"""Read local xperf tables, retain only the model's counters and aggregate event counts."""
import sys,json,re,subprocess
from pathlib import Path
import numpy as np
logs=Path(__file__).resolve().parents[1]/'logs'
etl=Path(sys.argv[1])
data=Path(sys.argv[2])/etl.stem
data.mkdir(exist_ok=True,parents=True)
def lines(action):
    out=data/(action.replace(" -","-")+".txt")
    if not out.exists():
        subprocess.run(["xperf.exe","-i",str(etl),"-o",str(out),"-a",*action.split()],check=True)
    return out.read_text(errors="replace").splitlines()

def stats(a):
    return [round(float(z),3) for z in [a.mean(),*np.percentile(a,[50,95,99]),max(a)]]
rows=[]
for line in lines("diskio -detail"):
    if "meter.exe" in line and "DiskRead" in line and "Qwen4-35B-A3B-UD-Q6_K_XL-00002" in line:
        x=line.split(",",15)
        rows.append([int(x[1]),int(x[2]),int(x[3]),int(x[4]),int(x[5],16),int(x[8]),int(x[9])])
r=np.array(rows)
faults=[s for s in lines('hardfault -file') if "meter.exe" in s]
cs=[s.split(",") for s in lines('cswitch -thread') if "meter.exe" in s]
events={}
for line in lines('tracestats -detail'):
    match=re.search(r'(\d+)\s+\d+\s+Microsoft-Windows-DxgKrnl/(\S+)',line)
    if match and any(k in match[2] for k in ('QueuePacket','DmaPacket','HwQueue','Preempt','VidMm','PageFault')):
        events[match[2]]=events.get(match[2],0)+int(match[1])
summary={'source':etl.name,'fields':['mean','p50','p95','p99','max'],'reads':len(rows),'bytes':int(r[:,4].sum()),
    "io_us":stats(r[:,2]),"service_us":stats(r[:,3]),"outstanding_at_issue":stats(r[:,5]),
    "model_hard_faults":sum(int(s.split(",")[0]) for s in faults if ".gguf" in s.lower()),
    "process_hard_faults":sum(int(s.split(",")[0]) for s in faults),
    "thread_ids":len(set(s[2].strip() for s in cs)),"per_thread_total_cpu_us":stats(np.array([int(s[0]) for s in cs])),
    "global_dxgkrnl":events}
print(json.dumps({k:v for k,v in summary.items() if k!="global_dxgkrnl"}))
(logs/(etl.stem+'-summary.json')).write_text(json.dumps(summary,indent=2))
