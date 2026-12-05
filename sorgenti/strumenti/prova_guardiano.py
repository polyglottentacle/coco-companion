# Prove del guardiano del tunnel (guardiano-tunnel.py) senza toccare nulla di vero:
# processi, rete, tunnel e avvio sono finti; diario e stato vanno in una cartella temporanea.
# L'unica cosa vera e' l'ultima prova, in sola lettura: la lista dei processi con Windows PowerShell 5.1.
# Uso: python -I sorgenti/strumenti/prova_guardiano.py
import importlib.util, json, shutil, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("guardiano", RADICE / "guardiano-tunnel.py")
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

TMP = Path(tempfile.mkdtemp(prefix="prova-guardiano-"))
g.DIARIO, g.STATO = TMP / "guardiano-tunnel.log", TMP / "guardiano-tunnel.json"
g.TUNNEL_ATTUALE, g.LOG_TUNNEL = TMP / "tunnel-attuale.txt", TMP / "log-tunnel.txt"
g.LOG_PRECEDENTE, g.LOG_AVVIO = TMP / "log-tunnel-precedente.txt", TMP / "avvio-coco.log"
g.CONFERMA_S = 0
FINTO = "https://finto-per-prova.invalid"  # .invalid non esiste mai; un indirizzo trycloudflare non deve entrare in git, neanche finto
g.TUNNEL_ATTUALE.write_text(FINTO + "\n", encoding="utf-8")
g.LOG_TUNNEL.write_text("diario del tunnel morto\n", encoding="utf-8")
VERI = {n: getattr(g, n) for n in ("processi", "salute", "raggiungibile", "chiudi_tunnel", "lancia_avvio")}
MORTO, VIVO = (False, "nome del tunnel inesistente (DNS)"), (True, "")
falliti = []


class Mondo:
    """Il PC finto: cosa rispondono i processi, il tunnel, la rete, la cuccia e l'avvio."""
    def __init__(self, salute=(VIVO,), avvii=0, altri=0, eta=(3600,), rete=True, cuccia=True, campanello=True):
        self.risposte, self.avvii, self.altri, self.eta = list(salute), avvii, altri, list(eta)
        self.rete, self.cuccia, self.campanello = rete, cuccia, campanello
        self.chiusure = self.lanci = self.controlli = 0

    def installa(self):
        g.processi = lambda: (self.avvii, self.altri, self.eta)
        g.salute = self.salute
        g.raggiungibile = lambda ospite_porta, secondi: self.cuccia if ospite_porta == g.CUCCIA else self.rete
        g.chiudi_tunnel = self.chiudi
        g.lancia_avvio = self.avvia
        return self

    def salute(self, url):
        self.controlli += 1
        return self.risposte.pop(0) if len(self.risposte) > 1 else self.risposte[0]

    def chiudi(self):
        self.chiusure += 1
        return 2, 0

    def avvia(self):
        self.lanci += 1
        g.LOG_AVVIO.write_text("--- avvio\n" + ("campanello: aggiornato su GitHub\n" if self.campanello
                                                 else "ERRORE campanello non aggiornato\n"), encoding="utf-8")
        return 0


def diario():
    return g.DIARIO.read_text(encoding="utf-8").splitlines() if g.DIARIO.exists() else []


def stato():
    return json.loads(g.STATO.read_text(encoding="utf-8")) if g.STATO.exists() else {}


def azzera():
    for f in (g.DIARIO, g.STATO, g.LOG_PRECEDENTE):
        f.unlink(missing_ok=True)


def prova(nome, mondo, **attesi):
    righe_prima = len(diario())
    codice = g.esegui()
    nuove = diario()[righe_prima:]
    st = stato()
    errori = []
    if codice != attesi.get("codice", 0):
        errori.append(f"codice {codice}")
    if "esito" in attesi and st.get("esito") != attesi["esito"]:
        errori.append(f"esito {st.get('esito')!r}")
    for chiave in ("chiusure", "lanci", "controlli"):
        if chiave in attesi and getattr(mondo, chiave) != attesi[chiave]:
            errori.append(f"{chiave} {getattr(mondo, chiave)} invece di {attesi[chiave]}")
    if "righe" in attesi and len(nuove) != len(attesi["righe"]):
        errori.append(f"{len(nuove)} righe nuove nel diario invece di {len(attesi['righe'])}")
    for atteso, riga in zip(attesi.get("righe", []), nuove):
        if atteso not in riga:
            errori.append(f"manca {atteso!r} nel diario")
    tutto = g.DIARIO.read_text(encoding="utf-8") if g.DIARIO.exists() else ""
    tutto += g.STATO.read_text(encoding="utf-8") if g.STATO.exists() else ""
    if any(x in tutto for x in ("trycloudflare", "https://", ".invalid", "finto-per-prova")):
        errori.append("un indirizzo e' finito nel diario o nello stato")
    print(f"  {'OK ' if not errori else 'NO '} {nome}" + ("" if not errori else "  <- " + "; ".join(errori)))
    if errori:
        falliti.append(nome)
    return nuove


print("Guardiano del tunnel: casi simulati")

azzera()
prova("tunnel vivo: nessuna azione, nessuna riga nel diario",
      Mondo().installa(), esito="OK", righe=[], chiusure=0, lanci=0)
