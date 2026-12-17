"""Summarize every scheduled observation and validate the pairs, one replicate per cold process."""
from pathlib import Path
import math, json, statistics as stats, random, argparse, csv
from collections import defaultdict, Counter
LOG=Path(__file__).parent/'logs'
def quant(values,q):
    a=sorted(values)
    if not a:return None
    h=(len(a)-1)*q
    i=int(h)
    return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(h-i)
def distribution(values):
    a=[v for v in values if v is not None]
    if not a:return {}
    return {k:round(v,5) for k,v in dict(n=len(a),minimum=min(a),median=stats.median(a),
        mean=stats.mean(a),maximum=max(a),variance=stats.variance(a) if len(a)>1 else 0,
        sd=stats.stdev(a) if len(a)>1 else 0,p95=quant(a,.95),p99=quant(a,.99)).items()}
def aggregate(a):
    s=lambda k:sum(d[k] for d in a)
    m=lambda k:stats.mean(x[k] for x in a if x[k] is not None) if any(x[k] is not None for x in a) else None
    c=[d['telemetry'] for d in a]
    total=lambda k:sum(x[k] for x in c) if all(x.get(k)!=None for x in c) else None
    gaps=[g for d in a for g in d['gaps']]
    samples=sum(d['wall_ms'] for d in a if 'gpu' in d['telemetry'])
    gpu=sum(d['wall_ms']*d['telemetry']['gpu'][1] for d in a if 'gpu' in d['telemetry'])/max(1,samples)
    return dict(generated=s('generated'),requests=len(a),decode=1000*s('generated')/max(1,s('decode_ms')),
        effective=1000*s('generated')/s('wall_ms'),answer_rate=1000*s('answer_tokens')/s('wall_ms'),
        wall_s=s('wall_ms')*.001,request_ms=m('wall_ms'),new=s('new'),reused=s('reused'),
        prefill=1000*s('new')/s('prefill_ms') if s('prefill_ms') else None,
        first_ms=m('first_ms'),first_text_ms=m('answer_ms'),stage=m('stage_ms'),sync=m('sync_ms'),
        p50=quant(gaps,.5),p95=quant(gaps,.95),p99=quant(gaps,.99),worst_gap=max(gaps,default=None),
        accepted_pct=100*s('accepted')/s('offered') if s('offered') else None,hit=m('hit'),
        expert_pcie=sum(x.get('expert_pcie') or 0 for x in a),gpu=gpu,
        hard_faults=total('hard_faults'),faults=total('faults'),cpu_s=total('cpu_s'),io_reads=total('proc_reads'),
        read_mib=total('proc_read_B')/2**20,rx_mib=total('rx_est_mib'),tx_mib=total('tx_est_mib'),
        peak_ram_mib=max((x['rss_mib'][2] for x in c if 'rss_mib' in x),default=None),
        min_free_mib=min((x['avail_mib'][0] for x in c if 'avail_mib' in x),default=None),
        peak_vram_mib=max((x['vram_mib'][2] for x in c if 'vram_mib' in x),default=None),
        peak_c=max((x['temp'][2] for x in c if 'temp' in x),default=None))
def contrast(base,arm):
    # Compare entire matched process pairs. Repeated tokens are not independent.
    out={}
    for metric in ('decode','effective','wall_s','first_ms','p99','prefill','stage'):
        rates=[100*(b[metric]/a[metric]-1) for a,b in zip(base,arm)
               if a[metric] and b[metric] is not None]
        if not rates:continue
        row=distribution(rates)
        if len(rates)>=4:
            rng=random.Random(3080)
            r=[sum(rng.choices(rates,k=len(rates)))/len(rates) for i in range(10000)]
            row.update(bootstrap_mean_95=[round(quant(r,k),4) for k in (.025,.975)])
        out[metric]=row
    return out

