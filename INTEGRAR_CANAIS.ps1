# Verifica (via API) todos os canais que usam o mesmo credentials/google-youtube.json e,
# se houver pendentes, conecta um por vez. Uso:  powershell -ExecutionPolicy Bypass -File .\INTEGRAR_CANAIS.ps1
Set-Location -Path $PSScriptRoot
node robots/integracao_canais.js --verificar --gravar
if ($LASTEXITCODE -ne 0) { Write-Host "Falha na verificacao." -ForegroundColor Red; exit 1 }
$r = Read-Host "Conectar agora os canais pendentes? (s/N)"
if ($r -match '^[sSyY]') {
    node robots/integracao_canais.js --conectar-pendentes
}
