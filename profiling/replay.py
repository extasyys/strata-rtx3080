"""Read-only replay of Strata's layer/token trace. No policy feeds decisions back to the model."""
import sys, json, os, hashlib
from pathlib import Path
import numpy as np
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
LOG=ROOT/'logs'
def load(name):
    path=LOG/name/'routes.bin'
    a=np.fromfile(path,dtype='<i4')
    assert len(a)>0 and len(a)%18==0, (len(a),path)
    a=a.reshape(-1,18)
    assert np.all(a[:,1]==8) and np.all((0<=a[:,0]) & (a[:,0]<40))
    assert np.all((a[:,2:10]>=0) & (a[:,2:10]<256))
    assert np.all(np.diff(np.sort(a[:,2:10],axis=1),axis=1)>0)
    return a[:,:10].copy()
def windows(a):
    flat=256*a[:,0,None]+a[:,2:10]
    starts=np.r_[0,np.flatnonzero(a[1:,0]<a[:-1,0])+1,len(a)]
    return [flat[i:j].reshape(-1) for i,j in zip(starts,starts[1:])]
def profile():
    p=Path(os.environ['LOCALAPPDATA'])/'Strata/Strata-data/models/qwen4-35b-a3b/expert-profile-40x256.bin'
    a=np.fromfile(p,dtype='<u2',offset=24,count=2*10240).reshape(-1,2).astype(int)
    ids=256*a[:,0]+a[:,1]
    assert len(set(ids))==10240 and max(ids)==10239
    return ids
def replay(ws,slots):
    # All policies see each distinct window only after scoring it. Costs include all promotions.
    ids=profile()
    seed=ids[:slots]
    caps=np.bincount(seed//256,minlength=40)
    first=np.zeros(10240,dtype=bool);first[seed]=True
    assert min(caps)>0
    scheme={k:first.copy() for k in ['initial','lru','lfu','layer_lfu','decayed','layer_decayed']}
    score=Counter(); moves=Counter()
    total=0
    last=np.empty(10240,dtype=float);last[ids]=-np.arange(10240)-1.
    counts=last*1.e-9
    heat=counts.copy()
    predicted=np.zeros(10240,dtype=bool)
    reuse=opps=preds=0
    for i,window in enumerate(ws):
        total+=len(window)
        for k,r in scheme.items():score[k]+=int(r[window].sum())
        batch=np.bincount(window,minlength=10240)
        miss=(batch>0)&~scheme['decayed']
        reuse+=int((miss&predicted).sum());opps+=int(miss.sum())
        last[batch>0]=i+1
        counts+=batch;heat*=.92;heat+=batch
        for k,v in [('lru',last),('lfu',counts),('layer_lfu',counts),('decayed',heat),('layer_decayed',heat)]:
            if k.startswith('layer'):
                top=np.argsort(-v.reshape(40,256),axis=1,kind="stable")
                ranked=(top+np.arange(40)[:,None]*256)[np.arange(256)[None,:]<caps[:,None]]
            else:
                ranked=np.argpartition(-v,slots-1)[:slots]
            old=scheme[k]
            moves[k]+=slots-int(old[ranked].sum())
            old.fill(False);old[ranked]=True
        predicted=(batch>0)&~scheme['decayed']
        if i+1<len(ws):preds+=int(predicted.sum())
    # This static bound uses the future. It cannot be used to select resident experts online.
    best=np.sort(np.bincount(np.concatenate(ws),minlength=10240))[-slots:].sum()
    return dict(windows=len(ws),routes=total,slots=slots,records_per_window=dict(Counter(len(w)//8 for w in ws)),
        hit_pct={k:round(score[k]*100/total,3) for k in scheme},promotions=dict(moves),
        hindsight_static_pct=round(float(best)*100/total,3),
        next_window_prefetch=dict(proposed=preds,used=reuse,distinct_misses=opps,precision=reuse/max(1,preds),recall=reuse/max(1,opps)))
def compare(a,b):
    common=min(len(a),len(b))
    eq=np.all(a[:common]==b[:common],axis=1)
    return dict(n0=len(a),n1=len(b),equal_records=int(eq.sum()),first_difference=int(np.flatnonzero(~eq)[0]) if not np.all(eq) else common,
                exact=bool(len(a)==len(b) and np.all(eq)))
if __name__=="__main__":
    label=sys.argv[1]
    p=json.loads((LOG/f'{label}-plan.json').read_text())
    names=[x[0] for x in p['plan']]
    traces={n:load(n) for n in names}
    first=next(n for n,arm in p['plan'] if arm.startswith("vendor"))
    result={'base':first,'sha256':{k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in traces.items()},
        'compare':{k:compare(traces[first],v) for k,v in traces.items() if k!=first}}
    if '--compare-only' not in sys.argv:
        rows=[json.loads(d) for d in (LOG/first/'metrics.jsonl').read_text().splitlines()]
        result['policies']=replay(windows(traces[first]),rows[0]['slots'])
    print(json.dumps(result,indent=2))
    (ROOT/'evidence').mkdir(exist_ok=True)
    (ROOT/'evidence'/f'{label}-replay.json').write_text(json.dumps(result,indent=2)+'\n')
