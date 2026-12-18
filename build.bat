@echo off
cd /d "%~dp0"
py -3 -m pip install pyinstaller
if errorlevel 1 exit /b 1
py -3 -m PyInstaller --onefile --windowed --noconfirm --name GitManager_v0.2.5 app.py
pause
