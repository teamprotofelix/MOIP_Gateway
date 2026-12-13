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
APPROVED=set(PLATFORMS.values())|{'https://eqai.moip.ai.kr/','https://peqrule.moip.ai.kr/','https://marie-control-center.inwardis.chatgpt.site/','https://skill.inwardis.chatgpt.site/'}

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

def validate_row(row,target):
    """Cross-check evidence, not merely the asserted status."""
    code,ms,error,final=row['httpStatus'],row['responseMs'],row['error'],row['finalUrl']
    cert=row['certificate']; at=timestamp(row['observedAt'])
    if cert['state']=='verified':
        if timestamp(cert['expiresAt'])<=at: raise ValueError('expired at observation')
    elif cert['expiresAt'] is not None or cert['issuer'] is not None:
        raise ValueError('invalid unverified certificate')
    if error is None:
        if code is None or ms is None or final is None or cert['state']!='verified':
            raise ValueError('missing HTTP/TLS evidence')
        if ms>target['timeoutSeconds']*1000 or code in (301,302,303,307,308):
            raise ValueError('invalid final HTTP evidence')
        if monitor.allowed_redirect(target['endpoint'],target['endpoint'],final)!=final:
            raise ValueError('invalid final URL')
    elif code is not None or ms is not None or final is not None or (error=='tls')!=(cert['state']=='error'):
        raise ValueError('inconsistent failed probe')
    if row['status']!=monitor.classify(row,target) or (row['status']=='unavailable' and row['attempts']!=2):
        raise ValueError('status contradicts evidence')

def validate_incidents(data,now):
    # Reconcile every retained failure with exactly one non-overlapping incident.
    runs=data['runs']; by_monitor={}; covered=set(); last_end={}
    cutoff=timestamp(runs[-1]['at']).replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=30) if runs else now
    for run in runs:
        for row in run['rows']:
            by_monitor.setdefault(row['monitorId'],[]).append((run,row))
    ordered=sorted(data['incidents'],key=lambda i:timestamp(i['firstFailureAt']))
    for i in ordered:
        mid=i['monitorId']; state=i['incidentState']; first=timestamp(i['firstFailureAt']); last=timestamp(i['lastFailureAt'])
        c,r,z=(timestamp(i[k]) if i[k] else None for k in ('confirmedAt','firstRecoveryAt','resolvedAt'))
        if not runs or first>last or last>now or any(x is not None and x>now for x in (c,r,z)):
            raise ValueError('invalid incident time')
        if (mid in last_end and (last_end[mid] is None or first<=last_end[mid])): raise ValueError('overlapping incidents')
        last_end[mid]=z
        if (state in ('confirmed','recovering','resolved'))!=(c is not None) or (state in ('recovering','resolved'))!=(r is not None) or (state in ('resolved','dismissed'))!=(z is not None):
            raise ValueError('invalid incident state fields')
        if c is not None and (not first<c<=last or i['evidenceCount']<2): raise ValueError('invalid confirmation')
        if r is not None and r<=last or z is not None and (z<=last or r is not None and z<=r): raise ValueError('invalid recovery')
        entries=[(run,row) for run,row in by_monitor.get(mid,[]) if first<=timestamp(row['observedAt']) and (z is None or timestamp(row['observedAt'])<=z)]
        failures=[(run,row) for run,row in entries if row['status']=='unavailable']
        for run,row in failures:
            key=(mid,run['id'])
            if key in covered: raise ValueError('duplicate failure evidence')
            covered.add(key)
        # Retention removes whole UTC run days. Evidence before the retained
        # boundary can only be checked structurally; surviving anchors still match.
        if first>=cutoff and (first>=cutoff+timedelta(minutes=10) or any(row['observedAt']==i['firstFailureAt'] for _,row in entries)):
            replay={'runs':[],'incidents':[]}
            for run,row in entries:
                single=dict(run,rows=[row]); update_incidents(replay,single); replay['runs'].append(single)
            if replay['incidents']!=[i]: raise ValueError('incident disagrees with retained evidence')
        else:
            if len(failures)>i['evidenceCount']: raise ValueError('excess failure evidence')
            anchors={row['observedAt']:(run,row) for run,row in entries}
            for key,wanted in [('firstFailureAt',{'unavailable'}),('lastFailureAt',{'unavailable'}),('confirmedAt',{'unavailable'}),('firstRecoveryAt',SUCCESS),('resolvedAt',SUCCESS)]:
                at=i[key]
                if at and timestamp(at)>=cutoff+timedelta(minutes=10) and (at not in anchors or anchors[at][1]['status'] not in wanted):
                    raise ValueError('missing retained incident anchor')
            for key,wanted in [('confirmedAt',{'unavailable'}),('resolvedAt',SUCCESS)]:
                at=i[key]
                if at and (key!='resolvedAt' or state=='resolved') and timestamp(at)>=cutoff+timedelta(hours=1,minutes=10):
                    run,_=anchors[at]
                    prior=timestamp(run['at']).replace(minute=0,second=0,microsecond=0)-timedelta(hours=1)
                    if not any(timestamp(x['at']).replace(minute=0,second=0,microsecond=0)==prior and row['status'] in wanted for x,row in entries):
                        raise ValueError('missing adjacent evidence')
    if covered!={(mid,run['id']) for mid,entries in by_monitor.items() for run,row in entries if row['status']=='unavailable'}:
        raise ValueError('untracked failure evidence')

