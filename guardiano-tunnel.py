# Guardiano del tunnel di Coco (3/12/2026).
# La task "CocoGuardiano" (installa-guardiano.ps1) lo lancia ogni 5 minuti con pythonw.exe: nessuna finestra.
# Se Coco non risponde da Internet attraverso il tunnel per due controlli di fila (a 90 s di distanza),
# la rete c'e' e nessun avvio e' in corso, chiude il tunnel morto e rilancia avvia-coco-tutto.ps1,
# che crea un indirizzo nuovo, lo verifica e suona il campanello. Al massimo una riparazione ogni 20 minuti.
# Serve perche' un tunnel rapido non sopravvive all'ibernazione del PC: il suo nome sparisce (3/12, due volte).
# Il diario (guardiano-tunnel.log) e lo stato (guardiano-tunnel.json) non contengono mai l'indirizzo.
# A mano: python -I guardiano-tunnel.py   (stessa logica; scrive anche a schermo)
# Prove dei casi senza toccare nulla: python -I sorgenti/strumenti/prova_guardiano.py
import base64, http.client, json, os, socket, subprocess, time, urllib.error, urllib.request
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
DIARIO = BASE / "guardiano-tunnel.log"
STATO = BASE / "guardiano-tunnel.json"
TUNNEL_ATTUALE = BASE / "tunnel-attuale.txt"
LOG_TUNNEL = BASE / "log-tunnel.txt"
LOG_PRECEDENTE = BASE / "log-tunnel-precedente.txt"
LOG_AVVIO = BASE / "avvio-coco.log"
AVVIA = BASE / "avvia-coco-tutto.ps1"

CONFERMA_S = 90                # attesa tra il primo e il secondo controllo
PAUSA_RIPARAZIONI_S = 20 * 60  # i tunnel rapidi hanno limiti: mai piu' di una riparazione ogni 20 minuti
TUNNEL_GIOVANE_S = 4 * 60      # un cloudflared acceso da meno di 4 minuti si sta ancora avviando
ATTESA_AVVIO_S = 8 * 60        # attesa massima per avvia-coco-tutto.ps1
RETE = ("api.trycloudflare.com", 443)  # dove nascono i tunnel rapidi: se non si raggiunge, rifarlo non serve
CUCCIA = ("127.0.0.1", 8787)
SENZA_FINESTRA = 0x08000000    # CREATE_NO_WINDOW
FORMATO = "%Y-%m-%d %H:%M:%S"
RIGHE_DIARIO = 1000


def ora():
    return datetime.now().strftime(FORMATO)


def annota(testo):
    riga = f"{ora()}  {testo}"
    print(riga)  # con pythonw non c'e' uno schermo e print non fa nulla
    try:
        righe = DIARIO.read_text(encoding="utf-8").splitlines() if DIARIO.exists() else []
        DIARIO.write_text("\n".join((righe + [riga])[-RIGHE_DIARIO:]) + "\n", encoding="utf-8")
    except OSError:
        pass


def leggi_stato():
    try:
        st = json.loads(STATO.read_text(encoding="utf-8"))
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def scrivi_stato(st):
    try:
        STATO.write_text(json.dumps(st, indent=1), encoding="utf-8")
    except OSError:
        pass


def da_testo(t):
    try:
        return datetime.strptime(t, FORMATO)
    except (TypeError, ValueError):
        return None


def indirizzo():
    try:
        u = TUNNEL_ATTUALE.read_text(encoding="utf-8-sig").strip().splitlines()[0].strip()
        return u if u.startswith("https://") else None
    except (OSError, IndexError):
        return None


def salute(url):
    """(True, '') se Coco risponde da Internet; altrimenti (False, motivo). Il motivo non contiene mai l'indirizzo."""
    if not url:
        return False, "nessun indirizzo in tunnel-attuale.txt"
    try:
        richiesta = urllib.request.Request(url + "/health", headers={"User-Agent": "coco-guardiano/1.0"})
        with urllib.request.urlopen(richiesta, timeout=15) as r:
            dati = json.loads(r.read(4096).decode("utf-8", "replace"))
        if isinstance(dati, dict) and dati.get("service") == "coco-home":
            return True, ""
        return False, "risposta inattesa"
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except urllib.error.URLError as e:
        if isinstance(e.reason, socket.gaierror):
            return False, "nome del tunnel inesistente (DNS)"
        if isinstance(e.reason, TimeoutError):
            return False, "nessuna risposta in 15 s"
        return False, f"errore di rete ({type(e.reason).__name__})"
    except TimeoutError:
        return False, "nessuna risposta in 15 s"
    except (OSError, ValueError, http.client.HTTPException) as e:
        return False, f"errore ({type(e).__name__})"


