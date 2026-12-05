# Controllo in un colpo d'occhio: la casa di Coco e' viva? (solo lettura, non cambia nulla)
# Uso: .\stato-coco.ps1
$base = $PSScriptRoot
function Riga($ok, $testo) { if ($ok) { Write-Host "  OK  $testo" -ForegroundColor Green } else { Write-Host "  NO  $testo" -ForegroundColor Red } }
function Porta($p) { Test-NetConnection 127.0.0.1 -Port $p -WarningAction SilentlyContinue -InformationLevel Quiet }

Write-Host "`nCasa di Coco - $(Get-Date -Format 'dd/MM HH:mm')`n"
$t = Get-ScheduledTask -TaskName CocoCasa -ErrorAction SilentlyContinue
Riga ($null -ne $t) "Avvio automatico 'CocoCasa' presente$(if ($t) { " (stato: $($t.State), ultimo esito: $((Get-ScheduledTaskInfo -TaskName CocoCasa).LastTaskResult))" })"
# Il guardiano (installa-guardiano.ps1) rifa' da solo il tunnel morto; il suo stato e' in guardiano-tunnel.json.
$g = Get-ScheduledTask -TaskName CocoGuardiano -ErrorAction SilentlyContinue
if (-not $g) { Riga $false "Guardiano del tunnel non installato: .\installa-guardiano.ps1" }
elseif ($g.State -eq 'Disabled') { Riga $false "Guardiano del tunnel disattivato: Enable-ScheduledTask CocoGuardiano" }
else {
    $gs = $null
    try { $gs = Get-Content "$base\guardiano-tunnel.json" -Raw -ErrorAction Stop | ConvertFrom-Json } catch { }
    $ultimo = if ($gs -and $gs.ultimo_controllo) { "ultimo controllo $($gs.ultimo_controllo.Substring(11, 5)): $($gs.esito)" } else { "nessun controllo ancora" }
    $rip = if ($gs -and $gs.ultima_riparazione) { "; ultima riparazione $(([datetime]::ParseExact($gs.ultima_riparazione, 'yyyy-MM-dd HH:mm:ss', $null)).ToString('dd/MM HH:mm'))" } else { "" }
    # 0 = finito bene, 267009 = in corso, 267011 = non ancora partito; 1 = errore interno (dettagli nel diario)
    $res = (Get-ScheduledTaskInfo -TaskName CocoGuardiano).LastTaskResult
    Riga (@(0, 267009, 267011) -contains $res) "Guardiano del tunnel attivo ogni 5 minuti ($ultimo$rip)"
}
# Portatile: se il caricatore si stacca, la batteria si esaurisce in 30-90 minuti e Windows iberna il PC (3/12, tre volte).
$batt = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | Select-Object -First 1
if ($batt) {
    $rete = $null
    try { $rete = [bool]((Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus -ErrorAction Stop | Select-Object -First 1).PowerOnline) } catch { $rete = ($batt.BatteryStatus -ne 1) }
    Riga $rete $(if ($rete) { "Caricatore collegato (batteria $($batt.EstimatedChargeRemaining)%)" } else { "Caricatore NON collegato (batteria $($batt.EstimatedChargeRemaining)%): a batteria scarica il PC si iberna e Coco smette di rispondere" })
}
Riga (Porta 8787) "Cuccia (cervello e memoria) sulla porta 8787"
Riga (Porta 8788) "Voce di Coco sulla porta 8788 (dopo un riavvio puo' servire qualche minuto)"
# Voce veloce ElevenLabs (facoltativa): la riga compare solo dopo "elevenlabs_voz.py clona". Solo contatori, mai testi.
$cfgVoce = Join-Path $HOME '.coco\voz-elevenlabs.json'
if (Test-Path $cfgVoce) {
    $vc = $null; $ve = $null
    try { $vc = Get-Content $cfgVoce -Raw -ErrorAction Stop | ConvertFrom-Json } catch { }
    try { $ve = Get-Content (Join-Path $HOME '.coco\voz-elevenlabs-estado.json') -Raw -ErrorAction Stop | ConvertFrom-Json } catch { }
    $conChiave = [bool]([Environment]::GetEnvironmentVariable('ELEVENLABS_API_KEY', 'User') -or $env:ELEVENLABS_API_KEY)
    $usati = 0; if ($ve -and $ve.mes -eq (Get-Date -Format 'yyyy-MM')) { $usati = [int]$ve.caracteres }
    $tope = 25000; if ($vc -and $vc.tope_caracteres_mes) { $tope = [int]$vc.tope_caracteres_mes }
    if (-not $vc -or $vc.activa -ne $true) { Riga $true "Voce veloce ElevenLabs spenta: parla la voce del PC" }
    elseif (-not $conChiave) { Riga $false "Voce veloce ElevenLabs accesa ma senza chiave: parla la voce del PC (salva-chiave-voce.ps1)" }
    elseif ($ve -and $ve.suspendida) { Riga $false "Voce veloce ElevenLabs SOSPESA ($($ve.suspendida)): parla la voce del PC. Vedi: python -I voce-locale\elevenlabs_voz.py stato" }
    else { Riga ($usati -lt $tope) "Voce veloce ElevenLabs accesa: $usati caratteri su $tope questo mese (oltre, parla la voce del PC)" }
}
Riga ($null -ne (Get-Process cloudflared -ErrorAction SilentlyContinue)) "Tunnel cloudflared acceso"

$url = (Get-Content "$base\tunnel-attuale.txt" -ErrorAction SilentlyContinue | Select-Object -First 1)
Riga ([bool]$url) "Indirizzo del tunnel: $url"
try {
    $b64 = gh api repos/YOUR-GITHUB-USER/coco-campanello/contents/dove.json --jq .content 2>$null
    $campanello = ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String(($b64 -join '')))) | ConvertFrom-Json
    Riga ($campanello.url -eq $url) "Campanello su GitHub uguale al tunnel ($($campanello.url))"
} catch { Riga $false "Campanello su GitHub non leggibile (rete o gh non autenticato)" }
if ($url) {
    $vivo = $false
    try { $h = Invoke-RestMethod "$url/health" -TimeoutSec 15; $vivo = ($h.service -eq 'coco-home') } catch { }
    Riga $vivo $(if ($vivo) { "Coco raggiungibile da Internet attraverso il tunnel" } else { "Coco NON raggiungibile da Internet attraverso il tunnel" })
    if (-not $vivo) {
        # Tunnel scaduto (es. dopo un'ibernazione del PC, 3/12): avvia-coco-tutto salta un cloudflared acceso, quindi va chiuso prima.
        $rimedio = if (Get-Process cloudflared -ErrorAction SilentlyContinue) { "Stop-Process -Name cloudflared   poi   .\avvia-coco-tutto.ps1" } else { ".\avvia-coco-tutto.ps1" }
        Write-Host "      Se hai appena acceso il PC, il tunnel puo' essere ancora in avvio: aspetta un minuto e rilancia questo controllo." -ForegroundColor Yellow
        if ($g) { Write-Host "      Il guardiano lo rifa' da solo entro una decina di minuti (diario: guardiano-tunnel.log)." -ForegroundColor Yellow }
        Write-Host "      Per rifarlo subito: $rimedio   (indirizzo nuovo in circa 1 minuto)" -ForegroundColor Yellow
    }
}
Write-Host ""
