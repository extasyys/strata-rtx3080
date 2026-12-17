"""Client pacing by request, retaining all requests below target and failures to finish."""
import statistics as s
import collections,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
logs=root/'logs'
def summary(rows):
    n=len(rows)
    total=lambda k:sum(r[k] for r in rows)
    d=[1000*r['generated']/r['decode_ms'] for r in rows]
    w=[1000*r['generated']/r['wall_ms'] for r in rows]
    return dict(n=n,finished=sum(r['finish'] in ('stop','tool_calls') for r in rows),
                generated=total('generated'),answer=total('answer_tokens'),decode_seconds=round(total('decode_ms')/1000,3),
                wall_seconds=round(total('wall_ms')/1000,3),mean_generated=round(total('generated')/n,1),
                generated_per_decode_s=round(1000*total('generated')/total('decode_ms'),3),
                generated_per_wall_s=round(1000*total('generated')/total('wall_ms'),3),
                text_per_wall_s=round(1000*total('answer_tokens')/total('wall_ms'),3),
                median_request_decode=round(s.median(d),3),min_request_decode=round(min(d),3),
                max_request_decode=round(max(d),3),decode_ge_200=sum(x>=200 for x in d),
                wall_ge_200=sum(x>=200 for x in w),
                max_gap_ms=max(max(r['gaps'],default=0) for r in rows),
                draft_accepted_pct=round(100*total('accepted')/total('offered'),3) if total('offered') else None)
def run(label):
    plan=json.loads((logs/(label+'-plan.json')).read_text())
    arms=collections.defaultdict(list)
    meta=collections.defaultdict(list)
    for name,arm in plan['plan']:
        p=logs/name
        rows=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()][1:]
        if [r['case'] for r in rows]!=plan['args']['cases'].split(','):raise RuntimeError('Missing requests')
        arms[arm].extend(rows)
        meta[arm].append(dict(name=name,**summary(rows)))
    output={}
    for arm,a in arms.items():
        bycase={k:summary([r for r in a if r['case']==k]) for k in sorted({r['case'] for r in a})}
        output[arm]=dict(all=summary(a),cases=bycase,processes=meta[arm],
            sweeps_ge_200_decode=sum(r['generated']*5 >= 1000*r['decode_seconds'] for r in meta[arm]),
            sweeps_ge_200_wall=sum(r['generated']*5 >= 1000*r['wall_seconds'] for r in meta[arm]))
        print(label,arm,output[arm]['all'])
    (root/'evidence'/f'{label}-sustain.json').write_text(json.dumps(output,indent=2)+'\n')
if __name__=='__main__':
    for label in sys.argv[1:]:run(label)
