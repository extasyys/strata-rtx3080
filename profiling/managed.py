"""Reconcile local gate usage with the engine log after the managed process has exited."""
from pathlib import Path
import collections,json,re,statistics,sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import bench

def check(ok,why):
    if not ok:raise ValueError(why)
def summarize(rows):
    n=len(rows)
    total=lambda k:sum(r[k] for r in rows)
    d=[round(1000*r['tokens']/r['decode_ms'],3) for r in rows]
    walls=[r['wall_ms'] for r in rows]
    out=dict(n=n,finished=sum(r['finish'] in ('stop','tool_calls') for r in rows),light_checks=sum(r['check'] for r in rows),
             generated=total('tokens'),wall_s=round(total('wall_ms')/1000,3),
             pooled_decode=round(1000*total('tokens')/total('decode_ms'),3),
             pooled_request=round(1000*total('tokens')/total('wall_ms'),3),
             request_decode_min_med_max=[min(d),statistics.median(d),max(d)],
             wall_ms_min_med_max=[min(walls),statistics.median(walls),max(walls)],
             median_first_ms=round(statistics.median(r['first_ms'] for r in rows),3),
             prompt_tps=round(1000*total('new')/total('prefill_ms'),2),
             prompt_reused=total('reused'),draft_pct=round(100*total('accepted')/total('proposed'),3),
             hit_pct_excluding_pcie=round(100*total('hits')/total('lookups'),3),
             decode_ge_200=sum(r['tokens']*5>=r['decode_ms'] for r in rows),
             wall_ge_200=sum(r['tokens']*5>=r['wall_ms'] for r in rows))
    if 'gap_count' in rows[0]:
        worst=max(rows,key=lambda r:r['worst_gap_ms'])
        out.update(gaps=total('gap_count'),ge_100ms=total('ge_100ms'),ge_250ms=total('ge_250ms'),
                   worst_gap_ms=worst['worst_gap_ms'],worst_case=worst['case'],worst_cycle=worst['cycle'])
    if any('raw_json' in r for r in rows):
        out['raw_json_passed']=sum(r.get('raw_json',False) for r in rows)
        out['raw_json_total']=sum('raw_json' in r for r in rows)
    return out

def reduce_run(name):
    if not re.fullmatch('[a-zA-Z0-9_-]+',name):raise ValueError('Label')
    report=json.loads((root/'evidence'/(name+'.json')).read_text())
    rows=report['requests_detail']
    n=len(rows)
    raw=(root/'logs'/(name+'-engine.log')).read_text(errors='replace').split('engine started:')[-1]
    matches=bench.PAT.findall(raw)
    hits=re.findall(r'decode expert cache hit rate: [\d.]+% \((\d+) hits / (\d+) lookups\)',raw)
    check(len(matches)==len(hits)>=n,'Missing measurements')
    check(report['usage_match'] and n==report['requests'] and n==report['cycles']*5,'Mismatched counts')
    check('LocalAI PLE split active' in raw,'Replica was inactive')
    counts=re.search(r'LocalAI PLE primary=(\d+) secondary=(\d+) retries=(\d+)',raw)
    check(counts,'Missing shutdown summary')
    groups=collections.defaultdict(list)
    cycles=collections.defaultdict(list)
    for r,obs,h in zip(rows,matches[-n:],hits[-n:]):
        p,k,new,pref,t,decode,_,accept,offer=obs
        check((int(p),int(k),int(t))==(r['prompt'],r['reused'],r['tokens']),r['case'])
        r.update(new=int(new),prefill_ms=int(pref),decode_ms=int(decode),accepted=int(accept),proposed=int(offer),
                 hits=int(h[0]),lookups=int(h[1]))
        cycles[r['cycle']].append(r)
        groups[r['case']].append(r)
    check(all([r['case'] for r in v]==['lookup','result','code','reason','lt'] for v in cycles.values()),'Sequence changed')
    out=dict(label=name,all=summarize(rows),case={k:summarize(v) for k,v in groups.items()},
             cycle=[summarize(v) for v in cycles.values()],including_client_intervals_tps=round(report['generated']/report['seconds'],3),
             slots=int(re.search(r'expert cache (\d+) slots',raw)[1]),
             ram_gib=float(re.search(r'resident RAM mode: ([\d.]+) GiB',raw)[1]) if 'resident RAM mode:' in raw else None,
             other_requests_before=len(matches)-n,process_reads_including_startup=dict(zip(('primary','secondary','retry'),map(int,counts.groups()))))
    for k in ('rss_mib','vram_mib','memory_mhz'):
        v=[x for r in rows for x in r[k]]
        out[k]=dict(first=v[0],last=v[-1],min=min(v),max=max(v),samples=len(v))
    (root/'evidence'/(name+'-summary.json')).write_text(json.dumps(out,indent=2)+'\n')
    print(name,out['all'])
if __name__=='__main__':
    for name in sys.argv[1:]:reduce_run(name)
