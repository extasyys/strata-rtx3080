"""Read window means from the engine. Weights are verification windows, not requests."""
from pathlib import Path
import collections,json, re, sys, statistics
ROOT=Path(__file__).resolve().parents[1]
LOG=ROOT/'logs'
pattern=re.compile(r'strata decode timing: (\d+) windows, avg T ([\d.]+), ([\d.]+) tokens/window, ([\d.]+) ms/window = adapt wait ([\d.]+) \+ verify ([\d.]+) \(GPU-reach wait ([\d.]+) \+ per-layer host ([\d.]+) \[plan ([\d.]+) actq ([\d.]+) jobs ([\d.]+) CPU ([\d.]+)\] \+ stage ([\d.]+)\) \+ commit/emit ([\d.]+) \+ draft ([\d.]+) \+ adapt join ([\d.]+) \+ other ([-\d.]+)')
keys="windows proposed_t emitted_t ms wait verify reach host plan actq jobs cpu stage commit draft join other".split()
def summarize(plan):
    groups=collections.defaultdict(list)
    for name,arm in plan['plan']:
        p=LOG/name
        text=(p/'engine.log').read_text(errors='replace')
        times=[dict(zip(keys,map(float,m))) for m in pattern.findall(text)]
        rows=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()]
        if len(times)!=len(rows):raise ValueError((name,len(rows),len(times)))
        for d,r in zip(times[1:],rows[1:]):
            d.update(generated=r['generated'],decode_ms=r['decode_ms'],wall_ms=r['wall_ms'],case=r['case'],
                  process=name,mode=r['mode'],slots=r['slots'],accepted=r['accepted'],offered=r['offered'])
            groups[arm].append(d)
    def collapse(data):
        total=lambda k:sum(x[k] for x in data)
        n=total('windows')
        av={k:round(sum(x[k]*x['windows'] for x in data)/n,4) for k in keys[1:]}
        t=total('generated')
        ms=total('decode_ms')/n
        token=t/n
        target=5*token
        def rate(cost):return round(token*1000/cost,3)
        return dict(n_requests=len(data),windows=int(n),generated=t,tokens_per_window=round(token,4),measured_ms=round(ms,4),
            decoded_tps=rate(ms),effective_tps=rate(total('wall_ms')/n),already_ge_200=sum(x['generated']*5>=x['decode_ms'] for x in data),
            target_ms=round(target,4),excess_ms=round(ms-target,4),stage_free_tps=rate(ms-av['stage']),
            stage_and_swaps_free_tps=rate(ms-av['stage']-av['wait']-av['join']),averages=av)
    return {arm:dict(overall=collapse(data),by_case={k:collapse([x for x in data if x['case']==k]) for k in sorted(set(x['case'] for x in data))},
            by_memory={k:collapse([x for x in data if x['mode']==k]) for k in sorted(set(x['mode'] for x in data))}) for arm,data in groups.items()}

for label in sys.argv[1:]:
    result=summarize(json.loads((LOG/f'{label}-plan.json').read_text()))
    (ROOT/'evidence'/f'{label}-path.json').write_text(json.dumps(result,indent=2)+'\n')
    print(label)
    for arm,a in result.items():
        b=a['overall']
        print(arm,'decoded',b['decoded_tps'],'ms',b['measured_ms'],'target',b['target_ms'],'stage',b['averages']['stage'],'without stage',b['stage_free_tps'],'without either',b['stage_and_swaps_free_tps'])
