@echo off
cd /d "%~dp0"
set "TSI_PYTHON=python"
if exist ".python-path" set /p TSI_PYTHON=<.python-path
if exist ".venv\Scripts\python.exe" set "TSI_PYTHON=.venv\Scripts\python.exe"
"%TSI_PYTHON%" run_tsi.py samples\request.json
pause
