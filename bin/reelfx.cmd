@echo off
rem reelfx launcher for Windows: uses the repo's .venv if present.
setlocal
set "D=%~dp0.."
set "PY=%D%\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONPATH=%D%;%PYTHONPATH%"
set "PYTHONUTF8=1"
"%PY%" -X utf8 -m reelfx.cli %*
