"""Validated persistent observation history; deterministic build, explicit live CLI."""
import argparse
import json
import math
import statistics
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from jsonschema import Draft202012Validator
if __package__:
    from . import ecosystem, monitor
else:
    import ecosystem, monitor

ROOT=Path(__file__).resolve().parents[1]
SUCCESS={'reachable','degraded'}
STATES=SUCCESS|{'restricted','unavailable','rate_limited','unknown'}
MAX_BYTES=12*1024*1024
PLATFORMS={'hq':'https://teamprotofelix.github.io/','ecosystem':'https://ecosystem.moip.ai.kr/'}
APPROVED=set(PLATFORMS.values())|{'https://eqai.moip.ai.kr/','https://peqrule.moip.ai.kr/','https://agent.moip.ai.kr/','https://skill.inwardis.chatgpt.site/'}

def normalized(u):
    if u.startswith('/'): return 'https://moip.ai.kr'+u
    p=monitor.endpoint(u)
    return p.scheme+'://'+p.netloc+(p.path or '/')

def policy(services,eco,mappings):
    data=ecosystem.read(ROOT/'registry/monitoring.json')
    Draft202012Validator(ecosystem.read(ROOT/'schemas/monitoring.schema.json')).validate(data)
    gw={s['id']:s for s in services}; es={s['id']:s for s in eco['services']}
    verified={m['gatewayServiceId']:m['ecosystemServiceId'] for m in mappings['mappings'] if m['mappingStatus']=='verified'}
    seen_g=set(); seen_e=set(); seen_p=set(); ids=set(); urls=set(); hosts=set()
    for t in data['targets']:
        g,e,p=t['gatewayServiceId'],t['ecosystemServiceId'],t['platform']
        if t['monitorId'] in ids or t['endpoint'] in urls: raise ValueError('duplicate target')
        ids.add(t['monitorId']); urls.add(t['endpoint'])
        if g:
            if g not in gw or g in seen_g or e!=verified.get(g) or p: raise ValueError('invalid Gateway mapping')
            s=gw[g]; seen_g.add(g)
            if t['endpoint']!=normalized(s['url']) or t['lifecycle']!=s['stage'] or t['access']!=s['access']: raise ValueError('stale Gateway metadata')
        if e:
            if e not in es or e in seen_e or p or (not g and e in verified.values()): raise ValueError('invalid ecosystem mapping')
            s=es[e]; seen_e.add(e)
            if t['endpoint']!=normalized(s['url']) or t['domains']!=s['domains']: raise ValueError('stale ecosystem metadata')
            if not g and (t['lifecycle']!=s['status'] or t['access']!=s['access']): raise ValueError('stale lifecycle')
        elif t['domains']: raise ValueError('unexpected domains')
        if p:
            if g or e or p in seen_p or t['endpoint']!=PLATFORMS[p]: raise ValueError('invalid platform')
            seen_p.add(p)
        if not (g or e or p): raise ValueError('missing reference')
        host=monitor.endpoint(t['endpoint']).hostname
        if t['enabled']:
            if t['endpoint'] not in APPROVED or t['exclusionReason'] is not None or t['lifecycle'] in ('paused','partner') or host in hosts: raise ValueError('unapproved target or duplicate enabled host')
            hosts.add(host)
        elif not t['exclusionReason']: raise ValueError('missing exclusion reason')
    if seen_g!=gw.keys() or seen_e!=es.keys() or seen_p!=PLATFORMS.keys(): raise ValueError('incomplete policy')
    return data

def timestamp(value):
    if not isinstance(value,str): raise ValueError('invalid timestamp')
    d=datetime.fromisoformat(value)
    if d.tzinfo is None or d.utcoffset()!=timedelta(0): raise ValueError('expected UTC')
    return d

def empty(environment):
    return {'schemaVersion':1,'environment':environment,'lastSuccessfulRunAt':None,'runs':[],'incidents':[],'daily':[]}

