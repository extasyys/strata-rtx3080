@echo off
setlocal
set "APP=%~dp0"
set "BLD=%LOCALAPPDATA%\LocalAI-Build\sm86"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
set "CUDA_PATH=%BLD%\cuda"
set "PATH=%CUDA_PATH%\bin;%CUDA_PATH%\nvvm\bin;%CUDA_PATH%\nvvm\bin\x64;%CUDA_PATH%\bin\x64;%PATH%"
cd /d "%BLD%" || exit /b 1
nvcc -std=c++20 -arch=sm_86 -Xcompiler=/O2 "%APP%tests\memory.cu" -o memory-test.exe || exit /b 1
memory-test.exe
exit /b %errorlevel%
