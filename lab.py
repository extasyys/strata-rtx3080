"""Balanced blocks run serially against fresh independent Strata servers. No VM or external actions."""
import argparse, hashlib, json, os, random, re, statistics, sys, time
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace
import bench
from telemetry import Monitor
from launch import EXPERIMENTS as FLAGS
from workloads import get_tokenizer

ROOT=Path(__file__).resolve().parent
LOGS=ROOT/'logs'
BLD=Path(os.environ["LOCALAPPDATA"])/'LocalAI-Build/sm86'
CASES=LOGS/'corpus.json'
GROUPS={
   "worker":["LOCALAI_WORKER"],"cvec":["LOCALAI_CVEC"],
   "smt":["LOCALAI_PLE_SMT"],"submit":["LOCALAI_PLE_SHORT"],
   "rotate":["STRATA_EXCHANGE_ROTATE","LOCALAI_BOUNDED_ROTATE"],
   "moe":["LOCALAI_MOE_86"],"plan":["LOCALAI_PLAN_86","STRATA_FUSE_WAIT"]
}
def pct(data,q):
    if not data:return None
    s=sorted(data)
    pos=(len(s)-1)*q
    i=int(pos)
    return round(s[i]+(s[min(len(s)-1,i+1)]-s[i])*(pos-i),4)

def stream(port,body):
    c=HTTPConnection(bench.HOST,port,timeout=420)
    t0=time.perf_counter()
    first_text=None; chunks=[]; tools={}; finish=None; usage=None; done=False
    try:
        c.request("POST","/v1/chat/completions",json.dumps(body).encode(),{"Content-Type":"application/json"})
        r=c.getresponse()
        if r.status!=200:raise RuntimeError(f"status {r.status} {r.read()[:300]}")
        for line in r:
            if not line.startswith(b'data:'):continue
            now=(time.perf_counter()-t0)*1000
            raw=line[5:].strip()
            if raw==b'[DONE]':done=True;break
            record=json.loads(raw)
            if record.get('usage'):usage=record['usage']
            if 'error' in record:raise RuntimeError(str(record)[:240])
            for choice in record.get('choices',[]):
                d=choice.get('delta',{})
                if choice.get("finish_reason"):finish=choice["finish_reason"]
                ans=d.get('content') or ''
                think=d.get('reasoning_content') or d.get('reasoning') or ''
                if (ans or d.get("tool_calls")) and first_text is None:first_text=now
                if ans or think or d.get("tool_calls"):chunks.append([round(now,4),ans,think])
                for tool in d.get("tool_calls",[]):
                    k=tool.get("index",0)
                    dest=tools.setdefault(k,dict(name="",arguments=""))
                    for field in ("name","arguments"):
                        dest[field]+=(tool.get('function') or {}).get(field) or ""
        wall=1000*(time.perf_counter()-t0)
    finally:c.close()
    assert done and chunks, 'incomplete stream'
    content=''.join(z[1] for z in chunks)
    reasoning=''.join(z[2] for z in chunks)
    durations=[round(b[0]-a[0],4) for a,b in zip(chunks,chunks[1:])]
    return dict(wall_ms=round(wall,3),first_ms=chunks[0][0],answer_ms=first_text,
                gaps=durations,events=len(chunks),content=content,tools=list(tools.values()),finish=finish,usage=usage,
                answer_hash=hashlib.sha256(content.encode()).hexdigest(),
                raw_hash=hashlib.sha256((content+'\0'+reasoning+json.dumps(tools,sort_keys=True)).encode()).hexdigest())

def correct(name,msg):
    s=msg["content"].strip().strip("*\x60 \n").strip()
    if s.startswith("json\n"):s=s[5:]
    try:
        if name=="json":return json.loads(s)=={"service":"Tide","total":10}
        if name=="reason":return s=="32"
        if name in ("long","extract"):return s=="ORCHID"
        if name=="report":return s=="637"
        if name=="turn":return s=="651"
        if name=="step2":return json.loads(s)=={"status":"ready","packages":4}
        if name=="tool":
            x=msg["tools"]
            return len(x)==1 and x[0]['name']=='lookup_order' and json.loads(x[0]['arguments'])=={"order_id":"TX-418"}
        if name=="code":
            # Never eval generated code. Only recognize an AST for a known solution.
            import ast
            src=s.removeprefix('python\n')
            shape=ast.dump(ast.parse(src))
            simple="def dedup(xs):\n return list(dict.fromkeys(xs))"
            return "canonical" if shape==ast.dump(ast.parse(simple)) else "review"
        if name=="warm":return s=="703"
    except (ValueError,TypeError,KeyError,SyntaxError):return False
    return None

