# Scarica i pesi del modello multilingue (prima volta ~2-3 GB) e conferma che il motore parte.
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
print("MODELLO PRONTO — sample rate:", model.sr)
