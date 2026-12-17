"""One-shot oracle. Compare route dumps, residual hashes and argmaxes on a forced continuation."""
from pathlib import Path
import argparse, array, hashlib, json, math, os, struct, subprocess, sys
import bench, mirror, workloads

def summarize(left,right,prompt):
    files=[f/'logits.bin' for f in (left,right)]
    windows=[(p/'windows.txt').read_text().splitlines() for p in (left,right)]
    if not windows[0] or not windows[1]:raise ValueError("No speculative hashes")
    info=dict(windows=list(map(len,windows)),identical=windows[0]==windows[1],
              verify_rows=[sum(int(r.split()[2]) for r in a) for a in windows],
              window_hash=[mirror.digest(p/'windows.txt') for p in (left,right)])
    info['route_bytes']=[(p/'routing.bin').stat().st_size for p in (left,right)]
    info['route_sha256']=[mirror.digest(p/'routing.bin') for p in (left,right)]
    if all(f.stat().st_size==0 for f in files):
        # Native IQ requires chunked prefill, which bypasses the scalar logit writer.
        info['raw_logits']='Unavailable in native IQ prefill. See probabilities.py for top logprobs.'
        return info
    headers=[]; payload=[]
    for f in files:
        with f.open('rb') as b:
            columns,declared=struct.unpack('<ii',b.read(8))
            a=array.array('f');a.frombytes(b.read())
            if not columns or len(a)%columns or len(a)//columns!=len(prompt):raise ValueError((columns,declared,len(a),len(prompt)))
            headers.append([columns,declared,len(a)//columns])
            payload.append(a)
    if headers[0]!=headers[1]:raise ValueError('Different dimensions')
    info.update(logit_header_vocab_declared_actual=headers[0],floats=len(payload[0]),sha256=[mirror.digest(f) for f in files])
    if not all(math.isfinite(x) for a in payload for x in a):raise ValueError('Nonfinite result')
    info['max_abs_delta']=0 if payload[0]==payload[1] else max(abs(a-b) for a,b in zip(*payload))
    return info

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('label')
    ap.add_argument('--exe',default='release.exe')
    ap.add_argument('--env',action='append',default=[])
    a=ap.parse_args()
    base=json.loads(bench.BASE.read_text(encoding="utf-8-sig"))
    build=Path(os.environ['LOCALAPPDATA'])/'LocalAI-Build/sm86'
    root=bench.HERE/'logs'/a.label
    root.mkdir(exist_ok=False,parents=True)
    t=workloads.get_tokenizer()
    prompt=t.encode('Write a Python function to deduplicate a list of words in input order.\n')
    fixed=t.encode('def dedup(xs):\n    seen = set()\n    result = []\n    for x in xs:\n        if x not in seen:\n            seen.add(x)\n            result.append(x)\n    return result\n\n# Repeated words must occur once.\nassert dedup(["a","a","b"]) == ["a","b"]\n')
    follow=root/'follow.txt'
    follow.write_text(','.join(map(str,fixed)))
    cfg=base['args'].copy()
    for flag,val in [('--expert-cache','3300'),('--vram-reserve-mib','960'),('--spec','3')]:
        cfg[cfg.index(flag)+1]=val
    mtp=Path(cfg[cfg.index('--native')+1]).parent/'mtp-rt-blk40'
    if not mtp.exists():raise ValueError("Missing MTP")
    cfg+=['--mtp',str(mtp),'--spec-min-p','0.5','--deterministic','--pcie-frac','0.30',
          '--resident-budget-gib','7.70','--adapt-every','0','--check-logits',
          '--tokens',','.join(map(str,prompt)),'--max-new',str(len(fixed)),'--spec-follow',str(follow)]
    for name,binary in [('stock',bench.LIB/'strata.exe'),('build',build/a.exe)]:
        path=root/name;path.mkdir()
        opts=cfg+['--window-hashes',str(path/'windows.txt'),'--dump-logits',str(path/'logits.bin'),
                  '--dump-routing',str(path/'routing.bin')]
        env=dict(os.environ,STRATA_ADAPT_FETCH="0",STRATA_ADAPT_LAG="0",STRATA_RESIDENT_HEADROOM_GIB="7")
        env['PATH']=str(bench.LIB)+os.pathsep+env['PATH']
        if name=='build':
            env.update(mirror.check())
            env.update(dict(pair.split('=',1) for pair in a.env))
        (path/'params.json').write_text(json.dumps(dict(args=opts,exe=str(binary),sha=mirror.digest(binary)),indent=2))
        if bench.telemetry()['vram']>2200:raise RuntimeError('GPU busy')
        with (path/'engine.log').open('wb') as f:
            p=subprocess.run([binary,*opts],cwd=path,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=240)
        print(name,p.returncode,flush=True)
        if p.returncode:raise RuntimeError((path/'engine.log').read_text(errors="replace")[-500:])
    result=summarize(root/'stock',root/'build',prompt)
    print(json.dumps(result,indent=2))
    (bench.HERE/'evidence'/f'{a.label}.json').write_text(json.dumps(result,indent=2)+'\n')
    if not (result['identical'] and ('raw_logits' in result or (result['max_abs_delta']==0 and len(set(result['sha256']))==1)) and
            min(result['route_bytes'])>0 and len(set(result['route_sha256']))==1):
        raise SystemExit(2)