def report(label,allow_partial=False,save=True):
    plan=json.loads((LOG/(label+'-plan.json')).read_text())
    args=plan['args']
    arms=args['arms'].split(',')
    cases=args['cases'].split(',')
    runs=defaultdict(list)
    ids=defaultdict(list)
    raw=[]
    for name,arm in plan['plan']:
        f=LOG/name/'metrics.jsonl'
        if not f.exists() and allow_partial:continue
        rows=[json.loads(line) for line in f.read_text().splitlines() if line.strip()]
        if [x['case'] for x in rows]!=['warm']+cases:
            if allow_partial:continue
            raise ValueError(f'Incomplete {name}')
        a=rows[1:]
        if any(x['arm']!=arm or (x['target'] and x['prompt']!=x['target']) for x in a):
            raise ValueError(f'Unexpected prompt or arm {name}')
        runs[arm].append(a)
        ids[arm].append(name)
        raw.append(dict(label=name,arm=arm,**aggregate(a)))
    result={'plan':args,'processes':raw,'arms':{},'compare':{}}
    print('Arm | runs | median decode | effective | range decode | total s median | stage ms | first ms | p99 ms | hit % | draft % | hard faults sum')
    for arm,a in runs.items():
        stats_by_case={}
        for case in ['all',*cases]:
            grouped=[aggregate([d for d in x if case=='all' or d['case']==case]) for x in a]
            stats_by_case[case]={k:distribution([d[k] for d in grouped]) for k in grouped[0]}
        every=[x for r in a for x in r]
        result['arms'][arm]={'per_process':stats_by_case,'pooled':aggregate(every),
            'outcomes':{n:dict(Counter(str(x['ok']) for x in every if x['case']==n)) for n in cases},
            'finish':dict(Counter(x['finish'] for x in every)),
            'mode_slots':dict(Counter(f"{x['mode']}-{x['slots']}" for x in every))}
        row=stats_by_case['all']
        fmt=lambda k:f"{row[k].get('median',0):.2f}"
        print(arm,len(a),fmt('decode'),fmt('effective'),f"{row['decode']['minimum']:.2f}..{row['decode']['maximum']:.2f}",
              fmt('wall_s'),fmt('stage'),fmt('first_ms'),fmt('p99'),fmt('hit'),fmt('accepted_pct'),aggregate(every)['hard_faults'])
    base=runs.get(arms[0],[])
    for arm in arms[1:]:
        a=runs.get(arm,[])
        if not a or not base or len(base)!=len(a) or allow_partial:continue
        pairs=[(u,v) for ra,rb in zip(base,a) for u,v in zip(ra,rb)]
        if any(u['request_hash']!=v['request_hash'] or u['prompt']!=v['prompt'] for u,v in pairs):
            raise ValueError("Mismatched request")
        eq={k:sum(u[k]==v[k] for u,v in pairs) for k in ('answer_hash','raw_hash','generated','accepted','offered','slots','mode','reused')}
        eq['n']=len(pairs)
        cmp=contrast(list(map(aggregate,base)),list(map(aggregate,a)))
        result['compare'][arm]=dict(equality=eq,percent_change=cmp,
            paired_cases={n:contrast([aggregate([u]) for u,v in pairs if u['case']==n],[aggregate([v]) for u,v in pairs if u['case']==n]) for n in cases})
        print(arm,'vs',arms[0],'paired mean decode delta %',cmp['decode']['mean'],'effective',cmp['effective']['mean'],
              'raw matches',eq['raw_hash'],'/',eq['n'])
    if save and not allow_partial:
        folder=LOG.parent/'evidence'
        folder.mkdir(exist_ok=True)
        (folder/f'{label}.json').write_text(json.dumps(result,indent=1)+'\n')
        with (folder/f'{label}.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=raw[0]);w.writeheader();w.writerows(raw)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('label',nargs='+')
    p.add_argument('--live',action='store_true')
    a=p.parse_args()
    for s in a.label:report(s,a.live)

