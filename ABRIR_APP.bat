@echo off
cd /d "%~dp0"
set "FCC_OPEN_BROWSER=false"
set "PYW=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
if not exist "%PYW%" set "PYW=pythonw"
start "" "%PYW%" robots\app_gui.py
exit /b 0
