# Prima del commit: nessun codice di abbinamento, chiave o indirizzo del tunnel nei file che entrano in git.
# Non stampa mai i codici: dice solo in quale file compare qualcosa.
import json, os, pathlib, re, subprocess
R = pathlib.Path(r"C:\Users\docum\Projects\coco")
out = subprocess.run(["git", "-C", str(R), "status", "--porcelain", "--untracked-files=all"], capture_output=True, text=True, encoding="utf-8").stdout
# Le righe con D (tolte dall'indice o cancellate) non entrano in git: si saltano, anche se il file resta sul disco.
files = [l[3:].strip().strip('"') for l in out.splitlines() if l and "D" not in l[:2]]
uscite = [l[3:].strip().strip('"') for l in out.splitlines() if l and "D" in l[:2]]
if uscite:
    print("escono da git (non controllati): " + ", ".join(uscite))
segreti = {}
for nome in ("config-marta.json", "config-prove.json"):
    segreti["codice " + nome] = json.loads((pathlib.Path.home() / ".coco" / nome).read_text(encoding="utf-8"))["pair"].encode()
# Le chiavi vere (dall'ambiente o dalle variabili utente di Windows), cercate cosi' come sono e mai stampate.
for nome in ("ANTHROPIC_API_KEY", "ELEVENLABS_API_KEY"):
    k = os.getenv(nome, "")
    if not k and os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
                k = str(winreg.QueryValueEx(h, nome)[0])
        except OSError:
            k = ""
    if len(k.strip()) >= 20:
        segreti["chiave " + nome] = k.strip().encode()
# api.trycloudflare.com e' il servizio pubblico che crea i tunnel (il guardiano lo usa per sapere se c'e' rete): non e' un indirizzo di Coco.
schemi = {"indirizzo trycloudflare": re.compile(rb"(?<![a-z0-9-])(?!api\.)[a-z0-9-]+\.trycloudflare\.com"), "chiave Anthropic": re.compile(rb"sk-ant-[A-Za-z0-9_-]{8,}"),
          "chiave ElevenLabs": re.compile(rb"(?<![A-Za-z0-9_])sk_[A-Za-z0-9]{32,}")}
trovati = 0
for f in files:
    p = R / f
    if not p.is_file():
        continue
    b = p.read_bytes()
    for nome, s in segreti.items():
        if s and s in b:
            print(f"ATTENZIONE: {nome} dentro {f}"); trovati += 1
    for nome, rx in schemi.items():
        if rx.search(b):
            print(f"ATTENZIONE: {nome} dentro {f}"); trovati += 1
print(f"file controllati: {len(files)} · problemi: {trovati}")
