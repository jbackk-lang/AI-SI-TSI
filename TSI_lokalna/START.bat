@echo off
cd /d "%~dp0"
set "PYTHONPATH="
set "PYTHONHOME="
"%~dp0python\python.exe" -E -s -B -X utf8 "%~dp0start_tsi.py" %*
if errorlevel 1 pause
