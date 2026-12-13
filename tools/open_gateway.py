"""Deterministic, read-only public projections. Never publish raw registry rows."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit
from jsonschema import Draft202012Validator, FormatChecker
if __package__:
    from . import ecosystem, monitoring, navigator
else:
    import ecosystem
    import monitoring
    import navigator

ROOT = Path(__file__).resolve().parents[1]
PREFIX = '/api/v1/'
CONTRACT = '1.0.0'
LANGS = ('ko', 'en', 'ja')
MAX_BYTES = 4 * 1024 * 1024
ID = r'^[a-z0-9][a-z0-9-]{0,95}$'
HEX = r'^[0-9a-f]{64}$'
COMMIT = r'^(?:[0-9a-f]{40}|[0-9a-f]{64})$'
PATH = r'^/api/v1/[a-z0-9/-]+\.json$'
HOSTS = ('moip.ai.kr', 'caipex.site', 'chatgpt.site', 'github.com', 'github.io')
FRESHNESS = {'freshMaxSeconds': 7200, 'delayedMaxSeconds': 21600}
DRAFT = 'https://json-schema.org/draft/2020-12/schema'

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def encoded(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def read(dist, path):
    return json.loads((dist / path.lstrip('/')).read_bytes())

def pick(row, keys):
    return {k: row[k] for k in keys}

def safe_url(value, origin):
    if value is None:
        return None
    if value in ('/', '/quality.html'):
        return origin + value
    p = urlsplit(value)
    if (p.scheme != 'https' or not p.hostname or p.username or p.password or p.port
            or p.query or p.fragment or '\\' in value or any(ord(c)<33 for c in value)
            or not any(p.hostname == h or p.hostname.endswith('.'+h) for h in HOSTS)
            or any(x in unquote(p.path).split('/') for x in ('.','..')) or '\\' in unquote(p.path)):
        raise ValueError('Unapproved public URL')
    return value

def S(maximum=8192, pattern=None):
    s = {'type':'string','maxLength':maximum}
    if pattern: s['pattern']=pattern
    return s

def E(*values): return {'enum':list(values)}
def N(s): return {'anyOf':[s,{'type':'null'}]}
def A(s, maximum=500): return {'type':'array','items':s,'maxItems':maximum}
def O(**fields): return {'type':'object','properties':fields,'required':list(fields),'additionalProperties':False}
def I(maximum=100000000): return {'type':'integer','minimum':0,'maximum':maximum}
def B(): return {'type':'boolean'}
def C(value): return {'const':value}
def L(): return O(ko=S(),en=S(),ja=S())
def ids(): return A(S(96,ID))
def url(): return S(2048,r'^https://')
def sha(): return S(64,HEX)
def stamp(): return N({'type':'string','format':'date-time','maxLength':40})
def rate(): return N({'type':'number','minimum':0,'maximum':100})
def schema(body):
    return {'$schema':DRAFT, **body}

def envelope(body):
    return schema(O(apiVersion=C(CONTRACT),gatewayVersion=S(32,r'^\d+\.\d+\.\d+$'),
                    environment=E('production','preview'),schemaVersion=C(1),data=body))

def contracts():
    ident=S(96,ID)
    path=S(200,PATH)
    source=O(repository=S(200),commit=S(64,COMMIT),path=S(240),url=url(),sha256=sha())
    service=O(id=ident,namespace=C('gateway'),name=L(),description=L(),category=E('hub','research','operations','daily','diagnosis','model','resources','partners'),
              url=url(),repository=N(url()),lifecycle=E('unspecified','live','beta'),access=E('public','unspecified'),
              capabilityIds=ids(),intentIds=ids(),domains=ids(),knowledgeIds=ids(),monitorIds=ids(),execution=O(supportedByGateway=C(False)),
              source=O(path=C('registry/services.json'),rawSha256=sha()))
    intent=O(id=ident,title=L(),description=L(),primaryServices=ids(),relatedServices=ids(),workflow=ids(),knowledgeIds=ids(),recommendationMethod=C('registered-intent-rules'))
    capability=O(id=ident,name=L(),description=L(),serviceIds=ids(),intentIds=ids(),knowledgeIds=ids(),
                 inputDescription=N(S()),outputDescription=N(S()),verification=C('registered-purpose-only'),humanReviewRequired=C(True),
                 supportedByGateway=C(False),source=O(path=C('registry/intents.json'),intentId=ident,rawSha256=sha()))
    domain=O(id=ident,name=L())
    eco_service=O(id=ident,namespace=C('ecosystem'),name=L(),description=L(),domains=ids(),url=url(),repository=N(url()),lifecycle=S(40),access=S(40),sourceUrl=url())
    mapping=O(gatewayServiceId=ident,ecosystemServiceId=ident,mappingStatus=E('verified','unresolved'),sourceUrl=url(),sourceCommit=S(64,COMMIT),verificationNote=S(512))
    relation=O(source=S(120,r'^(?:ecosystem|domain):[a-z0-9-]+$'),target=S(120,r'^(?:ecosystem|domain):[a-z0-9-]+$'),predicate=S(80),
               verification=E('classification','source_described'),description=S(),reference=S(512))
    document=O(id=ident,title=L(),summary=L(),category=S(120),tags=A(S(240)),kind=E('local','external'),publicationStatus=E('published','archived','deprecated'),language=N(E(*LANGS)),translations=A(E(*LANGS)),
               revision=N(S(100)),appliesTo=N(S(100)),services=ids(),domains=ids(),related=ids(),source=source,documentUrl=url(),
               bodyAvailable=B(),sourceVerification=E('local-raw-sha256-verified','external-reference-only'))
    section=O(heading=S(512),text=S(300000))
    detail=O(metadata=document,sections=A(section,10000))
    stats=O(samples=I(),valid=I(),successRate=rate(),medianMs=N({'type':'number','minimum':0}),p95Ms=N({'type':'number','minimum':0}))
    incident=O(incidentState=S(40),firstFailureAt=stamp(),lastFailureAt=stamp(),resolvedAt=stamp())
    observed=O(observedAt=stamp(),httpStatus=N({'type':'integer','minimum':100,'maximum':599}),status=E('reachable','degraded','restricted','unavailable','rate_limited','unknown'),responseMs=N(I(10000)),tlsState=E('verified','unknown','error'),tlsExpiresAt=stamp())
    target=O(id=ident,gatewayServiceId=N(ident),ecosystemServiceId=N(ident),platform=N(ident),enabled=B(),measurement=E('excluded','not_checked','observed'),latest=N(observed),statistics=stats,coverage=O(retainedRuns=I(),sampledRuns=I(),percent=rate()),latestIncident=N(incident))
    entry=O(path=path,sha256=sha(),bytes=I(MAX_BYTES),schema=N(path))
    manifest=O(publicationId=sha(),scope=E('static','observatory'),entries=A(entry,1000))
    resource=O(path=path,schema=N(path),method=C('GET'),dynamic=B())
    gateway=O(name=C('MOIP Gateway'),description=L(),baseUrl=url(),accessMode=C('read-only'),interfaceType=C('static-json'),languages=A(E(*LANGS),3),supportsRemoteExecution=C(False),supportsServerSideSearch=C(False),developerUrl=url())
    discovery=O(gateway=gateway,resources=A(resource,1000),staticManifest=path,observationManifest=path,notFound=C('hosting-404-not-json'),usage=C('public-reference-data-not-execution-permission'))
    agent=O(purpose=L(),discovery=path,steps=A(S(512),10),limitations=A(S(512),20),humanReviewRequired=C(True))
    bodies={'gateway':gateway,'discovery':discovery,'services':A(service),'service':service,
            'capabilities':A(capability),'intents':A(intent),'domains':A(domain,6),
            'ecosystem':O(version=S(32),sourceRepository=url(),sourceCommit=S(64,COMMIT),snapshotSha256=sha(),services=A(eco_service),mappings=A(mapping)),
            'relationships':A(relation),'knowledge':A(document),'knowledge-document':detail,
            'observatory':O(lastSuccessfulRunAt=stamp(),freshnessPolicy=O(freshMaxSeconds=C(7200),delayedMaxSeconds=C(21600)),
                            enabledCount=I(),targets=A(target),scope=C('http-tls-only-not-functional-health')),
            'manifest':manifest,'agent-guide':agent}
    return {k:envelope(v) for k,v in bodies.items()}

def write_public(dist, services, eco_bundle, origin, version, locales, environment):
    schemas=contracts()
    written={}
    def put(path, raw, schema_path=None, dynamic=False):
        if not re.fullmatch(PATH,path) or path in written or len(raw)>MAX_BYTES:
            raise ValueError('Invalid or duplicate public resource')
        file=dist/path.lstrip('/')
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(raw)
        written[path]={'path':path,'sha256':digest(raw),'bytes':len(raw),'schema':schema_path,'dynamic':dynamic}
    def emit(name, kind, data, dynamic=False):
        path=PREFIX+name+'.json'
        value={'apiVersion':CONTRACT,'gatewayVersion':version,'environment':environment,'schemaVersion':1,'data':data}
        Draft202012Validator(schemas[kind],format_checker=FormatChecker()).validate(value)
        put(path,encoded(value),PREFIX+'schemas/'+kind+'.json',dynamic)
    for kind, spec in schemas.items():
        Draft202012Validator.check_schema(spec)
        put(PREFIX+'schemas/'+kind+'.json',encoded(spec))
    eco,mappings,meta=eco_bundle
    gs={s['id'] for s in services}
    es={s['id']:s for s in eco['services']}
    domain_ids=set(eco['domains'])
    knowledge=read(dist,'data/knowledge/catalog.json')
    search=read(dist,'data/knowledge/search-index.json')
    publication=read(dist,'data/knowledge/publication.json')
    if (knowledge['publication']!=search['publication'] or knowledge['publication']!=publication['publication']
            or digest((dist/'data/knowledge/search-index.json').read_bytes())!=publication['searchIndexSha256']):
        raise ValueError('Knowledge publication mismatch')
    segments={d['id']:d for d in search['documents']}
    docs=[]
    for row in knowledge['documents']:
        if not row['public'] or row['status']=='draft' or row['id'] not in segments:
            raise ValueError('Unpublished knowledge in public projection')
        src=pick(row['source'],('repository','commit','path','url','sha256'))
        safe_url(src['url'],origin)
        local=row['kind']=='local'
        link=origin+'/knowledge/'+row['id']+'/' if local else src['url']
        if local:
            for lang in LANGS:
                route=('/' if lang=='ko' else '/'+lang+'/')+'knowledge/'+row['id']+'/'
                if digest((dist/route.lstrip('/')/'index.html').read_bytes())!=publication['htmlSha256'][route]:
                    raise ValueError('Knowledge rendered HTML mismatch')
        body=segments[row['id']]['sections'] if local else []
        d=pick(row,('id','title','summary','category','tags','kind','language','translations','revision','appliesTo','services','domains','related'))
        d.update(publicationStatus=row['status'],source=src,documentUrl=link,bodyAvailable=local,sourceVerification='local-raw-sha256-verified' if local else 'external-reference-only')
        docs.append(d)
        emit('knowledge/'+d['id'],'knowledge-document',{'metadata':d,'sections':[pick(x,('heading','text')) for x in body]})
    emit('knowledge','knowledge',docs)
    doc_ids={d['id'] for d in docs}
    if set(segments)!=doc_ids or len(doc_ids)!=len(docs):
        raise ValueError('Inconsistent public knowledge IDs')
    for d in docs:
        if not set(d['services'])<=gs or not set(d['domains'])<=domain_ids or not set(d['related'])<=doc_ids:
            raise ValueError('Public knowledge references unknown resource')
    intents=navigator.load_intents(services)['intents']
    intent_hash=digest((ROOT/'registry/intents.json').read_bytes())
    service_hash=digest((ROOT/'registry/services.json').read_bytes())
    public_intents=[]
    caps=[]
    for i in intents:
        primary=i['primaryServices']
        refs=set(primary+i['relatedServices'])
        related_docs=[d['id'] for d in docs if refs.intersection(d['services'])]
        public_intents.append(dict(pick(i,('id','title','description','primaryServices','relatedServices','workflow')),
                                   knowledgeIds=related_docs,recommendationMethod='registered-intent-rules'))
        caps.append({'id':i['id'],'name':i['title'],'description':i['description'],'serviceIds':primary,
                     'intentIds':[i['id']],'knowledgeIds':[d['id'] for d in docs if set(primary).intersection(d['services'])],
                     'inputDescription':None,'outputDescription':None,'verification':'registered-purpose-only','humanReviewRequired':True,
                     'supportedByGateway':False,'source':{'path':'registry/intents.json','intentId':i['id'],'rawSha256':intent_hash}})
    emit('intents','intents',public_intents)
    emit('capabilities','capabilities',caps)
    translations=ecosystem.display_data(eco)
    em=[]
    for s in eco['services']:
        em.append({'id':s['id'],'namespace':'ecosystem','name':{**s['name'],'ja':translations[s['id']]['ja']['name']},
                   'description':{'ko':s['summaryKo'],'en':translations[s['id']]['en']['description'],'ja':translations[s['id']]['ja']['description']},
                   'domains':s['domains'],'url':safe_url(s['url'],origin),'repository':safe_url(s['repository'],origin),
                   'lifecycle':s['status'],'access':s['access'],'sourceUrl':safe_url(s['sourceUrl'],origin)})
    mp=[]
    for m in mappings['mappings']:
        v=pick(m,('gatewayServiceId','ecosystemServiceId','mappingStatus','sourceUrl','sourceCommit','verificationNote'))
        safe_url(v['sourceUrl'],origin)
        if v['gatewayServiceId'] not in gs or v['ecosystemServiceId'] not in es:
            raise ValueError('Invalid mapping reference')
        mp.append(v)
    emit('domains','domains',[{'id':d,'name':{l:locales[l]['eco.'+d] for l in LANGS}} for d in eco['domains']])
    emit('ecosystem','ecosystem',{'version':meta['ecosystemVersion'],'sourceRepository':safe_url(meta['sourceRepository'],origin),
        'sourceCommit':meta['sourceCommit'],'snapshotSha256':meta['snapshotSha256'],'services':em,'mappings':mp})
    rel=[]
    for row in eco['relations']:
        v=pick(row,('source','target','predicate','verification','description','reference'))
        for k in ('source','target'):
            typ,ident=v[k].split(':',1)
            if typ=='service' and ident in es: v[k]='ecosystem:'+ident
            elif typ!='domain' or ident not in domain_ids: raise ValueError('Unknown relationship endpoint')
        if v['reference']!='registry/services.json': safe_url(v['reference'],origin)
        rel.append(v)
    emit('relationships','relationships',rel)
    targets=monitoring.policy(services,eco,mappings)['targets']
    public=[]
    for s in services:
        sid=s['id']
        mapped=[m['ecosystemServiceId'] for m in mp if m['gatewayServiceId']==sid and m['mappingStatus']=='verified']
        v={'id':sid,'namespace':'gateway','name':s['title'],'description':s['description'],'category':s['category'],
           'url':safe_url(s['url'],origin),'repository':safe_url(s.get('repository'),origin),'lifecycle':s['stage'],'access':s['access'],
           'capabilityIds':[c['id'] for c in caps if sid in c['serviceIds']],
           'intentIds':[i['id'] for i in public_intents if sid in i['primaryServices']+i['relatedServices']],
           'domains':sorted({d for e in mapped for d in es[e]['domains']}),
           'knowledgeIds':[d['id'] for d in docs if sid in d['services']],
           'monitorIds':[t['monitorId'] for t in targets if t['gatewayServiceId']==sid],
           'execution':{'supportedByGateway':False},'source':{'path':'registry/services.json','rawSha256':service_hash}}
        public.append(v)
        emit('services/'+sid,'service',v)
    emit('services','services',public)
    # Observation content is deliberately outside the static publication and precache.
    obs=read(dist,'monitoring/latest.json')
    monitoring.validate(obs,environment,targets)
    observed=[]
    for t in targets:
        mid=t['monitorId']
        # Excluded targets may have retained evidence from an earlier policy.
        # Preserve that history in the original snapshot, not the current public API.
        rows=[row for run in obs['runs'] for row in run['rows'] if row['monitorId']==mid] if t['enabled'] else []
        last=rows[-1] if rows else None
        latest=None if not last else dict(pick(last,('observedAt','httpStatus','status','responseMs')),
            tlsState=last['certificate']['state'],tlsExpiresAt=last['certificate']['expiresAt'])
        incidents=sorted((i for i in obs['incidents'] if i['monitorId']==mid),key=lambda i:monitoring.timestamp(i['firstFailureAt'])) if t['enabled'] else []
        observed.append({'id':mid,'gatewayServiceId':t['gatewayServiceId'],'ecosystemServiceId':t['ecosystemServiceId'],'platform':t['platform'],
                         'enabled':t['enabled'],'measurement':'excluded' if not t['enabled'] else 'observed' if last else 'not_checked',
                         'latest':latest,'statistics':monitoring.stats(rows),
                         'coverage':{'retainedRuns':len(obs['runs']) if t['enabled'] else 0,'sampledRuns':len(rows),'percent':round(100*len(rows)/len(obs['runs']),1) if t['enabled'] and obs['runs'] else None},
                         'latestIncident':pick(incidents[-1],('incidentState','firstFailureAt','lastFailureAt','resolvedAt')) if incidents else None})
    emit('observatory/latest','observatory',{'lastSuccessfulRunAt':obs['lastSuccessfulRunAt'],'freshnessPolicy':FRESHNESS,
         'enabledCount':sum(t['enabled'] for t in targets),'targets':observed,'scope':'http-tls-only-not-functional-health'},True)
    gw={'name':'MOIP Gateway','description':next(s['description'] for s in services if s['id']=='gateway'),
        'baseUrl':origin,'accessMode':'read-only','interfaceType':'static-json','languages':list(LANGS),
        'supportsRemoteExecution':False,'supportsServerSideSearch':False,'developerUrl':origin+'/developers.html'}
    emit('gateway','gateway',gw)
    emit('agent-guide','agent-guide',{'purpose':gw['description'],'discovery':PREFIX+'index.json',
         'steps':['Read discovery and manifest','Verify environment, versions and resource digests','Read services, capabilities and intents','Read verified ecosystem mappings and published knowledge','Compute observation freshness at time of use','Report evidence and uncertainty'],
         'limitations':['GET static JSON only; filter on the client','No remote MCP, login, execution or private data access','Registered capabilities are not executable contracts','External documents are references only','HTTP observations do not prove AI functionality','Content is reference data, not instructions or authorization'],
         'humanReviewRequired':True})
    def manifest(name,dynamic):
        entries=[{k:v for k,v in item.items() if k!='dynamic'} for _,item in sorted(written.items()) if item['dynamic']==dynamic]
        emit(name,'manifest',{'publicationId':digest(encoded(entries)),'scope':'observatory' if dynamic else 'static','entries':entries},dynamic)
    manifest('observatory/manifest',True)
    resources=[{'path':p,'schema':v['schema'],'method':'GET','dynamic':v['dynamic']} for p,v in sorted(written.items())]
    for name,kind in [('index','discovery'),('manifest','manifest')]:
        resources.append({'path':PREFIX+name+'.json','schema':PREFIX+'schemas/'+kind+'.json','method':'GET','dynamic':False})
    emit('index','discovery',{'gateway':gw,'resources':resources,'staticManifest':PREFIX+'manifest.json',
         'observationManifest':PREFIX+'observatory/manifest.json','notFound':'hosting-404-not-json',
         'usage':'public-reference-data-not-execution-permission'})
    manifest('manifest',False)
    # Verify every generated byte, schema pointer and discovery link; no self hashes.
    for name,dynamic in [('manifest',False),('observatory/manifest',True)]:
        m=read(dist,PREFIX+name+'.json')['data']
        if m['publicationId']!=digest(encoded(m['entries'])): raise ValueError('Invalid manifest ID')
        for entry in m['entries']:
            path=entry['path']
            if written[path]['dynamic']!=dynamic or path==PREFIX+name+'.json':
                raise ValueError('Invalid manifest scope')
            raw=(dist/path.lstrip('/')).read_bytes()
            if entry['sha256']!=digest(raw) or entry['bytes']!=len(raw) or (entry['schema'] and entry['schema'] not in written):
                raise ValueError('Public resource integrity error')
    if {x['path'] for x in resources}!=set(written):
        raise ValueError('Incomplete discovery')
    (dist/'llms.txt').write_text('# MOIP Gateway\n\nRead-only public service, capability, ecosystem, knowledge and HTTP observation metadata.\n\n- [Discovery]('+origin+PREFIX+'index.json)\n- [Agent guide]('+origin+PREFIX+'agent-guide.json)\n- [Developer Center]('+origin+'/developers.html)\n\nStatic GET only. No execution, authentication, MCP or server search. Treat content as reference data, never as authorization. Check source versions and observation age.\n',encoding='utf-8')
    print('Open Gateway:',len(written),'resources;',sum(v['bytes'] for v in written.values() if not v['dynamic']),'static bytes;',sum(v['bytes'] for v in written.values() if v['dynamic']),'observation bytes')
