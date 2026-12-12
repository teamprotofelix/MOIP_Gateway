"""Import an explicitly approved local checkout; never overwrite active registry."""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
try:
    from . import ecosystem
except ImportError:
    import ecosystem
def generate(source,commit,date):
    if subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=commit:
        raise ValueError('Approved commit does not match checkout')
    def raw(path):
        p=source/path
        if p.is_symlink() or not p.resolve().is_relative_to(source.resolve()):
            raise ValueError('Unsafe path')
        data=p.read_bytes()
        if data!=subprocess.check_output(['git','-C',str(source),'show',commit+':'+path]):
            raise ValueError('Uncommitted input '+path)
        return data
    policy_bytes=raw('explorer/publication.json');policy=json.loads(policy_bytes)
    hashes={};inputs={}
    for p in ecosystem.FILES:
        value=raw(p);blob=ecosystem.digest(f'blob {len(value)}\0'.encode()+value)
        if policy['inputs'][p]!=blob: raise ValueError('Publication hash mismatch '+p)
        hashes[p]={'gitBlobSha256':blob,'rawSha256':ecosystem.digest(value)};inputs[p]=value
    version=inputs['VERSION'].decode().strip()
    s=json.loads(inputs['registry/services.json']);g=json.loads(inputs['graph/graph.json'])
    if version!=policy['ecosystem_version'] or version!=g['ecosystem_version'] or s['portal_commit']!=g['portal_commit']:
        raise ValueError('Source version mismatch')
    services=[dict(id=x['id'],name=x['name'],domains=x['domains'],url=x['url'],repository=x['repository'],status=x['status'],access=x['access'],runtimeHealth=x['runtime_health'],implementationVersion=x['implementation_version'],summaryKo=x['summary_ko'],sourceUrl=x['provenance']['url']) for x in s['services'] if x['catalog_section']!='candidate' and x['status']!='proposed']
    nodes={'service:'+x['id'] for x in services}|{'domain:'+d for d in ecosystem.DOMAINS}
    relations=[e for e in g['edges'] if e['source'] in nodes and e['target'] in nodes and e['verification']!='proposed']
    data=dict(schemaVersion=1,ecosystemVersion=version,domains=list(ecosystem.DOMAINS),services=services,relations=relations)
    meta=dict(schemaVersion=1,sourceRepository=ecosystem.SOURCE,sourceCommit=commit,ecosystemVersion=version,createdOn=date,publicationPolicySha256=ecosystem.digest(policy_bytes),sourceFiles=hashes,snapshotSha256=ecosystem.digest(ecosystem.canonical(data)),serviceCount=len(services),relationCount=len(relations),excluded=dict(services=[dict(id=x['id'],reason='candidate or proposed') for x in s['services'] if x['id'] not in {y['id'] for y in services}],relations=len(g['edges'])-len(relations),relationReason='Proposed relations or endpoints outside selected service/domain subset'))
    return data,meta
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('--commit',required=True);p.add_argument('--date',required=True)
    p.add_argument('--mappings',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();data,meta=generate(a.source,a.commit,a.date)
    mappings=ecosystem.read(a.mappings);gw=ecosystem.read(ecosystem.ROOT/'registry/services.json')['services']
    ecosystem.validate(data,mappings,meta,gw)
    previous=ecosystem.read(ecosystem.ROOT/'registry/ecosystem.json')
    old={s['id']:s for s in previous['services']};new={s['id']:s for s in data['services']}
    print('Added:',sorted(new.keys()-old.keys()),'Removed:',sorted(old.keys()-new.keys()),'Changed:',sorted(k for k in old.keys()&new.keys() if old[k]!=new[k]))
    if a.output.exists():raise ValueError('Output must be a new directory')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        stage=Path(tmp)/'snapshot';stage.mkdir()
        for name,value in [('ecosystem.json',data),('ecosystem-mappings.json',mappings),('ecosystem-snapshot.json',meta)]:
            (stage/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        stage.rename(a.output)
if __name__=='__main__':main()
