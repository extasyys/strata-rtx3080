"""Verify every upstream engine file against a freshly patched scratch reconstruction."""
from pathlib import Path
import tempfile,subprocess,sys,zipfile,hashlib
mode,source,archive,*names=sys.argv[1:]
src=Path(source)
here=Path(__file__).parent.resolve()
patches=[str(here/q) for q in names]
if mode not in ('check','patch') or not src.is_dir():raise ValueError('bad mode or source path')
def apply(path):
    for p in patches:
        subprocess.run(['git','apply','--whitespace=nowarn',p],cwd=path,check=True)
def digest(b):
    # Git for Windows can convert patched text to CRLF even outside a checkout.
    return hashlib.sha256(b if b'\x00' in b else b.replace(b'\r\n',b'\n')).digest()
def validate():
    with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(archive) as z:
        prefix=src.name+'/engine/'
        files=[x for x in z.namelist() if x.startswith(prefix) and not x.endswith('/')]
        if len(files)<100:raise ValueError("archive root")
        original={}
        # Only files in the patches need a second physical copy.
        needed=set()
        for p in patches:
            needed.update(line[6:] for line in Path(p).read_text(encoding="utf-8").splitlines() if line.startswith("--- a/"))
        tmp=Path(d)/src.name
        tmp.mkdir()
        for x in files:
            rel=x[len(src.name)+1:]
            original[rel]=digest(z.read(x))
            if rel in needed:z.extract(x,d)
        apply(tmp)
        expected={k:(digest((tmp/k).read_bytes()) if k in needed else v) for k,v in original.items()}
        actual={k:digest((src/k).read_bytes()) for k in original}
        if actual!=expected:
            if mode=='patch' and actual==original:
                apply(src)
                actual={k:digest((src/k).read_bytes()) for k in original}
            if actual!=expected:
                raise ValueError(f'Changes outside expected variant: {[k for k in actual if actual[k]!=expected[k]][:12]}')
        print('Verified',len(actual),'upstream engine files,',len(needed),'patch targets')
if __name__=="__main__":validate()
