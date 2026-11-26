@echo off
cd /d "%~dp0"
echo ========================================================
echo   ENCERRANDO PROCESSOS DO VIDEO MAKER E LIBERANDO PC...
echo ========================================================

taskkill /F /FI "WINDOWTITLE eq Video Maker*" 2>nul
taskkill /F /IM "ffmpeg-win-x86_64-v9.0.2.exe" 2>nul
taskkill /F /IM "ffmpeg.exe" 2>nul
taskkill /F /IM "ffplay.exe" 2>nul
taskkill /F /T /IM "fcc-server.exe" 2>nul
schtasks /delete /tn "VideoMaker - Limpeza de videos" /f 2>nul

powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*app_gui.py*' -or $_.CommandLine -like '*auto_diario.py*' -or $_.CommandLine -like '*shorts_maker.py*' -or $_.CommandLine -like '*free_engine.py*' -or $_.CommandLine -like '*radar_temas.py*' -or $_.CommandLine -like '*gerar_video.py*' -or $_.CommandLine -like '*campanha_maker.py*' -or $_.CommandLine -like '*rodada_shorts_canais.py*' -or $_.CommandLine -like '*rodada_longos_canais.py*' -or $_.CommandLine -like '*rodada_campanhas_canais.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

echo ========================================================
echo   SUCESSO: TUDO ENCERRADO! COMPUTADOR 100%% LIVRE!
echo ========================================================
exit /b 0