def raggiungibile(ospite_porta, secondi):
    try:
        with socket.create_connection(ospite_porta, timeout=secondi):
            return True
    except OSError:
        return False


def powershell(comando, secondi=60):
    """Windows PowerShell senza finestra; il comando viaggia codificato, cosi' le virgolette non si rompono.
    Torna l'ultima riga scritta."""
    codificato = base64.b64encode(comando.encode("utf-16-le")).decode("ascii")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-EncodedCommand", codificato],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=secondi,
                       creationflags=SENZA_FINESTRA)
    righe = [x.strip() for x in r.stdout.splitlines() if x.strip()]
    return righe[-1] if righe else ""


def processi():
    """(avvii di Coco in corso, altri guardiani in corso, eta' in secondi di ogni cloudflared).
    Esclusi questo guardiano e chi l'ha lanciato."""
    io = (os.getpid(), os.getppid())
    uscita = powershell(
        f"$io = @({io[0]}, {io[1]}); "
        "$tutti = @(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $io -notcontains $_.ProcessId }); "
        "$a = @($tutti | Where-Object { $_.Name -match '^(powershell|pwsh)[.]exe$' -and $_.CommandLine -like '*avvia-coco-tutto*' }).Count; "
        "$g = @($tutti | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*guardiano-tunnel*' }).Count; "
        "$e = @(Get-Process cloudflared -ErrorAction SilentlyContinue | Where-Object { $_.StartTime } | "
        "ForEach-Object { [int]((Get-Date) - $_.StartTime).TotalSeconds }); "
        "'{0}|{1}|{2}' -f $a, $g, ($e -join ',')")
    avvii, altri, eta = uscita.split("|")
    return int(avvii), int(altri), [int(x) for x in eta.split(",") if x.strip()]


def chiudi_tunnel():
    """Chiude le finestre del tunnel (powershell -NoExit con cloudflared dentro, anche quelle rimaste vuote)
    e ogni cloudflared rimasto. Torna (finestre chiuse, cloudflared ancora vivi)."""
    uscita = powershell(
        "$n = 0; Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and "
        "$_.Name -match '^(powershell|pwsh)[.]exe$' -and $_.CommandLine -like '*cloudflared tunnel --url*' } | "
        "ForEach-Object { taskkill.exe /PID $_.ProcessId /T /F 2>&1 | Out-Null; $n++ }; "
        "Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue; "
        "Start-Sleep -Seconds 2; '{0}|{1}' -f $n, @(Get-Process cloudflared -ErrorAction SilentlyContinue).Count")
    finestre, rimasti = uscita.split("|")
    return int(finestre), int(rimasti)


def lancia_avvio():
    """avvia-coco-tutto.ps1 con Windows PowerShell 5.1, come la task CocoCasa, ma senza finestra.
    Riaccende solo cio' che e' spento; le finestre che apre restano vive dopo il guardiano.
    Priorita' normale esplicita: i figli la ereditano, e un tunnel (o una voce) a priorita' bassa
    perderebbe la CPU contro gli altri programmi. Le task di Windows partono basse (7) se non si dice altro.
    Torna il codice di uscita, o None se dopo 8 minuti e' ancora in corso (finira' da solo)."""
    p = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(AVVIA)],
                         cwd=str(BASE), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL,
                         creationflags=SENZA_FINESTRA | subprocess.NORMAL_PRIORITY_CLASS)
    try:
        return p.wait(timeout=ATTESA_AVVIO_S)
    except subprocess.TimeoutExpired:
        return None


def campanello_aggiornato():
    """Cosa dice il diario dell'ultimo avvio sul campanello: True, False o None (non si sa). L'indirizzo non si copia mai."""
    try:
        ultimo = LOG_AVVIO.read_text(encoding="utf-8", errors="replace").rsplit("--- avvio", 1)[-1]
    except OSError:
        return None
    if "campanello: aggiornato" in ultimo:
        return True
    return False if "ERRORE campanello" in ultimo else None


