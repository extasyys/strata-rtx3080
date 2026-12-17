@echo off
setlocal
call "%LOCALAPPDATA%\Strata\terminal\current\bin\strata.cmd" runtime stop --profile localai-3080-qwen4-128k
exit /b %ERRORLEVEL%
