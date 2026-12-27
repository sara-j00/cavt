@echo off
setlocal
set "CAVT_CLOUD=1"
if not defined OPENAI_MODEL set "OPENAI_MODEL=gpt-4.1-mini"
call "%~dp0Start-Diwan.cmd" %*
exit /b %errorlevel%
