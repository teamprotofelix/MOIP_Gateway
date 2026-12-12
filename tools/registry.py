"""Validate the service registry and render the site and reference catalog."""
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'registry/services.json'
SCHEMA = ROOT / 'schemas/services.schema.json'
SERVICE_DOC = ROOT / 'resources/SERVICES.md'
STAGE = {'live': ('운영 중', 'Live'), 'beta': ('베타', 'Beta'), 'unspecified': ('미기재', 'Unspecified')}
ACCESS = {'public': '공개', 'restricted': '제한', 'unspecified': '미기재'}
CATEGORIES = {
    'hub': '허브', 'operations': '운영', 'daily': '일상 업무', 'diagnosis': '진단 지원',
    'model': '오픈 모델', 'research': '연구', 'resources': '자료', 'partners': '파트너',
}
REFERENCE = re.compile(r'\{\{service:([a-z0-9-]+):(url|repository)\}\}')


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def load_registry(site, path=REGISTRY):
    data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    Draft202012Validator.check_schema(schema)
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda error: error.json_path)
    if errors:
        raise ValueError('\n'.join(f'{error.json_path}: {error.message}' for error in errors))

    ids = set()
    urls = set()
    for service in data['services']:
        service_id = service['id']
        if service_id in ids:
            raise ValueError(f'Duplicate service ID: {service_id}')
        ids.add(service_id)
        url = urlsplit(service['url'])
        if url.scheme:
            forbidden = set('<>"') | {chr(92)}
            if (not url.hostname or url.username is not None or url.password is not None
                    or forbidden.intersection(service['url'])):
                raise ValueError(f'{service_id}: invalid HTTPS service URL')
            port = url.port if url.port is not None else 443
            key = (url.hostname.lower(), port, url.path.rstrip('/'), url.query, url.fragment)
        else:
            target = site / url.path.lstrip('/')
            if target.is_dir():
                target /= 'index.html'
            if not target.resolve().is_relative_to(site.resolve()) or not target.is_file():
                raise ValueError(f'{service_id}: missing local service route {url.path}')
            key = target.resolve()
        if key in urls:
            raise ValueError(f'Duplicate service URL: {service["url"]}')
        urls.add(key)
        if image := service.get('image'):
            target = site / image
            if not target.resolve().is_relative_to(site.resolve()) or not target.is_file():
                raise ValueError(f'{service_id}: missing service image {image}')
    return data


def host(service):
    return urlsplit(service['url']).netloc


def home_card(service):
    home = service['home']
    features = '\n'.join(f'<li>{escape(item)}</li>' for item in home['features'])
    return f'''<article class="service-card" data-service-id="{service['id']}">
<div class="card-media">
<img alt="{escape(home['imageAlt'])}" loading="lazy" src="{escape(service['image'])}"/>
<span class="card-badge">{escape(home['badge'])}</span>
</div>
<div class="card-body">
<p class="card-url">{escape(host(service))}</p>
<h3 class="card-title">{escape(service['title']['ko'])}</h3>
<p class="card-subtitle">{escape(service['description']['ko'])}</p>
<ul class="feature-list">
{features}
</ul>
<div class="card-footer">
<span class="service-tag">{escape(home['tag'])}</span>
<a class="card-link" href="{escape(service['url'])}">바로 이동</a>
</div>
</div>
</article>'''


def footer_link(service, external=False):
    title = escape(service['title']['ko'])
    attrs = ' rel="noopener noreferrer" target="_blank"' if external else ''
    hint = '<span class="sr-only">(새 탭에서 열림)</span>' if external else ''
    return f'<a href="{escape(service["url"])}"{attrs}>{title} — {escape(host(service))}{hint}</a>'


def fallback_link(service):
    return f'''<a class="service" href="{escape(service['url'])}">
  <strong>{escape(service['title']['ko'])}</strong>
  <span>{escape(service['home']['summary'])}</span>
  <span class="url">{escape(host(service))}</span>
</a>'''


def bilingual(ko, en):
    return f'<span class="i18n-block-ko">{escape(ko)}</span><span class="i18n-block-en" lang="en">{escape(en)}</span>'