def measure(a,port,p,folder,cfg):
    items=json.loads(CASES.read_text(encoding="utf-8"))
    byname={x["name"]:x for x in items}
    byname["warm"]={"name":"warm","messages":bench.cases("answer")}
    for label in ("lt","short","reason","code"):
        byname['gen-'+label]={"name":"gen-"+label,"messages":bench.cases(label)}
    for label,question in {
        'daily-code':"Implement a short Python function that merges a list of overlapping half-open integer intervals, ignores empty intervals, and preserves gaps. Include three tests and explain the time complexity.",
        'daily-reason':"A system handles 1600 jobs a day. 20% need a second check. A worker handles 80 first checks per day or 40 second checks per day. How many workers are required to complete every job in one day if the workers can switch between tasks? Explain the calculation and test whether 27 would suffice.",
        'daily-lt':"Paaiškink lietuviškai, kaip praktiškai patikrinti, ar atsarginė kopija veikia. Pateik trumpą nuoseklų planą, pavyzdį ir tris dažnas klaidas.",
    }.items():
        byname[label]={"name":label,"messages":[{"role":"user","content":question}]}
    if 'lt-finish' in a.cases.split(','):
        from soak import cases as managed_cases
        payload=next(msg for kind,msg,_ in managed_cases(4) if kind=='lt')
        check_body=dict(model=cfg["model_name"],temperature=0,seed=42,stream=True,stream_options={'include_usage':True},
                        max_tokens=4096,reasoning_effort='high',**payload)
        expected="b3b6209c15fdeb307dc0e1825ff1a9e45c34d7249e07d00bf8ebd624b445b445"
        if hashlib.sha256(json.dumps(check_body,sort_keys=True).encode()).hexdigest()!=expected:
            raise ValueError('Different capped request')
        byname['lt-finish']=dict(name='lt-finish',**payload)
    logfile=folder/"engine.log"
    initial=logfile.read_text(errors="replace")
    slots=int(re.search(r'expert cache (\d+) slots',initial)[1])
    mode="full" if "arena: cudaHostRegister PORTABLE ok" in initial else "partial"
    if a.fixed and mode!=a.fixed:raise RuntimeError(f'wrong mode {mode}')
    tok=get_tokenizer()
    for i,name in enumerate(["warm"]+a.cases.split(",")):
        item=dict(byname[name])
        item.pop('name'); target=item.pop('target',None)
        body=dict(model=cfg["model_name"],temperature=0,seed=42,stream=True,
                  stream_options={"include_usage":True},reasoning_effort="high",max_tokens=128 if not i else a.tokens,**item)
        digest=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
        prev=logfile.stat().st_size
        mon=Monitor(p)
        mon.start()
        try: rec=stream(port,body)
        finally: counters=mon.finish()
        for _ in range(100):
            with logfile.open("rb") as f:
                f.seek(prev)
                part=f.read().decode("utf-8","replace")
            match=bench.PAT.search(part)
            if match:break
            time.sleep(.025)
        if not match:raise ValueError("No decode metrics")
        rec.update(dict(zip(bench.COLUMNS,[float(x) if "." in x else int(x) for x in match.groups()])))
        hit=re.search(r"expert cache hit rate: ([\d.]+)%",part)
        sync=re.search(r"adapt wait ([\d.]+).*?stage ([\d.]+)\).*?adapt join ([\d.]+)",part)
        gpu=re.search(r'(\d+) more read by the GPU over PCIe',part)
        rec.update(index=i,case=name,request_hash=digest,target=target,mode=mode,slots=slots,arm=a.arm,telemetry=counters,
                   hit=float(hit[1]) if hit else None,expert_pcie=int(gpu[1]) if gpu else None,
                   sync_ms=round(float(sync[1])+float(sync[3]),4) if sync else None,
                   stage_ms=float(sync[2]) if sync else None,ok=correct(name,rec),
                   answer_tokens=len(tok.encode(rec["content"])),ts=time.time())
        for q in (50,95,99):rec[f"p{q}"]=pct(rec["gaps"],q/100)
        with (folder/"metrics.jsonl").open("a",encoding="utf8") as f:print(json.dumps(rec,ensure_ascii=True),file=f)
        with (folder/'samples.jsonl').open('a') as f:print(json.dumps(dict(idx=i,values=mon.samples)),file=f)
        print(a.label,name,rec["prompt"],rec["generated"],rec["speed"],rec["first_ms"],rec["finish"],rec["ok"],rec['stage_ms'],slots,flush=True)
        if target and target!=rec["prompt"]:raise RuntimeError(f"length {name} wanted {target}, got {rec['prompt']}")
        if rec["usage"] and rec["usage"]["completion_tokens"]!=rec["generated"]:print("usage discrepancy",rec['usage'],flush=True)

