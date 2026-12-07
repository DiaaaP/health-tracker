@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" "%~dp0main.py" --demo
if errorlevel 1 pause
