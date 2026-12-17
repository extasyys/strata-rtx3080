// Compare the real fused operation with add_hits_kernel (per destination)
// followed by native_moe_combine_multi on the very same SM86 GPU.
#include "kernels/cuda/native_moe.cu"
#include <random>
#include <vector>
#include <algorithm>
#include <cstdio>
#include <cstring>

#define CHECK(x) do {cudaError_t rc=(x);if(rc!=cudaSuccess) {fprintf(stderr,"%s: %s\n",#x,cudaGetErrorString(rc));return 1;}}while(0)
using namespace strata::kernels;
constexpr int N=2048, K=8, T=8, C=N*K*T;
static_assert(KU==K);

__global__ void add_ref(float* __restrict__ parts, const float* __restrict__ hits,
                        const int* __restrict__ dest, const int* __restrict__ count) {
    const int h=blockIdx.y;
    if (h >= *count) return;
    const int i=dest[h]*N+blockIdx.x*256+threadIdx.x;
    parts[i]+=hits[i];
}

int main() {
    std::mt19937 rng(3080);
    cudaStream_t cs;
    cudaEvent_t begin,end;
    CHECK(cudaStreamCreateWithFlags(&cs,cudaStreamNonBlocking));
    CHECK(cudaEventCreate(&begin)); CHECK(cudaEventCreate(&end));
    // Test the production mapped-plan kernel, including the fallback,
    // guard words, shuffled payloads and non-32-aligned lengths.
    constexpr int words=2048;
    int *h,*dev,*copied;
    CHECK(cudaHostAlloc(&h,(words+1)*sizeof(int),cudaHostAllocMapped));
    CHECK(cudaHostGetDevicePointer(&dev,h,0));
    CHECK(cudaMalloc(&copied,(words+1)*sizeof(int)));
    std::vector<int> result(words+1);
    for (int n : {1,127,128,129,296,552,808,1024,1025,2048}) {
        for (int i=0;i<n;++i) h[i]=int(rng());
        h[words]=n;
        CHECK(cudaMemsetAsync(copied,0,(words+1)*sizeof(int),cs));
        wait_copy_i32_from_mapped((const uint32_t*)(dev+words),n,copied,dev,n,cs);
        CHECK(cudaStreamSynchronize(cs));
        CHECK(cudaMemcpy(result.data(),copied,(n+1)*sizeof(int),cudaMemcpyDeviceToHost));
        if (result[n]!=0 || memcmp(h,result.data(),n*sizeof(int))) return 1;
    }
    CHECK(cudaFreeHost(h)); CHECK(cudaFree(copied));
    printf("Mapped plan passed, ten widths including 808 words and the generic fallback\n");
    std::vector<float> in(2*C+T*N+K*T), a(T*N), b(T*N);
    for(auto& x:in)x=(int(rng()%20001)-10000)*0.00007f;
    std::vector<int> dest(T*K);
    for(int i=0;i<T*K;++i)dest[i]=i;
    float *d,*parts,*orig,*hits,*shared,*weights,*ref,*out;
    int *idx,*count;
    CHECK(cudaMalloc(&d,(in.size()+C+2*T*N)*sizeof(float)));
    CHECK(cudaMalloc(&idx,(T*K+1)*sizeof(int)));
    CHECK(cudaMemcpy(d,in.data(),in.size()*sizeof(float),cudaMemcpyHostToDevice));
    orig=d; hits=d+C; shared=hits+C; weights=shared+T*N;
    parts=weights+K*T; ref=parts+C; out=ref+T*N; count=idx+T*K;
    for (int t=1;t<=T;++t) {
        auto stock=[&] {
            add_ref<<<dim3(8,t*K),256,0,cs>>>(parts,hits,idx,count);
            native_moe_combine_multi(parts,weights,shared,ref,N,K,t,cs);
        };
        auto fused=[&] {
            native_moe_combine_multi_hits_added(orig,hits,idx,count,weights,shared,out,N,K,t,cs);
        };
        for(int n=0;n<=K*t;++n) {
            std::shuffle(dest.begin(),dest.begin()+K*t,rng);
            CHECK(cudaMemcpy(idx,dest.data(),t*K*sizeof(int),cudaMemcpyHostToDevice));
            CHECK(cudaMemcpy(count,&n,sizeof(int),cudaMemcpyHostToDevice));
            CHECK(cudaMemcpyAsync(parts,orig,C*sizeof(float),cudaMemcpyDeviceToDevice,cs));
            CHECK(cudaDeviceSynchronize());
            stock(); fused();
            CHECK(cudaStreamSynchronize(cs));
            CHECK(cudaMemcpy(a.data(),ref,t*N*sizeof(float),cudaMemcpyDeviceToHost));
            CHECK(cudaMemcpy(b.data(),out,t*N*sizeof(float),cudaMemcpyDeviceToHost));
            if(std::memcmp(a.data(),b.data(),t*N*sizeof(float))) {
                fprintf(stderr,"mismatch T=%d hits=%d\n",t,n); return 1;
            }
        }
        const int nh = (t*K*9)/10;
        CHECK(cudaMemcpy(count,&nh,sizeof(int),cudaMemcpyHostToDevice));
        cudaGraphExec_t exe[2];
        for(int k=0;k<2;k++) {
            cudaGraph_t graph;
            CHECK(cudaStreamBeginCapture(cs,cudaStreamCaptureModeThreadLocal));
            for(int j=0;j<40;j++) { if(k) fused(); else stock(); }
            CHECK(cudaStreamEndCapture(cs,&graph)); CHECK(cudaGraphInstantiate(&exe[k],graph,0));
            CHECK(cudaGraphDestroy(graph)); CHECK(cudaGraphLaunch(exe[k],cs));
        }
        float ms[2][15]{};
        for(int i=0;i<15;i++)for(int j=0;j<2;j++) {
            int k=(i+j)%2;
            CHECK(cudaEventRecord(begin,cs));
            for(int r=0;r<32;r++) CHECK(cudaGraphLaunch(exe[k],cs));
            CHECK(cudaEventRecord(end,cs)); CHECK(cudaEventSynchronize(end));
            CHECK(cudaEventElapsedTime(&ms[k][i],begin,end));
        }
        for(int k=0;k<2;k++) {std::sort(ms[k],ms[k]+15); CHECK(cudaGraphExecDestroy(exe[k]));}
        printf("MoE T=%d exact, 0..%d routes, 40 layers: %.2f -> %.2f us (%.2f%% less time)\n",
               t,t*K,ms[0][7]*1000/32,ms[1][7]*1000/32,100*(1-ms[1][7]/ms[0][7]));
    }
    CHECK(cudaDeviceReset());
}
