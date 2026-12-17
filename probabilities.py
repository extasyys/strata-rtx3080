"""A matched top-5 numerical comparison through the production API. No unsupported raw-logit path."""
from pathlib import Path
import math, json, statistics, sys
from types import SimpleNamespace
import bench,lab
def capture(a,port,p,folder,cfg):
    items=[]
    for name in ['answer','haiku','code']:
        request=dict(model=cfg["model_name"],messages=bench.cases(name),temperature=0,seed=42,stream=False,
           max_tokens=384,reasoning_effort='high',logprobs=True,top_logprobs=5)
        ans=bench.request(port,'/v1/chat/completions',request)
        data=ans['choices'][0]['logprobs']
        rows=[]
        for field in ('reasoning_content','content'):
            for r in data.get(field) or []:
                rows.append(dict(field=field,token=r['bytes'],logprob=r['logprob'],
                                 top=[(x['bytes'],x['logprob']) for x in r['top_logprobs']]))
        if not rows:raise RuntimeError('No returned log probabilities for '+name)
        items.append(dict(name=name,rows=rows))
        print(a.label,name,len(rows),flush=True)
    (folder/'lp.json').write_text(json.dumps(items))
def run(name):
    for arm in ['release+split+exact','vendor+exact']:
        exe,flags,mirror=lab.arm(arm)
        label=name+'_'+arm.replace('+','-')
        a=SimpleNamespace(label=label,arm=arm,cases='answer,haiku,code',repeat=1,sweep=None,profile=False,
            env=[f'{k}={v}' for k,v in flags.items()],tokens=384,effort='high',fixed='partial',exe=exe,mirror=mirror)
        if not (lab.LOGS/label/'lp.json').exists():bench.run(a,capture)
    def read(arm):
        return json.loads((lab.LOGS/(name+'_'+arm)/'lp.json').read_text())
    left=read('vendor-exact');right=read('release-split-exact')
    out={}
    for l,r in zip(left,right):
        x,y=l['rows'],r['rows']
        if l['name']!=r['name']:raise ValueError('Different inputs')
        diff=[]; selected=[]; identical=0; shared=0
        for a,b in zip(x,y):
            if a['field']!=b['field'] or a['token']!=b['token']:break
            shared+=1
            if a['top']==b['top']:identical+=1
            selected.append(abs(a['logprob']-b['logprob']))
            if [i[0] for i in a['top']]==[i[0] for i in b['top']]:
                diff.extend(abs(i[1]-j[1]) for i,j in zip(a['top'],b['top']))
        if not selected or not diff or not all(math.isfinite(z) for z in diff+selected):
            raise ValueError('No aligned finite scores')
        out[l['name']]=dict(lengths=[len(x),len(y)],matched_prefix=shared,identical_top_lists=identical,
          selected_max_abs=max(selected),aligned_top_values=len(diff),top_max_abs=max(diff),top_mean_abs=statistics.mean(diff))
    print(json.dumps(out,indent=2))
    (bench.HERE/'evidence'/f'{name}.json').write_text(json.dumps(out,indent=2)+'\n')
    return all(v['matched_prefix']==v['lengths'][0]==v['lengths'][1]==v['identical_top_lists'] and
               v['selected_max_abs']==v['top_max_abs']==0 for v in out.values())
if __name__=='__main__':sys.exit(0 if run(sys.argv[1]) else 2)
