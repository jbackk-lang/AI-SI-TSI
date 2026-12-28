@echo off
cd /d "%~dp0"
set "PYTHONPATH="
set "PYTHONHOME="
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
"%~dp0python\python.exe" -E -s -B "%~dp0bootstrap.py" --stop
if errorlevel 1 pause
