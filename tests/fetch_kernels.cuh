// SM86 experiment: one 32-bit offset walk per expert. The source pointer
// can refer to mapped host memory. No change to plan or admission targets.
__global__ void fetch_pages_sm86(const unsigned long long* __restrict__ src,
                                  const int32_t* __restrict__ n, uint4* __restrict__ dst,
                                  unsigned per, const unsigned long long* __restrict__ dst2) {
    const int count = *n;
    const unsigned start = blockDim.x * blockIdx.x + threadIdx.x;
    const unsigned stride = blockDim.x * gridDim.x;
    for (int k = 0; k < count; ++k) {
        const auto* __restrict__ source = reinterpret_cast<const uint4*>(src[k]);
        const unsigned long long alt = dst2 ? dst2[k] : 0;
        uint4* __restrict__ target = alt ? reinterpret_cast<uint4*>(alt) : dst + (size_t)k * per;
        for (unsigned off = start; off < per; off += stride) target[off] = source[off];
    }
}

__global__ void fetch_blobs_kernel(const unsigned long long* __restrict__ src, const int32_t* __restrict__ n,
                                   uint4* __restrict__ dst, long long per, const unsigned long long* __restrict__ dst2) {
    const long long total = (long long) *n * per;
    long long kd = -1;
    uint4* d = nullptr;
    for (long long i = (long long) blockIdx.x * blockDim.x + threadIdx.x; i < total;
         i += (long long) gridDim.x * blockDim.x) {
        const long long k = i / per, off = i - k * per;
        if (k != kd) {   // the blob's target, read once per blob a thread visits
            kd = k;
            d = dst2 != nullptr && dst2[k] != 0 ? (uint4*) dst2[k] : dst + k * per;
        }
        d[off] = ((const uint4*) src[k])[off];
    }
}
