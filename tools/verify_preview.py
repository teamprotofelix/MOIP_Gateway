"""Compare the deployed preview's actual HTTP bodies with the local approved build."""
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Unexpected preview redirect')

OPENER = build_opener(NoRedirect())

ORIGIN='https://gateway-pr.moip.ai.kr'
DIST=Path(__file__).resolve().parents[1]/'dist'

def read_remote(path,revision,expected_size):
    url=ORIGIN+'/'+quote(path,safe='/')+'?gateway_verify='+revision
    req=Request(url,headers={'Accept-Encoding':'identity','Cache-Control':'no-cache','User-Agent':'MOIP-Gateway-Preview-Verification'})
    with OPENER.open(req,timeout=20) as response:
        if response.status!=200 or response.geturl()!=url:
            raise ValueError('Unexpected preview response: '+path)
        if path.endswith('.json') and response.headers.get_content_type() != 'application/json':
            raise ValueError('Unexpected JSON Content-Type: '+path)
        if path == 'api/v1/index.json':
            print('Public API CORS:', response.headers.get('Access-Control-Allow-Origin', '(not provided)'))
        body = response.read(expected_size + 1)
        if len(body) != expected_size:
            raise ValueError('Unexpected preview response size: '+path)
        return body

def main():
    expected=(DIST/'version.json').read_bytes()
    version=json.loads(expected)
    if version['environment']!='preview':
        raise ValueError('Expected preview artifact')
    worker=(DIST/'sw.js').read_bytes()
    revision=hashlib.sha256(worker).hexdigest()[:20]
    # Same-version redeploys must also match service worker, not only version.json.
    for attempt in range(12):
        try:
            if read_remote('version.json',revision,len(expected))==expected and read_remote('sw.js',revision,len(worker))==worker:
                break
        except (OSError,ValueError):
            pass
        if attempt==11:
            raise ValueError('Preview did not converge to candidate version and worker')
        time.sleep(10)
    files=[p for p in sorted(DIST.rglob('*')) if p.is_file() and not p.name.startswith('.')]
    for p in files:
        path=p.relative_to(DIST).as_posix()
        remote=read_remote(path,revision,p.stat().st_size)
        if hashlib.sha256(remote).digest()!=hashlib.sha256(p.read_bytes()).digest():
            raise ValueError('Deployed bytes differ: '+path)
    print('Preview version:',version['version'],'environment:',version['environment'])
    print('Verified deployed HTTP responses:',len(files))

if __name__=='__main__':
    main()
