@echo off
cd /d "%~dp0"
"%~dp0python\python.exe" -E -s -B -X utf8 "%~dp0start_tsi.py" --stop
