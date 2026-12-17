"""Largest client delivery gap per arm. NVML runs on a separate thread. Times align approximately."""
from pathlib import Path
import collections,json,sys
root=Path(__file__).resolve().parents[1]
log=root/'logs'
def process(label):
    plan=json.loads((log/f'{label}-plan.json').read_text())
    grouped=collections.defaultdict(list)
    for folder,arm in plan['plan']:
        p=log/folder
        rows=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()][1:]
        if [r['case'] for r in rows]!=plan['args']['cases'].split(','):raise ValueError('Missing cases')
        for r in rows:
            if r['gaps']:grouped[arm].append((max(r['gaps']),folder,r))
    output={}
    for arm,records in grouped.items():
        peak,name,r=max(records,key=lambda item:item[0])
        samples=next(item['values'] for item in map(json.loads,(log/name/'samples.jsonl').read_text().splitlines()) if item['idx']==r['index'])
        i=r['gaps'].index(peak)
        start=r['first_ms']+sum(r['gaps'][:i])
        end=start+peak
        near=[]
        for s in samples:
            ms=(s['t']-samples[0]['t'])*1000
            if start-250<=ms<=end+250:
                near.append(dict(ms=round(ms,2),**{k:s.get(k) for k in ('gpu','clock','memory_mhz','temp','board_w','clock_flags','rx_kbs','tx_kbs')}))
        gaps=[t for _,_,q in records for t in q['gaps']]
        out=dict(run=name,case=r['case'],generated=r['generated'],request_mean_stage_ms=r['stage_ms'],
            request_hard_faults=r['telemetry']['hard_faults'],gap_start_ms=round(start,3),gap_end_ms=round(end,3),
            peak_gap_ms=peak,suite_gap_count=len(gaps),
            gaps_at_least_ms={t:sum(v>=t for v in gaps) for t in (50,100,250,500)},
            nearby_nvml_from_first_sample=near)
        print(label,arm,name,r['case'],peak,out['gaps_at_least_ms'])
        output[arm]=out
    (root/'evidence'/f'{label}-tails.json').write_text(json.dumps(output,indent=2)+'\n')
if __name__=='__main__':
    for label in sys.argv[1:]:process(label)
