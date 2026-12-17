// Compare the actual kernel bodies on mapped host pages and device output with untouched guards.
// No model data. CUDA events cover graphs, each 40-layer graph has 32 zero, 6 one and 2 two-blob launches.
#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <array>
#include <algorithm>
#include <random>
#include <cassert>
#include "fetch_kernels.cuh"
#define OK(x) do { cudaError_t e=(x); if (e!=cudaSuccess) {fprintf(stderr,"%s line %d\n",cudaGetErrorString(e),__LINE__);return 1;} } while (0)
using ptr_t=unsigned long long;
constexpr int inputs=16, cap=4, head=16, longest=1417216;
constexpr size_t stride=longest+4096, result_size=2*cap*stride+head*2;
int main() {
    unsigned char *h,*dev,*out;
    ptr_t *p,*alt;
    int *cnt;
    cudaStream_t s;
    OK(cudaStreamCreateWithFlags(&s,cudaStreamNonBlocking));
    OK(cudaHostAlloc(&h,inputs*stride,cudaHostAllocMapped));
    OK(cudaHostGetDevicePointer(&dev,h,0));
    OK(cudaMalloc(&out,result_size));
    OK(cudaMalloc(&p,inputs*sizeof(ptr_t)));
    OK(cudaMalloc(&alt,cap*sizeof(ptr_t)));
    OK(cudaMalloc(&cnt,(cap+1)*sizeof(int)));
    std::mt19937 gen(98003080);
    for(size_t i=0;i<inputs*stride;++i) h[i]=static_cast<unsigned char>(gen());
    ptr_t src[inputs],extra[cap];int counts[cap+1];
    for(int i=0;i<inputs;i++)src[i]=(ptr_t)(dev+i*stride);
    for(int i=0;i<cap;i++)extra[i]=(i&1)?0:(ptr_t)(out+head+stride*(cap+i));
    for(int i=0;i<=cap;i++)counts[i]=i;
    OK(cudaMemcpy(p,src,sizeof(src),cudaMemcpyHostToDevice));
    OK(cudaMemcpy(alt,extra,sizeof(extra),cudaMemcpyHostToDevice));
    OK(cudaMemcpy(cnt,counts,sizeof(counts),cudaMemcpyHostToDevice));
    auto issue=[&](int blocks,int bytes,int n,bool redirect,int idx){
        auto* dst=(uint4*)(out+head);
        if(!blocks)fetch_blobs_kernel<<<384,256,0,s>>>(p+idx,cnt+n,dst,bytes/16,redirect?alt:nullptr);
        else fetch_pages_sm86<<<blocks,256,0,s>>>(p+idx,cnt+n,dst,bytes/16,redirect?alt:nullptr);
    };
    std::vector<unsigned char> expected(result_size),actual(result_size);
    std::array<int,5> bs={0,68,136,272,384};
    int tests=0;
    for(int len:{16,4112,1048576,1159168,longest})for(int count=0;count<=cap;++count)
      for(bool redir:{true,false}) {
        std::fill(expected.begin(),expected.end(),0xa5);
        for(int i=0;i<count;++i){
            size_t at=redir && extra[i]?stride*(cap+i):(size_t)i*len;
            std::copy_n(h+i*stride,len,expected.data()+head+at);
        }
        for(int blocks:bs){
            OK(cudaMemsetAsync(out,0xa5,result_size,s));
            issue(blocks,len,count,redir,0);
            OK(cudaStreamSynchronize(s));
            OK(cudaMemcpy(actual.data(),out,result_size,cudaMemcpyDeviceToHost));
            if(actual!=expected){fprintf(stderr,"Mismatch %d %d %d %d\n",len,count,blocks,(int)redir); return 2;}
            ++tests;
        }
      }
    printf("PASS %d byte and guard checks\n",tests);
    cudaEvent_t a,b; OK(cudaEventCreate(&a));OK(cudaEventCreate(&b));
    cudaGraphExec_t exec[5]{};
    for(int i=0;i<5;++i){
        cudaGraph_t g;
        OK(cudaStreamBeginCapture(s,cudaStreamCaptureModeThreadLocal));
        for(int l=0;l<40;l++)issue(bs[i],1159168,(l%5!=0?0:(l%20==0?2:1)),true,l%(inputs-cap));
        OK(cudaStreamEndCapture(s,&g));OK(cudaGraphInstantiate(&exec[i],g,0));
        OK(cudaGraphDestroy(g));OK(cudaGraphLaunch(exec[i],s));OK(cudaStreamSynchronize(s));
    }
    std::array<int,5> order={0,1,2,3,4};
    printf("block,ctas,us_per_graph\n");
    for(int it=0;it<24;++it){
        if(it%2==0)std::shuffle(order.begin(),order.end(),gen);
        else std::reverse(order.begin(),order.end());
        for(int i:order) {
            OK(cudaEventRecord(a,s));
            for(int j=0;j<20;++j)OK(cudaGraphLaunch(exec[i],s));
            OK(cudaEventRecord(b,s));OK(cudaEventSynchronize(b));
            float ms; OK(cudaEventElapsedTime(&ms,a,b));printf("%d,%d,%.3f\n",it,bs[i],ms*50);
        }
    }
    for(auto g:exec)OK(cudaGraphExecDestroy(g));
    OK(cudaEventDestroy(a));OK(cudaEventDestroy(b));OK(cudaStreamDestroy(s));
    OK(cudaFree(cnt));OK(cudaFree(alt));OK(cudaFree(p));OK(cudaFree(out));OK(cudaFreeHost(h));
}
