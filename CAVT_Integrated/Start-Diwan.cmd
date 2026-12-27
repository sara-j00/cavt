@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto check
set "PY=..\.venv\Scripts\python.exe"
if exist "%PY%" goto check
goto setup
:check
"%PY%" -X utf8 -c "import uvicorn,cavt_api,archive" >nul 2>&1
if not errorlevel 1 goto start
:setup
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto deps
where py >nul 2>nul
if errorlevel 1 (
  python -m venv .venv
) else (
  py -3 -m venv .venv
)
if errorlevel 1 goto failed
:deps
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:start
echo Login details are in .cavt-data\demo-passwords.txt after setup.
echo Keep this window open. Press Ctrl+C to stop Diwan.
"%PY%" -X utf8 run.py %*
if not errorlevel 1 exit /b 0
:failed
echo Startup failed. See the error above. Use Python 3.12 or newer.
pause
exit /b 1
