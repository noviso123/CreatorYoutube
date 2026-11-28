@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================================
echo   ESTEIRA COMPLETA DE PROGRAMACAO ATE 10/12 - JHONATAN SATIRO (@jhonatansatiro1)
echo ============================================================================
echo.
echo [1/2] Executando esteira unitaria de Shorts (gera 1, valida QG 95+ e publica imediatamente)...
python -u -m robots.agendador_grade_completa --canais jhonatansatiro1 --inicio 2026-11-28 --fim 2026-12-10
echo.
echo [2/2] Agendando Videos Longos pendentes na API do YouTube...
python -u -m robots.agendador_longos_grade --publicar-fila
echo.
echo ============================================================================
echo   Ciclo concluido! Execute novamente apos 04:00 BRT se a cota atingiu limite.
echo ============================================================================
pause
