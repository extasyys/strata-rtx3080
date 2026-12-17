// Standalone test of temporary CUDA memory. No model or driver settings are touched.
#include <cuda_runtime.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <chrono>
#include <algorithm>
#include <atomic>

#define GPU(expr) do { cudaError_t e=(expr); if (e!=cudaSuccess) { \
    fprintf(stderr,"CUDA failure at %d: %s\n",__LINE__,cudaGetErrorString(e)); return 2; } } while(0)

using u32 = uint32_t;
constexpr size_t MiB=1024ull*1024;
constexpr size_t piece=32*MiB;
constexpr size_t words=piece/sizeof(u32);

__host__ __device__ static inline u32 value(u32 index, int pass) {
    switch (pass) {
        case 0: return 0u;
        case 1: return ~0u;
        case 2: return index;
        case 3: return ~index;
        case 4: return (index&1)?0x55555555u:0xaaaaaaaau;
        case 5: return (index&1)?0xaaaaaaaau:0x55555555u;
        default: {
            u32 v = index ^ ((pass/2)*0x9e3779b9u);
            v = (v ^ (v>>16)) * 0x7feb352du;
            v = (v ^ (v>>15)) * 0x846ca68bu;
            v ^= v>>16;
            return (pass&1)? ~v : v;
        }
    }
}

__global__ void write_range(u32* out, u32 start, int pass) {
    u32 i=blockIdx.x*blockDim.x+threadIdx.x;
    out[start+i]=value(start+i,pass);
}

int main() {
    cudaDeviceProp d{};
    GPU(cudaGetDeviceProperties(&d,0));
    if (d.major!=8 || d.minor!=6 || !strstr(d.name,"RTX 3080")) return 3;
    size_t freeB,allB;
    GPU(cudaMemGetInfo(&freeB,&allB));
    if (freeB < 8ull*1024*MiB) {fprintf(stderr,"GPU busy, memory check skipped\n");return 4;}
    const size_t count=std::min(6144ull*MiB,freeB-2560ull*MiB)/piece;
    u32 *ref=nullptr,*got=nullptr,*mem=nullptr;
    GPU(cudaMallocHost(&ref,piece));
    GPU(cudaMallocHost(&got,piece));
    GPU(cudaMalloc(&mem,count*piece));
    printf("Isolated CUDA allocation, %llu MiB across %llu chunks, %s\n",count*piece/MiB,count,d.name);
    auto before=std::chrono::steady_clock::now();
    constexpr int passes=14;
    for(int pass=0; pass<passes; ++pass) {
        for(size_t x=0;x<count;x++){
            u32 start=(u32)(x*words);
            write_range<<<unsigned(words/256),256>>>(mem,start,pass);
        }
        GPU(cudaGetLastError());
        GPU(cudaDeviceSynchronize());
        // Compute the expected words independently on the host. Read in both directions.
        for(size_t k=0;k<count;k++){
            size_t x=(pass&1)?count-1-k:k;
            u32 start=(u32)(x*words);
            GPU(cudaMemcpyAsync(got,mem+start,piece,cudaMemcpyDeviceToHost,0));
            for(u32 j=0;j<words;++j)ref[j]=value(start+j,pass);
            GPU(cudaStreamSynchronize(0));
            if(std::memcmp(got,ref,piece)!=0){
                for(u32 j=0;j<words;++j)if(got[j]!=ref[j]){
                    fprintf(stderr,"Mismatch pass %d word %u read %08x expected %08x\n",pass,start+j,got[j],ref[j]);
                    return 5;
                }
                return 6;
            }
        }
        printf("Pass %d complete\n",pass+1); fflush(stdout);
    }
    GPU(cudaFree(mem));GPU(cudaFreeHost(got));GPU(cudaFreeHost(ref));
    printf("PASS %llu MiB compared, zero mismatches, %.3f seconds\n",
           count*piece*passes/MiB,std::chrono::duration<double>(std::chrono::steady_clock::now()-before).count());
    return 0;
}
