"""Exercise one managed Strata instance through the local Hermes gate with synthetic requests."""
from pathlib import Path
import argparse, json, threading, runpy, time, sys, re, hashlib
import psutil
import bench, lab, workloads, telemetry, launch

def cases(cycle):
    tag=f"R{cycle+201}"
    ident=f"TX-{400+cycle}"
    # A two-step synthetic interaction. No returned text or tool is executed.
    first=workloads.flow()
    first['messages'][0]['content']=first['messages'][0]['content'].replace('TX-418',ident)
    first.pop('name')
    yield 'lookup',first,ident
    follow=workloads.followup()
    follow['messages'][0]=first['messages'][0]
    follow['messages'][1]['tool_calls'][0]['function']['arguments']=json.dumps({'order_id':ident})
    follow['messages'][2]['content']=json.dumps({'status':'ready','packages':cycle+2})
    follow.pop('name')
    yield 'result',follow,cycle+2
    for name,q in [
        ('code',f'Test case {tag}. Write Python code for an LRU cache with capacity {cycle+3}. Use only the standard library. Explain complexity and include three short tests for updates and eviction.'),
        ('reason',f'Run {tag}. Two people sort {cycle+7} and {cycle+13} records an hour. They work together for {cycle+4} hours. How many records do they sort? Explain and check your answer. Include a plain integer in the answer.'),
        ('lt',f'Atvejis {tag}. Paaiškink lietuviškai, kaip patikrinti programos atsargines kopijas. Pateik konkretų pavyzdį ir {cycle%8+2} klaidas, kurių reikia vengti.')]:
        yield name,dict(messages=[dict(role='user',content=q)]),(2*cycle+20)*(cycle+4)

def check(name,m,val):
    s=m['content'].strip()
    if name=='lookup':
        t=m['tools']
        return m['finish']=='tool_calls' and len(t)==1 and t[0]['name']=='lookup_order' and json.loads(t[0]['arguments'])=={'order_id':val}
    if name=='result':
        text=s.strip('* \n\x60').removeprefix('json\n')
        return json.loads(text)=={'status':'ready','packages':val}
    if name=='reason':return re.search(r'\b'+str(val)+r'\b',s) is not None
    if name=='code':return 'def ' in s
    return bool(s)

def run(label,cycles,limit=4096):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',label) or not 1<=cycles<=32 or limit not in (4096,8192):raise ValueError('Invalid run')
    proc=[p for p in psutil.process_iter(['name','exe']) if p.info['name']=='strata.exe'
          and p.info['exe'] and Path(p.info['exe'])==launch.BIN]
    if len(proc)!=1:raise RuntimeError('Expected exactly one running local build')
    proc=proc[0]
    if launch.sha(launch.BIN)!=(bench.HERE/'bin/strata.sha256').read_text().strip().upper():raise RuntimeError('Build identity changed')
    log=launch.CONFIG.with_suffix('.engine.log')
    start=log.stat().st_size
    folder=bench.HERE/'logs'/label
    if (bench.HERE/'evidence'/f'{label}.json').exists():raise FileExistsError(label)
    folder.mkdir(exist_ok=False)
    gate=runpy.run_path(str(bench.HERE.parent/'ai-lab/model_gate.py'))
    if gate['UPSTREAM']!=(bench.HOST,8080):raise RuntimeError('Unknown gate target')
    rows=[]
    with gate['S']((bench.HOST,0),gate['H']) as httpd:
        th=threading.Thread(target=httpd.serve_forever,daemon=True)
        th.start()
        try:
            model=bench.request(httpd.server_port,'/v1/models')['data'][0]
            if model.get('context_length')!=131072 or model['id']!='qwen4-35b-a3b-gsq-rco-iq3_xxs':
                raise ValueError('Context or model changed')
            t0=time.perf_counter()
            for cycle in range(cycles):
                for name,payload,val in cases(cycle):
                    if not proc.is_running():raise RuntimeError('Test process exited')
                    body=dict(model=model['id'],temperature=0,seed=42,stream=True,stream_options={'include_usage':True},
                              max_tokens=limit,reasoning_effort='high',**payload)
                    rss_before=proc.memory_info().rss
                    first=telemetry.sample()
                    m=lab.stream(httpd.server_port,body)
                    last=telemetry.sample()
                    try:passed=check(name,m,val)
                    except (ValueError,TypeError,KeyError):passed=False
                    usage=m['usage'] or {}
                    row=dict(case=name,cycle=cycle,worst_gap_ms=max(m['gaps'],default=0),gap_count=len(m['gaps']),
                         ge_100ms=sum(x>=100 for x in m['gaps']),ge_250ms=sum(x>=250 for x in m['gaps']),
                         gap_p99_ms=lab.pct(m['gaps'],.99),**{k:m[k] for k in ('finish','wall_ms','first_ms','events','raw_hash')},
                         request_sha=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest(),
                         tokens=usage.get('completion_tokens',0),prompt=usage.get('prompt_tokens',0),
                         reused=(usage.get('prompt_tokens_details') or {}).get('cached_tokens',0),
                         answer_chars=len(m['content']),check=passed,rss_mib=[round(rss_before/2**20),round(proc.memory_info().rss/2**20)],
                         vram_mib=[first['vram_mib'],last['vram_mib']],memory_mhz=[first['memory_mhz'],last['memory_mhz']])
                    if name=='result':
                        try:row['raw_json']=json.loads(m['content'])=={'status':'ready','packages':val}
                        except (TypeError,ValueError):row['raw_json']=False
                    rows.append(row)
                    with (folder/'requests.jsonl').open('a') as f:print(json.dumps(row),file=f)
                    print(cycle,name,m['finish'],row['tokens'],round(m['wall_ms']/1000,3),'check',passed,flush=True)
            seconds=time.perf_counter()-t0
        finally:
            httpd.shutdown()
            th.join(timeout=3)
    with log.open('rb') as f:
        f.seek(start)
        tail=f.read().decode('utf-8','replace')
    counts=[int(q[4]) for q in bench.PAT.findall(tail)]
    out=dict(engine_sha=launch.sha(launch.BIN),limit=limit,cycles=cycles,requests=len(rows),seconds=round(seconds,3),
       generated=sum(r['tokens'] for r in rows),same_process=proc.is_running(),
       complete=sum(r['finish'] in ('stop','tool_calls') and r['tokens']>0 for r in rows),
       checks=sum(r['check'] for r in rows),usage_match=counts==[r['tokens'] for r in rows],
       faults=tail.count('failed data or I/O check'),requests_detail=rows)
    print({k:v for k,v in out.items() if k!='requests_detail'},flush=True)
    (bench.HERE/'evidence'/f'{label}.json').write_text(json.dumps(out,indent=2)+'\n')
    return out['complete']==out['requests']==out['checks'] and out['same_process'] and out['usage_match'] and not out['faults']

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('label')
    p.add_argument('--cycles',type=int,default=5)
    p.add_argument('--limit',type=int,choices=[4096,8192],default=4096)
    a=p.parse_args()
    sys.exit(0 if run(a.label,a.cycles,a.limit) else 2)
