@echo off
setlocal
set "APP=%~dp0"
set "BLD=%LOCALAPPDATA%\LocalAI-Build\sm86"
set "STAGE=%~1"
if not defined STAGE set "STAGE=%BLD%\Screen"
set "ENGINE=%STAGE%\Strata-84b1e8307f54\engine"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set "CUDA_PATH=%BLD%\cuda"
set "PATH=%CUDA_PATH%\bin;%CUDA_PATH%\nvvm\bin;%CUDA_PATH%\nvvm\bin\x64;%CUDA_PATH%\bin\x64;%PATH%"
cd /d "%STAGE%" || exit /b 1
cl /nologo /std:c++20 /EHsc /O2 /I"%ENGINE%\include" "%ENGINE%\tests\core\exchange_storage_test.cpp" /Fe:original-test.exe || exit /b 1
original-test.exe || exit /b 1
cl /nologo /std:c++20 /EHsc /O2 /I"%ENGINE%\include" "%APP%tests\rotation.cpp" /Fe:bounded-test.exe || exit /b 1
bounded-test.exe || exit /b 1
nvcc -std=c++20 -arch=sm_86 --use_fast_math -Xptxas=-v -I"%ENGINE%\include" -I"%ENGINE%\src" "%APP%tests\cvec.cu" -o cvec-test.exe || exit /b 1
cvec-test.exe || exit /b 1
nvcc -std=c++20 -arch=sm_86 --use_fast_math -DSTRATA_Q4_OPT=1 -DSTRATA_VERIFY_MAX_T=8 -I"%STAGE%\obj\strata_geometry" -I"%ENGINE%\include" -I"%ENGINE%\src" "%APP%tests\moe.cu" obj\strata_kernels.lib obj\strata_core.lib -o moe-test.exe || exit /b 1
set "LOCALAI_PLAN_86=1"
moe-test.exe || exit /b 1
