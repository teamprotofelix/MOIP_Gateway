"""Build the localized gateway pages from the shared layout and service catalog."""
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from . import ecosystem, navigator, registry
else:
    import ecosystem
    import navigator
    import registry

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {'ko': '한국어', 'en': 'English', 'ja': '日本語'}
PAGES = {
    'index': ('indexTitle', 'indexDescription'),
    'navigator': ('navigatorTitle', 'navigatorDescription'),
    'ecosystem': ('ecosystemTitle', 'ecosystemDescription'),
    'quality': ('qualityTitle', 'qualityDescription'),
    'status': ('statusTitle', 'statusDescription'),
    '404': ('missingTitle', 'missingDescription'),
    'knowledge': ('knowledgeTitle', 'knowledgeDescription'),
    'developers': ('dev.title', 'dev.description'),
}
NAVIGATION = {'index': 'home', 'navigator': 'navigator', 'quality': 'directory', 'ecosystem': 'ecosystem', 'status': 'status', 'knowledge': 'knowledgeNav', 'developers': 'dev.nav'}
PAGE_BLOCKS = {'developers': (), 'knowledge': (), 'ecosystem': (), 'navigator': (), 'index': ('home', 'research'), 'quality': ('directory',),
               'status': ('status',), '404': ('404',)}
TOKEN = re.compile(r'\{\{([^{}]+)\}\}')


def load_locales(directory=ROOT / 'locales'):
    locales = {lang: json.loads((directory / f'{lang}.json').read_text(encoding='utf-8')) for lang in LANGUAGES}
    keys = set(locales['ko'])
    for lang, messages in locales.items():
        if set(messages) != keys:
            raise ValueError(f'{lang}: missing locale keys {sorted(keys - set(messages))}, '
                             f'extra keys {sorted(set(messages) - keys)}')
        if any(not isinstance(value, str) or not value.strip() for value in messages.values()):
            raise ValueError(f'{lang}: translations must be nonempty strings')
    return locales


def route(page, lang):
    prefix = '/' if lang == 'ko' else f'/{lang}/'
    return prefix if page == 'index' else f'{prefix}{page}.html'


def service_url(service, lang):
    url = service['url']
    if url == '/':
        return route('index', lang)
    if url == '/quality.html':
        return route('quality', lang)
    return url


def current_attr(page, current):
    return ' aria-current="page"' if page == current else ''


def render_card(service, lang, messages, kind):
    title = escape(service['title'][lang])
    desc = escape(service['description'][lang])
    url = escape(service_url(service, lang))
    image = ''
    if path := service.get('image'):
        image = f'<img class="card-image" src="/{escape(path)}" alt="" loading="lazy" decoding="async">'
    badge = messages[f'category.{service["category"]}']
    label = urlsplit(service['url']).hostname or ''
    metadata = ''
    target = ''
    id_attr = f' data-service-id="{service["id"]}"' if kind in {'home', 'directory'} else ''
    if kind == 'directory':
        stage = service['stage']
        directory = service['directory']
        badge = messages[f'stage.{stage}']
        label = directory['audience'][lang]
        keywords = ' '.join([directory['keywords'], *service['title'].values(), *service['description'].values(),
                             *directory['audience'].values(), directory['label'], badge])
        target = ' target="_blank" rel="noopener noreferrer"'
        metadata = (f' data-category="{service["category"]}" data-status="{stage}"'
                    f' data-keywords="{escape(keywords)}"')
    return f'''<article class="service-card"{id_attr}{metadata}>
{image}
<div class="card-body">
<p class="badge">{escape(badge)}</p>
<h3>{title}</h3>
<p>{desc}</p>
<p class="muted">{escape(label)}</p>
<a class="button" href="{url}"{target} aria-label="{escape(messages['open'])}: {title}{escape(messages['newTab']) if target else ''}">{escape(messages['open'])} <span aria-hidden="true">→</span></a>
</div>
</article>'''


