"""Replay a finite movement budget against fixed ordered MoE routes. No engine state or decisions change."""
from pathlib import Path
import collections,hashlib,json,re,sys
import numpy as np
from replay import LOG,ROOT,load,profile,windows

def select(p):
    rows=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()]
    log=(p/'engine.log').read_text(errors='replace')
    groups=windows(load(p.name))
    lengths=np.array([len(w) for w in groups])
    if not np.all(lengths%320==0):raise ValueError('Partial layer group')
    if not np.array_equal(lengths[:6]//320,[1,2,3,4,5,12]):raise ValueError('Warmup widths changed')
    count=list(map(int,re.findall(r'decode timing: (\d+) windows',log)))
    routes=list(map(int,re.findall(r'of all (\d+) routed',log)))
    if not (len(rows)==len(count)==len(routes) and rows[0]['case']=='warm'):
        raise ValueError('Missing request counters')
    # A range must agree with BOTH server totals. Allow unlogged groups between requests.
    # The earliest ordered prefix and latest ordered suffix bound every possible alignment.
    cum=np.r_[0,np.cumsum(lengths)]
    possible=[np.flatnonzero(cum[n:]-cum[:-n]==r) for n,r in zip(count,routes)]
    lower=6
    earliest=[]
    for opts,n in zip(possible,count):
        lo=int(min(x for x in opts if x>=lower))
        earliest.append(lo)
        lower=lo+n
    upper=len(groups)
    latest=[]
    for opts,n in reversed(list(zip(possible,count))):
        hi=int(max(x for x in opts if x+n<=upper))
        latest.append(hi)
        upper=hi
    ranges=[]
    tasks=[]
    for r,n,lo,hi in zip(rows,count,earliest,reversed(latest)):
        if lo>hi or hi>=lo+n:raise ValueError('No common window')
        if r['case']=='warm':continue
        ranges.append(dict(case=r['case'],count=n,first_possible_start=lo,last_possible_start=hi,
                           unambiguous=n-(hi-lo)))
        tasks.append(groups[hi:lo+n])
    slots={r['slots'] for r in rows}
    if len(slots)!=1 or slots!={3773}:raise ValueError(slots)
    return dict(raw_groups=len(groups),logged_scored_windows=sum(count[1:]),selected=sum(map(len,tasks)),
                tasks=ranges,slots=slots.pop(),raw_hash=hashlib.sha256((p/'routes.bin').read_bytes()).hexdigest()),tasks

def run(tasks,slots,decay=.92,interval=2,cap=192,min_gain=1.5,layered=True,threshold=2.0):
    # Approximation of generate.cpp admission and replacement. Tie breaks are stable by ID.
    cache=np.zeros(40*256,dtype=bool)
    cache[profile()[:slots]]=True
    initial=np.count_nonzero(cache.reshape(40,-1),axis=1)
    heat=np.zeros(len(cache),dtype=np.float32)
    rows=40 if layered else 1
    w=len(cache)//rows
    hits=total=moves=0
    moved=[]
    for i,task in enumerate(tasks):
        for j,ids in enumerate(task):
            hits+=int(np.sum(cache[ids]))
            total+=len(ids)
            heat+=np.bincount(ids,minlength=len(cache)).astype(np.float32)
            if (j+1)%interval or (i==len(tasks)-1 and j==len(task)-1):continue
            u=np.where(~cache & (heat>=threshold),-heat,np.inf).reshape(rows,w)
            v=np.where(cache,heat,np.inf).reshape(rows,w)
            width=min(cap,w)
            incoming=np.argsort(u,axis=1,kind='stable')[:,:width]
            outgoing=np.argsort(v,axis=1,kind='stable')[:,:width]
            offsets=(np.arange(rows)*w)[:,None]
            a=(incoming+offsets).ravel()
            b=(outgoing+offsets).ravel()
            gain=-u.ravel()[a]-v.ravel()[b]
            valid=np.flatnonzero(gain>=min_gain)
            keep=valid[np.argsort(-gain[valid],kind='stable')[:cap]]
            cache[a[keep]]=True
            cache[b[keep]]=False
            if int(cache.sum())!=slots:raise RuntimeError('Slot drift')
            if layered and not np.array_equal(initial,cache.reshape(40,-1).sum(axis=1)):raise RuntimeError('Layer drift')
            moved.append(len(keep))
            moves+=len(keep)
            heat*=np.float32(decay)
    return dict(routes=total,hits=hits,hit_pct=round(100*hits/total,4),
                promotions=moves,rounds=len(moved),cap_rounds=moved.count(cap),
                promotion_p95=round(float(np.percentile(moved,95)),2))

settings=dict(reference={},cap96={'cap':96},cap48={'cap':48},gain3={'min_gain':3.0},
              interval4={'interval':4},decay70={'decay':.70},frequency={'decay':1.0},
              across_layers={'layered':False})
if __name__=='__main__':
    out={}
    for tag in ('normalp','exactp'):
        plan=json.loads((LOG/f'{tag}-plan.json').read_text())
        for name,arm in plan['plan']:
            if tag=='exactp' and not arm.startswith('vendor'):continue # same ordered IDs
            info,tasks=select(LOG/name)
            runs={k:run(tasks,info['slots'],**v) for k,v in settings.items()}
            out[name]=dict(info,policies=runs)
            print(name,info['selected'],{k:(v['hit_pct'],v['promotions']) for k,v in runs.items()},flush=True)
    (ROOT/'evidence'/'bounded-replay.json').write_text(json.dumps(dict(settings=settings,traces=out),indent=2)+'\n')
