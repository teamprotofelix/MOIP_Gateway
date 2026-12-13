"""Validate the Gateway sources and build a self-contained Pages artifact."""
import argparse
import hashlib
import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

if __package__:
    from . import pages, registry, navigator, ecosystem, monitoring, knowledge, open_gateway
else:
    import pages
    import registry
    import navigator
    import ecosystem
    import monitoring
    import knowledge
    import open_gateway

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / 'site'
DIST = ROOT / 'dist'
PRODUCTION = 'https://moip.ai.kr'
PREVIEW = 'https://gateway-pr.moip.ai.kr'
LOCAL_HOSTS = {'moip.ai.kr', 'www.moip.ai.kr', 'gateway-pr.moip.ai.kr'}
REQUIRED = ('index.html', 'quality.html', '404.html', 'status.html', 'manifest.json', 'sw.js', 'register-sw.js')
CSS_URL = re.compile(r"""url\(\s*["']?([^"'()]+?)["']?\s*\)""", re.I)
INLINE_STYLE = re.compile(r'<style\b[^>]*>(.*?)</style\s*>', re.I | re.S)


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.urls.extend(attrs[key] for key in ('src', 'href', 'poster') if attrs.get(key))
        if tag == 'meta' and attrs.get('property') in {'og:image', 'og:url'}:
            self.urls.append(attrs['content'])
        self.urls.extend(CSS_URL.findall(attrs.get('style', '')))


def check(site):
    errors = []
    for name in REQUIRED:
        if not (site / name).is_file():
            errors.append(f'Missing required file: {name}')
    for path in site.rglob('*'):
        if path.is_symlink():
            errors.append(f'Symlink not allowed: {path.relative_to(site)}')

    def check_ref(source, value):
        url = urlsplit(value)
        if url.scheme and url.scheme not in {'http', 'https'}:
            return
        if url.netloc and url.hostname not in LOCAL_HOSTS:
            return
        if not url.path:
            return
        path = unquote(url.path)
        target = site / path.lstrip('/') if path.startswith('/') else source.parent / path
        if target.is_dir():
            target /= 'index.html'
        if not target.resolve().is_relative_to(site.resolve()) or not target.is_file():
            errors.append(f'{source.relative_to(site)} → {value} missing')

    for page in site.rglob('*.html'):
        html = page.read_text(encoding='utf-8')
        parser = References()
        parser.feed(html)
        for url in parser.urls:
            check_ref(page, url)
        for css in INLINE_STYLE.findall(html):
            for url in CSS_URL.findall(css):
                check_ref(page, url)

    manifest = site / 'manifest.json'
    if manifest.is_file():
        data = json.loads(manifest.read_text(encoding='utf-8'))
        if data.get('start_url') != './' or data.get('scope') != './':
            errors.append('Manifest start_url and scope must both be ./')
        icons = data.get('icons', [])
        if not {'192x192', '512x512'} <= {icon['sizes'] for icon in icons}:
            errors.append('Manifest requires 192x192 and 512x512 icons')
        for icon in icons:
            check_ref(manifest, icon['src'])

    if errors:
        raise ValueError('\n'.join(sorted(set(errors))))


def build(site=SITE, dist=DIST, *, preview=False, observations=None):
    catalog = registry.load_registry(site)
    services = catalog['services']
    origin = PREVIEW if preview else PRODUCTION
    eco_bundle=ecosystem.load(services)
    rendered = dict(pages.render_pages(site, services, origin=origin, preview=preview, ecosystem_bundle=eco_bundle))
    markdown = registry.render_markdown(services)
    if registry.SERVICE_DOC.read_text(encoding='utf-8') != markdown:
        raise ValueError('Service directory is out of date. Run python tools/build.py --update-service-docs')
    version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    if dist.exists():
        shutil.rmtree(dist)
    shutil.copytree(site, dist, ignore=shutil.ignore_patterns('CNAME', '.git', '__pycache__'))
    (dist / '.nojekyll').touch()
    for name, html in rendered.items():
        page = dist / name
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(html.replace('__GATEWAY_VERSION__', version) if name.endswith('developers.html') else html, encoding='utf-8')
    api = dist / 'api'
    api.mkdir(exist_ok=True)
    (api / 'services.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (dist / 'services.md').write_text(markdown, encoding='utf-8')

    if preview:
        manifest = dist / 'manifest.json'
        data = json.loads(manifest.read_text(encoding='utf-8'))
        data.update(name='MOIP Gateway 검토', short_name='MOIP 검토')
        manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    (dist / 'version.json').write_text(
        json.dumps({'version': version, 'environment': 'preview' if preview else 'production'}) + '\n',
        encoding='utf-8',
    )
    navigator.write_data(dist, services, pages.load_locales())
    ecosystem.write_data(dist, services, pages.load_locales())
    monitoring.build_data(dist,services,*eco_bundle[:2],pages.load_locales(),'preview' if preview else 'production',observations)
    knowledge.publish(dist, site, services, eco_bundle, origin, version, pages.load_locales())
    open_gateway.write_public(dist, services, eco_bundle, origin, version, pages.load_locales(), 'preview' if preview else 'production')
    # Anchor generated schemas to this application release, independently of the
    # downloaded manifest. This is integrity checking, not a digital signature.
    explorer=dist/'api-explorer.js'
    template=explorer.read_text(encoding='utf-8')
    marker='__GATEWAY_SCHEMA_HASHES__'
    if template.count(marker)!=1: raise ValueError('Expected one API schema hash placeholder')
    schema_hashes={'/'+p.relative_to(dist).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted((dist/'api/v1/schemas').glob('*.json'))}
    explorer.write_text(template.replace(marker,json.dumps(schema_hashes,sort_keys=True)),encoding='utf-8')
    check(dist)
    worker = dist / 'sw.js'
    files = sorted(path for path in dist.rglob('*') if path.is_file() and not path.relative_to(dist).as_posix().startswith(('monitoring/', 'api/v1/observatory/')))
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(dist).as_posix().encode('utf-8') + b'\0')
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    revision = f'{version}-{digest.hexdigest()[:16]}'
    precache = [p.relative_to(dist).as_posix() for p in files if p not in {worker, dist / '.nojekyll'} and (not p.relative_to(dist).as_posix().startswith('api/v1/') or p.relative_to(dist).as_posix() in {'api/v1/index.json','api/v1/services.json','api/v1/manifest.json','api/v1/schemas/discovery.json','api/v1/schemas/services.json','api/v1/schemas/manifest.json'})]
    template = worker.read_text(encoding='utf-8')
    if any(template.count(marker) != 1 for marker in ('__GATEWAY_REVISION__', '__GATEWAY_PRECACHE__')):
        raise ValueError('Expected one revision and one precache placeholder in sw.js')
    worker.write_text(
        template.replace('__GATEWAY_REVISION__', revision).replace('__GATEWAY_PRECACHE__', json.dumps(precache)),
        encoding='utf-8',
    )
    print(f'Pages artifact: {len(files)} files ({revision})')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', action='store_true', help='Build for gateway-pr.moip.ai.kr')
    parser.add_argument('--update-service-docs', action='store_true', help='Regenerate resources/SERVICES.md')
    parser.add_argument('--observations', type=Path, help='Validated environment-specific snapshot')
    args = parser.parse_args()
    try:
        if args.update_service_docs:
            services = registry.load_registry(SITE)['services']
            registry.SERVICE_DOC.write_text(registry.render_markdown(services), encoding='utf-8')
        else:
            build(preview=args.preview, observations=args.observations)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{exc}\n')
