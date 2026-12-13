"""Build offline ecosystem guidance from reviewed, public metadata."""
import hashlib
import json
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from jsonschema import Draft202012Validator
if __package__:
    from .registry import unique_keys
else:
    from registry import unique_keys

ROOT=Path(__file__).resolve().parents[1]
DOMAINS=('work','knowledge','intelligence','research','learning','network')
SOURCE='https://github.com/teamprotofelix/EQAI_Ecosystem'
HQ='https://teamprotofelix.github.io/'
FILES=('VERSION','registry/services.json','graph/graph.json')
def read(path):
    return json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=unique_keys)
def canonical(data):
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
def digest(data):
    return hashlib.sha256(data).hexdigest()
def safe_url(value):
    u=urlsplit(value)
    if u.scheme!='https' or not u.hostname or u.username is not None or u.password is not None or '\\' in value or any(c.isspace() or ord(c)<32 for c in value):
        raise ValueError('Unsafe ecosystem URL')
    return value
def validate(data,mappings,meta,services):
    for value,name in ((data,'ecosystem'),(mappings,'ecosystem-mappings')):
        schema=read(ROOT/'schemas'/(name+'.schema.json'))
        errors=list(Draft202012Validator(schema).iter_errors(value))
        if errors:
            raise ValueError(errors[0].message)
    if meta['schemaVersion']!=1 or meta['sourceRepository']!=SOURCE or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',meta['sourceCommit']):
        raise ValueError('Invalid source metadata')
    if meta['ecosystemVersion']!=data['ecosystemVersion'] or meta['snapshotSha256']!=digest(canonical(data)):
        raise ValueError('Snapshot version or SHA-256 mismatch')
    if set(meta['sourceFiles'])!=set(FILES) or not re.fullmatch(r'[0-9a-f]{64}',meta['publicationPolicySha256']):
        raise ValueError('Invalid publication metadata')
    for hashes in meta['sourceFiles'].values():
        if set(hashes)!={'rawSha256','gitBlobSha256'} or not all(re.fullmatch(r'[0-9a-f]{64}',h) for h in hashes.values()):
            raise ValueError('Invalid source hash')
    if (len(data['services']),len(data['relations']))!=(meta['serviceCount'],meta['relationCount']):
        raise ValueError('Snapshot count mismatch')
    ids={s['id']:s for s in data['services']}
    if len(ids)!=len(data['services']) or set(data['domains'])!=set(DOMAINS):
        raise ValueError('Duplicate service or invalid domain')
    if {s['id'] for s in meta['excluded']['services']} & ids.keys():
        raise ValueError('Excluded candidate imported')
    for s in ids.values():
        for k in ('url','repository','sourceUrl'):
            if s[k]: safe_url(s[k])
    nodes={'service:'+i for i in ids}|{'domain:'+i for i in DOMAINS}
    seen=set(); memberships=set()
    for e in data['relations']:
        key=(e['source'],e['target'],e['predicate'])
        if key in seen or not {e['source'],e['target']}<=nodes:
            raise ValueError('Duplicate or unknown relation')
        seen.add(key)
        if e['predicate']=='belongs_to':
            if not e['source'].startswith('service:') or not e['target'].startswith('domain:') or e['verification']!='classification':
                raise ValueError('Invalid classification direction')
            memberships.add((e['source'][8:],e['target'][7:]))
        elif not all(e[k].startswith('service:') for k in ('source','target')):
            raise ValueError('Invalid service relation')
        if e['reference'].startswith('https://'): safe_url(e['reference'])
        elif e['reference'] not in FILES: raise ValueError('Unknown relationship reference')
    if memberships!={(s['id'],d) for s in ids.values() for d in s['domains']}:
        raise ValueError('Domain membership mismatch')
    gw={s['id']:s for s in services};gseen=set();eseen=set()
    for m in mappings['mappings']:
        g,e=m['gatewayServiceId'],m['ecosystemServiceId']
        if g in gseen or e in eseen or g not in gw or e not in ids or m['sourceCommit']!=meta['sourceCommit']:
            raise ValueError('Duplicate, unknown or stale mapping')
        gseen.add(g);eseen.add(e);safe_url(m['sourceUrl'])
        if m['mappingStatus']=='verified' and gw[g]['url'].rstrip('/')!=ids[e]['url'].rstrip('/'):
            raise ValueError('Unverified URL identity')
    return data,mappings,meta

def load(services,directory=ROOT/'registry'):
    return validate(*(read(directory/n) for n in ('ecosystem.json','ecosystem-mappings.json','ecosystem-snapshot.json')),services)

