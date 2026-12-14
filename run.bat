@echo off
title NYXCORE
cd /d "%~dp0"
if exist "dist\NYXCORE.exe" (
    start "" "dist\NYXCORE.exe" %*
) else if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "main.py" %*
) else (
    start "" pythonw.exe "main.py" %*
)