def directory_card(service):
    directory = service['directory']
    stage = service['stage']
    title = service['title']
    description = service['description']
    audience = directory['audience']
    badge_ko, badge_en = STAGE[stage]
    label_ko = escape(f"{title['ko']} · {badge_ko} (새 탭)")
    label_en = escape(f"{title['en']} · {badge_en} (opens in new tab)")
    keywords = escape(f"{directory['keywords']} {title['ko']} {title['en']}".lower())
    return f'''<a class="service-card" href="{escape(service['url'])}" target="_blank" rel="noopener noreferrer"
   data-service-id="{service['id']}" data-category="{service['category']}" data-status="{stage}"
   data-keywords="{keywords}" aria-label="{label_ko}" data-label-ko="{label_ko}" data-label-en="{label_en}">
<div class="service-thumb">
<span class="badge badge-{stage}">{bilingual(badge_ko, badge_en)}</span>
<img src="{escape(service['image'])}" alt="" width="640" height="360" loading="lazy" decoding="async" onerror="this.style.opacity=0.2">
</div>
<div class="service-body">
<div class="en">{escape(directory['label'])}</div>
<h3>{bilingual(title['ko'], title['en'])}</h3>
<p>{bilingual(description['ko'], description['en'])}</p>
<div class="service-meta"><span class="chip">{bilingual(audience['ko'], audience['en'])}</span></div>
<div class="service-cta">{bilingual('바로가기 →', 'Open →')} <i class="fas fa-external-link-alt" aria-hidden="true" style="font-size:0.75em"></i></div>
</div></a>'''


def section(text, marker, replacement):
    token = f'<!-- services:{marker} -->'
    if text.count(token) != 1:
        raise ValueError(f'Expected exactly one {token}')
    return text.replace(token, replacement)


def render_pages(site, services):
    home = [service for service in services if 'home' in service]
    directory = sorted((service for service in services if 'directory' in service),
                       key=lambda service: service['stage'] != 'live')
    by_id = {service['id']: service for service in services}

    def resolve(match):
        service_id, field = match.groups()
        if field not in by_id.get(service_id, {}):
            raise ValueError(f'Unknown service reference: {service_id}.{field}')
        return escape(by_id[service_id][field])

    blocks = {
        'index.html': {
            'home': '\n'.join(map(home_card, home)),
            'home-count': str(len(home)),
            'home-footer': '\n'.join(map(footer_link, home)),
            'research-footer': '\n'.join(footer_link(s, external=True) for s in services
                                        if s['category'] == 'research' and 'home' not in s),
        },
        'quality.html': {'directory': '\n'.join(map(directory_card, directory))},
        '404.html': {'404': '\n'.join(map(fallback_link, home))},
    }
    pages = {}
    for name, page_blocks in blocks.items():
        text = (site / name).read_text(encoding='utf-8')
        for marker, replacement in page_blocks.items():
            text = section(text, marker, replacement)
        text = REFERENCE.sub(resolve, text)
        if '<!-- services:' in text or '{{service:' in text:
            raise ValueError(f'{name}: unresolved service template')
        pages[name] = text
    return pages


def render_markdown(services):
    lines = [
        '# 서비스 디렉터리', '',
        '<!-- Generated from registry/services.json by python tools/build.py --update-service-docs -->', '',
        '운영 단계와 접근 범위는 카탈로그에 등록된 값입니다. 실시간 가용성은 별도로 확인해야 합니다.', '',
        '| 구분 | 서비스 | 운영 단계 | 접근 범위 | 연결 | GitHub |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for service in services:
        title = escape(service['title']['ko']).replace('|', '&#124;')
        url = service['url']
        if url.startswith('/'):
            url = 'https://moip.ai.kr' + url
        repo = '—'
        if 'repository' in service:
            repo = f'<{service["repository"]}>'
        lines.append(f'| {CATEGORIES[service["category"]]} | {title} | {STAGE[service["stage"]][0]} | '
                     f'{ACCESS[service["access"]]} | <{url.replace("|", "%7C")}> | {repo} |')
    return '\n'.join(lines) + '\n'


def render_status(services):
    rows = '\n'.join(
        f'<tr><th scope="row"><a href="{escape(s["url"])}">{escape(s["title"]["ko"])}</a></th>'
        f'<td>{CATEGORIES[s["category"]]}</td><td>{STAGE[s["stage"]][0]}</td><td>{ACCESS[s["access"]]}</td></tr>'
        for s in services
    )
    return f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>서비스 상태 | MOIP Gateway</title>
<link rel="manifest" href="manifest.json">
<style>
body {{ font: 1rem/1.6 system-ui, sans-serif; max-width: 60rem; margin: auto; padding: 1.5rem; color: #0e2a52; }}
a {{ color: #154e91; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ text-align: left; padding: .65rem; border-bottom: 1px solid #d8e1ed; }}
.table {{ overflow-x: auto; }}
</style>
</head>
<body>
<nav><a href="./">MOIP Gateway</a> · <a href="quality.html">서비스 검색</a></nav>
<main>
<h1>서비스 상태</h1>
<p>카탈로그에 등록된 운영 단계와 접근 범위입니다. 실시간 가용성은 표시하지 않습니다.</p>
<div class="table"><table>
<thead><tr><th scope="col">서비스</th><th scope="col">구분</th><th scope="col">운영 단계</th><th scope="col">접근 범위</th></tr></thead>
<tbody>
{rows}
</tbody>
</table></div>
<p><a href="api/services.json">서비스 카탈로그 JSON</a></p>
</main>
<script src="register-sw.js" defer></script>
</body>
</html>
'''
