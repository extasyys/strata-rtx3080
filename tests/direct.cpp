// Read-only test of the split backend. Compare each completion to an ordinary primary read.
#include "strata/platform/direct_file.hpp"
#include <vector>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <algorithm>
using namespace strata::platform;
int main() {
    const char* path = std::getenv("LOCALAI_PLE_SOURCE");
    if (!path) return 1;
    FILE* ref = std::fopen(path,"rb");
    DirectFile f;
    std::string err;
    if (!ref || !f.open(path,err)) return 2;
    constexpr int n=48;
    auto* buf=(unsigned char*)DirectFile::alloc_aligned(n*8192);
    if (!buf) return 3;
    uint64_t count=0;
    for (int iter=0;iter<6;++iter) {
        uint64_t offset[n]; uint32_t length[n]; bool done[n]{};
        for (int i=0;i<n;++i) {
            offset[i]=(i==0 ? (f.size()-1)/4096 : ((uint64_t)(i+iter*n)*1958611)%(f.size()/4096))*4096;
            length[i]=(i%3==1 ? 4096 : 8192);
#ifdef LOCALAI_INLINE_EXPERIMENT
            if (!f.submit(offset[i],buf+8192*i,length[i],i,err,i%2==1,i%4!=3)) return 4;
#else
            if (!f.submit(offset[i],buf+8192*i,length[i],i,err,i%4!=3)) return 4;
#endif
        }
        int left=n;
        for (int waits=0;left && waits<200;waits++) {
            Completion c[n];
            int k=f.wait(c,left,1000);
            for (int j=0;j<k;j++) {
                if (c[j].tag==DirectFile::WAKE_TAG) continue;
                if (c[j].tag>=n || !c[j].ok) return 5;
                const int id=(int)c[j].tag;
                if (done[id]) return 6;
                done[id]=true;
                if (_fseeki64(ref,offset[id],SEEK_SET)!=0) return 7;
                unsigned char cmp[8192];
                size_t bytes=std::fread(cmp,1,length[id],ref);
                if (bytes!=c[j].bytes || std::memcmp(cmp,buf+8192*id,bytes)) return 8;
                --left; ++count;
            }
        }
        if (left) return 9;
    }
    Completion extra;
    if (f.wait(&extra,1,1)>0) return 10;
    f.close();
    DirectFile::free_aligned(buf);
    std::fclose(ref);
    std::printf("PASS %llu IOCP completions with short EOF and concurrent reads\n",count);
}
