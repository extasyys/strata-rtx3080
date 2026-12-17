"""Read-only process counters and device-wide NVML samples (Windows x64)."""
import ctypes as c
import time,threading,statistics
from ctypes import wintypes as w
import psutil
nv=c.WinDLL("nvml.dll")
class Memory(c.Structure):
    _fields_=[("total",c.c_uint64),("free",c.c_uint64),("used",c.c_uint64)]
class Util(c.Structure):
    _fields_=[("gpu",c.c_uint),("mem",c.c_uint)]
dev=c.c_void_p()
assert nv.nvmlInit_v2()==0 and nv.nvmlDeviceGetHandleByIndex_v2(0,c.byref(dev))==0
nt=c.WinDLL('ntdll.dll')
def hardfaults(pid):
    # SystemProcessInformation, Windows 11 x64. Reject an unrecognized layout.
    if c.sizeof(c.c_void_p)!=8: return None
    size=c.c_ulong(0)
    buf=c.create_string_buffer(8<<20)
    if nt.NtQuerySystemInformation(5,buf,c.sizeof(buf),c.byref(size))!=0:return None
    off=0
    while off+88 < size.value:
        if c.c_uint64.from_buffer(buf,off+80).value==pid:
            return c.c_uint32.from_buffer(buf,off+16).value
        skip=c.c_uint32.from_buffer(buf,off).value
        if not skip: break
        off+=skip
    return None

def sample():
    m=Memory(); u=Util(); tx=c.c_uint(); rx=c.c_uint(); clk=c.c_uint(); temp=c.c_uint()
    if nv.nvmlDeviceGetMemoryInfo(dev,c.byref(m)) or nv.nvmlDeviceGetUtilizationRates(dev,c.byref(u)):
        raise RuntimeError("NVML metrics unavailable")
    tx_ok=not nv.nvmlDeviceGetPcieThroughput(dev,0,c.byref(tx))
    rx_ok=not nv.nvmlDeviceGetPcieThroughput(dev,1,c.byref(rx))
    nv.nvmlDeviceGetClockInfo(dev,1,c.byref(clk))
    nv.nvmlDeviceGetTemperature(dev,0,c.byref(temp))
    memclk=c.c_uint()
    pstate=c.c_uint()
    limit=c.c_uint()
    memory_mhz=None if nv.nvmlDeviceGetClockInfo(dev,2,c.byref(memclk)) else memclk.value
    p_state=None if nv.nvmlDeviceGetPerformanceState(dev,c.byref(pstate)) else pstate.value
    limit_w=None if nv.nvmlDeviceGetPowerManagementLimit(dev,c.byref(limit)) else limit.value/1000
    flags=c.c_uint64()
    power=c.c_uint()
    board=None
    if not nv.nvmlDeviceGetPowerUsage(dev,c.byref(power)):board=round(power.value/1000.,3)
    reason=None
    if not nv.nvmlDeviceGetCurrentClocksEventReasons(dev,c.byref(flags)):reason=flags.value
    return dict(t=time.perf_counter(),vram_mib=m.used/2**20,gpu=u.gpu,mem_busy=u.mem,
                board_w=board,clock_flags=reason,memory_mhz=memory_mhz,pstate=p_state,limit_w=limit_w,
                tx_kbs=tx.value if tx_ok else None,rx_kbs=rx.value if rx_ok else None,
                clock=clk.value,temp=temp.value)

def engine(p):
    for proc in psutil.Process(p.pid).children(recursive=True):
        if proc.name().lower() in {"strata.exe","meter.exe","v4.exe","unmodified-sm86.exe","candidate.exe","release.exe"}:
            return proc
    raise RuntimeError("engine child not identified")

class Monitor:
    def __init__(self,p):
        self.proc=engine(p)
        self.samples=[]
        self.halt=threading.Event()
        self.thread=threading.Thread(target=self.worker,daemon=True)
    def worker(self):
        while not self.halt.is_set():
            x=sample()
            x["rss_mib"]=round(self.proc.memory_info().rss/2**20,2)
            x["avail_mib"]=round(psutil.virtual_memory().available/2**20,2)
            self.samples.append(x)
            self.halt.wait(.052)
    def counters(self):
        p=self.proc
        u=p.io_counters()
        h=hardfaults(p.pid)
        return dict(proc_read_B=u.read_bytes,proc_writes_B=u.write_bytes,proc_reads=u.read_count,
                    faults=p.memory_info().num_page_faults,hard_faults=h,ctx=sum(p.num_ctx_switches()),
                    cpu_s=sum(p.cpu_times()[:2]))
    def start(self):
        self.begin=self.counters()
        self.thread.start()
    def finish(self):
        self.halt.set(); self.thread.join()
        finish=self.counters()
        s=self.samples
        result={k:round(v-self.begin[k],4) if v is not None and self.begin[k] is not None else None for k,v in finish.items()}
        for k in ("vram_mib","rss_mib","temp","gpu","avail_mib","clock","mem_busy"):
            nums=[x[k] for x in s]
            if nums: result[k]=[round(min(nums),2),round(statistics.mean(nums),2),round(max(nums),2)]
        for field in ("tx","rx"):
            k=field+"_kbs"
            if len(s)>1 and all(x[k] is not None for x in s):
                result[field+"_est_mib"]=round(sum((x[k]+y[k])*.5*(y["t"]-x["t"])/1024 for x,y in zip(s,s[1:])),2)
        return result