def display_data(data):
    items=read(ROOT/'registry/ecosystem-display.json')
    translations=items['translations']
    if items['schemaVersion']!=1 or set(translations)!={s['id'] for s in data['services']}:
        raise ValueError('Display translation IDs differ from snapshot')
    for row in translations.values():
        if set(row)!={'ja','en'} or set(row['ja'])!={'name','description'} or set(row['en'])!={'description'} or not all(isinstance(v,str) and v.strip() for x in row.values() for v in x.values()):
            raise ValueError('Incomplete display translation')
    return translations

def write_data(dist,services,locales):
    data,mappings,_=load(services)
    ids={s['id']:s for s in data['services']}
    verified={m['gatewayServiceId']:ids[m['ecosystemServiceId']]['domains'] for m in mappings['mappings'] if m['mappingStatus']=='verified'}
    translations=display_data(data)
    mapped={m['ecosystemServiceId'] for m in mappings['mappings']}
    extra=[{'id':s['id'],'domains':s['domains'],'status':s['status'],'title':{**s['name'],'ja':translations[s['id']]['ja']['name']}} for s in data['services'] if s['id'] not in mapped and s['status']!='paused']
    (dist/'ecosystem-data.js').write_text('globalThis.MOIP_ECOSYSTEM = '+json.dumps({'verified':verified,'extra':extra},ensure_ascii=True)+';\n',encoding='utf-8')

def link(url,label,external=True):
    attr=' target="_blank" rel="noopener noreferrer"' if external else ''
    return f'<a class="button" href="{escape(url)}"{attr}>{escape(label)}</a>'

