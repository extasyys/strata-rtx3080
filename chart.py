"""Assemble a local, self-contained view of complete matched runs. Do not copy model outputs into the page."""
from pathlib import Path
import argparse,json,re
from examine import aggregate

here=Path(__file__).parent
evidence=here/'evidence'
logs=here/'logs'
cases={'all':'Whole sweep','daily-code':'Code','daily-reason':'Reasoning','daily-lt':'Lithuanian','lt-finish':'Lithuanian retry',
       'json':'1K · JSON','code':'8K · Code','reason':'16K · Reasoning','extract':'32K · Retrieval','turn':'32K · Follow-up',
       'report':'64K · Correction','long':'120K · Retrieval','tool':'Tool call','step2':'Tool result',
       'gen-code':'Code','gen-reason':'Reasoning','gen-lt':'Lithuanian','gen-short':'Short prompt'}
experiments=[
('dailyfixedp','Everyday · matched','Same 7.70 GiB expert memory budget, 3,773 effective slots and 0.30 PCIe share. GPU memory held at 9,361 MHz in the long-reply samples. Each engine handled 30 scored requests.'),
('finish','Automatic · new curve','Automatic memory selection. The Lithuanian question is the one that reached the earlier cap. Each request can generate 8,192 tokens here. Actual residency and cache size can vary.'),
('matrixp','1K–120K · matched','Matched cache and memory budgets. Six prompt lengths, a cached follow-up and two tool turns. Four pairs before a Windows restart and two after.'),
('daily','Automatic · earlier','Exploratory. The cache resized between launches and GPU settings may have changed. The 4,096-token cap let each request finish.'),
('steadyfull','Full RAM · capped','Exploratory. Each request stopped at 800 tokens. Almost all of the work was reasoning. The GPU profile was unrecorded in early runs.')]
keys='decode effective answer_rate wall_s generated first_ms p50 p95 p99 worst_gap hit accepted_pct hard_faults peak_vram_mib peak_ram_mib gpu stage sync'.split()
def build(label,title,note):
    report=json.loads((evidence/f'{label}.json').read_text())
    plan=json.loads((logs/f'{label}-plan.json').read_text())
    arms=plan['args']['arms'].split(',')
    if arms!=['vendor','release+split'] or report['plan']!=plan['args']:raise ValueError('Different plan')
    bycase={'all':[],**{k:[] for k in plan['args']['cases'].split(',')}}
    for j,(folder,arm) in enumerate(plan['plan']):
        p=logs/folder
        rows=[json.loads(line) for line in (p/'metrics.jsonl').read_text().splitlines()][1:]
        if [r['case'] for r in rows]!=list(bycase)[1:]:raise ValueError(folder)
        for k in bycase:
            take=rows if k=='all' else [r for r in rows if r['case']==k]
            t=aggregate(take)
            if k=='all':
                expected=report['processes'][j]
                if expected['label']!=folder or any(t[key]!=expected[key] for key in keys):raise ValueError('Unexpected process values')
            bycase[k].append(dict(pair=1+j//2,arm=arms.index(arm),slots=take[0]['slots'],mode=take[0]['mode'],
                 **{key:t[key] for key in keys}))
    return dict(name=title,note=note,label=label,cases=[dict(name=cases[k],rows=x) for k,x in bycase.items()])
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('labels',nargs='*',help='Optional paired reruns with fresh labels')
    cli.add_argument('--output',help='HTML filename within evidence')
    a=cli.parse_args()
    output=a.output or ('rerun.html' if a.labels else 'compare.html')
    if not re.fullmatch(r'[A-Za-z0-9_-]+\.html',output):cli.error('Use a simple HTML filename')
    data=[]
    for label in a.labels:
        if not re.fullmatch(r'[A-Za-z0-9_-]+',label):cli.error('Unexpected label')
        spec=json.loads((logs/f'{label}-plan.json').read_text())['args']
        data.append(build(label,label,f"{spec['blocks']} paired blocks. Memory mode {spec['mode']}. Output limit {spec['limit']:,} tokens. Actual residency and slots appear below."))
    if not a.labels:data=[build(*p) for p in experiments]
    if not data:raise ValueError('No experiments')
    template=(here/'chart.template.html').read_text(encoding='utf-8')
    if a.labels:template=template.replace('12–13 December 2026 · Single stream','Local repeat · Single stream')
    content=template.replace('/*RESULTS*/',json.dumps(data,ensure_ascii=True,allow_nan=False,separators=(',',':')).replace('<',r'\u003c'))
    session=None
    if not a.labels:
        session=json.loads((evidence/'managed100-summary.json').read_text())
        if len(session['cycle'])!=20 or sum(r['generated'] for r in session['cycle'])!=session['all']['generated']:
            raise ValueError('Session mismatch')
        if any(not (175<=r[k]<200) for r in session['cycle'] for k in ('pooled_request','pooled_decode')):
            raise ValueError('Check chart scale and conclusion')
    content=content.replace('/*SESSION*/',json.dumps(session,allow_nan=False,separators=(',',':')).replace('<',r'\u003c'))
    (evidence/output).write_text(content,encoding='utf-8')
    print('Compared',sum(len(q['cases'][0]['rows']) for q in data),'processes across',len(data),'experiments')
