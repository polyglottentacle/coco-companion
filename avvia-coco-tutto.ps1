# Accende l'intera casa di Coco: voce, cuccia e tunnel, ognuno nella sua finestra.
# Pensato per l'avvio automatico (task "CocoCasa" all'accesso a Windows): se una parte e' gia' accesa, non la duplica.
# Ogni avvio lascia una traccia in avvio-coco.log (orari ed esito, nessun dato personale).
$base = $PSScriptRoot
$log = "$base\avvio-coco.log"
function Annota($testo) { $riga = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $testo"; Add-Content -Path $log -Value $riga; Write-Host $riga }
function Occupata($porta) {
    (Test-NetConnection -ComputerName 127.0.0.1 -Port $porta -WarningAction SilentlyContinue -InformationLevel Quiet)
}
Annota "--- avvio"

# 1) La voce (Chatterbox, porta 8788): il modello impiega qualche minuto a caricare.
if (-not (Occupata 8788)) {
    Start-Process powershell -ArgumentList "-NoExit","-Command","& '$base\voce-locale\venv\Scripts\python.exe' '$base\voce-locale\servizio_voce.py'" -WindowStyle Minimized
    Annota "voce: avviata (pronta tra qualche minuto)"
} else { Annota "voce: gia' accesa" }

# 2) La cuccia (server, porta 8787): legge la chiave dal registro utente.
if (-not (Occupata 8787)) {
    Start-Process powershell -ArgumentList "-NoExit","-Command","& '$base\avvia-cuccia.ps1'" -WindowStyle Minimized
    Annota "cuccia: avviata"
} else { Annota "cuccia: gia' accesa" }

# 3) Il tunnel. Il registro vecchio si cancella PRIMA di avviarne uno nuovo: altrimenti, nei ~20 s
#    in cui la nuova finestra si apre, si rischierebbe di ripubblicare l'indirizzo vecchio (ormai morto).
if (-not (Get-Process cloudflared -ErrorAction SilentlyContinue)) {
    Remove-Item "$base\log-tunnel.txt" -ErrorAction SilentlyContinue
    Start-Process powershell -ArgumentList "-NoExit","-Command","cloudflared tunnel --url http://127.0.0.1:8787 2>&1 | Tee-Object -FilePath '$base\log-tunnel.txt'" -WindowStyle Minimized
    Annota "tunnel: avviato"
} else { Annota "tunnel: gia' acceso" }

# 4) Aspetta l'indirizzo del tunnel (fino a 2 minuti: la finestra impiega ~20 s solo ad aprirsi).
$url = $null
for ($i = 0; $i -lt 60 -and -not $url; $i++) {
    # Finche' la finestra nuova non crea il registro si aspetta e basta (cercarlo prima dava errori rossi innocui).
    # api.trycloudflare.com e' il servizio che crea i tunnel, non un indirizzo di Coco: compare nel registro
    # quando cloudflared non riesce a chiedere il tunnel (rete non ancora pronta) e non va mai pubblicato.
    $riga = $null
    if (Test-Path "$base\log-tunnel.txt") {
        $riga = Select-String -Path "$base\log-tunnel.txt" -Pattern 'https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com' -ErrorAction SilentlyContinue | Select-Object -Last 1
    }
    if ($riga) { $url = $riga.Matches[0].Value } else { Start-Sleep -Seconds 2 }
}
if (-not $url) { Annota "ERRORE: il tunnel non ha dato un indirizzo in 2 minuti (guarda log-tunnel.txt)"; exit 1 }
Annota "tunnel: indirizzo $url"

# 5) Prima di pubblicarlo, verifica che Coco risponda davvero da quell'indirizzo (la cuccia puo' metterci qualche secondo).
$vivo = $false
for ($i = 0; $i -lt 30 -and -not $vivo; $i++) {
    try { $h = Invoke-RestMethod "$url/health" -TimeoutSec 10; if ($h.service -eq 'coco-home') { $vivo = $true } } catch { Start-Sleep -Seconds 3 }
}
Annota ("verifica /health attraverso il tunnel: " + $(if ($vivo) { "OK" } else { "NON ancora (pubblico comunque: e' l'unico indirizzo valido)" }))
Set-Content "$base\tunnel-attuale.txt" $url

# 6) Suona il campanello: scrive l'indirizzo del giorno nel micro-repo GitHub che l'app di Marta legge.
try {
    $json = '{"url":"' + $url + '"}'
    $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
    $sha = (gh api repos/YOUR-GITHUB-USER/coco-campanello/contents/dove.json --jq .sha 2>$null)
    if ($sha) { gh api -X PUT repos/YOUR-GITHUB-USER/coco-campanello/contents/dove.json -f message="indirizzo del giorno" -f content=$b64 -f sha=$sha | Out-Null }
    else { gh api -X PUT repos/YOUR-GITHUB-USER/coco-campanello/contents/dove.json -f message="indirizzo del giorno" -f content=$b64 | Out-Null }
    if ($LASTEXITCODE -ne 0) { throw "gh ha risposto con errore $LASTEXITCODE" }
    Annota "campanello: aggiornato su GitHub"
} catch { Annota "ERRORE campanello non aggiornato ($_): l'app usera' l'ultimo indirizzo noto" }
