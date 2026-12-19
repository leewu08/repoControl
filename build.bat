@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install -r requirements.txt
if errorlevel 1 goto fail
py -3 -m PyInstaller --clean --onefile --windowed --noconfirm --name RepoControl_v0.3.0 --add-data "index.html;." desktop.py
if errorlevel 1 goto fail
echo Built dist\RepoControl_v0.3.0.exe
exit /b 0
:fail
echo Build failed.
if not defined CI pause
exit /b 1
