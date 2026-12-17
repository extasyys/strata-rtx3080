@echo off
setlocal
set "TERMINAL=%LOCALAPPDATA%\Strata\terminal\current"
if "%LOCALAI_STOCK%"=="1" goto stock
if not "%LOCALAI_OPT_IN%"=="1" if exist "%~dp0stock.flag" goto stock
if not exist "%TERMINAL%\python\python.exe" goto stock
if not exist "%~dp0launch.py" goto stock
"%TERMINAL%\python\python.exe" -I -X utf8 "%~dp0launch.py"
if "%ERRORLEVEL%"=="42" goto stock
exit /b %ERRORLEVEL%

:stock
echo Using the original Qwen4 128K preset.
call "%TERMINAL%\bin\strata.cmd" launch --preset "Qwen4 GSQ-RCO Uncensored 128K" --yes --no-tui
exit /b %ERRORLEVEL%
