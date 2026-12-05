# Genera le frasi di Coco con la voce di Emanuele (clonazione locale, zero cloud).
# Uso: python clona.py <campione.wav/m4a/mp3>
import sys, pathlib
import torchaudio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

campione = sys.argv[1]
out = pathlib.Path(__file__).parent / "uscite"; out.mkdir(exist_ok=True)

FRASI = {
    "saludo": "¡Miau! Soy Coco. Vamos paso a paso. ¿Qué hacemos hoy?",
    "aqui": "Miau. Estoy aquí, Marta.",
    "recordatorio": "Marta, tienes un recordatorio en Mi día. Un pequeño paso cada vez.",
}

model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
for nome, testo in FRASI.items():
    print("genero:", nome, flush=True)
    wav = model.generate(testo, language_id="es", audio_prompt_path=campione)
    torchaudio.save(str(out / f"{nome}.wav"), wav, model.sr)
print("FATTO —", out)