def validate(data,environment,targets):
    Draft202012Validator(ecosystem.read(ROOT/'schemas/observations.schema.json')).validate(data)
    if data['environment']!=environment: raise ValueError('environment mismatch')
    ids={t['monitorId']:t for t in targets}; previous=None; known=set()
    for run in data['runs']:
        at=timestamp(run['at'])
        if previous and at<=previous: raise ValueError('unordered observations')
        previous=at
        if run['id'] in known or run['id']!=at.strftime('%Y-%m-%dT%H'): raise ValueError('duplicate or invalid run')
        known.add(run['id']); seen=set()
        for row in run['rows']:
            if row['monitorId'] not in ids or row['monitorId'] in seen: raise ValueError('invalid row identity')
            seen.add(row['monitorId'])
            target=ids[row['monitorId']]
            if row['finalUrl'] is not None and monitor.allowed_redirect(target['endpoint'],target['endpoint'],row['finalUrl'])!=row['finalUrl']: raise ValueError('invalid final URL')
            if row['status'] in SUCCESS and row['httpStatus'] not in target['expectedStatusCodes']: raise ValueError('unexpected successful status')
            if abs((timestamp(row['observedAt'])-at).total_seconds())>600: raise ValueError('invalid observation time')
            cert=row['certificate']
            if cert['state']=='verified': timestamp(cert['expiresAt'])
            elif cert['expiresAt'] is not None: raise ValueError('invalid certificate')
            if row['status'] in SUCCESS and (row['responseMs'] is None or row['httpStatus'] is None or row['error'] is not None): raise ValueError('invalid success')
    if data['lastSuccessfulRunAt']!=(data['runs'][-1]['at'] if data['runs'] else None): raise ValueError('invalid last run')
    incident_ids=set()
    for i in data['incidents']:
        if i['monitorId'] not in ids or i['incidentId'] in incident_ids: raise ValueError('invalid incident identity')
        incident_ids.add(i['incidentId'])
        first=timestamp(i['firstFailureAt']); last=timestamp(i['lastFailureAt'])
        if last<first: raise ValueError('invalid incident order')
        for k in ('confirmedAt','firstRecoveryAt','resolvedAt'):
            if i[k] is not None and timestamp(i[k])<first: raise ValueError('invalid incident time')
    daily_ids=set()
    for d in data['daily']:
        key=(d['monitorId'],d['day'])
        if key in daily_ids or key[0] not in ids: raise ValueError('invalid daily identity')
        datetime.strptime(key[1],'%Y-%m-%d'); daily_ids.add(key)
    return data

def load(path,environment,targets):
    if path is None: return empty(environment)
    if path.stat().st_size>MAX_BYTES: raise ValueError('history too large')
    return validate(ecosystem.read(path),environment,targets)

def update_incidents(data,run):
    # Only adjacent hourly slots are evidence of consecutive scheduled observations.
    prior=data['runs'][-1] if data['runs'] else None
    adjacent=prior and timestamp(run['at']).replace(minute=0,second=0,microsecond=0)-timestamp(prior['at']).replace(minute=0,second=0,microsecond=0)==timedelta(hours=1)
    prior_rows={r['monitorId']:r for r in prior['rows']} if adjacent else {}
    for r in run['rows']:
        mid=r['monitorId']; at=r['observedAt']; state=r['status']
        incident=next((i for i in reversed(data['incidents']) if i['monitorId']==mid and i['incidentState'] not in ('resolved','dismissed')),None)
        old=prior_rows.get(mid,{}).get('status')
        if state=='unavailable':
            if incident is None:
                incident={'incidentId':mid+'@'+run['id'],'monitorId':mid,'firstFailureAt':at,'confirmedAt':None,'lastFailureAt':at,'firstRecoveryAt':None,'resolvedAt':None,'failureCategory':r['error'] or 'http','incidentState':'suspected','evidenceCount':0}
                data['incidents'].append(incident)
            incident['lastFailureAt']=at; incident['firstRecoveryAt']=None; incident['evidenceCount']+=1
            if incident['confirmedAt'] or old=='unavailable':
                incident['confirmedAt']=incident['confirmedAt'] or at; incident['incidentState']='confirmed'
        elif state in SUCCESS and incident:
            if not incident['confirmedAt']:
                incident['incidentState']='dismissed'; incident['resolvedAt']=at
            elif incident['incidentState']=='recovering' and old in SUCCESS:
                incident['incidentState']='resolved'; incident['resolvedAt']=at
            else:
                incident['incidentState']='recovering'; incident['firstRecoveryAt']=at
        elif incident and incident['incidentState']=='recovering':
            incident['incidentState']='confirmed'; incident['firstRecoveryAt']=None

