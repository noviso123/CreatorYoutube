@echo off
chcp 65001 >nul
title Conectar Canal YouTube (@jhonatan.satiro) - Projeto YoutubeCreator
cd /d "%~dp0"
node conectar_youtube.js
pause
