@echo off
setlocal
where python >nul 2>nul
if errorlevel 1 (
  py -3 -B "%~dp0launcher.py"
) else (
  python -B "%~dp0launcher.py"
)
set "result=%ERRORLEVEL%"
pause
exit /b %result%