def main():
    avvii, altri, eta = processi()
    if altri:
        print("un altro guardiano sta gia' controllando: esco")
        return
    st = leggi_stato()
    st["ultimo_controllo"] = ora()

    def fine(esito):
        st["esito"] = esito
        scrivi_stato(st)
        print(f"esito: {esito}")

    if avvii:
        return fine("avvio in corso: aspetto")
    if any(e < TUNNEL_GIOVANE_S for e in eta):
        return fine("tunnel appena acceso: aspetto")
    ok, motivo = salute(indirizzo())
    if not ok:  # seconda prova, per non scambiare un intoppo di un attimo per un tunnel morto
        time.sleep(CONFERMA_S)
        avvii, altri, eta = processi()
        if avvii or altri or any(e < TUNNEL_GIOVANE_S for e in eta):
            return fine("avvio in corso: aspetto")
        ok, motivo = salute(indirizzo())

    if ok:
        if st.get("guasto_dal"):
            annota(f"Coco di nuovo raggiungibile da Internet (irraggiungibile almeno dalle {st['guasto_dal'][:16]})")
        st.update(guasto_dal=None, rete_assente=False, pausa_annotata=False)
        if st.get("campanello_da_rifare"):
            lancia_avvio()  # con tutto acceso non riaccende nulla: rilegge l'indirizzo e risuona il campanello
            if campanello_aggiornato():
                st["campanello_da_rifare"] = False
                annota("campanello aggiornato al nuovo tentativo")
            else:
                return fine("OK, ma campanello NON aggiornato: riprovo al prossimo controllo")
        return fine("OK")

    if not st.get("guasto_dal"):
        st["guasto_dal"] = ora()
        annota(f"Coco NON raggiungibile attraverso il tunnel: {motivo}")
    if not raggiungibile(RETE, 10):
        if not st.get("rete_assente"):
            annota("rete assente (il servizio dei tunnel rapidi non risponde): il tunnel non si tocca")
            st["rete_assente"] = True
        return fine("NO: rete assente")
    st["rete_assente"] = False
    ultima = da_testo(st.get("ultima_riparazione"))
    if ultima and datetime.now() - ultima < timedelta(seconds=PAUSA_RIPARAZIONI_S):
        if not st.get("pausa_annotata"):
            annota("ultima riparazione da meno di 20 minuti: si riprova dopo")
            st["pausa_annotata"] = True
        return fine("NO: pausa tra due riparazioni")
    st["pausa_annotata"] = False

    st["ultima_riparazione"] = ora()  # scritta prima: anche se qualcosa va storto, niente riparazioni a raffica
    fine("riparazione in corso")
    t0 = time.monotonic()
    if raggiungibile(CUCCIA, 3):
        try:
            if LOG_TUNNEL.exists():
                LOG_PRECEDENTE.write_bytes(LOG_TUNNEL.read_bytes())  # il diario del tunnel morto, per capire dopo
        except OSError:
            pass
        finestre, rimasti = chiudi_tunnel()
        annota(f"riparo: chiuse {finestre} finestre del tunnel (cloudflared rimasti: {rimasti}), rilancio avvia-coco-tutto")
    else:
        annota("riparo: la cuccia in locale non risponde, rilancio avvia-coco-tutto senza toccare il tunnel")
    codice = lancia_avvio()
    ok, motivo = salute(indirizzo())
    secondi = time.monotonic() - t0
    if ok:
        st["guasto_dal"] = None
        st["campanello_da_rifare"] = not campanello_aggiornato()
        if not st["campanello_da_rifare"]:
            annota(f"riparato in {secondi:.0f} s: Coco di nuovo raggiungibile, indirizzo pubblicato sul campanello")
            return fine("OK (riparato)")
        annota(f"riparato in {secondi:.0f} s, ma il campanello NON risulta aggiornato (vedi avvio-coco.log): riprovo al prossimo controllo")
        return fine("OK, ma campanello NON aggiornato: riprovo al prossimo controllo")
    stato_avvio = "ancora in corso" if codice is None else f"uscita {codice}"
    annota(f"riparazione non riuscita dopo {secondi:.0f} s: {motivo} (avvio: {stato_avvio}; vedi avvio-coco.log)")
    return fine("NO: riparazione non riuscita")


def esegui():
    try:
        main()
        return 0
    except Exception as e:  # mai il testo dell'errore: potrebbe contenere l'indirizzo
        esito = f"errore interno del guardiano ({type(e).__name__})"
        st = leggi_stato()
        if st.get("esito") != esito:  # lo stesso errore ogni 5 minuti si annota una volta sola
            annota(esito)
        st.update(ultimo_controllo=ora(), esito=esito)
        scrivi_stato(st)
        return 1


if __name__ == "__main__":
    raise SystemExit(esegui())
