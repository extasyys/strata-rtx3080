"""Local-only Strata A/B. The server and engine logs are private to each run."""
import argparse, datetime, hashlib, json, os, re, socket, subprocess, sys, time
from pathlib import Path
from http.client import HTTPConnection

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ["LOCALAPPDATA"]) / "Strata"
TERM = ROOT / "terminal/current"
BASE = ROOT / "launch/qwen4-gsq-rco-uncensored-128k.json"
LIB = ROOT / "components/shapes/q4_lite/engine/0.1.77-windows-x86_64-cuda-cuda13"
CASES = TERM / "bench/prompts/standard-v1/requests"
HOST = "127.0.0.1"
PAT = re.compile(r"strata serve: prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms .*?, (\d+) generated in (\d+) ms \(([\d.]+) tok/s\), drafts accepted (\d+) of (\d+)")
COLUMNS = ["prompt", "reused", "new", "prefill_ms", "generated", "decode_ms", "speed", "accepted", "offered"]
EXTRA = {
    "answer": "Atsakyk tik vienu skaičiumi. Kiek yra 37 * 19?",
    "haiku": "List exactly three Lithuanian names of trees in one line and separate them with commas. No explanation.",
    "lt": "Paaiškink, kaip duomenų bazėje veikia indeksas, pateik praktinį pavyzdį su nedidele prekių lentele ir aptark dvi optimizavimo strategijas.",
    "code": "Implement a streaming UTF-8 CSV reader in Python without third-party modules. Support delimiters, quoted newlines and a file-like input. Include tests and explain memory use.",
    "reason": "A robot can walk east and north on a 12 by 12 grid. Two squares (2,3) and (5,7) are blocked. Give a complete combinatorial derivation for paths from (0,0) to (12,12) without visiting those squares, and check with a small program.",
}
def cases(name):
    if name in EXTRA:
        return [{"role":"user", "content":EXTRA[name]}]
    if name == "48k":
        rows = [cases("16k-"+str(i))[0]["content"] for i in (1,2,3)]
        return [{"role":"user","content":"Analyze the following three inputs together.\n" + "\n".join(rows)}]
    if name == "tool":
        return json.loads((CASES/"sanity-T1.json").read_text(encoding="utf-8"))["messages"]
    title, _, rep = name.partition("-")
    case = "short" if title == "short" else "prompt-"+title
    return json.loads((CASES / f"performance-{case}-r{rep or 1}.json").read_text(encoding="utf-8"))["messages"]

def request(port,path,body=None,timeout=240):
    c = HTTPConnection(HOST,port,timeout=timeout)
    try:
        c.request("POST" if body else "GET",path,json.dumps(body).encode() if body else None,{"Content-Type":"application/json"})
        r = c.getresponse()
        data = r.read()
        if r.status != 200: raise RuntimeError(f"status {r.status} {data[:300]}")
        return json.loads(data)
    finally:
        c.close()

def telemetry():
    data = subprocess.check_output(["nvidia-smi","--query-gpu=memory.used,temperature.gpu,clocks.current.sm,power.draw,utilization.gpu","--format=csv,noheader,nounits"],text=True).splitlines()[0]
    return dict(zip(["vram","temp","sm_mhz","power","gpu"],map(float,data.split(","))))

