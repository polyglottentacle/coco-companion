# Aggiorna la voce di Coco con una nuova registrazione di Emanuele. Fa tutto da solo:
# converte, sostituisce il campione (con copia di sicurezza), riavvia il servizio voce
# e rigenera tutte le frasi incise dentro l'app. Unico passo dopo: ricompilare l'APK.
#
# Uso:  .\aggiorna-voce.ps1 -Registrazione "C:\percorso\nuova-registrazione.m4a"
param([Parameter(Mandatory=$true)][string]$Registrazione)
$base = $PSScriptRoot
$campione = "$base\voce-locale\campione.wav"

if (-not (Test-Path $Registrazione)) { Write-Host "Non trovo il file: $Registrazione" -ForegroundColor Red; exit 1 }

# 1) Copia di sicurezza del campione attuale (si torna indietro rinominandola).
if (Test-Path $campione) { Copy-Item $campione "$base\voce-locale\campione-precedente.wav" -Force; Write-Host "Campione vecchio salvato come campione-precedente.wav" }

# 2) Conversione nel formato che il clone preferisce: mono, 24000 Hz.
ffmpeg -y -loglevel error -i "$Registrazione" -ac 1 -ar 24000 "$campione"
if ($LASTEXITCODE -ne 0) { Write-Host "Conversione fallita: controlla il file." -ForegroundColor Red; exit 1 }
Write-Host "Nuovo campione al suo posto." -ForegroundColor Green

# 3) Riavvio del servizio voce, che legge il campione all'avvio (il modello impiega qualche minuto).
try { Get-NetTCPConnection -LocalPort 8788 -State Listen -ErrorAction Stop | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force -Confirm:$false } } catch {}
Start-Process powershell -ArgumentList "-NoExit","-Command","& '$base\voce-locale\venv\Scripts\python.exe' '$base\voce-locale\servizio_voce.py'" -WindowStyle Minimized
Write-Host "Aspetto che la voce si scaldi (puo' volerci qualche minuto)..."
$n = 0
while (-not (Test-NetConnection 127.0.0.1 -Port 8788 -WarningAction SilentlyContinue -InformationLevel Quiet) -and $n -lt 120) { Start-Sleep 5; $n++ }
if ($n -ge 120) { Write-Host "La voce non si e' accesa: guarda la finestra del servizio." -ForegroundColor Red; exit 1 }

# 4) Rigenera le 4 frasi fisse e le 10 frasi del giorno dentro gli asset dell'app.
& "$base\voce-locale\venv\Scripts\python.exe" "$base\voce-locale\rigenera_frasi.py"
if ($LASTEXITCODE -ne 0) { Write-Host "Rigenerazione frasi fallita." -ForegroundColor Red; exit 1 }

Write-Host ""
Write-Host "FATTO. Ultimo passo: ricompilare l'APK e reinstallarlo (chiedi ad Athena: 'ricompila con la voce nuova')." -ForegroundColor Green
