"""Record exact source content fingerprint and artifact sizes in CI."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

def main():
    names=sorted(subprocess.check_output(['git','ls-files','-z']).split(b'\0'))
    source=hashlib.sha256()
    for name in names:
        if not name: continue
        path=Path(name.decode())
        source.update(name+b'\0'+hashlib.sha256(path.read_bytes()).digest())
    print('Source content SHA-256:',source.hexdigest())
    dist=Path('dist')
    files=[p for p in dist.rglob('*') if p.is_file()]
    api=[p for p in (dist/'api/v1').rglob('*.json')]
    schemas=[p for p in api if p.parent.name=='schemas']
    dynamic=[p for p in api if 'observatory' in p.relative_to(dist/'api/v1').parts]
    match=re.search(r'const PRECACHE_FILES = (\[.*?\]);',(dist/'sw.js').read_text())
    cache=json.loads(match[1])
    print('Artifact metrics:',json.dumps({
        'siteFiles':len(files),'siteBytes':sum(p.stat().st_size for p in files),
        'apiResources':len(api),'staticApiBytes':sum(p.stat().st_size for p in api if p not in dynamic),
        'observatoryApiBytes':sum(p.stat().st_size for p in dynamic),
        'schemaCount':len(schemas),'schemaBytes':sum(p.stat().st_size for p in schemas),
        'precacheFiles':len(cache),'precacheBytes':sum((dist/p).stat().st_size for p in cache),
        'precacheApiBytes':sum((dist/p).stat().st_size for p in cache if p.startswith('api/v1/'))
    },sort_keys=True))
if __name__=='__main__': main()
