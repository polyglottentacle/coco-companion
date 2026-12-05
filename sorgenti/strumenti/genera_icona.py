"""Genera l'icona di Coco dal personaggio approvato (assets/coco.png).

Uscite:
  res/mipmap-*/ic_launcher_fg.png     primo piano dell'icona adattiva (108 dp)
  res/mipmap-*/ic_launcher_mono.png   strato monocromatico (icone a tema, Android 13+)
  res/mipmap-anydpi-v26/ic_launcher*.xml, res/values/icona.xml
  res/drawable-*/ic_stat_coco.png     silhouette bianca per la barra di stato (24 dp)
  consegna/icona-coco-512.png         icona quadrata 512 px (Play Store)
  prove/icona-anteprima.png           anteprima con le maschere dei launcher
Uso: python -I sorgenti/strumenti/genera_icona.py
"""
import pathlib
from PIL import Image, ImageDraw, ImageFilter

BASE = pathlib.Path(__file__).resolve().parents[2]
RES = BASE / "sorgenti/app/src/main/res"
SRC = BASE / "sorgenti/app/src/main/assets/coco.png"
FONDO = (207, 235, 221, 255)  # menta chiaro: il bianco e nero di Coco risalta
DENSITA = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}

im = Image.open(SRC).convert("RGBA")

# Quadrato di origine attorno alla testa: lato 830 px -> 108 dp. La testa (~480 px) occupa ~60%
# della tela, dentro la zona sicura di 66 dp; i bordi del ritaglio cadono fuori dall'area visibile.
CX, CY, LATO = 690, 300, 830
def ritaglio():
    tela = Image.new("RGBA", (LATO, LATO), (0, 0, 0, 0))
    x0, y0 = CX - LATO // 2, CY - LATO // 2
    tela.alpha_composite(im, dest=(max(0, -x0), max(0, -y0)),
                         source=(max(0, x0), max(0, y0), min(im.width, x0 + LATO), min(im.height, y0 + LATO)))
    return tela
QUADRO = ritaglio()

# Occhi: centroidi dei pixel verde-giallo dell'iride nella zona della testa.
def occhi():
    px = im.load(); sx = [[], []]; sy = [[], []]
    for y in range(200, 450):
        for x in range(480, 940):
            r, g, b, a = px[x, y]
            if a > 200 and g > 110 and g > b + 40 and r > 70 and g > r * 0.95 and g - r < 90:
                i = 0 if x < 712 else 1; sx[i].append(x); sy[i].append(y)
    return [(sum(sx[i]) / len(sx[i]), sum(sy[i]) / len(sy[i])) for i in range(2)]
OCCHI = occhi()

def mono(quadro):
    """Strato a tema: il disegno tuxedo (pelo scuro opaco, muso bianco trasparente)."""
    out = Image.new("RGBA", quadro.size, (0, 0, 0, 0)); p = quadro.load(); o = out.load()
    for y in range(quadro.height):
        for x in range(quadro.width):
            r, g, b, a = p[x, y]
            lum = 0.3 * r + 0.59 * g + 0.11 * b
            o[x, y] = (255, 255, 255, int(a * max(0.0, min(1.0, (170 - lum) / 90))))
    return out

