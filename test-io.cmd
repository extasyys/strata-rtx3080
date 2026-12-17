@echo off
setlocal
set "APP=%~dp0"
set "BLD=%LOCALAPPDATA%\LocalAI-Build\sm86"
set "ENGINE=%BLD%\Strata-84b1e8307f54\engine"
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cd /d "%BLD%" || exit /b 1
cl /nologo /D_CRT_SECURE_NO_WARNINGS /std:c++20 /EHsc /O2 /I"%ENGINE%\include" "%APP%tests\direct.cpp" "%ENGINE%\src\platform\direct_file.cpp" /Fe:direct-test.exe || exit /b 1
"%LOCALAPPDATA%\Strata\terminal\current\python\python.exe" -I -B "%APP%tests\direct.py"
exit /b %errorlevel%
