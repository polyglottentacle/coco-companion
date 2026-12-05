# Prova di voce-locale/elevenlabs_voz.py contro un ElevenLabs finto: niente rete, niente crediti, niente file veri.
# Configurazione e stato in una cartella temporanea (cancellata alla fine); voce del PC irraggiungibile apposta.
# Uso: python -I sorgenti/strumenti/prova_voce_veloce.py   (dopo ogni modifica alla voce veloce)
import json, locale, os, shutil, subprocess, sys, tempfile, threading, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STRUMENTO = Path(__file__).resolve().parents[2] / 'voce-locale' / 'elevenlabs_voz.py'
CHIAVE = 'sk_' + '0123456789abcdef' * 3  # finta, scritta a pezzi apposta
FRASE = '¡Miau! Soy Coco. Hoy vamos paso a paso, sin prisa: estoy aquí contigo.'
S = {'storia': [], 'n': 0, 'crediti': 1000, 'cabecera': True, 'borrado': 200, 'voci_create': 0, 'chiavi_ok': True}


class Finto(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, st, d):
        b = json.dumps(d).encode()
        self.send_response(st)
        self.send_header('content-type', 'application/json')
        self.send_header('content-length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _chiave(self):
        if self.headers.get('xi-api-key') != CHIAVE:
            S['chiavi_ok'] = False
            self._json(401, {'detail': {'status': 'invalid_api_key', 'message': 'Invalid API key'}})
            return False
        return True

    def do_GET(self):
        if not self._chiave():
            return
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path == '/v1/user/subscription':
            return self._json(200, {'tier': 'starter', 'status': 'active', 'character_count': S['crediti'], 'character_limit': 30000,
                                    'next_character_count_reset_unix': 1798761600, 'can_use_instant_voice_cloning': True})
        if u.path == '/v1/history':
            vid = q.get('voice_id', [None])[0]
            items = [i for i in reversed(S['storia']) if vid is None or i['voice_id'] == vid]
            return self._json(200, {'history': items, 'has_more': False, 'last_history_item_id': items[-1]['history_item_id'] if items else None})
        self._json(404, {'detail': 'no'})

    def do_POST(self):
        if not self._chiave():
            return
        u = urllib.parse.urlparse(self.path)
        corpo = self.rfile.read(int(self.headers.get('content-length', 0)))
        if u.path == '/v1/voices/add':
            if not (b'name="files"; filename="campione.wav"' in corpo and b'name="name"' in corpo and b'RIFF' in corpo):
                return self._json(422, {'detail': [{'loc': ['body', 'files'], 'msg': 'field required'}]})
            S['voci_create'] += 1
            return self._json(200, {'voice_id': 'vozfalsa123', 'requires_verification': False, 'library_voice_match': None})
        if u.path.startswith('/v1/text-to-speech/'):
            d = json.loads(corpo)
            assert urllib.parse.parse_qs(u.query)['output_format'] == ['pcm_24000'], u.query
            S['n'] += 1
            hid = f'h-{S["n"]}'
            S['storia'].append({'history_item_id': hid, 'text': d['text'], 'voice_id': u.path.rsplit('/', 1)[1], 'model_id': d['model_id']})
            S['crediti'] += len(d['text']) // 2  # mezzo credito a carattere, come dice il listino
            pcm = b'\x10\x00\xf0\xff' * 24000 * 2  # 4 s a 24 kHz, 16 bit mono
            self.send_response(200)
            self.send_header('content-type', 'audio/pcm')
            if S['cabecera']:
                self.send_header('history-item-id', hid)
            self.send_header('content-length', str(len(pcm)))
            self.end_headers()
            self.wfile.write(pcm)
            return
        self._json(404, {'detail': 'no'})

    def do_DELETE(self):
        if not self._chiave():
            return
        if S['borrado'] != 200:
            return self._json(S['borrado'], {'detail': 'errore finto'})
        hid = urllib.parse.unquote(self.path.rsplit('/', 1)[1])
        prima = len(S['storia'])
        S['storia'] = [i for i in S['storia'] if i['history_item_id'] != hid]
        self._json(200 if len(S['storia']) < prima else 404, {'status': 'ok'})


srv = ThreadingHTTPServer(('127.0.0.1', 0), Finto)
threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = Path(tempfile.mkdtemp(prefix='coco-eleven-'))
env = dict(os.environ, COCO_ELEVEN_URL=f'http://127.0.0.1:{srv.server_address[1]}', COCO_ELEVEN_CFG=str(tmp / 'voz-elevenlabs.json'),
           COCO_ELEVEN_ESTADO=str(tmp / 'voz-elevenlabs-estado.json'), COCO_ELEVEN_USCITE=str(tmp / 'uscite'),
           ELEVENLABS_API_KEY=CHIAVE, COCO_VOZ_URL='http://127.0.0.1:9/voz')


def lancia(*arg):
    r = subprocess.run([sys.executable, '-I', str(STRUMENTO), *arg], env=env, capture_output=True, text=True,
                       encoding=locale.getpreferredencoding(False), errors='replace', timeout=120)
    print(f'\n$ elevenlabs_voz.py {" ".join(arg)}   (uscita {r.returncode})')
    print((r.stdout + r.stderr).rstrip())
    assert CHIAVE not in r.stdout + r.stderr, 'LA CHIAVE E\' STATA STAMPATA'
    assert 'Soy Coco' not in r.stdout + r.stderr, 'UN TESTO E\' STATO STAMPATO'
    assert 'Traceback' not in r.stderr, 'ERRORE INATTESO'
    return r


def cfg():
    return json.loads((tmp / 'voz-elevenlabs.json').read_text(encoding='utf-8'))


def stato():
    p = tmp / 'voz-elevenlabs-estado.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}


try:
    lancia('stato')
    assert lancia('clona').returncode == 0 and cfg()['voice_id'] == 'vozfalsa123' and cfg()['activa'] is False and cfg()['tope_caracteres_mes'] == 25000
    assert lancia('clona').returncode == 1 and S['voci_create'] == 1          # non rifà la voce senza --di-nuovo
    assert lancia('accendi').returncode == 1 and cfg()['activa'] is False     # niente prova superata
    r = lancia('prova')                                                      # voce del PC irraggiungibile: confronto saltato
    assert r.returncode == 0 and 'PROVA SUPERATA' in r.stdout and 'confronto saltato' in r.stdout
    assert S['storia'] == [] and cfg()['prova_superata']['modelo'] == 'eleven_v4_turbo'
    assert cfg()['tope_caracteres_mes'] == 51000                             # 85% di 30.000 crediti a 0,5 per carattere
    assert (tmp / 'uscite' / 'prova-elevenlabs-eleven_v4_turbo.wav').stat().st_size > 1000
    assert stato()['caracteres'] == len(FRASE)
    assert lancia('accendi', '--tope', '0').returncode == 1 and cfg()['activa'] is False
    assert lancia('accendi').returncode == 0 and cfg()['activa'] is True     # PARA-MARTA (radice e consegna) cita ElevenLabs
    S['cabecera'] = False                                                    # senza numero nella risposta: la cerca nella cronologia
    r = lancia('prova', '--senza-locale', '--modello', 'eleven_flash_v2_5')
    assert r.returncode == 0 and 'PROVA SUPERATA' in r.stdout and S['storia'] == [] and cfg()['modelo'] == 'eleven_flash_v2_5'
    S['cabecera'] = True
    S['borrado'] = 500                                                       # cancellazione rotta: sospende
    r = lancia('prova', '--senza-locale')
    assert 'NON superata' in r.stdout and stato().get('suspendida') and len(S['storia']) == 1
    assert lancia('accendi').returncode == 1                                 # sospesa: non si accende
    assert lancia('riattiva').returncode == 1 and stato().get('suspendida')   # cronologia sporca: resta sospesa
    lancia('stato')
    assert lancia('pulisci').returncode == 0 and len(S['storia']) == 1     # senza --conferma conta e basta
    S['borrado'] = 200
    assert lancia('pulisci', '--conferma').returncode == 0 and S['storia'] == []
    assert lancia('riattiva').returncode == 0 and not stato().get('suspendida')
    assert lancia('spegni').returncode == 0 and cfg()['activa'] is False
    assert S['chiavi_ok']
    print('\nTUTTO COME PREVISTO: 0 crediti spesi, nessuna chiave o testo stampato.')
finally:
    srv.shutdown()
    shutil.rmtree(tmp, ignore_errors=True)
