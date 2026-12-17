@echo off
setlocal
set "APP=%~dp0"
set "BLD=%LOCALAPPDATA%\LocalAI-Build\sm86"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cd /d "%BLD%" || exit /b 1
cl /std:c++20 /EHsc /O2 /nologo "%APP%scheduler.cpp" /Fe:local-scheduler.exe || exit /b 1
python -B "%APP%scheduler.py" %*
exit /b %errorlevel%
