@echo off
setlocal
cd /d "%~dp0"
title Nyxora - Secret Exposure Monitor

rem --- Find Python. The core app needs nothing installed (standard library only). ---
set "PYEXE="
for %%P in ("py -3" "python" "python3") do (
  if not defined PYEXE (
    %%~P --version >nul 2>&1 && set "PYEXE=%%~P"
  )
)

if not defined PYEXE (
  echo.
  echo   Python was not found on this computer.
  echo   1^) Install Python 3.11 or 3.12 from:  https://www.python.org/downloads/windows/
  echo   2^) On the FIRST installer screen, TICK  "Add python.exe to PATH".
  echo   3^) Then double-click this file again.
  echo.
  pause
  exit /b 1
)

echo Installing optional extras (native window + PDF/DOCX reading). This is optional;
echo if it fails or is slow, Nyxora still runs in your browser.
%PYEXE% -m pip install --quiet --disable-pip-version-check -r requirements.txt 1>nul 2>nul

echo.
echo Starting Nyxora. Keep THIS window open; press Ctrl+C to stop.
echo.
%PYEXE% main.py
if errorlevel 1 (
  echo.
  echo   Could not open the native window. Trying the browser dashboard instead...
  %PYEXE% main.py --browser
  if errorlevel 1 pause
)
exit /b
