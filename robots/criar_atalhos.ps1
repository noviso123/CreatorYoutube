$pasta = (Get-Item $PSScriptRoot).Parent.FullName
$pyw = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\pythonw.exe'
if (-not (Test-Path $pyw)) {
    $cmd = Get-Command pythonw -ErrorAction SilentlyContinue
    if ($cmd) { $pyw = $cmd.Source } else { $pyw = 'pythonw' }
}
$desk = [Environment]::GetFolderPath('Desktop')
$ws = New-Object -ComObject WScript.Shell

# 1. Atalho para o App GUI (CreatorYoutube)
$lnk1 = $ws.CreateShortcut((Join-Path $desk 'CreatorYoutube.lnk'))
$lnk1.TargetPath = $pyw
$lnk1.Arguments = 'robots\app_gui.py'
$lnk1.WorkingDirectory = $pasta
$lnk1.IconLocation = "$env:SystemRoot\System32\imageres.dll,18"
$lnk1.Description = 'CreatorYoutube - Canal @jhonatan.satiro'
$lnk1.Save()

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  ATALHOS CRIADOS COM SUCESSO NA SUA AREA DE TRABALHO:" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ("  1. " + (Join-Path $desk 'CreatorYoutube.lnk')) -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Cyan
