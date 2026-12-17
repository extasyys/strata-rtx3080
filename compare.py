"""Summarize complete bench.py runs. Warmup zero is always excluded."""
import argparse
import json
from pathlib import Path
import re
import statistics as st

ROOT = Path(__file__).resolve().parent / "logs"
TRACE = re.compile(r"strata decode timing: (\d+) windows, .*? ([\d.]+) ms/window = adapt wait ([\d.]+) .*? stage ([\d.]+)\).*?adapt join ([\d.]+)")

def read(label):
    folder = ROOT / label
    meta = json.loads((folder/"info.json").read_text())
    opts = meta["params"]
    if opts["sweep"]:
        raise ValueError(f"{label} is a parameter sweep")
    rows = [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines() if line.strip()]
    assert rows.pop(0)["index"] == 0
    assert [r["case"] for r in rows] == opts["cases"].split(",") * opts["repeat"], f"incomplete {label}"
    log = (folder/"engine.log").read_text(errors="replace")
    matches = TRACE.findall(log)[1:]
    if len(matches) != len(rows):
        raise ValueError(f"{label} needs STRATA_DECODE_TIMING=1")
    mode = "full" if "arena: cudaHostRegister PORTABLE ok" in log else "partial"
    slots = int(re.search(r"expert cache (\d+) slots",log)[1])
    if opts["fixed"] and (mode != opts["fixed"] or slots != 3773):
        raise ValueError(f"inconsistent cache control {label}")
    for r, trace in zip(rows,matches):
        w,ms,wait,stage,join=map(float,trace)
        r.update(windows=w,stage_ms=w*stage,sync_ms=w*(wait+join),win_ms=w*ms,mode=mode,slots=slots)
        assert r["usage"]["completion_tokens"] == r["generated"], f"token counter mismatch {label}"
    key = (meta["model"],opts["fixed"],opts["cases"],opts["tokens"],opts.get("effort","medium"),opts["repeat"],mode)
    return rows,key

def report(rows):
    def total(k): return sum(r[k] for r in rows)
    return dict(count=len(rows),tokens=total("generated"),decode_tps=round(1000*total("generated")/total("decode_ms"),2),
                wall_tps=round(1000*total("generated")/total("wall_ms"),2),seconds=round(total("wall_ms")/1000,3),
                decode_seconds=round(total("decode_ms")/1000,3),prefill_seconds=round(total("prefill_ms")/1000,3),
                median_request_tps=round(st.median(r["speed"] for r in rows),2),
                mean_window_ms=round(total("win_ms")/total("windows"),3),
                mean_stage_ms=round(total("stage_ms")/total("windows"),3),
                mean_sync_ms=round(total("sync_ms")/total("windows"),3),
                acceptance=round(100*total("accepted")/total("offered"),2),
                mode=rows[0]["mode"],cache_slots=sorted(set(r["slots"] for r in rows)),
                gpu_max_c=max(r["gpu"]["temp"] for r in rows))

def compare(stock,custom):
    runs={}; samples=[[],[]]; key=None
    for i,group in enumerate([stock,custom]):
        for label in group.split(","):
            rows,k=read(label)
            if key is not None and key != k: raise ValueError(f"different conditions {label}")
            key=k
            runs[label]=report(rows)
            samples[i].extend(rows)
    a,b=map(report,samples)
    if a["count"] != b["count"]: raise ValueError("unbalanced comparison")
    return dict(stock=a,sm86=b,decode_gain_percent=round(100*(b["decode_tps"]/a["decode_tps"]-1),2),
                wall_gain_percent=round(100*(b["wall_tps"]/a["wall_tps"]-1),2),runs=runs)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stock",help="comma-separated directory labels")
    p.add_argument("custom")
    a=p.parse_args()
    print(json.dumps(compare(a.stock,a.custom),indent=2))