def validate(data,environment,targets,now=None):
    now=now or datetime.now(timezone.utc)
    Draft202012Validator(ecosystem.read(ROOT/'schemas/observations.schema.json')).validate(data)
    if data['environment']!=environment: raise ValueError('environment mismatch')
    ids={t['monitorId']:t for t in targets}; previous=None; known=set()
    for run in data['runs']:
        at=timestamp(run['at'])
        if at>now: raise ValueError('future run')
        if previous and at<=previous: raise ValueError('unordered observations')
        previous=at
        if run['id'] in known or run['id']!=at.strftime('%Y-%m-%dT%H'): raise ValueError('duplicate or invalid run')
        known.add(run['id']); seen=set()
        for row in run['rows']:
            if row['monitorId'] not in ids or row['monitorId'] in seen: raise ValueError('invalid row identity')
            seen.add(row['monitorId'])
            target=ids[row['monitorId']]
            observed=timestamp(row['observedAt'])
            if not at<=observed<=min(now,at+timedelta(minutes=10)): raise ValueError('invalid observation time')
            validate_row(row,target)
    if data['lastSuccessfulRunAt']!=(data['runs'][-1]['at'] if data['runs'] else None): raise ValueError('invalid last run')
    incident_ids=set()
    for i in data['incidents']:
        if i['monitorId'] not in ids or i['incidentId'] in incident_ids: raise ValueError('invalid incident identity')
        incident_ids.add(i['incidentId'])
        first=timestamp(i['firstFailureAt']); last=timestamp(i['lastFailureAt'])
        if last<first: raise ValueError('invalid incident order')
        for k in ('confirmedAt','firstRecoveryAt','resolvedAt'):
            if i[k] is not None and timestamp(i[k])<first: raise ValueError('invalid incident time')
    validate_incidents(data,now)
    daily_ids=set()
    for d in data['daily']:
        key=(d['monitorId'],d['day'])
        if key in daily_ids or key[0] not in ids: raise ValueError('invalid daily identity')
        datetime.strptime(key[1],'%Y-%m-%d'); daily_ids.add(key)
    return data

def load(path,environment,targets):
    if path is None: return empty(environment)
    if path.stat().st_size>MAX_BYTES: raise ValueError('history too large')
    data=ecosystem.read(path)
    # Endpoint migration: validate retired evidence against its original endpoint,
    # never reinterpret it as a probe of the replacement address.
    current=next((t for t in targets if t['monitorId']=='g-marie-control-v2'),None)
    if current is None:
        return validate(data,environment,targets)
    retired={
        'g-marie-control': 'https://agent.moip.ai.kr/',
        'e-marie-control': 'https://marie-control-center.inwardis.chatgpt.site/',
    }
    legacy=[dict(current,monitorId=mid,endpoint=endpoint) for mid,endpoint in retired.items()]
    validate(data,environment,[*targets,*legacy])
    # The input file and prior data-branch commits remain intact. Only current
    # observations are projected/persisted; unrelated rows and run IDs survive.
    for run in data['runs']:
        run['rows']=[row for row in run['rows'] if row['monitorId'] not in retired]
    for key in ('incidents','daily'):
        data[key]=[row for row in data[key] if row['monitorId'] not in retired]
    return validate(data,environment,targets)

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
