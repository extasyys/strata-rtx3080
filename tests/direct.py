"""Independent verification of checksum, IOCP fallback and missing drive."""
import os,subprocess,tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import mirror
cfg=mirror.check()
exe=Path(os.environ["LOCALAPPDATA"])/'LocalAI-Build/sm86/direct-test.exe'
with tempfile.TemporaryDirectory() as tmp:
    zeros=Path(tmp)/'bad.bin'
    with zeros.open('wb') as f:f.truncate(mirror.INDEX.stat().st_size)
    for name,args,expected in [
        ('good',{},'secondary=216 retries=0'),
        ('crc',{'LOCALAI_PLE_INDEX':str(zeros)},'failed data or I/O check'),
        ('missing',{'LOCALAI_PLE_MIRROR':str(Path(tmp)/'absent')},'PASS')]:
        p=subprocess.run([exe],env={**os.environ,**cfg,**args},capture_output=True,timeout=20,text=True)
        data=p.stderr+p.stdout
        print(name,data,flush=True)
        if p.returncode or expected not in data or (name=='missing' and 'split active' in data):
            raise RuntimeError(f'{name} failed {p.returncode}')