def stats(rows):
    samples=sorted(r['responseMs'] for r in rows if r['status'] in SUCCESS and r['responseMs'] is not None)
    good=sum(r['status'] in SUCCESS for r in rows); bad=sum(r['status']=='unavailable' for r in rows)
    return {'samples':len(rows),'valid':good+bad,'successRate':round(100*good/(good+bad),1) if good+bad else None,'medianMs':statistics.median(samples) if samples else None,'p95Ms':samples[math.ceil(.95*len(samples))-1] if len(samples)>=5 else None}

def append(data,run):
    if any(r['id']==run['id'] for r in data['runs']): return False
    now=timestamp(run['at'])
    if data['runs'] and now<=timestamp(data['runs'][-1]['at']): raise ValueError('nonmonotonic run')
    update_incidents(data,run)
    data['runs'].append(run); data['lastSuccessfulRunAt']=run['at']
    groups={}
    for x in data['runs']:
        for r in x['rows']: groups.setdefault((r['monitorId'],x['at'][:10]),[]).append(r)
    # Freeze days older than the raw window; keep the boundary day's aggregate intact.
    cutoff=(now-timedelta(days=30)).date().isoformat()
    daily={(d['monitorId'],d['day']):d for d in data['daily'] if d['day']<cutoff}
    daily.update({k:dict(stats(v),monitorId=k[0],day=k[1]) for k,v in groups.items()})
    data['daily']=sorted((d for d in daily.values() if d['day']>=(now-timedelta(days=90)).date().isoformat()),key=lambda d:(d['day'],d['monitorId']))
    data['runs']=[r for r in data['runs'] if timestamp(r['at']).date().isoformat()>=cutoff]
    data['incidents']=[i for i in data['incidents'] if i['resolvedAt'] is None or timestamp(i['resolvedAt'])>=now-timedelta(days=365)]
    return True

def write(path,data):
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n'
    if len(raw.encode())>MAX_BYTES: raise ValueError('history size limit')
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp'); tmp.write_text(raw,encoding='utf-8'); os.replace(tmp,path)

def build_data(dist,services,eco,mappings,locales,environment,path=None):
    targets=policy(services,eco,mappings)['targets']
    data=load(path,environment,targets)
    gs={s['id']:s for s in services}; es={s['id']:s for s in eco['services']}
    translations=ecosystem.display_data(eco)
    enriched=[]
    for t in targets:
        g,e=t['gatewayServiceId'],t['ecosystemServiceId']
        if g: title=gs[g]['title']; repo=gs[g].get('repository')
        elif e: title={**es[e]['name'],'ja':translations[e]['ja']['name']}; repo=es[e]['repository']
        else: title={l:('TeamProtoFelix HQ' if t['platform']=='hq' else 'EQAI Ecosystem') for l in locales}; repo='https://github.com/teamprotofelix/'+('teamprotofelix.github.io' if t['platform']=='hq' else 'EQAI_Ecosystem')
        enriched.append(dict(t,title=title,repository=repo))
    (dist/'observatory-data.js').write_text('globalThis.MOIP_OBSERVATORY='+json.dumps({'environment':environment,'targets':enriched,'messages':{l:{k:v for k,v in m.items() if k.startswith(('obs.','stage.','access.','ecoStage.','eco.'))} for l,m in locales.items()}},ensure_ascii=True)+';\n',encoding='utf-8')
    write(dist/'monitoring/latest.json',data)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--environment',required=True,choices=['preview','production']); p.add_argument('--history',type=Path); p.add_argument('--output',required=True,type=Path); a=p.parse_args()
    g=ecosystem.read(ROOT/'registry/services.json')['services']; e,m,_=ecosystem.load(g)
    targets=policy(g,e,m)['targets']; data=load(a.history,a.environment,targets)
    now=datetime.now(timezone.utc); rid=now.strftime('%Y-%m-%dT%H')
    if not any(r['id']==rid for r in data['runs']):
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(monitor.observe,[t for t in targets if t['enabled']]))
        append(data,{'id':rid,'at':now.isoformat(),'rows':rows})
    validate(data,a.environment,targets); write(a.output,data)
    print('Observation rows:',len(data['runs'][-1]['rows']) if data['runs'] else 0)
if __name__=='__main__': main()
