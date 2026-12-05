# Avvia la cuccia di Coco con la chiave letta dal registro utente (mai nei log, mai nel repo).
$env:ANTHROPIC_API_KEY = [Environment]::GetEnvironmentVariable('ANTHROPIC_API_KEY', 'User')
$env:COCO_DB = "$PSScriptRoot\sorgenti\server\coco.sqlite3"
if (-not $env:ANTHROPIC_API_KEY) { Write-Host "ATTENZIONE: chiave assente - il cervello restera' spento." -ForegroundColor Yellow }
else { Write-Host ("Cervello: chiave di " + $env:ANTHROPIC_API_KEY.Length + " caratteri caricata.") -ForegroundColor Green }
Set-Location "$PSScriptRoot\sorgenti\server"
python server.py serve --port 8787
