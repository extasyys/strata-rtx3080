// Read the existing WPR trace offline. Only save scheduling edges for the specified meter threads.
// The prefixes are the documented CSwitch and ReadyThread layouts, full event counts checked against xperf.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <unordered_set>
#include <algorithm>
#pragma comment(lib,"advapi32.lib")

static const GUID threadProvider={0x3d6fa8d1,0xfe05,0x11d0,{0x9d,0xda,0x00,0xc0,0x4f,0xd7,0xba,0x7c}};
static const GUID dxProvider={0x802ec45a,0x1e99,0x4b83,{0x99,0x20,0x87,0xc9,0x82,0x77,0xba,0x9d}};
static std::unordered_set<DWORD> need;
static DWORD target;
static unsigned long long cs,ready,bad,dx,dxpid;
static LONGLONG lo=MAXLONGLONG, hi=0;
static FILE* out;
static void WINAPI consume(PEVENT_RECORD e){
    const auto& h=e->EventHeader;
    const auto time=h.TimeStamp.QuadPart;
    if (IsEqualGUID(h.ProviderId,dxProvider)){
        ++dx;
        if(h.ProcessId==target)++dxpid;
        return;
    }
    if(!IsEqualGUID(h.ProviderId,threadProvider))return;
    const auto op=h.EventDescriptor.Opcode;
    if(op!=36 && op!=50)return;
    const unsigned cpu=e->BufferContext.ProcessorIndex;
    lo=std::min(lo,time); hi=std::max(hi,time);
    const auto* raw=(const uint8_t*)e->UserData;
    if(!raw || e->UserDataLength < (op==36?24:8)){++bad; return;}
    uint32_t first;
    memcpy(&first,raw,sizeof(first));
    if(op==50){
        ++ready;
        if(need.count(first))fprintf(out,"%lld,%u,%u,w,0\n",time,first,cpu);
    }else{
        ++cs;
        uint32_t old;
        memcpy(&old,raw+4,sizeof(old));
        if(need.count(old))fprintf(out,"%lld,%u,%u,o,%u\n",time,old,cpu,unsigned(raw[14]));
        if(need.count(first))fprintf(out,"%lld,%u,%u,i,0\n",time,first,cpu);
    }
}
int wmain(int argc, wchar_t** argv){
    if(argc<5)return 2;
    target=wcstoul(argv[3],nullptr,10);
    for(int j=4;j<argc;j++)need.insert(wcstoul(argv[j],nullptr,10));
    EVENT_TRACE_LOGFILEW log{};
    log.LogFileName=argv[1];
    log.ProcessTraceMode=PROCESS_TRACE_MODE_EVENT_RECORD|PROCESS_TRACE_MODE_RAW_TIMESTAMP;
    log.EventRecordCallback=consume;
    TRACEHANDLE session=OpenTraceW(&log);
    if(session==INVALID_PROCESSTRACE_HANDLE)return 3;
    if(_wfopen_s(&out,argv[2],L"wb")||!out){CloseTrace(session);return 4;}
    auto status=ProcessTrace(&session,1,nullptr,nullptr);
    CloseTrace(session);
    fclose(out);
    printf("%lld %lld %lld %llu %llu %llu %llu %llu %lu\n",
           log.LogfileHeader.PerfFreq.QuadPart,lo,hi,cs,ready,bad,dx,dxpid,log.LogfileHeader.EventsLost);
    return status || bad || !cs || !ready ? 5 : 0;
}