def status_row(service, lang, messages):
    title = escape(service['title'][lang])
    url = escape(service_url(service, lang))
    fields = ''.join(f'<td>{escape(messages[f"{key}.{service[key]}"])}</td>'
                     for key in ('category', 'stage', 'access'))
    return f'<tr><th scope="row"><a href="{url}">{title}</a></th>{fields}</tr>'


def render_pages(site, services, *, origin, preview=False, ecosystem_bundle=None):
    locales = load_locales()
    version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    layout = (ROOT / 'templates/layout.html').read_text(encoding='utf-8')
    by_id = {service['id']: service for service in services}
    home = [service for service in services if 'home' in service]
    directory = sorted((s for s in services if 'directory' in s), key=lambda s: s['stage'] != 'live')
    research = [s for s in services if s['category'] == 'research' and 'home' not in s]
    sources = {page: (site / f'{page}.html').read_text(encoding='utf-8') for page in PAGES}
    eco_data, eco_mappings, eco_meta = ecosystem_bundle if ecosystem_bundle is not None else ecosystem.load(registry.load_registry(site)['services'])
    intents = navigator.load_intents(services)['intents']
    for lang, messages in locales.items():
        eco_home, eco_overview = ecosystem.render(eco_data, eco_mappings, eco_meta, services, intents, lang, messages, '' if lang == 'ko' else '/'+lang)
        blocks = {
            'home': '\n'.join(render_card(s, lang, messages, 'home') for s in home),
            'directory': '\n'.join(render_card(s, lang, messages, 'directory') for s in directory),
            'research': '\n'.join(render_card(s, lang, messages, 'research') for s in research),
            '404': '\n'.join(render_card(s, lang, messages, '404') for s in home),
            'status': '\n'.join(status_row(s, lang, messages) for s in services),
        }

        def replace(match):
            key = match[1]
            kind, _, value = key.partition(':')
            try:
                if key == 'origin':
                    return origin
                if kind == 't':
                    return escape(messages[value])
                if kind == 'page':
                    if value not in PAGES:
                        raise KeyError(value)
                    return route(value, lang)
                if kind == 'service':
                    service_id, field = value.split(':')
                    return escape(by_id[service_id][field])
                return fields[key]
            except KeyError as exc:
                raise ValueError(f'{lang}/{page}.html: unknown template key {key}') from exc

        for page, (title, description) in PAGES.items():
            body = sources[page].replace('<!-- ecosystem:home -->', eco_home).replace('<!-- ecosystem:overview -->', eco_overview)
            for block in PAGE_BLOCKS[page]:
                token = f'<!-- services:{block} -->'
                if body.count(token) != 1:
                    raise ValueError(f'{page}.html: expected one {token}')
                body = body.replace(token, blocks[block])
            fields = {
                'lang': lang, 'languageName': LANGUAGES[lang], 'title': escape(messages[title]),
                'description': escape(messages[description]), 'origin': origin, 'current': route(page, lang),
                'body': TOKEN.sub(replace, body),
                'releaseVersion': escape(version),
                'releaseState': escape(messages['release.preview' if preview else 'release.production']),
                'navigation': '\n'.join(
                    f'<a href="{route(target, lang)}"{current_attr(target, page)}>{escape(messages[key])}</a>'
                    for target, key in NAVIGATION.items()
                ),
                'languages': ''.join(
                    f'<li><a href="{route(page, code)}" lang="{code}" hreflang="{code}"'
                    f'{current_attr(code, lang)}>{label}</a></li>'
                    for code, label in LANGUAGES.items()
                ),
                'alternates': '\n'.join(
                    f'<link rel="alternate" hreflang="{code}" href="{origin}{route(page, code)}">'
                    for code in LANGUAGES
                ),
            }
            html = TOKEN.sub(replace, layout)
            if preview or page == '404':
                html = html.replace('</head>', '<meta name="robots" content="noindex, nofollow">\n</head>', 1)
            if TOKEN.search(html) or '<!-- services:' in html:
                raise ValueError(f'{lang}/{page}.html: unresolved template')
            filename = f'{page}.html'
            yield filename if lang == 'ko' else f'{lang}/{filename}', html
