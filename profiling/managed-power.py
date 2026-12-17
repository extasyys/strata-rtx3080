"""Sample the long smoke request or reconstruct the summary from an existing raw log."""
from pathlib import Path
import argparse, json, sys, time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import power

def capture(smoke_log):
    import telemetry
    def status():
        return smoke_log.read_text(encoding="utf-8",errors="replace") if smoke_log.is_file() else ""
    if smoke_log.exists():
        raise FileExistsError("Use a new smoke log for each recording")
    start=time.monotonic()
    while "Synthetic tool only" not in status():
        if time.monotonic()-start>170:raise RuntimeError("Smoke missing")
        time.sleep(.15)
    s=[]
    begin=time.perf_counter()
    while "Long input" not in status():
        if time.perf_counter()-begin>=85:raise RuntimeError("Long input incomplete")
        s.append(telemetry.sample())
        time.sleep(.12)
    return s

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("label",help="New local log name without extension")
    p.add_argument("--replay",action="store_true")
    a=p.parse_args()
    if not a.label.replace("-","").replace("_","").isalnum():p.error("Invalid label")
    raw=power.LOG/(a.label+".json")
    dest=power.ROOT/"evidence"/raw.name
    if a.replay:
        s=json.loads(raw.read_text())
    else:
        if raw.exists() or dest.exists():raise FileExistsError("Choose a new label")
        s=capture(power.LOG/(a.label+".log"))
        if s:
            with raw.open("x") as f:json.dump(s,f)
    if not s:raise RuntimeError("No samples")
    out={"duration_s":s[-1]["t"]-s[0]["t"],"total_n":len(s),"all":power.summary(s)}
    print(out)
    if a.replay and dest.exists():
        if json.loads(dest.read_text())!=json.loads(json.dumps(out)):raise RuntimeError("Replayed summary differs")
    else:
        with dest.open("x") as f:f.write(json.dumps(out,indent=2)+"\n")
