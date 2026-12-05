# Salva la chiave di ElevenLabs (voce veloce di Coco) tra le variabili utente di Windows.
# La chiave non passa da Claude e non viene mai stampata: solo quanti caratteri ha.
# La cuccia la legge da sola dal registro utente: non serve riavviare niente.
# Uso: powershell -ExecutionPolicy Bypass -File C:\Users\docum\Projects\coco\salva-chiave-voce.ps1
Write-Host ""
Write-Host "=== CHIAVE DELLA VOCE DI COCO (ElevenLabs) ===" -ForegroundColor Green
Write-Host "Incolla qui la chiave copiata da elevenlabs.io e premi Invio."
Write-Host "Mentre incolli non vedi niente: e' normale, la chiave resta nascosta."
Write-Host ""
$s = Read-Host "Chiave" -AsSecureString
$p = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
try { $k = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($p) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($p) }
$k = $k.Trim().Trim('"')
Write-Host ""
if ($k.StartsWith("sk-ant-")) {
    Write-Host "Questa e' la chiave di Anthropic (il cervello), non quella di ElevenLabs. Niente salvato." -ForegroundColor Red
} elseif ($k.Length -ge 30 -and $k -notmatch '\s') {
    [Environment]::SetEnvironmentVariable('ELEVENLABS_API_KEY', $k, 'User')
    $nota = if ($k.StartsWith("sk_")) { "" } else { " (non inizia con sk_: se la prova da' errore, ricopiala)" }
    Write-Host ("SALVATA: chiave di " + $k.Length + " caratteri" + $nota + ". Torna da Claude e scrivi: fatto") -ForegroundColor Green
} else {
    Write-Host "Questa non sembra una chiave intera (troppo corta o con spazi). Niente salvato: ricopiala e rilancia." -ForegroundColor Red
}
$k = $null
