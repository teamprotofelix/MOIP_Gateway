"""Explicit publication of reviewed Markdown sources; no network on build."""
import hashlib
import json
import re
import unicodedata
from html import escape
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urlsplit

from jsonschema import Draft202012Validator
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
LANGS = ('ko', 'en', 'ja')
DOMAINS = ('work', 'knowledge', 'intelligence', 'research', 'learning', 'network')
MAX_DOC = 256 * 1024
MAX_INDEX = 2 * 1024 * 1024
MAX_PUBLICATION = 8 * 1024 * 1024
REPO = 'teamprotofelix/MOIP_Gateway'
# Narrow secret patterns, supplementary to human publication review.
SECRET = re.compile(r'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-(?:proj-)?[A-Za-z0-9_-]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)', re.I)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_text(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n'


def checked_path(root, relative):
    path = PurePosixPath(relative)
    if (not relative or '\\' in relative or path.is_absolute()
            or any(p in ('..', '.') for p in relative.split('/'))
            or any(not p for p in relative.split('/'))):
        raise ValueError('Unsafe knowledge path')
    current = root
    for part in path.parts:
        current /= part
        if current.is_symlink():
            raise ValueError('Knowledge symlink refused')
    if not current.resolve().is_relative_to(root.resolve()) or not current.is_file():
        raise ValueError('Missing or unsafe knowledge source')
    return current


def read_catalog(root=ROOT, service_ids=()):
    raw = (root / 'registry/knowledge.json').read_bytes()
    if len(raw) > MAX_INDEX:
        raise ValueError('Knowledge registry too large')
    value = json.loads(raw)
    schema = json.loads((root / 'schemas/knowledge.schema.json').read_text())
    Draft202012Validator(schema).validate(value)
    rows = value['documents']
    ids = {d['id'] for d in rows}
    if len(ids) != len(rows):
        raise ValueError('Duplicate knowledge ID')
    visible = {d['id'] for d in rows if d['public'] and d['status'] != 'draft'}
    public = []
    bodies = {}
    for row in rows:
        ident, source = row['id'], row['source']
        if not set(row['services']) <= set(service_ids) or not set(row['domains']) <= set(DOMAINS):
            raise ValueError('Invalid knowledge service/domain relation: ' + ident)
        if not set(row['related']) <= ids - {ident}:
            raise ValueError('Invalid related document: ' + ident)
        if ident not in visible:
            continue
        if not set(row['related']) <= visible:
            raise ValueError('Public document references unpublished document: ' + ident)
        if row['kind'] == 'local':
            if (source['repository'] != REPO or not source['path'].startswith('docs/')
                    or not source['path'].endswith('.md') or row['language'] not in LANGS
                    or row['translations'] or not row['revision'] or not row['appliesTo']):
                raise ValueError('Invalid local knowledge source: ' + ident)
            path = checked_path(root, source['path'])
            body = path.read_bytes()
            if len(body) > MAX_DOC or sha(body) != source['sha256']:
                raise ValueError('Knowledge source SHA-256 mismatch or size limit: ' + ident)
            text = body.decode('utf-8', errors='strict')
            if SECRET.search(text):
                raise ValueError('Potential credential in knowledge source: ' + ident)
            reject_comments(text)
            bodies[ident] = text
        elif row['kind'] == 'external':
            if row['language'] is not None or row['translations'] or row['images']:
                raise ValueError('External references cannot claim published bodies')
        else:
            raise ValueError('Snapshot body publication requires explicit implementation and review')
        # Never expose unpublished references or a free-form redirect.
        expected = 'https://github.com/' + source['repository'] + '/blob/' + source['commit'] + '/' + source['path']
        if source['url'] != expected or '..' in PurePosixPath(source['path']).parts or not re.fullmatch(r'[A-Za-z0-9_./-]+', source['path']):
            raise ValueError('Invalid pinned knowledge source URL')
        if SECRET.search(json_text(row)):
            raise ValueError('Potential credential in knowledge metadata')
        public.append(row)
    return sorted(public, key=lambda d: d['id']), bodies


def route(lang, ident=None):
    prefix = '' if lang == 'ko' else '/' + lang
    return prefix + ('/knowledge.html' if ident is None else '/knowledge/' + ident + '/')


def slug(text):
    text = unicodedata.normalize('NFKC', text).casefold()
    return re.sub(r'[\W_]+', '-', text, flags=re.UNICODE).strip('-') or 'section'


def inline_text(token):
    return ''.join('\n' if t.type in ('softbreak', 'hardbreak') else t.content for t in (token.children or []) if t.type in ('text', 'code_inline', 'softbreak', 'hardbreak', 'image'))


def reject_comments(text):
    # Fail closed, including malformed/unclosed markers and literal code examples.
    # Public authors must use an escaped example instead of a raw comment opener.
    if '<!--' in text:
        raise ValueError('HTML comment opener in public knowledge source')


def parser():
    return MarkdownIt('commonmark', {'html': False, 'linkify': False}).enable('table')


def headings(tokens):
    used = set()
    toc = []
    for i, token in enumerate(tokens):
        if token.type != 'heading_open':
            continue
        label = inline_text(tokens[i + 1])
        base = 'doc-' + slug(label)
        ident = base
        n = 2
        while ident in used:
            ident = f'{base}-{n}'
            n += 1
        used.add(ident)
        token.attrSet('id', ident)
        toc.append({'id': ident, 'title': label, 'level': int(token.tag[1])})
    return toc


def render_markdown(row, text, rows, lang, site, toc_by_path):
    reject_comments(text)
    md = parser()
    unavailable = {'ko': '발행되지 않은 자료', 'en': 'Unavailable in this publication', 'ja': '未公開の資料'}[lang]
    md.renderer.rules['unavailable_link_close'] = lambda tokens, idx, options, env: (
        ' <span class="k-link-note" lang="' + lang + '">(' + escape(unavailable) + ')</span></span>')
    tokens = md.parse(text)
    toc = headings(tokens)
    own_path = row['source']['path']
    local_by_path = {r['source']['path']: r for r in rows if r['kind'] == 'local'}
    segments = []
    current = ''
    for i, token in enumerate(tokens):
        if token.type == 'heading_open':
            current = token.attrGet('id')
        if token.type == 'inline':
            label = inline_text(token)
            if label:
                segments.append({'heading': current, 'text': label})
            unavailable_link = False
            for child in token.children or []:
                if child.type == 'link_open':
                    unavailable_link = False
                    href = child.attrGet('href') or ''
                    u = urlsplit(href)
                    safe = None
                    if u.scheme == 'https' and u.hostname and not u.username and not u.password:
                        safe = href
                    elif not u.scheme and not u.netloc and not u.query:
                        rawpath = unquote(u.path)
                        target = str(PurePosixPath(own_path).parent / rawpath) if rawpath else own_path
                        if rawpath.startswith('/') or '..' in PurePosixPath(target).parts:
                            target = ''
                        if target in local_by_path:
                            fragment = ''
                            if u.fragment:
                                candidate = unquote(u.fragment)
                                anchors = toc_by_path[target]
                                candidate = candidate if candidate.startswith('doc-') else 'doc-' + slug(candidate)
                                if candidate in anchors:
                                    fragment = '#' + quote(candidate)
                                else:
                                    fragment = None
                            if fragment is not None:
                                safe = route(lang, local_by_path[target]['id']) + fragment
                    if safe:
                        child.attrSet('href', safe)
                        if safe.startswith('https://'):
                            child.attrSet('rel', 'noopener noreferrer')
                    else:
                        child.type = 'span_open'
                        child.tag = 'span'
                        child.attrs = {'class': 'k-unavailable-link'}
                        unavailable_link = True
                elif child.type == 'link_close' and unavailable_link:
                    child.type = 'unavailable_link_close'
                    child.tag = 'span'
                    unavailable_link = False
                elif child.type == 'image':
                    src = unquote(child.attrGet('src') or '')
                    if src not in row['images']:
                        raise ValueError('Unapproved knowledge image: ' + row['id'])
                    checked_path(site, src)
                    if not src.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.gif')):
                        raise ValueError('Unsupported knowledge image type')
                    child.attrSet('src', '/' + src)
        if token.type in ('fence', 'code_block'):
            segments.append({'heading': current, 'text': token.content})
    return md.renderer.render(tokens, md.options, {}), toc, segments


def write(dist, path, content):
    target = dist / path.lstrip('/')
    if target.name == '' or path.endswith('/'):
        target /= 'index.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding='utf-8')


def link(href, label, cls=''):
    return f'<a href="{escape(href)}"{(" class="+chr(34)+escape(cls)+chr(34)) if cls else ""}>{escape(label)}</a>'


def doc_link(row, lang):
    return link(route(lang, row['id']) if row['kind'] == 'local' else row['source']['url'], row['title'][lang])


def section(label, body, ident=''):
    return f'<section class="wrap section" id="{escape(ident)}"><h2>{escape(label)}</h2>{body}</section>'


def details(label, body):
    return f'<details class="k-details" open><summary>{escape(label)}</summary>{body}</details>'


def list_docs(rows, lang):
    return '<ul>' + ''.join('<li>' + doc_link(d, lang) + '</li>' for d in rows) + '</ul>'


def select(name, label, items, all_label):
    return f'<label>{escape(label)}<select id="k-{name}"><option value="">{escape(all_label)}</option>' + ''.join(f'<option value="{escape(value)}">{escape(title)}</option>' for value, title in items) + '</select></label>'


def language_metadata(row, msg):
    available = ([row['language']] if row['language'] else []) + row['translations']
    translations = ', '.join(row['translations']) or msg['k.noTranslation']
    return (f'<p class="muted">{escape(msg["k.available"])}: {escape(", ".join(available) or msg["k.unknown"])}'
            f' · {escape(msg["k.translation"])}: {escape(translations)}</p>')


def provenance_hash(label, value, msg):
    # Native disclosure keeps the complete identifier available even without JS.
    name = escape(label)
    full = escape(value)
    short = escape(value[:12]) + '…'
    copy_label = escape(msg['k.copy'] + ' ' + label)
    return (f'<dt>{name}</dt><dd class="k-hash-row">'
            f'<div class="k-hash-actions"><details class="k-hash-value"><summary>'
            f'<code>{short}</code> <span class="k-hash-hint">{escape(msg["k.fullValue"])}</span></summary>'
            f'<code class="k-hash-full">{full}</code></details>'
            f'<button class="button k-hash-copy" type="button" aria-label="{copy_label}" hidden>{escape(msg["k.copy"])}</button></div>'
            '<span class="k-hash-status" role="status"></span></dd>')


def provenance_panel(row, msg):
    source = row['source']
    extra = (f'<p class="muted">{escape(msg["k.externalHash"])}</p>' + language_metadata(row,msg)
             if row['kind'] == 'external' else '')
    return (f'<details class="k-details k-provenance-panel"><summary>{escape(msg["k.provenance"])}</summary>'
            f'{extra}<dl class="k-provenance"><dt>{escape(msg["k.repo"])}</dt><dd>{escape(source["repository"])}</dd>'
            + provenance_hash('Commit',source['commit'],msg)
            + provenance_hash('SHA-256',source['sha256'],msg) + '</dl></details>')


def portal(rows, lang, msg, publication, version, service_names):
    local = [d for d in rows if d['kind'] == 'local']
    groups = [('k.technical', local), ('k.research', [d for d in rows if d['category'] == 'Research']), ('k.standards', [d for d in rows if d['category'] == 'Standards'])]
    def options(key, translate=lambda x: x):
        values = sorted({v for d in rows for v in (d[key] if isinstance(d[key], list) else [d[key]]) if v is not None})
        return [(v, translate(v)) for v in values]
    selectors = ''.join(select(name, msg['k.' + label], opts, msg['k.all']) for name, label, opts in [
        ('category','category',options('category',lambda x: msg['k.category.'+x])),
        ('domain','domain',options('domains',lambda x: msg['eco.'+x])),
        ('service','service',options('services',lambda x:service_names[x])),
        ('tag','tag',options('tags')), ('language','language',options('language')),
        ('translation','translation',options('translations') + [('none',msg['k.noTranslation'])]),
        ('available','available',[(code,code) for code in LANGS if any(code in ([d['language']] + d['translations']) for d in local)]),
        ('status','status',options('status',lambda x:msg['k.'+x])),
        ('kind','kind',options('kind',lambda x:msg['k.externalKind' if x=='external' else 'k.'+x])),
        ('sort','sort',[('relevance',msg['k.relevance']),('title',msg['k.title'])])])
    cards = []
    for label, group in groups:
        items = []
        for d in group:
            external = d['kind'] == 'external'
            source_type = (msg['k.externalKind'] + ' · ' + msg['k.metadata'] if external
                           else msg['k.bodySearch'] + ' · ' + (d['language'] or msg['k.unknown']))
            language = '' if external else language_metadata(d,msg)
            provenance = provenance_panel(d,msg) if external else ''
            items.append(f'<article class="service-card k-card" data-k-id="{d["id"]}"><div class="card-body"><p class="badge">{escape(msg["k.category."+d["category"]])}</p><h3>{doc_link(d,lang)}</h3><p>{escape(d["summary"][lang])}</p><p class="muted">{escape(source_type)}</p>{language}{provenance}<p class="k-snippet" hidden></p><button type="button" class="button k-favorite" data-k-favorite="{d["id"]}" hidden>{escape(msg["k.favorites"])}</button></div></article>')
        cards.append(f'<section class="k-group" data-k-group><h2>{escape(msg[label])}</h2><div class="card-grid">{"".join(items)}</div></section>')
    return f'''<section class="wrap section" id="k-portal" data-publication="{publication}">
<p>{len(local)} {escape(msg['k.count'])} · {escape(msg['k.publication'])} {escape(version)} · {escape(msg['k.noDate'])}</p>
<form id="k-search-form" hidden role="search"><label for="k-query">{escape(msg['k.search'])}</label><input type="search" id="k-query" maxlength="256" autocomplete="off"><div class="k-filters">{selectors}</div><button class="button" type="button" id="k-reset">{escape(msg['k.reset'])}</button></form>
<p class="muted">{escape(msg['k.privacy'])}</p><p id="k-results" role="status" aria-live="polite"></p>
<div id="k-saved" hidden><h2>{escape(msg['k.favorites'])}</h2><div id="k-favorites"></div><h2>{escape(msg['k.recent'])}</h2><div id="k-recent"></div><button class="button" type="button" id="k-clear">{escape(msg['k.clear'])}</button></div>
<p class="muted">{escape(msg['k.disclaimer'])}</p><div id="k-groups">{"".join(cards)}</div></section>
<script src="/knowledge-index.js" defer></script><script src="/knowledge-engine.js" defer></script><script src="/knowledge.js" defer></script>'''


def document(row, rows, rendered, toc, lang, msg, version, service_names, service_urls, publication):
    source = row['source']
    ident = row['id']
    related = [d for d in rows if d['id'] in row['related']]
    locals_ = [d for d in rows if d['kind'] == 'local']
    i = locals_.index(row)
    neighbors = []
    if i:
        neighbors.append(link(route(lang,locals_[i-1]['id']),msg['k.previous']+' · '+locals_[i-1]['title'][lang]))
    if i+1<len(locals_):
        neighbors.append(link(route(lang,locals_[i+1]['id']),msg['k.next']+' · '+locals_[i+1]['title'][lang]))
    table = '<ul>' + ''.join(f'<li class="k-level-{h["level"]}">{link("#"+quote(h["id"]),h["title"])}</li>' for h in toc) + '</ul>'
    language_note = f'<p class="muted">{escape(msg["k.fallback"])}</p>' if lang != row['language'] else ''
    return f'''<div class="wrap section k-layout" data-k-document="{ident}" data-publication="{publication}">
<aside>{details(msg['k.documents'],list_docs(locals_,lang))}</aside>
<div class="k-reader">
<p>{link(route(lang),msg['knowledgeNav'])} / {escape(msg['k.category.'+row['category']])}</p>
<h1>{escape(row['title'][lang])}</h1><p>{escape(row['summary'][lang])}</p>
<p class="muted">{escape(msg['k.original'])}: {row['language']} · {escape(msg['k.revision'])}: {escape(row['revision'])} · {escape(msg['k.applies'])}: {escape(row['appliesTo'])} · {escape(msg['k.publication'])}: {escape(version)}</p>
{language_metadata(row,msg)}{language_note}<button class="button k-favorite" data-k-favorite="{ident}" hidden>{escape(msg['k.favorites'])}</button>
<article class="k-markdown" lang="{row['language']}">{rendered}</article>
<p>{link(source['url'],msg['k.source'])} · {escape(msg['k.noDate'])}</p>{provenance_panel(row,msg)}
<p>{link('/api/v1/knowledge/'+ident+'.json','JSON')}</p>
<h2>{escape(msg['k.service'])}</h2><ul class="k-related-services">{''.join('<li>'+link(service_urls[s],service_names[s])+' · '+link('/api/v1/services/'+s+'.json','JSON')+'</li>' for s in row['services'])}</ul>
<h2>{escape(msg['k.related'])}</h2>{list_docs(related,lang)}<nav class="actions">{" · ".join(neighbors)}</nav></div>
<aside class="k-toc">{details(msg['k.toc'],table)}</aside></div>
<script src="/knowledge-catalog.js" defer></script><script src="/knowledge-engine.js" defer></script><script src="/knowledge.js" defer></script>'''


def publish(dist, site, services, eco_bundle, origin, version, locales):
    rows, bodies = read_catalog(service_ids=[s['id'] for s in services])
    local = [d for d in rows if d['kind']=='local']
    toc_by_path = {d['source']['path']: {h['id'] for h in headings(parser().parse(bodies[d['id']]))} for d in local}
    index = []
    renders = {}
    for d in rows:
        rec = {**d, 'sections': [], 'headings': []}
        if d['kind'] == 'local':
            renders[d['id']] = {lang: render_markdown(d,bodies[d['id']],rows,lang,site,toc_by_path) for lang in LANGS}
            _, toc, segments = renders[d['id']]['ko']
            rec.update(sections=segments,headings=toc)
        index.append(rec)
    # Hash document input, not current Git commit or monitoring output.
    localized = {l:{k:v for k,v in m.items() if k.startswith('k.')} for l,m in locales.items()}
    publication = sha(json_text({'version':version,'documents':index,'locales':localized,
                                 'rendered':{i:{l:r[0] for l,r in v.items()} for i,v in renders.items()}}).encode())
    payload = {'publication':publication,'version':version,'documents':index,'locales':localized}
    catalog = {**payload,'documents':rows}
    encoded = json_text(payload)
    if len(encoded.encode()) > MAX_INDEX:
        raise ValueError('Knowledge search index size limit')
    write(dist,'data/knowledge/search-index.json',encoded)
    write(dist,'data/knowledge/catalog.json',json_text(catalog))
    write(dist,'/knowledge-index.js','globalThis.MOIP_KNOWLEDGE_INDEX = '+encoded.rstrip()+';\n')
    write(dist,'/knowledge-catalog.js','globalThis.MOIP_KNOWLEDGE_CATALOG = '+json_text(catalog).rstrip()+';\n')
    html_hashes = {}
    total = len(encoded.encode())
    for lang in LANGS:
        msg = locales[lang]
        names = {s['id']:s['title'][lang] for s in services}
        prefix = '' if lang=='ko' else lang+'/'
        service_urls = {s['id']: ('/'+prefix+s['url'].lstrip('/') if s['url'].startswith('/') else s['url']) for s in services}
        file = dist / (prefix+'knowledge.html')
        html = file.read_text(encoding='utf-8')
        file.write_text(html.replace('<!-- knowledge:portal -->',portal(rows,lang,msg,publication,version,names)),encoding='utf-8')
        for d in local:
            rendered,toc,_ = renders[d['id']][lang]
            body = document(d,rows,rendered,toc,lang,msg,version,names,service_urls,publication)
            detail = re.sub(r'(<main id="main">).*?(</main>)',lambda m:m[1]+'\n'+body+'\n'+m[2],html,flags=re.S)
            detail = detail.replace('<title>'+escape(msg['knowledgeTitle']),'<title>'+escape(d['title'][lang]),1)
            for code in LANGS:
                old,new = route(code),route(code,d['id'])
                detail = detail.replace('content="'+origin+old+'"','content="'+origin+new+'"').replace('href="'+origin+old+'"','href="'+origin+new+'"')
                detail = detail.replace('href="'+old+'" lang="'+code+'"','href="'+new+'" lang="'+code+'"')
            path = route(lang,d['id'])
            write(dist,path,detail)
            html_hashes[path]=sha(detail.encode())
            total+=len(detail.encode())
        home = section(msg['knowledgeTitle'],f'<p>{escape(msg["knowledgeDescription"])}</p><p>{len(local)} {escape(msg["k.count"])}</p>'+list_docs([d for d in local if d['id'] in ('architecture','navigator','knowledge')],lang)+link(route(lang),msg['knowledgeNav'],'button'),'knowledge-home')
        status = section(msg['k.guides'],list_docs([d for d in local if d['id'] in ('operations','observatory')],lang),'knowledge-status')
        navigator = section(msg['k.guides'],f'<div class="actions" id="knowledge-recommendations"></div>'+list_docs([d for d in local if d['id']=='navigator'],lang)+link(route(lang),msg['knowledgeNav']),'knowledge-navigator')
        ecosystem = '<div class="k-domain-links">'+''.join(f'<p>{escape(msg["eco."+domain])} · {len([d for d in rows if domain in d["domains"]])} — {link(route(lang)+"?domain="+domain,msg["k.guides"])}</p>' for domain in DOMAINS)+'</div>'
        for page,mark,fragment in [('index','home',home),('status','status',status),('navigator','navigator',navigator),('ecosystem','ecosystem',ecosystem)]:
            target=dist/(prefix+page+'.html')
            content=target.read_text(encoding='utf-8')
            marker='<!-- knowledge:'+mark+' -->'
            if content.count(marker)!=1:
                raise ValueError('Missing knowledge integration marker: '+page)
            target.write_text(content.replace(marker,fragment),encoding='utf-8')
    if total > MAX_PUBLICATION:
        raise ValueError('Knowledge core publication exceeds offline budget')
    write(dist,'data/knowledge/publication.json',json_text({'publication':publication,'version':version,'htmlSha256':html_hashes,'searchIndexSha256':sha(encoded.encode()),'localCount':len(local),'externalCount':len(rows)-len(local)}))
    print(f'Knowledge: {len(local)} local, {len(rows)-len(local)} external, search {len(encoded.encode())} bytes, core {total} bytes')
