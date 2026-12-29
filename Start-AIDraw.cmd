@echo off
setlocal
cd /d "%~dp0"
if not exist "frontend\dist\index.html" call "%~dp0Build-AIDraw.cmd"
if not exist "backend\.venv\Scripts\python.exe" call "%~dp0Build-AIDraw.cmd"
cd /d "%~dp0backend"
set PYTHONUTF8=1
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
if errorlevel 1 pause
