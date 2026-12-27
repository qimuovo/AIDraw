@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" "aidraw.py"
if errorlevel 1 pause
