@echo off
setlocal
set "LOCALAI_OPT_IN=1"
call "%~dp0start.cmd"
exit /b %errorlevel%
