@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run start_windows.bat first, then close Nyxora before building.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --name Nyxora --add-data "web;web" --add-data "shared;shared" --collect-all webview --collect-all pythonnet --collect-all clr_loader --collect-all pypdf --collect-all docx main.py
if errorlevel 1 goto failed
echo.
echo Built dist\Nyxora\Nyxora.exe. Keep the entire dist\Nyxora folder together.
echo Browser and VS Code companions remain separate installations.
pause
exit /b 0
:failed
echo Build failed. Review the error above. Build on Windows with Python 3.11 or 3.12.
pause
exit /b 1
