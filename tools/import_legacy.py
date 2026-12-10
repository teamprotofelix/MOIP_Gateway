"""Import the exact allowlisted original site; no credentials or source rewrites."""
import argparse, hashlib, io, json, os, shutil, sys, tempfile, urllib.request, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'migration/legacy-lock.json'
def git_sha(data):
    return hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
def verify(entry, data):
    if len(data) != entry['size'] or git_sha(data) != entry['git_blob_sha']:
        raise ValueError('Original bytes mismatch: ' + entry['path'])
def download(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent':'MOIP-Gateway-Migration/0.1.0'}), timeout=60) as response:
        return response.read(100 * 1024 * 1024 + 1)
def archive_files(data, lock):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        top = {n.split('/')[0] for n in names if n}
        if len(top) != 1: raise ValueError('Unexpected archive root')
        prefix = next(iter(top)) + '/'
        return {e['path']: z.read(prefix+e['path']) for e in lock['files']}
def obtain(lock, archive=None):
    if archive:
        return archive_files(Path(archive).read_bytes(), lock)
    try:
        return archive_files(download('https://codeload.github.com/'+lock['repository']+'/zip/'+lock['commit']), lock)
    except Exception as exc:
        print(f'Archive download unavailable ({exc}); trying individual raw files.',file=sys.stderr)
    base = 'https://raw.githubusercontent.com/'+lock['repository']+'/'+lock['commit']+'/'
    from urllib.parse import quote
    return {e['path']:download(base+quote(e['path'])) for e in lock['files']}
def import_site(archive=None):
    lock=json.loads(LOCK.read_text(encoding='utf-8')); site=ROOT/'site'
    if site.exists():
        raise FileExistsError('site/ already exists. Refusing to overwrite; move it aside manually if re-import is intended.')
    contents=obtain(lock,archive)
    for e in lock['files']: verify(e,contents[e['path']])
    with tempfile.TemporaryDirectory(prefix='.import-',dir=ROOT) as tmp:
        stage=Path(tmp)/'site';stage.mkdir()
        for path,data in contents.items():
            dest=stage/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
        stage.rename(site)
    print(f'Imported and verified {len(contents)} files from {lock["commit"]}.')
def package():
    output=ROOT.parent/'MOIP_Gateway_v0.1.0_UPLOAD.zip'
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(ROOT.rglob('*')):
            rel=p.relative_to(ROOT)
            if not p.is_file() or any(x in {'.git','dist','__pycache__'} or x.startswith('.import-') for x in rel.parts) or p.suffix=='.zip': continue
            z.write(p,rel.as_posix())
    print('Upload ZIP:',output)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--archive',help='Optional original GitHub ZIP for the pinned commit');parser.add_argument('--package',action='store_true');args=parser.parse_args()
    try:
        import_site(args.archive)
        if args.package: package()
    except Exception as exc:
        sys.exit(str(exc))
