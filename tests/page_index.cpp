// An unbuffered pass over the already SHA-verified primary. Zen 5 / x64.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <nmmintrin.h>
#include <cstdio>
#include <cstdint>
#include <algorithm>
int wmain(int argc, wchar_t** argv) {
    if (argc != 3) return 1;
    auto h = CreateFileW(argv[1], GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                         FILE_FLAG_NO_BUFFERING | FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
    LARGE_INTEGER size{};
    if (h == INVALID_HANDLE_VALUE || !GetFileSizeEx(h,&size)) return 2;
    constexpr DWORD chunk = 4 << 20;
    auto buf = (unsigned char*)VirtualAlloc(nullptr, chunk, MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    FILE* out = _wfopen(argv[2],L"wbx");
    if (!out || !buf) return 3;
    long long remain = size.QuadPart;
    while (remain > 0) {
        DWORD got = 0;
        if (!ReadFile(h,buf,chunk,&got,nullptr) || got != (std::min)(remain,(long long)chunk)) return 4;
        for (DWORD i=0;i<got;i+=4096) {
            uint32_t v = ~0u;
            DWORD end = (std::min)(got, i+4096), j=i;
            for (;j+8<=end;j+=8) v=(uint32_t)_mm_crc32_u64(v,*(const uint64_t*)(buf+j));
            for (;j<end;++j) v=_mm_crc32_u8(v,buf[j]);
            if (fwrite(&v,sizeof(v),1,out)!=1) return 5;
        }
        remain-=got;
    }
    VirtualFree(buf,0,MEM_RELEASE);
    CloseHandle(h);
    return fclose(out)!=0;
}
