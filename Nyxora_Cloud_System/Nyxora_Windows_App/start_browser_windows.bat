@echo off
setlocal
cd /d "%~dp0"
title Nyxora - Secret Exposure Monitor

rem --- Zero-install path: run the browser dashboard with system Python, no venv, no pip. ---
set "PYEXE="
if exist ".venv\Scripts\python.exe" set "PYEXE=.venv\Scripts\python.exe"
if not defined PYEXE for %%P in ("py -3" "python" "python3") do (
  if not defined PYEXE (
    %%~P --version >nul 2>&1 && set "PYEXE=%%~P"
  )
)

if not defined PYEXE (
  echo.
  echo   Python was not found. Install Python 3.11 or 3.12 from:
  echo       https://www.python.org/downloads/windows/
  echo   and TICK "Add python.exe to PATH" on the first installer screen.
  echo.
  pause
  exit /b 1
)

echo Starting Nyxora in your browser. Keep THIS window open; press Ctrl+C to stop.
%PYEXE% main.py --browser
if errorlevel 1 pause
exit /b
