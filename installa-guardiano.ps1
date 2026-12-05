# Installa (o toglie) il guardiano del tunnel di Coco.
# La task "CocoGuardiano" lancia guardiano-tunnel.py ogni 5 minuti con pythonw.exe (nessuna finestra):
# se Coco non risponde da Internet (es. tunnel morto dopo un'ibernazione) rifa' il tunnel e suona il campanello.
# Uso:  .\installa-guardiano.ps1             installa, o aggiorna se c'e' gia', e fa subito un primo controllo
#       .\installa-guardiano.ps1 -Rimuovi    toglie la task (i file restano nella cartella)
# Diario: guardiano-tunnel.log   Stato: guardiano-tunnel.json   Controllo d'insieme: .\stato-coco.ps1
param([switch]$Rimuovi, [string]$Python)
$ErrorActionPreference = 'Stop'
$base = $PSScriptRoot
$nome = 'CocoGuardiano'

if ($Rimuovi) {
    if (Get-ScheduledTask -TaskName $nome -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $nome -Confirm:$false
        Write-Host "Guardiano tolto: la task $nome non c'e' piu'. I file restano nella cartella." -ForegroundColor Yellow
    } else {
        Write-Host "La task $nome non c'era: niente da togliere."
    }
    return
}

# pythonw.exe e' il Python di sempre, ma senza finestra. Mai l'alias di Microsoft Store (aprirebbe lo Store).
if (-not $Python) {
    $Python = Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\pythonw.exe" -ErrorAction SilentlyContinue |
        Sort-Object { [int]($_.Directory.Name -replace '\D', '') } -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}
if (-not $Python -or -not (Test-Path $Python)) { throw "pythonw.exe non trovato: rilancia con -Python 'C:\percorso\pythonw.exe'" }
$script = Join-Path $base 'guardiano-tunnel.py'
if (-not (Test-Path $script)) { throw "Manca $script" }

$azione = New-ScheduledTaskAction -Execute $Python -Argument "-I `"$script`"" -WorkingDirectory $base
# Ogni giorno da mezzanotte, ripetuto ogni 5 minuti per 24 ore: in pratica sempre.
# Un controllo perso mentre il PC dorme parte appena si risveglia (StartWhenAvailable).
$scatto = New-ScheduledTaskTrigger -Daily -At '00:00'
$scatto.Repetition = (New-ScheduledTaskTrigger -Once -At '00:00' -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 1)).Repetition
$scatto.Repetition.StopAtDurationEnd = $false  # una riparazione in corso a mezzanotte non va interrotta
# Anche a batteria; mai due insieme; al massimo 30 minuti (un giro normale dura pochi secondi, una riparazione 2-3 minuti).
$regole = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
# Priorita' normale (4): Windows farebbe partire la task bassa (7), e il tunnel rifatto la erediterebbe.
$regole.Priority = 4
# Solo con l'utente collegato (le finestre del tunnel stanno sul suo desktop) e senza diritti di amministratore.
$chi = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $nome -Action $azione -Trigger $scatto -Settings $regole -Principal $chi -Force `
    -Description "Coco: ogni 5 minuti controlla che Coco risponda da Internet; se il tunnel e' morto lo rifa' (guardiano-tunnel.py)" | Out-Null

$t = Get-ScheduledTask -TaskName $nome
$r = $t.Triggers[0].Repetition
Start-ScheduledTask -TaskName $nome
Write-Host "Guardiano installato: task $nome con $Python" -ForegroundColor Green
Write-Host "  ripetizione: ogni $($r.Interval) per $($r.Duration), ogni giorno da mezzanotte; a batteria: si; dopo il risveglio: si"
Write-Host "  primo controllo avviato ora: tra qualche secondo .\stato-coco.ps1 ne mostra l'esito"
Write-Host "  diario: guardiano-tunnel.log   per toglierlo: .\installa-guardiano.ps1 -Rimuovi"
