# Rigenera TUTTE le frasi incise di Coco col campione attuale, tramite il servizio
# voce locale (porta 8788, deve essere acceso e caldo): le 4 frasi fisse in
# assets/voice/ e le 10 frasi del giorno di riserva in assets/frases/.
# Uso: python rigenera_frasi.py   (poi ricompilare l'APK)
import json, pathlib, shutil, subprocess, urllib.request

BASE = pathlib.Path(__file__).resolve().parent.parent
VOICE = BASE / "sorgenti/app/src/main/assets/voice"
FRASES = BASE / "sorgenti/app/src/main/assets/frases"
FFMPEG = shutil.which("ffmpeg") or r"C:\Users\docum\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe"

FISSE = {
    "saludo": "¡Miau! Soy Coco. Vamos paso a paso. ¿Qué hacemos hoy?",
    "aqui": "Miau. Estoy aquí, Marta.",
    "recordatorio": "Marta, tienes un recordatorio en Mi día. Un pequeño paso cada vez.",
    "navidad": "¡Miau! Soy Coco. ¡Feliz Navidad, Marta! Vamos paso a paso. ¿Qué hacemos hoy?",
}
DEL_DIA = [
    "Buenos días, Marta. Hoy no hace falta poder con todo: con un poquito ya está bien. Miau.",
    "Un pasito pequeño hoy vale más que un plan perfecto mañana. Yo estoy contigo.",
    "Si hoy pesa, respira despacio. Ya has salido de días más duros, y lo sabes.",
    "Hoy date permiso para descansar un ratito sin culpa. Te lo has ganado.",
    "Lo estás haciendo mejor de lo que crees. De verdad, miau.",
    "Hoy busca una cosa pequeña y bonita, y quédatela. Con eso basta.",
    "No corras: las cosas buenas también llegan andando despacio.",
    "Eres más fuerte de lo que te cuentas cuando estás cansada.",
    "Hoy, si puedes: un vaso de agua, un paseo cortito y algo que te guste. Lo demás puede esperar.",
    "Pase lo que pase hoy, aquí tienes un gato que te quiere. Miau.",
]

def genera(testo: str, mp3: pathlib.Path):
    req = urllib.request.Request("http://127.0.0.1:8788/voz",
        data=json.dumps({"text": testo}).encode(),
        headers={"content-type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=600) as r:
        wav = mp3.with_suffix(".wav"); wav.write_bytes(r.read())
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(wav),
                    "-codec:a", "libmp3lame", "-qscale:a", "4", str(mp3)], check=True)
    wav.unlink()

VOICE.mkdir(parents=True, exist_ok=True); FRASES.mkdir(parents=True, exist_ok=True)
for nome, testo in FISSE.items():
    print("frase fissa:", nome, flush=True); genera(testo, VOICE / f"{nome}.mp3")
indice = []
for i, testo in enumerate(DEL_DIA, 1):
    print(f"frase del día {i}/10", flush=True)
    f = f"frase{i:02d}.mp3"; genera(testo, FRASES / f); indice.append({"text": testo, "file": f})
(FRASES / "frases.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
print("FATTO. Ora ricompila l'APK (sorgenti/build-apk.sh) e reinstalla.")
