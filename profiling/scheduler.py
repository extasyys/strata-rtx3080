"""Correlate raw ETW context switches and readied threads with QPC at the end of each decode window."""
from pathlib import Path
import collections, csv, json, os, re, subprocess, sys
import numpy as np
root=Path(__file__).resolve().parents[1]
bld=Path(os.environ['LOCALAPPDATA'])/'LocalAI-Build/sm86'
tag=sys.argv[1]
meter=sys.argv[2]
work=bld/tag
table=(work/'cswitch-thread.txt').read_text(errors='replace')
busy=sorted([(int(t),int(pid),int(tid)) for t,pid,tid in re.findall(r'(\d+),\s*meter.exe\s*\((\d+)\),\s*(\d+)',table)],reverse=True)
if len(busy)<8 or len({p for t,p,i in busy})!=1:raise ValueError('Expected one meter process')
# The eight continuously active CPU threads are identified by their CPU time, without guessing names.
hot=[str(i) for t,p,i in busy if t>1_000_000]
if not hot:raise ValueError('No continuous threads')
dest=work/'edges.csv'
meta=list(map(int,subprocess.check_output([str(bld/'local-scheduler.exe'),str(root/'logs'/f'{tag}.etl'),str(dest),str(busy[0][1]),*hot]).decode().split()))
freq,lo,hi,cs,ready,bad,dx,dxpid,lost=meta
print('frequency / range / CS / ready / bad / Dx / attributed headers / lost',meta)
stat=(work/'tracestats-detail.txt').read_text(errors='replace')
for k,count in (('CSwitch',cs),('ReadyThread',ready)):
    expect=int(re.search(r'(\d+)\s+\d+\s+Thread: '+k,stat)[1])
    if count!=expect:raise RuntimeError(f'{k} count mismatch {count} vs {expect}')
def us(t):return t*1_000_000/freq
def stats(v):
    if not v:return {'n':0}
    out=dict(zip(('min','p50','p95','p99','max'),[round(float(x),3) for x in np.percentile(v,(0,50,95,99,100))]))
    return dict(n=len(v),mean=round(float(np.mean(v)),3),**out)
edges=collections.defaultdict(list)
with dest.open() as f:
    for t,i,cpu,kind,state in csv.reader(f):edges[i].append((int(t),kind,int(state),int(cpu)))
intervals=[]
wake=[]
unmatched=0
preempts=[]
wait_only=[]
threads=[]
woken={}
for i in hot:
    out=None
    seen=None
    active=collections.Counter()
    details=[]
    for t,kind,state,cpu in sorted(edges[i],key=lambda q:q[0]):
        if kind=='o':
            out=(t,state)
            seen=None
        if kind=='w' and out and seen is None:
            seen=t
        if kind=='i':
            active[cpu]+=1
            if out:
                start,why=out
                if why==1:
                    intervals.append((start,t))
                    preempts.append(us(t-start))
                elif seen is not None and start<=seen<=t:
                    intervals.append((seen,t))
                    wake.append(us(t-seen))
                    details.append((start,seen,t))
                    wait_only.append(us(seen-start))
                else:unmatched+=1
                seen=None
                out=None
    if set(active)=={0}:
        woken[i]=details
    threads.append(dict(xperf_cpu_us=next(t for t,p,tid in busy if str(tid)==i),cpus=dict(active)))
windows=[]
last=None
with (root/'logs'/meter/'windows.csv').open() as f:
    for q in csv.DictReader(f):
        end=int(q['qpc'])
        if last and last['req']==q['req'] and int(last['qpc'])>=lo and end<=hi:
            windows.append((int(last['qpc']),end,q))
        last=q
if not windows:raise ValueError('No overlapping raw QPC windows. Check the ETL time base.')
# Wall-time union across all hot threads, without multiplying simultaneous waits.
merged=[]
for a,b in sorted(intervals):
    if merged and merged[-1][1]>=a:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
    else:merged.append((a,b))
delay=[]
stage=[]
tot=[]
k=0
for a,b,w in windows:
    while k<len(merged) and merged[k][1]<=a:k+=1
    j=k
    value=0
    while j<len(merged) and merged[j][0]<b:
        u,v=merged[j]
        value+=max(0,min(v,b)-max(u,a))
        j+=1
    delay.append(us(value))
    tot.append(us(b-a))
    stage.append(float(w['host_ms'])*1000)
# For this machine the engine logs that the host is pinned to 0.
exceptions=[]
hostlog=(root/'logs'/meter/'engine.log').read_text(errors='replace')
if len(woken)==1 and 'the host thread on 0 ' in hostlog:
    host=next(iter(woken.values()))
    for a,b,w in windows:
        if float(w['host_ms'])<1:continue
        waits=[dict(switch_out_offset_us=round(us(u-a),2),blocked_us=round(us(v-u),2),
                    runnable_us=round(us(z-v),2),off_cpu_us=round(us(z-u),2))
               for u,v,z in host if a<=u<=v<=z<=b]
        exceptions.append(dict(request=int(w['req']),window=int(w['idx']),stage_us=float(w['host_ms'])*1000,
                 collect_us=float(w['collect_us']),reads=int(w['ple_reads']),reads_ge_1ms=int(w['late_1ms']),
                 waits=waits))
result=dict(trace=tag,slow_windows=exceptions,frequency=freq,trace_switch_span_s=round((hi-lo)/freq,4),
            total_switches=cs,total_ready=ready,events_lost=lost,dxgkrnl=dx,dxgkrnl_with_process_header=dxpid,
            threads=threads,ready_to_run_us=stats(wake),preempted_ready_us=stats(preempts),
            switch_out_to_ready_us=stats(wait_only),unmatched_switches=unmatched,
            windows=len(delay),window_us=stats(tot),measured_s=round(sum(tot)/1e6,4),
            ready_union_us_per_window=stats(delay),ready_union_percent=round(100*sum(delay)/sum(tot),4),
            preparation_us=stats(stage),windows_stage_ge_1ms=sum(x>=1000 for x in stage),
            windows_ready_ge_1ms=sum(x>=1000 for x in delay),
            both_ge_1ms=sum(x>=1000 and y>=1000 for x,y in zip(delay,stage)))
print(json.dumps({k:v for k,v in result.items() if k!='threads'},indent=2))
(root/'evidence'/f'{tag}-scheduler.json').write_text(json.dumps(result,indent=2)+'\n')
