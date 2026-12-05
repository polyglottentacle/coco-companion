"""Servicio local de voz: Chatterbox con la voz clonada de Emanuele.
Escucha SOLO en 127.0.0.1:8788; la cuccia (server.py) le reenvía los textos.
Las peticiones se atienden en cola: en CPU cada frase tarda decenas de segundos — estilo audio de WhatsApp.
"""
import io, json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
import torchaudio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

CAMPIONE = os.getenv('COCO_VOZ_CAMPIONE', os.path.join(os.path.dirname(__file__), 'campione.wav'))
print('Cargando modelo (primera vez: minutos)…', flush=True)
MODEL = ChatterboxMultilingualTTS.from_pretrained(device='cpu')
# Il campione si analizza UNA volta all'avvio: passandolo a ogni generate() costava ~40 s fissi per frase.
# Stesso campione, stesso condizionamento: la voce resta identica.
MODEL.prepare_conditionals(CAMPIONE)
print('VOZ LISTA — 127.0.0.1:8788 — campione:', CAMPIONE, flush=True)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass  # niente contenuti nei log
    def do_POST(self):
        if self.path != '/voz':
            self.send_error(404); return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            text = json.loads(self.rfile.read(size))['text'][:600]
            wav = MODEL.generate(text, language_id='es')
            buf = io.BytesIO(); torchaudio.save(buf, wav, MODEL.sr, format='wav')
            b = buf.getvalue()
            self.send_response(200)
            self.send_header('Content-Type', 'audio/wav')
            self.send_header('Content-Length', str(len(b)))
            self.end_headers(); self.wfile.write(b)
        except Exception as e:
            self.send_error(500, str(e)[:120])

if __name__ == '__main__':
    HTTPServer(('127.0.0.1', 8788), H).serve_forever()
