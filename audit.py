"""Verify the stored plans, actual engine invocations and request hashes. No models are launched."""
from pathlib import Path
import collections, hashlib, json, re, sys

base=Path(__file__).parent
logs=base/'logs'
labels='dailyfixedp finish daily steadyfull matrixp storage screen exactp normalp'.split()
def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()
def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
def command(path):
    all_runs=re.findall(r'engine started: .*? (--serve .*)',path.read_text(errors='replace'))
    if not all_runs:raise ValueError(f'No startup in {path.name}')
    return all_runs[-1]
def check(cond,why):
    if not cond:raise ValueError(why)
def inspect(label):
    plan=load(logs/f'{label}-plan.json')
    spec=plan['args']
    arms=spec['arms'].split(',')
    tasks=['warm']+spec['cases'].split(',')
    n=len(arms)
    check(len(plan['plan'])==spec['blocks']*n,'Missing planned arm')
    grouped=collections.defaultdict(dict)
    hashes=collections.defaultdict(set)
    full=set()
    comparison=set()
    all_images=collections.defaultdict(set)
    completed=0
    lengths=collections.defaultdict(set)
    for i,(name,arm) in enumerate(plan['plan']):
        p=logs/name
        info=load(p/'info.json')
        params=info['params']
        check((params['label'],params['arm'],params['tokens'])==(name,arm,spec['limit']),name)
        exe=info['engine_sha256'].lower()
        all_images[arm].add(exe)
        text=command(p/'engine.log')
        for s in ('--kv int8','--kv-resident 16384','--max-context 131072','--control-vector-layer-range 1 39',
                  '--control-vector-scaled ','--cvec-mode project','--mtp ','--spec 3','--spec-min-p 0.5','--vram-reserve-mib 960'):
            check(s in text,(name,s))
        full.add(digest(text))
        comparison.add(digest(re.sub(r'--dump-routing \S+',r'--dump-routing <file>',text)))
        rows=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()]
        check([q['case'] for q in rows]==tasks,name)
        for q in rows:
            hashes[q['case']].add(q['request_hash'])
            lengths[q['case']].add(q['prompt'])
            check(q.get('usage') and q['usage']['completion_tokens']==q['generated'],name)
            check(q['prompt']==q['reused']+q['new'],name)
            if q['case']!='warm':completed+=q['finish'] in ('tool_calls','stop')
        check(arm not in grouped[i//n],name)
        grouped[i//n][arm]=(rows[0]['slots'],rows[0]['mode'])
        check(all((r['slots'],r['mode'])==grouped[i//n][arm] for r in rows),name)
    check(all(set(v)==set(arms) for v in grouped.values()),'Missing arm')
    check(all(len(x)==1 for x in hashes.values()),label+' prompt or setting varied')
    check(all(len(x)==1 for x in lengths.values()),label+' prompt length varied')
    check(len(comparison)==1,label+' engine arguments varied')
    check(all(len(x)==1 for x in all_images.values()),label+' executable changed')
    equal=sum(len(set(v.values()))==1 for v in grouped.values())
    if spec['mode']!='auto':check(equal==len(grouped),'Mismatched cache '+label)
    return dict(processes=len(plan['plan']),scored=len(plan['plan'])*(len(tasks)-1),finished=completed,
        blocks=len(grouped),blocks_matching_slots_and_mode=equal,mode=spec['mode'],
        engine_hash_by_arm={k:next(iter(v)) for k,v in all_images.items()},distinct_commands=len(full),
        args_sha256_normalized_route_destination=next(iter(comparison)),
        requests={k:dict(sha256=next(iter(v)),tokens=next(iter(lengths[k]))) for k,v in hashes.items()})

if __name__=='__main__':
    data={label:inspect(label) for label in sys.argv[1:] or labels}
    for k,v in data.items():print(k,v['processes'],v['scored'],v['finished'],v['blocks_matching_slots_and_mode'])
    out=dict(suites=data,**{k:sum(v[k] for v in data.values()) for k in ('processes','scored','finished')})
    for name in ('managed1','managed100'):
        log=logs/(name+'-engine.log')
        if not log.exists():continue
        sha=digest(command(log))
        for l,v in data.items():
            if v['mode']=='auto':check(sha==v['args_sha256_normalized_route_destination'],'Managed argv mismatch '+l)
        out[name+'_last_args_sha256']=sha
    print({k:v for k,v in out.items() if k!='suites'})
    if not sys.argv[1:]:(base/'evidence'/'audit.json').write_text(json.dumps(out,indent=2)+'\n')