m = Mondo(salute=(MORTO, VIVO)).installa()
prova("intoppo di un attimo (NO poi OK dopo 90 s): nessuna riparazione",
      m, esito="OK", righe=[], chiusure=0, lanci=0, controlli=2)
m = Mondo(avvii=1).installa()
prova("avvio di Coco in corso: aspetta senza controllare",
      m, esito="avvio in corso: aspetto", righe=[], controlli=0)
m = Mondo(eta=(60,)).installa()
prova("tunnel acceso da 1 minuto: aspetta senza controllare",
      m, esito="tunnel appena acceso: aspetto", righe=[], controlli=0)
st_prima = g.STATO.read_text(encoding="utf-8")
m = Mondo(altri=1).installa()
prova("un altro guardiano al lavoro: esce senza scrivere", m, righe=[], controlli=0)
if g.STATO.read_text(encoding="utf-8") != st_prima:
    print("  NO  ...lo stato e' cambiato"); falliti.append("altro guardiano")

azzera()
m = Mondo(salute=(MORTO,), rete=False).installa()
prova("tunnel morto e rete assente: annota e non tocca nulla",
      m, esito="NO: rete assente", righe=["NON raggiungibile", "rete assente"], chiusure=0, lanci=0)
prova("...stesso guasto 5 minuti dopo: nessuna riga ripetuta",
      m, esito="NO: rete assente", righe=[], chiusure=0, lanci=0)
m = Mondo(salute=(MORTO, MORTO, VIVO)).installa()
prova("rete tornata, tunnel ancora morto: chiude, rilancia l'avvio, riparato",
      m, esito="OK (riparato)", righe=["chiuse 2 finestre", "riparato in"], chiusure=1, lanci=1)
if not g.LOG_PRECEDENTE.exists():
    print("  NO  ...il diario del tunnel morto non e' stato conservato"); falliti.append("diario precedente")
m = Mondo(salute=(MORTO,)).installa()
prova("di nuovo morto dopo pochi minuti: pausa di 20 minuti, nessuna riparazione",
      m, esito="NO: pausa tra due riparazioni", righe=["NON raggiungibile", "meno di 20 minuti"], chiusure=0, lanci=0)
prova("...ancora in pausa: nessuna riga ripetuta",
      m, esito="NO: pausa tra due riparazioni", righe=[], chiusure=0, lanci=0)
st = stato()
st["ultima_riparazione"] = (datetime.now() - timedelta(minutes=21)).strftime(g.FORMATO)
g.STATO.write_text(json.dumps(st), encoding="utf-8")
prova("passati 20 minuti: riprova, ma la riparazione non riesce",
      m, esito="NO: riparazione non riuscita", righe=["chiuse 2 finestre", "riparazione non riuscita"], chiusure=1, lanci=1)
m = Mondo().installa()
prova("poi torna raggiungibile: lo annota una volta",
      m, esito="OK", righe=["di nuovo raggiungibile"], chiusure=0, lanci=0)

azzera()
m = Mondo(salute=(MORTO, MORTO, VIVO), cuccia=False).installa()
prova("cuccia spenta: rilancia l'avvio senza chiudere il tunnel",
      m, esito="OK (riparato)", righe=["NON raggiungibile", "cuccia in locale non risponde", "riparato in"],
      chiusure=0, lanci=1)

azzera()
m = Mondo(salute=(MORTO, MORTO, VIVO), campanello=False).installa()
prova("riparato ma campanello non aggiornato: lo dice e lo segna",
      m, esito="OK, ma campanello NON aggiornato: riprovo al prossimo controllo",
      righe=["NON raggiungibile", "chiuse 2 finestre", "campanello NON risulta aggiornato"], chiusure=1, lanci=1)
m = Mondo(campanello=True).installa()
prova("...al controllo dopo risuona il campanello",
      m, esito="OK", righe=["campanello aggiornato al nuovo tentativo"], chiusure=0, lanci=1)
prova("...e poi non lo rifa' piu'", m, esito="OK", righe=[], lanci=1)

azzera()
m = Mondo(rete=False).installa()
g.salute = VERI["salute"]
g.TUNNEL_ATTUALE.write_text("https://prova-coco-inesistente.invalid\n", encoding="utf-8")
prova("controllo vero su un nome inesistente: motivo senza indirizzo",
      m, esito="NO: rete assente", righe=["nome del tunnel inesistente", "rete assente"])
g.TUNNEL_ATTUALE.write_text(FINTO + "\n", encoding="utf-8")


def guasto():
    raise RuntimeError("errore con dentro " + FINTO)


azzera()
Mondo().installa()
g.processi = guasto
prova("errore interno con un indirizzo nel testo: solo il tipo nel diario",
      None, codice=1, esito="errore interno del guardiano (RuntimeError)", righe=["errore interno del guardiano"])
prova("...lo stesso errore 5 minuti dopo: nessuna riga ripetuta",
      None, codice=1, righe=[])

print("\nProcessi veri, sola lettura (Windows PowerShell 5.1):")
avvii, altri, eta = VERI["processi"]()
print(f"  avvii di Coco in corso: {avvii} · altri guardiani: {altri} · cloudflared accesi: {len(eta)}"
      + (f" (il piu' giovane da {min(eta)} s)" if eta else ""))

shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{'Tutte le prove passate' if not falliti else 'PROVE FALLITE: ' + ', '.join(falliti)}")
sys.exit(1 if falliti else 0)
