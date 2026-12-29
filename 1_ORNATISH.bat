@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title DeutschMaster AI: o'rnatish

echo.
echo  DeutschMaster AI o'rnatilmoqda. Birinchi marta 2-5 daqiqa ketadi.
echo.
echo  [1/3] Python qidirilmoqda...
set "PY="
for %%V in (3.13 3.12 3.14 3.11) do (
    if not defined PY for /f %%R in ('py -%%V -c "import tkinter; print('ok')" 2^>nul') do set "PY=py -%%V"
)
if not defined PY for /f %%R in ('python -c "import sys, tkinter; print('ok' if sys.version_info >= (3, 11) else '')" 2^>nul') do set "PY=python"
if not defined PY call :install_python
if not defined PY goto :no_python

echo  [2/3] Kutubxonalar o'rnatilmoqda...
if exist ".venv\Scripts\python.exe" (".venv\Scripts\python.exe" -c "import tkinter" >nul 2>&1 || rmdir /s /q ".venv")
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto :failed
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --quiet -r requirements.txt
if errorlevel 1 goto :failed

echo  [3/3] Tekshirilmoqda...
if not exist ".env" copy /y ".env.example" ".env" >nul
".venv\Scripts\python.exe" -c "import customtkinter, PIL, edge_tts, pygame, sounddevice, numpy, requests, dotenv, pypdfium2"
if errorlevel 1 goto :failed

echo.
echo  Tayyor! Endi 2_ISHGA_TUSHIRISH.bat faylini oching.
echo  Kalitlarni ilovaning "Sozlamalar" sahifasida kiritasiz.
echo.
if /i not "%~1"=="/auto" pause
exit /b 0

:install_python
echo.
echo  Python topilmadi. Uni Microsoft'ning winget dasturi orqali o'rnatish mumkin.
choice /c 12 /n /m "  1 - o'rnatish, 2 - bekor qilish: "
if errorlevel 2 exit /b 0
winget install --exact --id Python.Python.3.13 --scope user --accept-source-agreements --accept-package-agreements
if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
exit /b 0

:no_python
echo.
echo  Python 3.13 kerak: https://www.python.org/downloads/
echo  O'rnatishda "Add python.exe to PATH" katagini belgilang, keyin bu faylni qayta oching.
echo.
if /i not "%~1"=="/auto" pause
exit /b 1

:failed
echo.
echo  O'rnatish tugamadi. Internetni tekshirib, bu faylni qayta oching.
echo  Yuqoridagi xato matnini Claude'ga yuborsangiz, sababini topib beradi.
echo.
if /i not "%~1"=="/auto" pause
exit /b 1
