@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" call "1_ORNATISH.bat" /auto
if not exist ".venv\Scripts\pythonw.exe" (
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" main.py
