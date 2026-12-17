// Offline ETL reducer for Win11 x64. Inspect the host DxgKrnl provider manifest for the selected versions.
// Convert kernel handles into monotonically allocated local numbers. Never export raw handles or other PIDs.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <unordered_map>
#pragma comment(lib,"advapi32.lib")
using U=unsigned long long;
static const GUID provider={0x802ec45a,0x1e99,0x4b83,{0x99,0x20,0x87,0xc9,0x82,0x77,0xba,0x9d}};
static std::unordered_map<U,U> labels;
static U label(U h) {
    if(!h)return 0;
    return labels.try_emplace(h,labels.size()+1).first->second;
}
static U pid;
static unsigned bad;
static void WINAPI readEvent(PEVENT_RECORD e){
    auto &h=e->EventHeader;
    if(!IsEqualGUID(h.ProviderId,provider))return;
    const auto id=h.EventDescriptor.Id;
    const auto version=h.EventDescriptor.Version;
    const uint8_t* d=(const uint8_t*)e->UserData;
    const unsigned len=e->UserDataLength;
    auto u64=[&](unsigned index){U x=0; if(index+8>len)++bad;else memcpy(&x,d+index,8);return x;};
    auto u32=[&](unsigned index){uint32_t x=0; if(index+4>len)++bad;else memcpy(&x,d+index,4);return (U)x;};
    auto key=[&](unsigned index){return label(u64(index));};
    auto emit=[&](U a,U b=0,U c=0,U x=0,U y=0,U z=0){
        printf("%lld %u %u %llu %llu %llu %llu %llu %llu\n",
            h.TimeStamp.QuadPart,(unsigned)id,(unsigned)(h.ProcessId==pid),a,b,c,x,y,z);
    };
    auto match=[&](int ver,int size){bool ok=version==ver && len==size; if(!ok)++bad;return ok;};
    switch(id){
    case 471: case 491: if(match(0,24))emit(key(0),u64(8)==pid);break;
    case 27: case 29: if(match(2,60))emit(key(20),u64(0)==pid,key(40));break;
    case 30: case 32: if(match(0,64))emit(key(40),key(0),u32(8),key(56));break;
    case 424: if(match(0,24))emit(key(8),key(0),key(16));break;
    // Queue payload: context, sequence, packet, kind, progress value, status.
    case 178: if(match(1,60))emit(key(0),u32(12),key(44),u32(8),u64(52));break;
    case 244: if(match(2,48))emit(key(0),u32(8),key(32));break;
    case 245: if(match(3,52))emit(key(0),u32(8),key(36));break;
    case 180: if(match(1,32))emit(key(0),u32(12),key(24),u32(8),u32(16),u32(20));break;
    case 450: if(match(0,32))emit(key(0),u64(8),u32(24));break;
    case 451: if(match(0,16))emit(key(0),u64(8));break;
    case 175: if(match(1,44))emit(key(0),u32(28),u64(20),key(8));break;
    case 176: if(match(0,28))emit(key(0),u32(20),u64(12),u32(24));break;
    }
}
int wmain(int argc,wchar_t**argv){
    if(argc!=3)return 1;
    pid=wcstoul(argv[2],nullptr,10);
    EVENT_TRACE_LOGFILEW log{};
    log.LogFileName=argv[1];
    log.ProcessTraceMode=PROCESS_TRACE_MODE_EVENT_RECORD|PROCESS_TRACE_MODE_RAW_TIMESTAMP;
    log.EventRecordCallback=readEvent;
    TRACEHANDLE session=OpenTraceW(&log);
    if(session==INVALID_PROCESSTRACE_HANDLE)return 2;
    auto status=ProcessTrace(&session,1,nullptr,nullptr);
    CloseTrace(session);
    if(status||bad||log.LogfileHeader.EventsLost) {
        fprintf(stderr,"status=%lu unknown record layouts=%u lost=%lu\n",status,bad,log.LogfileHeader.EventsLost);
        return 3;
    }
    printf("%lld 0 0 0 0 0 0 0 0\n",log.LogfileHeader.PerfFreq.QuadPart);
    return 0;
}
