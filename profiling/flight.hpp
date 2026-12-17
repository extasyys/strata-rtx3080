#pragma once
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <chrono>
#include <atomic>
#include <cstdlib>
#include <nvtx3/nvToolsExt.h>
namespace meter {
using Steady = std::chrono::steady_clock;
inline auto now(){return Steady::now();}
inline double micros(Steady::time_point t){return std::chrono::duration<double,std::micro>(now()-t).count();}
inline std::atomic<unsigned long long> reads{}, bytes{}, us{}, late{}, submit{}, queued{};
inline thread_local double graph=0, collect=0, gather=0, issue=0;
inline thread_local int ngraph=0;
struct Span {
    Steady::time_point start;
    double& sum;
    explicit Span(double& dst, const char* name): start(now()),sum(dst) {nvtxRangePushA(name);}
    ~Span(){sum+=micros(start);nvtxRangePop();}
};
struct Window {
    double host, pool, wait;
    long long hit, miss, pci;
    unsigned long long nr,nb,nu,nl,ns,nq;
    double ng, nc, nf, ni;
    int count;
};
inline Window snap(double h, double p, double w, long long hit, long long miss, long long pc) {
    return {h,p,w,hit,miss,pc,reads.load(),bytes.load(),us.load(),late.load(),submit.load(),queued.load(),
            graph,collect,gather,issue,ngraph};
}
}