def render(data,mappings,meta,services,intents,lang,msg,prefix):
    names={d:msg['eco.'+d] for d in DOMAINS}
    verified={m['ecosystemServiceId']:m['gatewayServiceId'] for m in mappings['mappings'] if m['mappingStatus']=='verified'}
    gw={s['id']:s for s in services}
    verified={s['id']:verified[s['id']] for s in data['services'] if s['id'] in verified and verified[s['id']] in gw and gw[verified[s['id']]]['url'].rstrip('/')==s['url'].rstrip('/')}
    graph_svg='<svg aria-hidden="true" viewBox="0 0 600 340" preserveAspectRatio="none"><path d="M300 170L300 32 M300 170L535 95 M300 170L535 245 M300 170L300 308 M300 170L65 245 M300 170L65 95"/></svg>'
    def graph(home=False):
        base=prefix+'/ecosystem.html' if home else ''
        buttons=''.join(f'<a class="eco-node eco-{d}" href="{base}#area-{d}" data-eco-select="{d}">{escape(names[d])}</a>' for d in DOMAINS)
        return f'<div class="eco-map">{graph_svg}<span class="eco-hub">MOIP Gateway</span>{buttons}</div>'
    actions=link(prefix+'/ecosystem.html',msg['ecoOverview'],False)+link('https://ecosystem.moip.ai.kr/',msg['ecoExplorer'])+link(SOURCE,'GitHub')
    home=f'<section class="wrap section" id="ecosystem"><h2>{escape(msg["ecosystemTitle"])}</h2><p>{escape(msg["ecosystemDescription"])}</p>{graph(True)}<p class="muted">{escape(msg["ecoDisclaimer"])}</p><div class="actions">{actions}</div></section>'
    translations=display_data(data)
    cards=[]
    for s in data['services']:
        gid=verified.get(s['id'])
        title=s['name'][lang] if lang in s['name'] else translations[s['id']]['ja']['name']
        desc=s['summaryKo'] if lang=='ko' else translations[s['id']][lang]['description']
        badges=' · '.join(names[d] for d in s['domains'])
        stage=msg['ecoStage.'+s['status']]
        links=link(gw[gid]['url'] if gid else s['url'],msg['open'])
        if s['repository']: links+=link(s['repository'],'GitHub')
        if gid:
            for i in intents:
                if gid in i['primaryServices'] or gid in i['relatedServices']:
                    links+=link(prefix+'/navigator.html?intent='+i['id'],i['title'][lang],False)
                    break
        links+=link(s['sourceUrl'],msg['ecoSource'])
        tags=' '.join(s['domains'])
        cards.append(f'<article class="service-card eco-card" id="service-{escape(s["id"])}" data-ecosystem-id="{escape(s["id"])}" data-eco-domains="{escape(tags)}"><div class="card-body"><h3>{escape(title)}</h3><p>{escape(desc)}</p><p class="muted">{escape(badges)} · {escape(stage)} · {escape(msg["ecoAccess"])} · {escape(msg["ecoHealth"])}</p><div class="actions">{links}</div></div></article>')
    areas=''.join(f'<li id="area-{d}"><strong>{escape(names[d])}</strong> — {escape(msg["ecoRole."+d])}</li>' for d in DOMAINS)
    platforms=[]
    for key,href in [('gateway',prefix+'/'),('eqai','https://eqai.moip.ai.kr/'),('ecosystem','https://ecosystem.moip.ai.kr/'),('hq',HQ),('peq','https://peqrule.moip.ai.kr/'),('marie','https://agent.moip.ai.kr/')]:
        platforms.append(f'<article class="service-card"><div class="card-body"><h3>{escape(msg["ecoPlatform."+key])}</h3><p>{escape(msg["ecoPlatformRole."+key])}</p>{link(href,msg["open"],key!="gateway")}</div></article>')
    relation_rows=[]
    by_id={s['id']:s for s in data['services']}
    for e in data['relations']:
        if e['predicate']=='belongs_to': continue
        a,b=(by_id[e[k][8:]] for k in ('source','target'))
        label=lambda s:s['name'].get(lang,translations[s['id']]['ja']['name'])
        relation_rows.append(f'<li>{escape(label(a))} → {escape(label(b))}: {escape(msg["ecoRelation."+e["predicate"]])} ({escape(msg["ecoRegistered"])}) {link(e["reference"],msg["ecoSource"])}</li>')
    hq_intro={'ko':'AI와 코딩을 탐구 도구로 활용하는 범학문적 연구·창작팀입니다. HQ는 대표 연구 본부이고 protofelix.moip.ai.kr은 독립 AI 공동창조 연구 프로젝트입니다.','en':'A transdisciplinary research and creation team using AI and code as tools for inquiry. HQ is the research headquarters; protofelix.moip.ai.kr is a separate human–AI co-creation research project.','ja':'AIとコーディングを探究の道具とする分野横断型の研究・創作チームです。HQは研究本部であり、protofelix.moip.ai.krは独立したAI共同創造研究プロジェクトです。'}[lang]
    roadmap=' · '.join(['v0.2 Structured Knowledge','v0.3 Explorer','v0.4 Knowledge Intelligence','v0.5 Connected Intelligence','v0.6 Knowledge Reasoning','v0.7 Collaborative Intelligence','v0.8 Contextual Intelligence','v0.9 Adaptive Intelligence','v1.0 Ambient AI Ecosystem'])
    overview=f'<section class="wrap section"><h1>{escape(msg["ecosystemTitle"])}</h1><p>{escape(msg["ecosystemDescription"])}</p><h2>{escape(msg["ecoPlatforms"])}</h2><div class="card-grid">{"".join(platforms)}</div><h2>Living Ecosystem Map</h2><p>{escape(msg["ecoDisclaimer"])}</p>{graph()}<ul class="eco-areas">{areas}</ul><!-- knowledge:ecosystem --><p><a class="button" href="#all-areas" data-eco-select="all">{escape(msg["all"])}</a></p><p id="eco-selection" role="status" aria-live="polite"></p><div id="all-areas" class="card-grid">{"".join(cards)}</div><h2 class="eco-heading">{escape(msg["ecoRelations"])}</h2><ul>{"".join(relation_rows)}</ul><h2 class="eco-heading">{escape(msg["ecoResearch"])}</h2><p>{escape(msg["ecoResearchNote"])}</p><div class="eco-hq"><img src="/TPFlogo.jpg" width="80" alt=""><p>{escape(hq_intro)}</p></div><div class="actions">{link(HQ,"TeamProtoFelix HQ")}{link("https://github.com/teamprotofelix/teamprotofelix.github.io","GitHub")}{link(prefix+"/navigator.html",msg["navigator"],False)}</div><h2 class="eco-heading">EQAI Ecosystem · {escape(meta["ecosystemVersion"])}</h2><p>{escape(roadmap)}</p><div class="actions">{link("https://ecosystem.moip.ai.kr/",msg["ecoExplorer"])}{link(SOURCE,"GitHub")}</div><h2 class="eco-heading">{escape(msg["ecoSource"])}</h2><p>{escape(msg["ecoHashNote"])}</p><details><summary>{escape(msg["ecoSource"])} · <code>{escape(meta["sourceCommit"][:12])}…</code></summary><p>Commit: <code class="eco-hash">{escape(meta["sourceCommit"])}</code></p><p>SHA-256: <code class="eco-hash">{escape(meta["snapshotSha256"])}</code></p></details><p>{escape(meta["createdOn"])} · {meta["serviceCount"]} services · {meta["relationCount"]} relations</p>{link(SOURCE+"/tree/"+meta["sourceCommit"],msg["ecoSource"])}</section>'
    return home,overview
