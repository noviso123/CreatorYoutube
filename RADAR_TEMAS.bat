@echo off
chcp 65001 >nul
title Radar de Temas em Alta (X + Google + Wikipedia)
cd /d "%~dp0"
set PYTHONUTF8=1
set PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe
if not exist "%PY%" set PY=python
"%PY%" robots\radar_temas.py --top 12
echo.
pause
