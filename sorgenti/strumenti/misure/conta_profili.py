# Conteggi dei due profili nella cuccia, riconosciuti dall'impronta del codice (i codici non vengono mai stampati).
# Solo numeri: i messaggi di Marta non si leggono (promessa in PARA-MARTA.md, «Tus datos, claros»).
# Uso: python -I conta_profili.py
import hashlib, json, pathlib, sqlite3
db = r"C:\Users\docum\Projects\coco\sorgenti\server\coco.sqlite3"
c = sqlite3.connect("file:///" + db.replace("\\", "/") + "?mode=ro", uri=True)
for nome, f in (("Marta", "config-marta.json"), ("Prove", "config-prove.json")):
    pair = json.loads((pathlib.Path.home() / ".coco" / f).read_text(encoding="utf-8"))["pair"]
    p = c.execute("select id from pets where token_hash=?", (hashlib.sha256(pair.encode()).hexdigest(),)).fetchone()
    if not p: print(f"{nome}: profilo non trovato"); continue
    n = c.execute("select count(*) from messages where pet_id=?", (p[0],)).fetchone()[0]
    m = c.execute("select count(*) from memories where pet_id=?", (p[0],)).fetchone()[0]
    print(f"{nome}: {n} messaggi, {m} ricordi")