def arm(name):
    parts=name.split("+")
    cfg={}
    for opt in parts:
        if opt in GROUPS:cfg.update({k:FLAGS[k] for k in GROUPS[opt]})
        elif opt=="all":cfg.update(FLAGS)
        elif opt=="awake":
            cfg.update(STRATA_SSD_KEEPALIVE="4",STRATA_SSD_KEEPALIVE_WINDOW="1")
        elif opt=="split":
            from mirror import check
            cfg.update(check())
        elif opt=="predict":cfg.update(STRATA_LOOKAHEAD_STATS="1")
        elif opt=="iqfuse":cfg.update(STRATA_IQ512_FUSED_MAX="4")
        elif opt=="prefetch":cfg.update(STRATA_IQ_PREFETCH="512")
        elif opt=="gather":cfg.update(STRATA_IQ_GATHER="1")
        elif opt=="priority":cfg.update(STRATA_GRAPH_PRIO="1")
        elif opt=="fusewait":cfg.update(STRATA_FUSE_WAIT="2")
        elif opt=="exact":cfg.update(STRATA_DETERMINISTIC="1",STRATA_ADAPT_FETCH="0",STRATA_ADAPT_LAG="0")
        elif opt=="release":pass
        elif opt in ("base","vendor","E","plain","primary","routes"):pass
        else: raise ValueError(f"Unknown experiment {opt}")
    exe=None if "vendor" in parts else str(BLD/"v4.exe")
    if "split" in parts or "primary" in parts:exe=str(Path(os.environ["LOCALAPPDATA"])/'LocalAI-Build/sm86/candidate.exe')
    if "release" in parts:exe=str(Path(os.environ["LOCALAPPDATA"])/'LocalAI-Build/sm86/release.exe')
    if "plain" in parts:exe=str(Path(os.environ["LOCALAPPDATA"])/'LocalAI-Build/sm86/unmodified-sm86.exe')
    return exe,cfg,'E' in parts

def run(label,name,mode,cases,limit,extra=()):
    exe,flags,mirror=arm(name)
    flags['STRATA_DECODE_TIMING']="1"
    for pair in extra:
        k,v=pair.split('=',1);flags[k]=v
    opts=SimpleNamespace(label=label,arm=name,cases=cases,repeat=1,sweep=None,profile=False,env=[f"{k}={v}" for k,v in flags.items()],
       tokens=limit,effort='high',fixed=None if mode=='auto' else mode,exe=exe,mirror=mirror)
    bench.run(opts,measure)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("label")
    ap.add_argument("--arms",default="vendor,release+split")
    ap.add_argument("--mode",choices=("full","partial","auto"),default="full")
    ap.add_argument("--cases",default="json,code,reason,extract,turn,report,long,tool,step2")
    ap.add_argument("--limit",type=int,default=1536)
    ap.add_argument("--blocks",type=int,default=1)
    ap.add_argument("--shuffle",type=int,default=98003080)
    ap.add_argument("--extra",action="append",default=[])
    a=ap.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",a.label) or a.blocks<1 or a.limit<1:
        raise ValueError("Invalid run label, block count or token limit")
    rng=random.Random(a.shuffle)
    order=a.arms.split(",")
    plan=[]
    for block in range(a.blocks):
        if block%2==0:rng.shuffle(order)
        else:order.reverse()
        for x in order:plan.append((f'{a.label}_{block:02d}_{x.replace("+","-")}',x))
    planfile=LOGS/(a.label+'-plan.json')
    spec=json.dumps(dict(plan=plan,args=vars(a)),indent=2)
    if planfile.exists() and planfile.read_text()!=spec:raise ValueError("plan changed, use a new name")
    planfile.write_text(spec)
    for label,x in plan:
        file=LOGS/label/'metrics.jsonl'
        if file.exists() and len(file.read_text().splitlines())==len(a.cases.split(","))+1:continue
        if file.parent.is_dir():
            saved=LOGS/(label+'-interrupted-'+str(time.time_ns()))
            file.parent.rename(saved)
            print("Kept partial logs at",saved,flush=True)
        run(label,x,a.mode,a.cases,a.limit,a.extra)

