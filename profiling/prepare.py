"""Produce a narrow diagnostic delta on top of the local sources."""
from pathlib import Path
import difflib,sys
src=Path(sys.argv[1])
here=Path(__file__).parent
out=[]
def edit(name,fn,header="flight.hpp"):
    path="engine/src/"+name
    before=(src/path).read_text(encoding="utf-8")
    assert '"flight.hpp"' not in before and '"recorder.hpp"' not in before
    after=fn(before).replace("#include <chrono>",'#include <chrono>\n#include "'+header+'"',1)
    out.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),"a/"+path,"b/"+path))
def ple(s):
    s=s.replace("double issued_us = 0;","double issued_us = 0, queued_us = 0;")
    s=s.replace("m.queue.push_back(std::move(j));","{ j.queued_us = now_us(); m.queue.push_back(std::move(j)); }")
    s=s.replace("stats.submit_us += now_us() - j.issued_us;","""const auto sent=now_us();
                stats.submit_us += sent - j.issued_us;
                meter::submit += (uint64_t)(sent-j.issued_us);
                if (j.queued_us) meter::queued += (uint64_t)(j.issued_us-j.queued_us);""")
    s=s.replace("record_latency(now_us() - j.issued_us);","""const auto dur=now_us()-j.issued_us;
        record_latency(dur);
        meter::reads++; meter::us+=(uint64_t)dur; meter::bytes+=c.bytes; if(dur>=1000)meter::late++;""")
    for marker,what in [('PleReader::collect(', 'collect'),('PleReader::issue(', 'issue')]:
        i=s.index('{',s.index(marker))+1
        s=s[:i]+f'\n    meter::Span localSpan(meter::{what},"PLE.{what}");'+s[i:]
    return s
def verify(s):
    s=s.replace("launch_o.emplace(run_exec, cs_, device_, threaded_launch,", """const auto hgl_ts=meter::now();
        launch_o.emplace(run_exec, cs_, device_, threaded_launch,""")
    s=s.replace("const cudaError_t le = launch_o->status();","""const cudaError_t le = launch_o->status();
        meter::graph += meter::micros(hgl_ts); meter::ngraph++;""")
    s=s.replace("const cudaError_t le = cudaGraphLaunch(run_exec, cs_);","""const auto met_gpu_ts=meter::now();
        const cudaError_t le = cudaGraphLaunch(run_exec, cs_);
        meter::graph+=meter::micros(met_gpu_ts); meter::ngraph++;""")
    return s.replace("ms_host += ms_since(tp);","meter::gather += 1000.0*ms_since(tp); ms_host += ms_since(tp);")
def generate(s):
    s=s.replace("const DecSnap ds0 = dec_snap();","""const DecSnap ds0 = dec_snap();
            auto sample_meter = [&] {
                const auto x=dec_snap();
                return meter::snap(x.host,x.pool,x.wait,x.hits,x.misses,x.pcie);
            };
            meter::Record flight(sample_meter());""")
    s=s.replace("dt_run += msd(tw0, tw1);","flight.row(sample_meter(),msd(tw0,tw1),msd(tw2,tw3));\n                    dt_run += msd(tw0, tw1);")
    return s
edit("ngram/ple_reader.cpp",ple)
edit("core/verify.cpp",verify)
edit("program/generate.cpp",generate,"recorder.hpp")
(here/"diagnostic.patch").write_text("".join(out),encoding="utf-8",newline="\n")

