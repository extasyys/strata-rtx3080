@echo off
setlocal
cd /d "%~dp0"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set "CUDA_PATH=%~dp0cuda"
set "PATH=%CUDA_PATH%\bin;%CUDA_PATH%\nvvm\bin;%CUDA_PATH%\nvvm\bin\x64;%CUDA_PATH%\bin\x64;%PATH%"
set "CMAKE=%VSINSTALLDIR%Common7\IDE\CommonExtensions\Microsoft\CMake"
set "PATH=%CMAKE%\CMake\bin;%CMAKE%\Ninja;%PATH%"
set "STAGE=%~1"
if not defined STAGE set "STAGE=%~dp0"
cmake -G Ninja -S "%STAGE%\Strata-84b1e8307f54\engine" -B "%STAGE%\obj" -DCMAKE_BUILD_TYPE=Release -DSTRATA_ENABLE_CUDA=ON -DSTRATA_BUILD_TESTS=OFF -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_PORTABLE=ON -DSTRATA_GEOMETRY=q4_lite -DSTRATA_BUILD_INKLING2=OFF -DSTRATA_BUILD_INKLING=OFF -DCMAKE_CUDA_ARCHITECTURES=86-real "-DCMAKE_CUDA_COMPILER=%CUDA_PATH%\bin\nvcc.exe" "-DCUDAToolkit_ROOT=%CUDA_PATH%" || exit /b 1
cmake --build "%STAGE%\obj" --target strata -j 6
