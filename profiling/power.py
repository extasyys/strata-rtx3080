"""Read-only NVML clock-reason analysis. Percentages describe snapshots, not exact time under throttle."""
from pathlib import Path
import json,csv,statistics as s,sys
ROOT=Path(__file__).resolve().parents[1]
LOG=ROOT/'logs'
def summary(a):
    if not a:return dict(n=0)
    out=dict(n=len(a))
    for k in ('clock','temp','board_w','gpu'):
        z=[x[k] for x in a]
        out[k]=dict(min=min(z),mean=round(s.mean(z),3),median=s.median(z),max=max(z))
    for k,mask in [('power',4),('hw_slow',8),('thermal',0x60),('brake',0x80)]:
        out[k+'_count']=sum(bool(x['clock_flags']&mask) for x in a)
        out[k+'_pct']=round(100*out[k+'_count']/len(a),3)
    for k in ('memory_mhz','pstate','limit_w'):
        vals=[x.get(k) for x in a if x.get(k) is not None]
        if vals:out[k]={v:vals.count(v) for v in sorted(set(vals))}
    return out
def process(label):
    plan=json.loads((LOG/f'{label}-plan.json').read_text())
    records=[]
    detail=[]
    for name,arm in plan['plan']:
        p=LOG/name
        if not (p/'samples.jsonl').exists():
            if '--live' in sys.argv:continue
            raise ValueError(f'No samples for {name}')
        samples=[json.loads(line) for line in (p/'samples.jsonl').read_text().splitlines()]
        metrics=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()]
        if '--live' not in sys.argv and (len(samples)!=len(metrics) or len(metrics)!=1+len(plan['args']['cases'].split(','))):
            raise ValueError(f'Incomplete samples for {name}')
        for x,m in zip(samples,metrics):
            if x['idx']!=m['index']:raise ValueError("Request metadata")
            if not m['index'] or m['decode_ms']<1000:continue
            v=x['values']
            if not v:continue
            after=[y for y in v if (y['t']-v[0]['t'])*1000>=m['first_ms']+250 and None not in (y['clock_flags'],y['board_w'])]
            if not after:continue
            records.extend((arm,y) for y in after)
            detail.append(dict(name=name,arm=arm,case=m['case'],speed=m['speed'],mode=m['mode'],slots=m['slots'],stage=m['stage_ms'],**summary(after)))
    out={'all':summary([x for k,x in records]),'by_arm':{arm:summary([x for k,x in records if k==arm]) for arm in plan['args']['arms'].split(',')},'requests':detail}
    print(label,out['all'])
    if '--live' not in sys.argv:(ROOT/'evidence'/f'{label}-power.json').write_text(json.dumps(out,indent=2)+'\n')
def prefill():
    f=LOG/'power-matrix-end.csv'
    if not f.exists():return
    rows=[]
    for r in list(csv.reader(f.open()))[1:]:
        if len(r)!=11:continue
        flags=sum(v for k,v in zip(r[7:],(4,32,8,128)) if k.strip()=='Active')
        rows.append(dict(board_w=float(r[2]),clock=int(r[3]),temp=float(r[5]),gpu=int(r[6]),clock_flags=flags))
    out=summary(rows)
    print('Long prompt interval',out)
    if '--live' not in sys.argv:(ROOT/'evidence'/'power-matrix-end.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':
    prefill()
    for label in sys.argv[1:]:
        if not label.startswith('--'):process(label)