def run(a, workload=None):
    folder = HERE / "logs" / a.label
    folder.mkdir(parents=True,exist_ok=False)
    cfg = json.loads(BASE.read_text(encoding="utf-8-sig"))
    config,log = folder/"launch.json",folder/"engine.log"
    with socket.socket() as sock:
        sock.bind((HOST,0))
        port=sock.getsockname()[1]
    cfg.update(log=str(log),host=HOST,port=port,open_browser=False)
    if "routes" in getattr(a,"arm","").split("+"):
        for key in ("args","args_written","user_args"):
            cfg[key].extend(["--dump-routing",str(folder/"routes.bin")])
    if getattr(a,'mirror',False):
        import mirror
        mirror.check()
        for key in ("args", "args_written", "args_derived"):
            arr=cfg[key]
            i=arr.index("--ple-gguf")+1
            if Path(arr[i])!=mirror.PRIMARY:raise ValueError("Unexpected primary")
            arr[i]=str(mirror.SECONDARY)
    if a.fixed:
        # Compare identical CPU/GPU assignments. The automatic sizes and PCIe
        # controller otherwise change between launches and can affect rounding.
        for key in ("args", "args_written", "args_derived"):
            arr=cfg[key]
            arr[arr.index("--expert-cache")+1]="3300"
        flags=["--pcie-frac","0.30"]
        if "exact" in getattr(a,"arm","").split("+"):
            flags.extend(["--adapt-every","0"])
        if a.fixed=="partial":
            flags.extend(["--resident-budget-gib","7.70","--conversation-cache-min-free-mib","7168"])
        for key in ("args","args_written","user_args"):
            cfg[key].extend(flags)
    if a.exe:
        cfg.update(exe=str(Path(a.exe).resolve(strict=True)),lib_dirs=[str(LIB)])
    env = dict(os.environ, PYTHONNOUSERSITE="1",PYTHONUTF8="1",PYTHONUNBUFFERED="1")
    env.pop("PYTHONHOME",None)
    env.pop("PYTHONPATH",None)
    env["PATH"]=str(LIB)+os.pathsep+env["PATH"]
    if a.profile:
        env.update(STRATA_VERIFY_PROFILE="1",STRATA_DECODE_TIMING="1")
    env.update(dict(pair.split("=",1) for pair in a.env))
    if a.fixed=="partial":
        env["STRATA_RESIDENT_HEADROOM_GIB"]="7"
    config.write_text(json.dumps(cfg,indent=2),encoding="utf-8")
    cmd = [str(TERM/"python/python.exe"),"-m","serve.server","--engine","strata","--config",str(config),"--host",HOST,"--port",str(port)]
    gpu=telemetry()
    if gpu['vram']>2200: raise RuntimeError(f"GPU already busy {gpu}")
    print(a.label,port,gpu,flush=True)
    t0=time.perf_counter()
    with (folder/"server.log").open("wb") as out:
        p = subprocess.Popen(cmd,cwd=TERM,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            while time.perf_counter()-t0<180:
                if p.poll() is not None: raise RuntimeError(f"server exited with {p.returncode}")
                try:
                    models=request(port,"/v1/models",timeout=3)["data"]
                    if models and models[0]["id"]==cfg["model_name"]:break
                except (OSError,RuntimeError): pass
                time.sleep(.25)
            else: raise TimeoutError("Strata readiness")
            print("ready", round(time.perf_counter()-t0,1),models[0]['id'],flush=True)
            binary=Path(a.exe) if a.exe else LIB/"strata.exe"
            with binary.open("rb") as f:
                digest=hashlib.file_digest(f,'sha256').hexdigest()
            meta=dict(params=vars(a),timestamp=datetime.datetime.now().astimezone().isoformat(),server_pid=p.pid,gpu_start=gpu,model=cfg["model_name"],engine_sha256=digest)
            (folder/"info.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
            if workload is not None:
                return workload(a,port,p,folder,cfg)
            schedule=[("reason",64,None)] + [(s,a.tokens,None) for _ in range(a.repeat) for s in a.cases.split(",")]
            if a.sweep:
                schedule=[schedule[0]] + [(s,a.tokens,json.loads(x)) for i in range(a.repeat) for s in a.cases.split(",") for x in (a.sweep if i%2==0 else a.sweep[::-1])]
            for i,(name,limit,tune) in enumerate(schedule):
                if i==1 and a.wpr:
                    logs = HERE / "logs"
                    (logs/"capture-go.txt").write_text(str(time.time()))
                    for _ in range(90):
                        if (logs/"capture-running.txt").exists() and (logs/"capture-running.txt").read_text().strip()==a.wpr: break
                        time.sleep(.1)
                    print("WPR workload",time.time(),flush=True)
                prev=log.stat().st_size if log.exists() else 0
                body=dict(model=cfg["model_name"],messages=cases(name),temperature=0,seed=42,stream=False,max_tokens=limit,reasoning_effort=a.effort)
                if name=="tool":
                    case=json.loads((CASES/"sanity-T1.json").read_text(encoding="utf-8"))
                    body.update(tools=case["tools"],tool_choice=case["tool_choice"])
                if tune:body["strata_tune"]=tune
                t=time.perf_counter()
                resp=request(port,"/v1/chat/completions",body)
                wall=round(1000*(time.perf_counter()-t),2)
                for _ in range(50):
                    with log.open("rb") as f:
                        f.seek(prev)
                        sample=f.read().decode("utf-8","replace")
                    m=PAT.search(sample)
                    if m:break
                    time.sleep(.04)
                if not m: raise ValueError(f"missing engine statistics for {name}")
                choice=resp["choices"][0]
                msg=choice["message"]
                data=json.dumps([msg.get(k) for k in ("content","reasoning_content","tool_calls")],sort_keys=True)
                row=dict(zip(COLUMNS,[float(x) if "." in x else int(x) for x in m.groups()]))
                row.update(case=name,index=i,tune=tune,wall_ms=wall,finish=choice["finish_reason"],sha=hashlib.sha256(data.encode()).hexdigest(),usage=resp["usage"],gpu=telemetry())
                if name in ("answer","haiku","tool"):
                    row["answer"]=msg.get("content")
                    row["tools"]=msg.get("tool_calls")
                hit=re.search(r"expert cache hit rate: ([\d.]+)%",sample)
                if hit:row["hit"]=float(hit[1])
                with (folder/"results.jsonl").open("a",encoding="utf-8") as file:print(json.dumps(row),file=file)
                print(i,name,tune,row["prompt"],row["generated"],row["speed"],row["prefill_ms"],wall,row.get('hit'),row["sha"][:10],row["gpu"]["temp"],flush=True)
        finally:
            if p.poll() is None:p.terminate()
            p.wait(timeout=20)
            time.sleep(2)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("label")
    ap.add_argument("--cases",default="short,code,lt,4k,16k")
    ap.add_argument("--tokens",type=int,default=384)
    ap.add_argument("--effort",choices=("low","medium","high"),default="medium")
    ap.add_argument("--repeat",type=int,default=1)
    ap.add_argument("--exe")
    ap.add_argument("--fixed",choices=["full","partial"])
    ap.add_argument("--profile",action="store_true")
    ap.add_argument("--wpr")
    ap.add_argument("--mirror",action="store_true")
    ap.add_argument("--env",action="append",default=[])
    ap.add_argument("--sweep",action="append")
    run(ap.parse_args())
