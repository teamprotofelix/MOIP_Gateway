"""Validate and copy the local static site into an isolated Pages artifact."""
import json, re, shutil, sys
from pathlib import Path, PurePosixPath
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
ROOT=Path(__file__).resolve().parents[1]; SITE=ROOT/'site'; DIST=ROOT/'dist'
LOCK=ROOT/'migration/legacy-lock.json'
# Existing legacy links are deliberately preserved, not declared working.
LEGACY_ROUTES={'/contest','/notice','/welcomebot','/trademarkbot'}
class Refs(HTMLParser):
    def __init__(self): super().__init__(); self.urls=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        for k in ('src','href','poster'):
            if a.get(k): self.urls.append(a[k])
        if tag=='meta' and a.get('property')=='og:image': self.urls.append(a.get('content',''))
        if a.get('style'):
            self.urls.extend(m.group(1) for m in re.finditer(r'''url\(\s*["']?([^"'()]+?)["']?\s*\)''', a['style'], re.I))
def check(site):
    lock=json.loads(LOCK.read_text(encoding='utf-8'))
    required={e['path'] for e in lock['files']}
    errors=[]; warnings=set()
    for p in sorted(required):
        if not (site/p).is_file(): errors.append('Missing baseline file: '+p)
    if not site.is_dir(): raise ValueError('site/ missing; run tools/import_legacy.py first.')
    for p in site.rglob('*'):
        if p.is_symlink(): errors.append('Symlink not allowed: '+str(p.relative_to(site)))
    def ref(source,value):
        u=urlsplit(value)
        if u.scheme and u.scheme not in {'http','https'}: return
        if u.netloc and u.netloc.lower() not in {'moip.ai.kr','www.moip.ai.kr'}: return
        if not u.path: return
        path=unquote(u.path)
        if path.rstrip('/') in LEGACY_ROUTES:
            warnings.add('Legacy route preserved, not provided by this repository: '+path);return
        target=site/path.lstrip('/') if path.startswith('/') or u.netloc else source.parent/path
        if target.is_dir(): target=target/'index.html'
        if not target.resolve().is_relative_to(site.resolve()) or not target.is_file(): errors.append(f'{source.relative_to(site)} -> {value} missing')
    for p in site.rglob('*.html'):
        s=p.read_text(encoding='utf-8');parser=Refs();parser.feed(s)
        for u in parser.urls: ref(p,u)
        for css in re.findall(r'(?is)<style\b[^>]*>(.*?)</style\s*>', s):
            for match in re.finditer(r'''url\(\s*["']?([^"'()]+?)["']?\s*\)''',css,re.I): ref(p,match.group(1))
    p=site/'manifest.json'
    if p.is_file():
        data=json.loads(p.read_text(encoding='utf-8'));ref(p,data['start_url'])
        for icon in data.get('icons',[]): ref(p,icon['src'])
    p=site/'sw.js'
    if p.is_file():
        s=p.read_text(encoding='utf-8');m=re.search(r'urlsToCache\s*=\s*\[(.*?)\]',s,re.S)
        if m:
            for u in re.findall(r"['\"]([^'\"]+)['\"]",m.group(1)): ref(p,u)
    for w in sorted(warnings): print('WARNING:',w)
    if errors: raise ValueError('\n'.join(sorted(set(errors))))
def build():
    check(SITE)
    if DIST.exists(): shutil.rmtree(DIST)
    shutil.copytree(SITE,DIST,ignore=shutil.ignore_patterns('CNAME','.git','__pycache__'))
    (DIST/'.nojekyll').touch()
    print(f'Pages artifact: {sum(p.is_file() for p in DIST.rglob("*"))} files')
if __name__=='__main__':
    try: build()
    except Exception as exc: sys.exit(str(exc))