def silhouette():
    """Testa con orecchie, tagliata sotto il mento; occhi come fori. Bianco su trasparente."""
    alpha = im.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    testa = Image.new("L", im.size, 0); d = ImageDraw.Draw(testa)
    d.ellipse((400, 120, 1010, 590), fill=255)            # cranio e guance
    d.polygon([(400, 330), (450, 20), (640, 170)], fill=255)  # orecchio sinistro
    d.polygon([(780, 160), (960, 10), (1000, 330)], fill=255)  # orecchio destro
    sil = Image.new("L", im.size, 0); sil.paste(alpha, mask=testa)
    # chiusura (riempie la tacca tra le orecchie) poi apertura (toglie i baffi sottili ai bordi)
    sil = sil.filter(ImageFilter.GaussianBlur(14)).point(lambda v: 255 if v > 140 else 0)
    d2 = ImageDraw.Draw(sil)
    for ex, ey in OCCHI:
        d2.ellipse((ex - 46, ey - 40, ex + 46, ey + 40), fill=0)
    box = sil.getbbox(); sil = sil.crop(box)
    lato = max(sil.size) + 40
    q = Image.new("L", (lato, lato), 0); q.paste(sil, ((lato - sil.width) // 2, (lato - sil.height) // 2))
    out = Image.new("RGBA", q.size, (255, 255, 255, 0)); out.putalpha(q.filter(ImageFilter.GaussianBlur(1.2)))
    return out

SIL = silhouette()
# Strato a tema = la silhouette (il negativo del pelo sembrava un gatto con gli occhi rovesciati).
# Glifo al 56% della tela: dentro la zona sicura come chiedono le icone a tema.
MONO = Image.new("RGBA", QUADRO.size, (255, 255, 255, 0))
_g = round(QUADRO.width * 0.56); MONO.alpha_composite(SIL.resize((_g, _g), Image.LANCZOS), ((QUADRO.width - _g) // 2, (QUADRO.height - _g) // 2))
for nome, f in DENSITA.items():
    d = RES / f"mipmap-{nome}"; d.mkdir(parents=True, exist_ok=True)
    lato = round(108 * f)
    QUADRO.resize((lato, lato), Image.LANCZOS).save(d / "ic_launcher_fg.png", optimize=True)
    MONO.resize((lato, lato), Image.LANCZOS).save(d / "ic_launcher_mono.png", optimize=True)
    s = RES / f"drawable-{nome}"; s.mkdir(parents=True, exist_ok=True)
    SIL.resize((round(24 * f), round(24 * f)), Image.LANCZOS).save(s / "ic_stat_coco.png", optimize=True)

xml = ('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
       ' <background android:drawable="@color/coco_icona_fondo"/>\n <foreground android:drawable="@mipmap/ic_launcher_fg"/>\n'
       ' <monochrome android:drawable="@mipmap/ic_launcher_mono"/>\n</adaptive-icon>\n')
a = RES / "mipmap-anydpi-v26"; a.mkdir(parents=True, exist_ok=True)
(a / "ic_launcher.xml").write_text(xml, encoding="utf-8"); (a / "ic_launcher_round.xml").write_text(xml, encoding="utf-8")
(RES / "values").mkdir(exist_ok=True)
(RES / "values/icona.xml").write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n <color name="coco_icona_fondo">#CFEBDD</color>\n</resources>\n', encoding="utf-8")

# Icona 512 per il Play Store e anteprima con le maschere dei launcher.
def composta(lato):
    t = Image.new("RGBA", (lato, lato), FONDO); t.alpha_composite(QUADRO.resize((lato, lato), Image.LANCZOS)); return t
(BASE / "consegna").mkdir(exist_ok=True)
composta(512).save(BASE / "consegna/icona-coco-512.png")
icon = composta(432)
fogli = []
for forma in ("cerchio", "squircle", "quadrato"):
    m = Image.new("L", (432, 432), 0); d = ImageDraw.Draw(m)
    if forma == "cerchio": d.ellipse((72, 72, 360, 360), fill=255)
    elif forma == "squircle": d.rounded_rectangle((72, 72, 360, 360), radius=110, fill=255)
    else: d.rounded_rectangle((72, 72, 360, 360), radius=40, fill=255)
    t = Image.new("RGBA", (432, 432), (40, 44, 52, 255)); t.paste(icon, mask=m); fogli.append(t.crop((52, 52, 380, 380)))
barra = Image.new("RGBA", (328, 328), (20, 22, 26, 255)); s96 = SIL.resize((96, 96), Image.LANCZOS)
barra.alpha_composite(s96, (40, 40)); barra.alpha_composite(SIL.resize((48, 48), Image.LANCZOS), (160, 64))
temi = Image.new("RGBA", (432, 432), (60, 72, 120, 255)); mm = MONO.resize((432, 432))
tinta = Image.new("RGBA", (432, 432), (200, 215, 255, 255)); temi.paste(tinta, mask=mm.getchannel("A"))
mt = Image.new("L", (432, 432), 0); ImageDraw.Draw(mt).ellipse((72, 72, 360, 360), fill=255)
t2 = Image.new("RGBA", (432, 432), (40, 44, 52, 255)); t2.paste(temi, mask=mt); fogli += [t2.crop((52, 52, 380, 380)), barra]
foglio = Image.new("RGBA", (328 * 5 + 40, 328), (255, 255, 255, 255))
for i, f in enumerate(fogli): foglio.paste(f, (i * 338, 0))
foglio.save(BASE / "prove/icona-anteprima.png")
print("occhi trovati:", [(round(x), round(y)) for x, y in OCCHI])
print("FATTO: mipmap, silhouette, icona 512, anteprima")
