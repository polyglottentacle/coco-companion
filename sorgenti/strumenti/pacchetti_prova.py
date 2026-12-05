"""Crea i pacchetti di prova per il blocco G (episodi): uno valido, uno valido con cartella in cima,
e quattro difettosi (troncato, percorso ../, griglia sbagliata, senza pet.json).
Uso: python -I sorgenti/strumenti/pacchetti_prova.py <cartella di uscita>"""
import io, json, pathlib, sys, zipfile

BASE = pathlib.Path(__file__).resolve().parents[2]
PETS = BASE / "sorgenti/app/src/main/assets/pets"
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)

clasico = json.loads((PETS / "coco/pet.json").read_text(encoding="utf-8"))
clasico.update(id="coco-clasico", displayName="Coco clásico (sin gorro)", version=1, minApp=18,
               description="Coco de siempre, sin el traje de Navidad.")
sheet = (PETS / "coco/spritesheet.png").read_bytes()

def zip_bytes(voci):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dati in voci: z.writestr(nome, dati)
    return b.getvalue()

pacchetti = {
    "coco-clasico.zip": zip_bytes([("pet.json", json.dumps(clasico, ensure_ascii=False)), ("spritesheet.png", sheet)]),
    "coco-clasico-cartella.zip": zip_bytes([("coco-clasico/pet.json", json.dumps(dict(clasico, version=2), ensure_ascii=False)), ("coco-clasico/spritesheet.png", sheet)]),
    "rotto-ruta.zip": zip_bytes([("pet.json", json.dumps(clasico)), ("../fuera.json", "{}"), ("spritesheet.png", sheet)]),
    "rotto-cuadricula.zip": zip_bytes([("pet.json", json.dumps(dict(clasico, frame={"width": 256, "height": 256, "columns": 4, "rows": 6}))), ("spritesheet.png", sheet)]),
    "rotto-sin-pet.zip": zip_bytes([("spritesheet.png", sheet)]),
    # 31 MB di zeri: compressi sono pochi KB, ma estratti superano il limite di 30 MB (bomba zip)
    "rotto-grande.zip": zip_bytes([("pet.json", "{}"), ("enorme.png", b"\0" * (31 << 20))]),
    # un pacchetto porta solo dati: niente codice eseguibile
    "rotto-ejecutable.zip": zip_bytes([("pet.json", "{}"), ("classes.dex", b"dex\n035\0")]),
}
valido = pacchetti["coco-clasico.zip"]
pacchetti["rotto-truncado.zip"] = valido[: int(len(valido) * 0.6)]
for nome, dati in pacchetti.items():
    (out / nome).write_bytes(dati); print(f"{nome:28s} {len(dati):>9,d} byte")
