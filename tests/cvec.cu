// Compare the runtime-shape kernel with the compiled projection for sm_86.
#include "kernels/cuda/cvec.cu"
#include <algorithm>
#include <cstdio>
#include <random>
#include <cstring>
#define CHECK(x) do {cudaError_t rc=(x);if(rc!=cudaSuccess) {fprintf(stderr,"%s: %s\n",#x,cudaGetErrorString(rc));return 1;}}while(0)
using namespace strata::kernels;
int main() {
    constexpr int N=2048, H=4, maxT=12, n=maxT*N*H;
    std::vector<float> init(n), ref(n), got(n);
    std::mt19937 rand(9800);
    for(auto& x:init)x=(int(rand()%20001)-10000)*0.000002f;
    float *a,*b,*d;
    int *on;
    CHECK(cudaMalloc(&a,4*n)); CHECK(cudaMalloc(&b,4*n));
    CHECK(cudaMalloc(&d,4*n)); CHECK(cudaMalloc(&on,4));
    CHECK(cudaMemcpy(d,init.data(),4*n,cudaMemcpyHostToDevice));
    cudaStream_t cs; CHECK(cudaStreamCreate(&cs));
    cudaEvent_t begin,end; CHECK(cudaEventCreate(&begin)); CHECK(cudaEventCreate(&end));
    for(int t : {1,2,3,4,5,12}) {
        for(int flag : {0,1}) {
            CHECK(cudaMemcpy(on,&flag,4,cudaMemcpyHostToDevice));
            CHECK(cudaMemcpy(a,init.data(),4*n,cudaMemcpyHostToDevice));
            CHECK(cudaMemcpy(b,init.data(),4*n,cudaMemcpyHostToDevice));
            cvec_kernel<false><<<dim3(H,t),256,0,cs>>>(a,d,d+42*N,on,0,8,N,H,H*N,d+20*N,N,d+40*N,H,1);
            cvec_kernel<true><<<dim3(H,t),256,0,cs>>>(b,d,d+42*N,on,0,8,N,H,H*N,d+20*N,N,d+40*N,H,1);
            CHECK(cudaStreamSynchronize(cs));
            CHECK(cudaMemcpy(ref.data(),a,4*n,cudaMemcpyDeviceToHost));
            CHECK(cudaMemcpy(got.data(),b,4*n,cudaMemcpyDeviceToHost));
            if(std::memcmp(ref.data(),got.data(),4*n)!=0) return 2;
        }
        cudaGraphExec_t exe[2];
        for(int k=0;k<2;k++) {
            cudaGraph_t graph;
            CHECK(cudaStreamBeginCapture(cs,cudaStreamCaptureModeThreadLocal));
            for(int j=0;j<39;j++) {
                if(k==0) cvec_kernel<false><<<dim3(H,t),256,0,cs>>>(a,d,d+42*N,on,0,j,N,H,H*N,d+20*N,N,d+40*N,H,1);
                else cvec_kernel<true><<<dim3(H,t),256,0,cs>>>(b,d,d+42*N,on,0,j,N,H,H*N,d+20*N,N,d+40*N,H,1);
            }
            CHECK(cudaStreamEndCapture(cs,&graph)); CHECK(cudaGraphInstantiate(&exe[k],graph,0));
            CHECK(cudaGraphDestroy(graph)); CHECK(cudaGraphLaunch(exe[k],cs));
        }
        float us[2][15]{};
        for(int i=0;i<15;++i)for(int j=0;j<2;j++) {
            int k=(i+j)%2;
            CHECK(cudaEventRecord(begin,cs));
            for(int repeat=0;repeat<32;repeat++) CHECK(cudaGraphLaunch(exe[k],cs));
            CHECK(cudaEventRecord(end,cs)); CHECK(cudaEventSynchronize(end));
            CHECK(cudaEventElapsedTime(&us[k][i],begin,end));
        }
        for(int k=0;k<2;++k) {std::sort(us[k],us[k]+15); CHECK(cudaGraphExecDestroy(exe[k]));}
        printf("T=%d exact on and off, 39 launches: %.2f -> %.2f us (%.2f%% less time)\n",
               t,us[0][7]*1000/32,us[1][7]*1000/32,100*(1-us[1][7]/us[0][7]));
    }
    CHECK(cudaGetLastError());
    CHECK(cudaDeviceReset());
}
