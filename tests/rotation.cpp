// Stand-alone integrity check for the mapped expert buffer manager.
#include "strata/core/exchange_storage.hpp"
#include <cassert>
#include <cstdio>
#include <random>
#include <set>

using strata::core::detail::ExchangeStorage;
int main() {
    constexpr size_t n = 192, depth = 16, classes = 12, guard = 4096;
    std::vector<uint64_t> offsets(2*n, UINT64_MAX), sizes(2*n);
    std::mt19937 rng(3080);
    uint64_t bytes = 0;
    for (size_t i = 0; i < n; ++i) {
        offsets[i] = bytes;
        // Force class overflow, then stress rotations of different sizes.
        sizes[i] = sizes[n+i] = 128 + (i < 73 ? 0 : (i % classes)*97);
        bytes += sizes[i];
    }
    const auto spare = ExchangeStorage::exchange_bytes_needed(sizes,n+depth,n);
    std::vector<uint8_t> ram(bytes+2*guard,0xdc), staging(spare+2*guard,0xcd);
    std::vector<uint8_t> ram_dev(bytes), staging_dev(spare);
    std::string err;
    ExchangeStorage table;
    assert(table.initialize_sized(offsets,sizes,ram.data()+guard,ram_dev.data(),bytes,
           staging.data()+guard,staging_dev.data(),spare,n+depth,n,err,depth));
    std::vector<std::vector<uint8_t>> ref(n*2);
    std::vector<size_t> order;
    for(size_t i=0;i<2*n;++i) {
        ref[i].resize(sizes[i]);
        for(auto& x:ref[i]) x=uint8_t(rng());
        if (i<n) std::memcpy(table.resident(i).host,ref[i].data(),sizes[i]);
    }
    for(size_t q=0;q<n;q++) order.push_back(q);
    size_t commits=0;
    for(int round=0;round<1000;round++) {
        const size_t count = (round%7==0) ? n : 1+rng()%n;
        std::shuffle(order.begin(),order.end(),rng);
        std::vector<size_t> inputs;
        std::set<uint8_t*> targets;
        for(size_t q=0;q<count;q++) {
            size_t i=order[q];
            if (!table.resident(i).host) i+=n;
            const size_t out=(i+n)%(2*n);
            auto view=table.acquire(q,sizes[i]);
            assert(view.host && view.device && targets.insert(view.host).second);
            assert(table.acquire(q,sizes[i]).host==view.host);
            assert(!table.acquire(q,sizes[i]==128 ? 225 : 128).host);
            std::memcpy(view.host,ref[out].data(),sizes[out]);
            inputs.push_back(i);
        }
        for(size_t q=count;q-->0;) {
            const size_t i=inputs[q], out=(i+n)%(2*n);
            auto p=table.acquire(q,sizes[i]).host;
            assert(!table.finish(i,out,q,p+1,sizes[i]));
            assert(table.finish(i,out,q,p,sizes[i]));
            assert(!table.resident(i).host);
            ++commits;
        }
        for(size_t i=0;i<2*n;i++) {
            auto v=table.resident(i);
            if(!v.host) {assert(table.resident((i+n)%(2*n)).host);continue;}
            assert(!std::memcmp(v.host,ref[i].data(),sizes[i]));
            if(v.host>=ram.data()+guard && v.host<ram.data()+guard+bytes)
                assert(v.device==ram_dev.data()+(v.host-ram.data()-guard));
            else assert(v.device==staging_dev.data()+(v.host-staging.data()-guard));
        }
    }
    for(size_t j=0;j<guard;j++) {
        assert(ram[j]==0xdc && ram[guard+bytes+j]==0xdc);
        assert(staging[j]==0xcd && staging[guard+spare+j]==0xcd);
    }
    assert(table.exchanges()>0 && table.exchanges()<commits);
    printf("%zu exchanges, %llu rotations, %zu copies. All payloads, GPU aliases and guards OK.\n",
        commits,(unsigned long long)table.exchanges(),commits-table.exchanges());
}
