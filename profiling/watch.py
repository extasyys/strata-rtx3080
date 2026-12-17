"""Read-only, low-frequency samples for a subset of a long managed test. Stop with its process."""
from pathlib import Path
import collections,json,os,re,sys,time
import psutil
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import power

def record(p):
    import telemetry
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    procs=[a for a in psutil.process_iter(['exe','name']) if a.info['name']=='strata.exe'
           and a.info['exe'] and Path(a.info['exe'])==root/'bin/strata.exe']
    if len(procs)!=1:raise RuntimeError('Expected managed engine')
    proc=procs[0]
    req=p.parent/'requests.jsonl'
    if not req.exists():raise RuntimeError('No requests to monitor')
    t0=time.monotonic()
    with p.open('x') as out:
        while proc.is_running() and time.monotonic()-t0<3600:
            try:
                record=telemetry.sample()
                record.update(completed=len(req.read_bytes().splitlines()),
                    rss_mib=round(proc.memory_info().rss/2**20,2),
                    avail_mib=round(psutil.virtual_memory().available/2**20,2),
                    disk={k:[d.read_count,d.read_bytes,d.read_time] for k,d in psutil.disk_io_counters(perdisk=True).items()
                        if k in ('PhysicalDrive1','PhysicalDrive2')})
                print(json.dumps(record),file=out,flush=True)
            except psutil.NoSuchProcess:break
            time.sleep(1)

def summarize(p):
    s=[json.loads(r) for r in p.read_text().splitlines()]
    if not s:raise RuntimeError('No samples')
    t=s[-1]['t']-s[0]['t']
    out=dict(duration_s=round(t,3),completed_range=[s[0]['completed'],s[-1]['completed']],all=power.summary(s))
    # Last samples can outlive the final request. Retain them in "all" and separate unloading.
    report=root/'evidence'/(p.parent.name+'.json')
    if report.exists():
        n=json.loads(report.read_text())['requests']
        serving=[q for q in s if q['completed']<n]
        out['before_final_completion']=power.summary(serving)
        out['at_or_after_completion_n']=len(s)-len(serving)
    for k in ('rss_mib','avail_mib','vram_mib'):
        v=[x[k] for x in s]
        out[k]=dict(first=v[0],last=v[-1],min=min(v),max=max(v))
    out['whole_device_read_change']={}
    for k in s[0]['disk']:
        old=s[0]['disk'][k]
        new=s[-1]['disk'][k]
        out['whole_device_read_change'][k]=dict(zip(('count','bytes','reported_read_time_counter'),(b-a for a,b in zip(old,new))))
    print(json.dumps(out))
    return out
if __name__=="__main__":
    label=sys.argv[1]
    if not re.fullmatch('[a-zA-Z0-9_-]+',label):raise ValueError('Label')
    p=root/'logs'/label/'watch.jsonl'
    if '--replay' not in sys.argv and '--live' not in sys.argv:record(p)
    v=summarize(p)
    if '--live' not in sys.argv:
        (root/'evidence'/(label+'-watch.json')).write_text(json.dumps(v,indent=2)+'\n')
