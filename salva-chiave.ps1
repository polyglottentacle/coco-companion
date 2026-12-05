# Salva la chiave Anthropic nell'ambiente utente, chiedendola direttamente a Emanuele.
Write-Host ""
Write-Host "=== CHIAVE DEL CERVELLO DI COCO ===" -ForegroundColor Green
Write-Host "Incolla qui la chiave copiata da console.anthropic.com e premi Invio."
Write-Host "(Deve iniziare con sk-ant- ed essere molto lunga.)"
Write-Host ""
$k = Read-Host "Chiave"
$k = $k.Trim().Trim('"')
if ($k.StartsWith("sk-ant-") -and $k.Length -gt 60) {
    setx ANTHROPIC_API_KEY "$k" | Out-Null
    Write-Host ""
    Write-Host "PERFETTO: chiave salvata (" $k.Length "caratteri). Torna da Claude e scrivi: fatto" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "Questa non sembra una chiave vera (deve iniziare con sk-ant- ed essere lunga)." -ForegroundColor Red
    Write-Host "Riprova: esegui di nuovo questo script dopo averla copiata bene." -ForegroundColor Red
}
