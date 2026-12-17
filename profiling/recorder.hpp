#pragma once
#include "flight.hpp"
#include <cstdio>
#include <vector>
#include <mutex>
#include <algorithm>
#include <utility>
#include <unordered_map>
#include <string>
#include <cstring>
#include <cupti.h>
#include <psapi.h>
#pragma comment(lib, "cupti.lib")
#pragma comment(lib, "psapi.lib")
namespace meter {
struct Activity {uint64_t begin,end,bytes; unsigned kind;};
inline std::vector<Activity> gpu;
inline std::mutex mu;
inline size_t dropped=0;
struct Cost { uint64_t count=0,total=0,longest=0; };
inline std::unordered_map<std::string,Cost> costs;
inline void CUPTIAPI allocate(uint8_t** buf,size_t* n,size_t* max) {
    *n=8u<<20; *max=0; *buf=(uint8_t*)_aligned_malloc(*n,16);
}
inline void CUPTIAPI finish(CUcontext ctx,uint32_t stream,uint8_t* buf,size_t /*sz*/,size_t n) {
    CUpti_Activity* a=nullptr;
    std::lock_guard<std::mutex> lock(mu);
    while (cuptiActivityGetNextRecord(buf,n,&a)==CUPTI_SUCCESS) {
        if(a->kind==CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL || a->kind==CUPTI_ACTIVITY_KIND_KERNEL){
            auto* k=(CUpti_ActivityKernel10*)a;
            const bool waits = k->name && std::strstr(k->name,"wait_flag_ge");
            gpu.push_back({k->start,k->end,0,waits ? 2u : 1u});
            if(k->name && k->start && k->end>=k->start){
                auto& z=costs[k->name];
                ++z.count;
                const uint64_t dt=k->end-k->start;
                z.total+=dt;
                z.longest=std::max(z.longest,dt);
            }
        } else if(a->kind==CUPTI_ACTIVITY_KIND_MEMCPY){
            auto* m=(CUpti_ActivityMemcpy6*)a;
            gpu.push_back({m->start,m->end,m->bytes,10u+(unsigned)m->copyKind});
        }
    }
    size_t lost=0;
    if (cuptiActivityGetNumDroppedRecords(ctx,stream,&lost)==CUPTI_SUCCESS) dropped+=lost;
    _aligned_free(buf);
}
inline bool cu(CUptiResult rc) {
    if(rc==CUPTI_SUCCESS)return true;
    const char* txt=nullptr;cuptiGetResultString(rc,&txt);
    fprintf(stderr,"METER CUPTI %d %s\n",(int)rc,txt?txt:"unknown");
    return false;
}
struct Record {
    Window last;
    std::vector<Window> rows;
    std::vector<std::pair<double,double>> ms;
    std::vector<uint64_t> clocks;
    PROCESS_MEMORY_COUNTERS_EX before{};
    IO_COUNTERS io{};
    FILETIME create{},exit{},kernel{},user{};
    unsigned long long cycles=0;
    bool trace=false;
    int seq;
    static uint64_t ticks(FILETIME x){return (uint64_t(x.dwHighDateTime)<<32)|x.dwLowDateTime;}
    explicit Record(Window init):last(init){
        static int request=0;
        seq=++request;
        rows.reserve(4096); ms.reserve(4096); clocks.reserve(4096);
        const char* which=getenv("LOCALAI_CUPTI");
        if(which && atoi(which)==seq){
            gpu.reserve(900000);
            trace=cu(cuptiActivityRegisterCallbacks(allocate,finish)) && cu(cuptiActivityEnable(CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL));
            if(trace)cu(cuptiActivityEnable(CUPTI_ACTIVITY_KIND_MEMCPY));
        }
        GetProcessMemoryInfo(GetCurrentProcess(),(PROCESS_MEMORY_COUNTERS*)&before,sizeof(before));
        GetProcessIoCounters(GetCurrentProcess(),&io);
        GetThreadTimes(GetCurrentThread(),&create,&exit,&kernel,&user);
        QueryThreadCycleTime(GetCurrentThread(),&cycles);
        nvtxRangePushA("LocalAI.decode");
    }
    void row(Window w,double verify,double draft) {
        LARGE_INTEGER q; QueryPerformanceCounter(&q);
        clocks.push_back(q.QuadPart);
        rows.push_back({w.host-last.host,w.pool-last.pool,w.wait-last.wait,
            w.hit-last.hit,w.miss-last.miss,w.pci-last.pci,w.nr-last.nr,w.nb-last.nb,w.nu-last.nu,w.nl-last.nl,
            w.ns-last.ns,w.nq-last.nq,w.ng-last.ng,w.nc-last.nc,w.nf-last.nf,w.ni-last.ni,w.count-last.count});
        ms.push_back({verify,draft});
        last=w;
    }
    ~Record(){
        nvtxRangePop();
        PROCESS_MEMORY_COUNTERS_EX end{}; IO_COUNTERS endio{};
        FILETIME cc{},ee{},kk{},uu{};
        unsigned long long ccpu=0;
        QueryThreadCycleTime(GetCurrentThread(),&ccpu);
        GetThreadTimes(GetCurrentThread(),&cc,&ee,&kk,&uu);
        GetProcessMemoryInfo(GetCurrentProcess(),(PROCESS_MEMORY_COUNTERS*)&end,sizeof(end));
        GetProcessIoCounters(GetCurrentProcess(),&endio);
        fprintf(stderr,"METER req=%d win=%zu faults=%lu ws=%llu ws_end=%llu readB=%llu reads=%llu writerB=%llu hostcpu_us=%llu hostcycles=%llu\n",seq,rows.size(),
            end.PageFaultCount-before.PageFaultCount,(uint64_t)before.WorkingSetSize,(uint64_t)end.WorkingSetSize,
            endio.ReadTransferCount-io.ReadTransferCount,endio.ReadOperationCount-io.ReadOperationCount,endio.WriteTransferCount-io.WriteTransferCount,
            (ticks(kk)+ticks(uu)-ticks(kernel)-ticks(user))/10,ccpu-cycles);
        if(trace){
            cu(cuptiActivityDisable(CUPTI_ACTIVITY_KIND_CONCURRENT_KERNEL));cu(cuptiActivityDisable(CUPTI_ACTIVITY_KIND_MEMCPY));
            cu(cuptiActivityFlushAll(1));
            std::lock_guard<std::mutex> lock(mu);
            if(const char* dest=getenv("LOCALAI_KERNELS")) if(FILE* f=fopen(dest,"w")){
                fprintf(f,"count\ttotal_ns\tmax_ns\tname\n");
                for(auto& c:costs) fprintf(f,"%llu\t%llu\t%llu\t%s\n",c.second.count,c.second.total,c.second.longest,c.first.c_str());
                fclose(f);
            }
            std::sort(gpu.begin(),gpu.end(),[](auto& a,auto& b){return a.begin<b.begin;});
            uint64_t lo=0,hi=0,busy=0,maxgap=0,htod=0,dtoh=0,copy=0,kernels=0;
            uint64_t no_wait_hi=0,no_wait=0,wait_hi=0,wait=0;
            for(auto& a:gpu)if(a.begin && a.end>=a.begin){
                if(!lo)lo=hi=a.begin;
                uint64_t& prev=a.kind==2?wait_hi:no_wait_hi;
                uint64_t& covered=a.kind==2?wait:no_wait;
                if(a.end>prev)covered+=a.end-std::max(prev,a.begin);
                prev=std::max(prev,a.end);
                if(a.kind==11)htod+=a.bytes;
                if(a.kind==12)dtoh+=a.bytes;
                if(a.kind>2)copy+=a.end-a.begin;else ++kernels;
                if(a.begin>hi)maxgap=std::max(maxgap,a.begin-hi);
                if(a.end>hi)busy+=a.end-std::max(hi,a.begin);
                hi=std::max(hi,a.end);
            }
            fprintf(stderr,"METER GPU req=%d count=%zu kernels=%llu dropped=%zu span_us=%llu busy_us=%llu maxgap_us=%llu h2d=%llu d2h=%llu copy_us=%llu\n",seq,gpu.size(),kernels,dropped,(hi-lo)/1000,busy/1000,maxgap/1000,htod,dtoh,copy/1000);
            fprintf(stderr,"METER GPU wait_union_us=%llu overlap_other_us=%llu wait_only_us=%llu other_union_us=%llu\n",
                wait/1000,(wait+no_wait-busy)/1000,(busy-no_wait)/1000,no_wait/1000);
        }
        const char* path=getenv("LOCALAI_WINDOWS");
        if(path)if(FILE* f=fopen(path,"a")){
            if(seq==1)fprintf(f,"req,idx,qpc,verify_ms,draft_ms,host_ms,pool_ms,gpureach_ms,hit,miss,pcie,ple_reads,ple_bytes,ple_us,late_1ms,submit_us,queue_us,launch_us,collect_us,gather_us,issue_us,graphs\n");
            for(size_t i=0;i<rows.size();++i){
                auto& w=rows[i];
                fprintf(f,"%d,%zu,%llu,%.4f,%.4f,%.4f,%.4f,%.4f,%lld,%lld,%lld,%llu,%llu,%llu,%llu,%llu,%llu,%.2f,%.2f,%.2f,%.2f,%d\n",
                    seq,i,clocks[i],ms[i].first,ms[i].second,w.host,w.pool,w.wait,w.hit,w.miss,w.pci,w.nr,w.nb,w.nu,w.nl,w.ns,w.nq,w.ng,w.nc,w.nf,w.ni,w.count);
            }
            fclose(f);
        }
    }
};
}

