@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0.."
title DeutschMaster AI: EXE yasash
echo.
echo  O'rnatiladigan EXE yasalmoqda. Kod o'zgargandan keyin shu faylni ochsangiz bo'ldi.
echo.

echo  [1/3] Kutubxonalar...
if not exist ".venv\Scripts\python.exe" call "1_ORNATISH.bat" /auto
if not exist ".venv\Scripts\python.exe" goto :failed
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --quiet "pyinstaller>=6.22,<7"
if errorlevel 1 goto :failed

echo  [2/3] Ilova yig'ilmoqda (1-3 daqiqa)...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --log-level WARN "tools\ilova.spec"
if errorlevel 1 goto :failed

echo  [3/3] O'rnatgich...
set "NSIS=%ProgramFiles(x86)%\NSIS\makensis.exe"
if not exist "%NSIS%" winget install --exact --id NSIS.NSIS --accept-source-agreements --accept-package-agreements
if not exist "%NSIS%" goto :failed
for /f %%V in ('".venv\Scripts\python.exe" -c "from core.config import APP_VERSION; print(APP_VERSION)"') do set "VERSION=%%V"
"%NSIS%" /V2 /INPUTCHARSET UTF8 /DVERSION=%VERSION% "tools\ornatgich.nsi"
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" "tools\nashr.py"
if errorlevel 1 goto :failed

echo.
echo  Tayyor: dist\DeutschMaster_AI_%VERSION%_ornatish.exe
echo  Hammaga chiqarish tartibi: docs\versiya_chiqarish.md
echo.
start "" explorer "dist"
pause
exit /b 0

:failed
echo.
echo  EXE yasalmadi. Yuqoridagi xato matnini Claude'ga yuborsangiz, sababini topib beradi.
echo.
pause
exit /b 1
