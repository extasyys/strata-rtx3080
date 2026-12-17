"""Count and join DxgKrnl events only when ownership and packet identifiers agree."""
from pathlib import Path
import collections, json, os, re, subprocess, sys
import numpy as np
root=Path(__file__).resolve().parents[1]
bld=Path(os.environ['LOCALAPPDATA'])/'LocalAI-Build/sm86'
tag=sys.argv[1]
xp=bld/tag
pids=set(re.findall(r'meter.exe\s*\((\d+)\)',(xp/'cswitch-thread.txt').read_text(errors='replace')))
if len(pids)!=1:raise ValueError('Expected one metered engine')
raw=subprocess.check_output([str(bld/'local-wddm.exe'),str(root/'logs'/f'{tag}.etl'),next(iter(pids))])
events=[tuple(map(int,s.split())) for s in raw.splitlines()]
freq=events.pop()[0]
events.sort()
count=collections.Counter(e[1] for e in events)
meter_header=collections.Counter(e[1] for e in events if e[2])
process={a for _,k,_,a,b,*_ in events if k in (471,491) and b}
devices={a for _,k,_,a,b,c,*_ in events if k in (27,29) and (b or c in process)}
contexts={a:c for _,k,_,a,b,c,*_ in events if k in (30,32) and b in devices}
# On this machine the provider also emits rundown entries with a null HW handle.
# Keep the parent handle for lookup and omit the null child only.
null_hw=sum(1 for _,k,_,a,b,*_ in events if k==424 and b in contexts and not a)
hw={a:b for _,k,_,a,b,*_ in events if k==424 and b in contexts and a}
if any(not a for _,k,_,a,*_ in events if k in (178,180,244,245)):raise ValueError('Unidentified queue handle')
if 0 in contexts or 0 in hw or 0 in devices:raise ValueError('Unexpected zero identifier')
# The DxgKrnl packet hContext on this HAGS trace resolves to the parent
# from event 424. Include both queue identities, even for an empty child slot.
parents={c:b for _,k,_,a,b,c,*_ in events if k==424 and b in contexts and c}
target=set(contexts)|set(hw)|set(parents)
if not target or any(a not in target for _,k,h,a,*_ in events if h and k==178):
    raise ValueError('Missing ownership for one or more process submissions')
def us(diff):return diff*1e6/freq
def stats(v):
    if not v:return dict(n=0)
    return dict(n=len(v),mean=round(float(np.mean(v)),3),
        **{k:round(float(q),3) for k,q in zip(('min','p50','p95','p99','max'),np.percentile(v,(0,50,95,99,100)))})
counts=collections.Counter()
pending={}
started={}
results=collections.defaultdict(list)
perkind=collections.defaultdict(list)
active=[]
fences=collections.defaultdict(list)
fence_events={450:collections.defaultdict(list),451:collections.defaultdict(list)}
for t,k,h,a,b,c,x,y,z in events:
    if k not in (175,176,178,180,244,245,450,451):continue
    if a not in target:continue
    counts[f'owned_{k}']+=1
    if h:counts[f'owned_and_same_process_header_{k}']+=1
    key=(a,b,c)
    if k in (178,244,245):
        if not c:counts['no_packet_id']+=1;continue
        if key in pending:counts['overwritten_packet']+=1
        pending[key]=(t,k,x)
        if k==178 and y:fences[(a,y)].append(t)
    elif k==180:
        match=pending.pop(key,None)
        if match is None:counts['no_start_for_stop']+=1;continue
        old,kind,ptype=match
        if kind==178 and ptype!=x:counts['packet_type_conflict']+=1;continue
        counts['flag_preempted']+=bool(y)
        counts['flag_timeout']+=bool(z)
        results[kind].append(us(t-old))
        if kind==178:
            perkind[x].append(us(t-old))
            active.append((old,t))
    elif k==175:
        if key in started:counts['duplicate_dma']+=1
        started[key]=t
    elif k==176 and key in started:
        results['dma'].append(us(t-started.pop(key)))
    elif k in (450,451) and b:
        fence_events[k][a,b].append(t)
        if k==450:counts['nonzero_status']+=bool(c)
unique=lambda z:{key:v[0] for key,v in z.items() if len(v)==1}
f0=unique(fence_events[450]);f1=unique(fence_events[451])
pairs=[(t,f1[key]) for key,t in f0.items() if key in f1 and t<=f1[key]]
starts=unique(fences)
delays=[us(f0[k]-s) for k,s in starts.items() if k in f0 and f0[k]>=s]
merged=[]
for a,b in sorted(active):
    if merged and merged[-1][1]>=a:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
    else:merged.append((a,b))
dur=sum(us(b-a) for a,b in merged)
result=dict(trace=tag,frequency=freq,counts=dict(count),header_pid_counts=dict(meter_header),
    null_hw_child_rundowns=null_hw,device_count=len(devices),context_count=len(contexts),hwqueue_count=len(hw),parent_queue_count=len(parents),
    active_handles_by_identity={k:len({a for _,kind,_,a,*_ in events if kind==178 and a in ids})
        for k,ids in [('context',contexts),('queue',hw),('parent',parents)]},owned=dict(counts),
    pending_without_stop=len(pending),queue_start_to_stop_us={str(k):stats(v) for k,v in results.items()},
    normal_packet_elapsed_us_by_type={str(k):stats(v) for k,v in perkind.items()},
    normal_packet_union_s=round(dur/1e6,5),unique_fence_450_to_451_us=stats([us(b-a) for a,b in pairs]),
    queue_to_450_same_handle_and_fence_us=stats(delays))
if len(sys.argv)>2:
    import csv
    sched=json.loads((root/'evidence'/f'{tag}-scheduler.json').read_text())
    if sched['frequency']!=freq:raise ValueError('Different time base')
    prior=None
    windows={}
    with (root/'logs'/sys.argv[2]/'windows.csv').open() as f:
        for q in csv.DictReader(f):
            if prior and prior['req']==q['req']:
                windows[int(q['req']),int(q['idx'])]=(int(prior['qpc']),int(q['qpc']),float(q['host_ms']))
            prior=q
    def covered(a,b):
        if not (events[0][0]<=a<b<=events[-1][0]):raise ValueError('Times outside the trace')
        v=sum(max(0,min(b,y)-max(a,x)) for x,y in merged if y>a and x<b)
        return dict(total_us=round(us(b-a),2),with_packet_us=round(us(v),2),without_packet_us=round(us(b-a-v),2))
    slow=[]
    for q in sched['slow_windows']:
        a,b,stage=windows[q['request'],q['window']]
        if abs(stage*1000-q['stage_us'])>0.1:raise ValueError('Window mismatch')
        waits=[]
        for w in q['waits']:
            if w['off_cpu_us']<500:continue
            u=a+round(w['switch_out_offset_us']*freq/1e6)
            v=u+round(w['blocked_us']*freq/1e6)
            z=u+round(w['off_cpu_us']*freq/1e6)
            waits.append(dict(blocked=covered(u,v) if v>u else None,runnable=covered(v,z) if z>v else None))
        slow.append(dict(request=q['request'],window=q['window'],whole=covered(a,b),host_waits_ge_500us=waits))
    result['slow_windows']=slow
print(json.dumps(result,indent=2))
(root/'evidence'/f'{tag}-wddm.json').write_text(json.dumps(result,indent=2)+'\n')
