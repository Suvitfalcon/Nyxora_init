@echo off
setlocal
cd /d "%~dp0"
title Nyxora Cloud - Admin Console
set "PYEXE="
for %%P in ("py -3" "python" "python3") do ( if not defined PYEXE ( %%~P --version >nul 2>&1 && set "PYEXE=%%~P" ) )
if not defined PYEXE ( echo Install Python 3.11+ from https://www.python.org/downloads/windows/ ^(tick "Add to PATH"^). & pause & exit /b 1 )
echo Starting Nyxora Cloud...  the admin console opens in your browser.
start "" http://127.0.0.1:8900/
%PYEXE% cloud_server.py
pause
