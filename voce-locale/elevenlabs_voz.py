# -*- coding: utf-8 -*-
"""Voce veloce di Coco con ElevenLabs: lo strumento di Emanuele (solo libreria standard, niente da installare).

Dalla cartella del progetto, con il Python di sistema:
  python -I voce-locale\\elevenlabs_voz.py stato                 chiave (solo se c'è), voce, contatori del mese, piano
  python -I voce-locale\\elevenlabs_voz.py clona                 crea il clone della voce dal campione (voce-locale\\campione.wav)
  python -I voce-locale\\elevenlabs_voz.py prova                 una frase vera (pochi crediti), poi la cancella dalla cronologia
  python -I voce-locale\\elevenlabs_voz.py accendi [--tope N]    da qui Coco parla con ElevenLabs (la voce del PC resta di riserva)
  python -I voce-locale\\elevenlabs_voz.py spegni                torna la voce del PC
  python -I voce-locale\\elevenlabs_voz.py pulisci [--conferma]  conta (e con --conferma cancella) gli audio rimasti nella cronologia
  python -I voce-locale\\elevenlabs_voz.py riattiva              dopo una sospensione, quando la cronologia è pulita

La chiave arriva da ELEVENLABS_API_KEY (la salva salva-chiave-voce.ps1) e non si stampa mai.
I testi delle risposte di Coco non si stampano mai: solo numeri.
Usa le funzioni della cuccia (sorgenti/server/server.py): stessa richiesta, stessi file, stessa cancellazione.
"""
import argparse, datetime as dt, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, uuid, wave
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADICE / 'sorgenti' / 'server'))
import server as cuccia  # noqa: E402  (stessi percorsi: ~/.coco/voz-elevenlabs.json e voz-elevenlabs-estado.json)

FRASE_PROVA = '¡Miau! Soy Coco. Hoy vamos paso a paso, sin prisa: estoy aquí contigo.'
NOME_VOCE = 'Coco - voce di Emanuele'
CAMPIONE = RADICE / 'voce-locale' / 'campione.wav'
USCITE = Path(os.getenv('COCO_ELEVEN_USCITE', str(RADICE / 'voce-locale' / 'uscite')))
CARTE = (RADICE / 'PARA-MARTA.md', RADICE / 'consegna' / 'v1.5.0' / 'PARA-MARTA.md')
TOPE = 25000  # caratteri al mese finché la prova non misura il costo: stanno nei 30.000 crediti dello Starter anche a 1 credito per carattere


def esci(messaggio, codice=1):
    print(messaggio)
    sys.exit(codice)


def mese():
    return dt.date.today().strftime('%Y-%m')


def maschera(voice_id):
    return voice_id[:4] + '...'


def chiave():
    k = cuccia._clave_rapida().strip()
    if not k:
        esci('Manca la chiave ELEVENLABS_API_KEY: prima lancia salva-chiave-voce.ps1 (la chiave non passa da Claude).')
    return k


def leggi_cfg():
    try:
        c = json.loads(cuccia.ELEVEN_CFG.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        esci(f'{cuccia.ELEVEN_CFG} non si legge: correggilo o spostalo, poi riprova.')
    return c if isinstance(c, dict) else {}


def scrivi_json(percorso, dati):
    percorso.parent.mkdir(parents=True, exist_ok=True)
    tmp = percorso.with_suffix('.tmp')
    tmp.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, percorso)


def chiama(key, metodo, percorso, dati=None, tipo=None, timeout=30):
    '''(stato HTTP, intestazioni, corpo): gli errori HTTP tornano come risposta, non come eccezione.'''
    h = {'xi-api-key': key}
    if tipo:
        h['content-type'] = tipo
    req = urllib.request.Request(cuccia.ELEVEN_URL + percorso, data=dati, headers=h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers, r.read(16_000_000)
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read(4000)


def errore(corpo):
    '''Il messaggio di ElevenLabs in breve (una chiave, se mai comparisse, viene mascherata).'''
    try:
        d = json.loads(corpo)
        if isinstance(d, dict):
            d = d.get('detail', d)
        if isinstance(d, dict):
            testo = str(d.get('message') or d.get('status') or json.dumps(d, ensure_ascii=False))
        else:
            testo = json.dumps(d, ensure_ascii=False)
    except ValueError:
        testo = corpo.decode('utf-8', 'replace')
    return re.sub(r'sk_[A-Za-z0-9]{6,}', 'sk_...', testo).strip()[:300]


def cronologia(key, voice_id):
    '''Audio fatti con la voce di Coco: ([(id, testo)], 200, b'') oppure (None, stato, corpo).
    I testi servono solo a riconoscere la frase di prova e restano in memoria: mai stampati.'''
    voci, dopo = [], None
    for _ in range(50):  # al massimo 50 pagine da 1000
        q = {'voice_id': voice_id, 'page_size': 1000}
        if dopo:
            q['start_after_history_item_id'] = dopo
        st, _, corpo = chiama(key, 'GET', '/v1/history?' + urllib.parse.urlencode(q))
        if st != 200:
            return None, st, corpo
        d = json.loads(corpo)
        pezzi = [i for i in (d.get('history') or []) if isinstance(i, dict) and i.get('history_item_id')]
        # Si filtra anche qui: mai toccare audio di altre voci, anche se il filtro del sito non funzionasse.
        voci += [(i['history_item_id'], i.get('text')) for i in pezzi if i.get('voice_id') in (None, voice_id)]
        if not d.get('has_more') or not pezzi:
            break
        dopo = d.get('last_history_item_id') or pezzi[-1]['history_item_id']
    return voci, 200, b''


def crediti_usati(key):
    st, _, corpo = chiama(key, 'GET', '/v1/user/subscription')
    if st != 200:
        return None
    try:
        return int(json.loads(corpo).get('character_count'))
    except (TypeError, ValueError):
        return None


def durata_wav(p):
    try:
        with wave.open(str(p)) as w:
            return w.getnframes() / w.getframerate()
    except (wave.Error, EOFError, OSError):
        return None


def multipart(campi, nome_campo_file, files):
    confine = 'coco' + uuid.uuid4().hex
    b = io.BytesIO()
    for nome, valore in campi.items():
        b.write(f'--{confine}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n{valore}\r\n'.encode('utf-8'))
    for p in files:
        tipo = {'.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.ogg': 'audio/ogg', '.flac': 'audio/flac'}.get(p.suffix.lower(), 'application/octet-stream')
        b.write(f'--{confine}\r\nContent-Disposition: form-data; name="{nome_campo_file}"; filename="{p.name}"\r\nContent-Type: {tipo}\r\n\r\n'.encode('utf-8'))
        b.write(p.read_bytes())
        b.write(b'\r\n')
    b.write(f'--{confine}--\r\n'.encode('utf-8'))
    return b.getvalue(), 'multipart/form-data; boundary=' + confine


# --- comandi ---------------------------------------------------------------------------------------------

def stato(a):
    k = cuccia._clave_rapida().strip()
    print('Chiave ElevenLabs:', f'presente ({len(k)} caratteri)' if k else 'ASSENTE (lancia salva-chiave-voce.ps1)')
    c = leggi_cfg()
    tope = int(c.get('tope_caracteres_mes', TOPE))
    if not c.get('voice_id'):
        print('Voce di Coco su ElevenLabs: non ancora creata (comando: clona)')
    else:
        print(f"Voce di Coco: {maschera(c['voice_id'])} · {'ACCESA' if c.get('activa') is True else 'spenta'} · modello {c.get('modelo')} · {c.get('formato')} · lingua {c.get('idioma')}")
        p = c.get('prova_superata')
        print('Prova:', f"superata il {p.get('quando')} ({p.get('modelo')}, audio in {p.get('secondi')} s)" if isinstance(p, dict) else 'non ancora (comando: prova)')
    e = cuccia._lee_estado()
    usati = int(e.get('caracteres', 0)) if e.get('mes') == mese() else 0
    print(f'Questo mese: {usati} caratteri su {tope} (tetto della cuccia: oltre, parla la voce del PC)')
    if e.get('mes') == mese() and e.get('fallos'):
        print('Problemi questo mese:', ', '.join(f'{n} {v}' for n, v in sorted(e['fallos'].items())), '· ultimo', e.get('ultimo_fallo'))
    if e.get('suspendida'):
        print(f"SOSPESA dal {e.get('suspendida_desde')}: {e['suspendida']} -> controlla con pulisci, poi riattiva")
    if not k:
        return
    st, _, corpo = chiama(k, 'GET', '/v1/user/subscription')
    if st == 200:
        s = json.loads(corpo)
        print(f"Piano ElevenLabs: {s.get('tier')} ({s.get('status')}) · crediti usati {s.get('character_count')} su {s.get('character_limit')}")
        if s.get('next_character_count_reset_unix'):
            print('   i crediti ripartono il', dt.datetime.fromtimestamp(int(s['next_character_count_reset_unix'])).strftime('%d/%m/%Y'))
        if 'can_use_instant_voice_cloning' in s:
            print('   clonazione della voce:', 'sì' if s['can_use_instant_voice_cloning'] else 'NO (serve almeno lo Starter)')
    elif st in (401, 403):
        print(f'Piano ElevenLabs: la chiave non può leggerlo ({errore(corpo)}). Per la voce non serve; per vedere i crediti, permesso User in lettura.')
    else:
        print(f'Piano ElevenLabs: non letto (HTTP {st})')
    if c.get('voice_id'):
        voci, st, corpo = cronologia(k, c['voice_id'])
        if voci is None:
            print(f'Cronologia: non letta (HTTP {st}: {errore(corpo)}). Alla chiave serve il permesso History in scrittura.')
        else:
            print(f'Audio con la voce di Coco nella cronologia di ElevenLabs: {len(voci)}' + (' (dovrebbero essere 0: vedi pulisci)' if voci else ''))


def clona(a):
    k = chiave()
    c = leggi_cfg()
    if c.get('voice_id') and not a.di_nuovo:
        esci(f"La voce di Coco esiste già ({maschera(c['voice_id'])}). Per rifarla: clona --di-nuovo (la vecchia resta sul sito, dove si può cancellare).")
    campioni = [Path(p) for p in a.campione] if a.campione else [CAMPIONE]
    for p in campioni:
        if not p.is_file():
            esci(f'Campione non trovato: {p}')
    durate = [durata_wav(p) for p in campioni]
    if all(d is not None for d in durate):
        totale = sum(durate)
        print(f'Campione: {len(campioni)} file, {totale:.0f} secondi di voce.')
        if totale < 60:
            print('Nota: è corto. Con una registrazione più lunga e pulita il clone somiglia di più; si rifà con: clona --di-nuovo --campione file1.wav file2.wav')
    campi = {'name': NOME_VOCE, 'description': 'Voce di Coco, il gatto compagno di Marta: clone dal campione di Emanuele.'}
    errori = []
    for nome_campo in ('files', 'files[]'):  # se il sito volesse l'altro nome, ci riprova: senza voce creata non costa nulla
        dati, tipo = multipart(campi, nome_campo, campioni)
        st, _, corpo = chiama(k, 'POST', '/v1/voices/add', dati, tipo, timeout=180)
        if st == 200:
            break
        errori.append(f'HTTP {st}: {errore(corpo)}')
        if not (st in (400, 422) and b'files' in corpo.lower()):
            break
    if st != 200:
        esci('ElevenLabs non ha creato la voce: ' + ' / poi, con l\'altro nome del campo: '.join(errori)
             + ('\nIl piano gratuito non clona le voci: serve almeno lo Starter. Alla chiave serve anche il permesso Voices in scrittura.' if st in (401, 402, 403) else ''))
    d = json.loads(corpo)
    vid = d.get('voice_id')
    if not isinstance(vid, str) or not vid:
        esci('Risposta senza voice_id: niente salvato.')
    c.update(voice_id=vid, activa=False, creata=dt.datetime.now().isoformat(timespec='seconds'))
    for nome, valore in (('modelo', 'eleven_v4_turbo'), ('formato', 'pcm_24000'), ('idioma', 'es'), ('tope_caracteres_mes', TOPE)):
        c.setdefault(nome, valore)
    c.pop('prova_superata', None)
    scrivi_json(cuccia.ELEVEN_CFG, c)
    print(f'Voce creata: {maschera(vid)} ("{NOME_VOCE}"), per ora spenta. Configurazione: {cuccia.ELEVEN_CFG}')
    if d.get('requires_verification'):
        print('ElevenLabs chiede di verificare la voce prima di usarla: su elevenlabs.io apri Voices, cerca "' + NOME_VOCE + '" e segui le istruzioni.')
    if d.get('library_voice_match'):
        print('ElevenLabs dice che il campione somiglia a una voce protetta della sua libreria: serve la verifica sul sito.')
    print('Prossimo passo: prova')


def prova(a):
    k = chiave()
    c = leggi_cfg()
    if not c.get('voice_id'):
        esci('Prima serve la voce di Coco: clona')
    modello = a.modello or c.get('modelo', 'eleven_v4_turbo')
    req, fmt, voice_id = cuccia._peticion_rapida(dict(c, modelo=modello), k, FRASE_PROVA)
    prima, st, corpo = cronologia(k, voice_id)
    if prima is None:
        esci(f'La chiave non legge la cronologia (HTTP {st}: {errore(corpo)}). Le serve il permesso History in scrittura: senza, la cuccia non potrebbe cancellare gli audio.')
    print(f'Modello {modello}, formato {fmt}. Audio con la voce di Coco già nella cronologia: {len(prima)}')
    crediti_prima = crediti_usati(k)
    borrati_prima = int((cuccia._lee_estado().get('fallos') or {}).get('borrado', 0))
    inizio = int(time.time())
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            audio = r.read(16_000_000)
            hid = r.headers.get('history-item-id') or ''
            tipo = r.headers.get('content-type', '?')
    except urllib.error.HTTPError as e:
        esci(f'ElevenLabs ha risposto HTTP {e.code}: {errore(e.read(4000))}')
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        cuccia._borra_de_cronologia(k, voice_id, '', FRASE_PROVA, inizio, obligatorio=False)
        esci(f'Rete: nessuna risposta da ElevenLabs ({e.__class__.__name__}). Riprova tra poco.')
    secondi = time.perf_counter() - t0
    cuccia._anota(caracteres=len(FRASE_PROVA))
    print(f"Audio arrivato in {secondi:.1f} s ({len(audio)} byte, {tipo}); numero per cancellarlo nella risposta: {'sì' if hid else 'no, la cuccia lo cerca nella cronologia'}")
    esiti = {}
    wav = cuccia._a_wav(audio, fmt)
    if wav is None:
        esiti['audio'] = False
        print(f'NO: l\'audio non è nel formato {fmt} chiesto: la cuccia userebbe la voce del PC.')
    else:
        with wave.open(io.BytesIO(wav)) as w:
            canali, bit, hz = w.getnchannels(), 8 * w.getsampwidth(), w.getframerate()
            durata = w.getnframes() / hz
        USCITE.mkdir(parents=True, exist_ok=True)
        dest = USCITE / f'prova-elevenlabs-{modello}.wav'
        dest.write_bytes(wav)
        esiti['audio'] = canali == 1 and bit == 16 and 2 <= durata <= 20
        print(f"{'OK' if esiti['audio'] else 'NO'}: WAV {canali} canale, {bit} bit, {hz} Hz, {durata:.1f} secondi -> {dest}")
    # La stessa cancellazione della cuccia: se non riesce, la voce veloce si sospende proprio come nella cuccia.
    cuccia._borra_de_cronologia(k, voice_id, hid, FRASE_PROVA, inizio)
    time.sleep(3)
    dopo, st, corpo = cronologia(k, voice_id)
    e = cuccia._lee_estado()
    fallita = int((e.get('fallos') or {}).get('borrado', 0)) > borrati_prima
    if dopo is None:
        esiti['cancellata'] = False
        print(f'NO: cronologia non riletta (HTTP {st}: {errore(corpo)})')
    else:
        rimasti = sum(1 for _, t in dopo if t == FRASE_PROVA)
        esiti['cancellata'] = rimasti == 0 and not fallita
        print(f"{'OK' if esiti['cancellata'] else 'NO'}: dopo la cancellazione, audio con la voce di Coco nella cronologia: {len(dopo)} (della prova: {rimasti})")
    if fallita:
        print(f"Cancellazione non riuscita: voce veloce SOSPESA ({e.get('suspendida')}). Poi: pulisci --conferma e riattiva.")
    tope = None
    time.sleep(2)  # i crediti del piano si aggiornano poco dopo
    crediti_dopo = crediti_usati(k) if crediti_prima is not None else None
    if crediti_prima is not None and crediti_dopo is not None and crediti_dopo > crediti_prima:
        costo = (crediti_dopo - crediti_prima) / len(FRASE_PROVA)
        st, _, corpo = chiama(k, 'GET', '/v1/user/subscription')
        piano = json.loads(corpo).get('character_limit') if st == 200 else None
        print(f'Costo misurato: {crediti_dopo - crediti_prima} crediti per {len(FRASE_PROVA)} caratteri ({costo:.2f} per carattere).')
        if piano and 0.2 <= costo <= 2.0:
            tope = int(int(piano) * 0.85 / costo)  # l'85% dei crediti del piano, al costo misurato
    else:
        print('Costo per carattere: non misurato (i crediti del piano non si leggono o non sono ancora aggiornati).')
    if all(esiti.values()):
        c.update(modelo=modello, prova_superata={'quando': dt.datetime.now().isoformat(timespec='seconds'), 'modelo': modello, 'formato': fmt, 'secondi': round(secondi, 1)})
        if tope:
            c['tope_caracteres_mes'] = tope
        scrivi_json(cuccia.ELEVEN_CFG, c)
        print(f"Tetto della cuccia: {c.get('tope_caracteres_mes', TOPE)} caratteri al mese"
              + (" (l'85% dei crediti del piano al costo misurato)." if tope else ' (prudente: il costo non è misurato).'))
        print('PROVA SUPERATA. Ascolta il file; se la voce ti piace: accendi')
    else:
        print("Prova NON superata: la configurazione resta com'era.")
    if a.senza_locale:
        return
    print('Ora la stessa frase con la voce del PC, per il confronto (in CPU può volerci qualche minuto)...', flush=True)
    t0 = time.perf_counter()
    try:
        locale = cuccia._voz_local(FRASE_PROVA, timeout=900)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        print(f'Voce del PC non raggiungibile ({e.__class__.__name__}): confronto saltato.')
        return
    dest = USCITE / 'prova-locale.wav'
    dest.write_bytes(locale)
    print(f'Voce del PC: {time.perf_counter() - t0:.0f} s -> {dest}')


def accendi(a):
    if a.tope is not None and not 0 < a.tope <= 1_000_000:
        esci('Il tetto va da 1 a 1.000.000 caratteri al mese.')
    chiave()
    c = leggi_cfg()
    if not c.get('voice_id'):
        esci('Prima: clona, poi prova.')
    p = c.get('prova_superata')
    if not isinstance(p, dict) or p.get('modelo') != c.get('modelo') or p.get('formato') != c.get('formato'):
        esci('Prima serve una prova superata con questo modello e questo formato: prova')
    for carta in CARTE:
        if not carta.is_file() or 'ElevenLabs' not in carta.read_text(encoding='utf-8'):
            esci(f'{carta.relative_to(RADICE)} non parla ancora di ElevenLabs: Marta deve saperlo prima che le risposte di Coco passino da lì.')
    e = cuccia._lee_estado()
    if e.get('suspendida'):
        esci(f"La voce veloce è sospesa ({e['suspendida']}): prima pulisci e riattiva.")
    if a.tope is not None:
        c['tope_caracteres_mes'] = a.tope
    c['activa'] = True
    scrivi_json(cuccia.ELEVEN_CFG, c)
    print(f"ACCESA: dal prossimo audio Coco parla con ElevenLabs, fino a {c.get('tope_caracteres_mes', TOPE)} caratteri al mese.")
    print('Se ElevenLabs non risponde, finisce i crediti o non cancella un audio, torna da sola la voce del PC. Per spegnerla: spegni')


def spegni(a):
    c = leggi_cfg()
    if not c:
        esci('Niente da spegnere: la voce veloce non è mai stata configurata.', 0)
    c['activa'] = False
    scrivi_json(cuccia.ELEVEN_CFG, c)
    print('Spenta: da adesso parla la voce del PC.')


def pulisci(a):
    k = chiave()
    c = leggi_cfg()
    if not c.get('voice_id'):
        esci('Nessuna voce di Coco configurata: niente da pulire.', 0)
    voci, st, corpo = cronologia(k, c['voice_id'])
    if voci is None:
        esci(f'Cronologia non letta (HTTP {st}: {errore(corpo)}).')
    print(f'Audio con la voce di Coco nella cronologia di ElevenLabs: {len(voci)}')
    if not voci:
        return
    if not a.conferma:
        esci('Per cancellarli tutti (definitivo, anche quelli fatti da te sul sito con questa voce): pulisci --conferma', 0)
    tolti = falliti = 0
    for hid, _ in voci:
        st, _, _ = chiama(k, 'DELETE', '/v1/history/' + urllib.parse.quote(hid, safe=''))
        if st == 200:
            tolti += 1
        else:
            falliti += 1
    print(f'Cancellati {tolti}, non riusciti {falliti}.')


def riattiva(a):
    k = chiave()
    c = leggi_cfg()
    e = cuccia._lee_estado()
    if not e.get('suspendida'):
        esci('Non è sospesa: niente da fare.', 0)
    if c.get('voice_id'):
        voci, st, corpo = cronologia(k, c['voice_id'])
        if voci is None:
            esci(f'Cronologia non letta (HTTP {st}): resta sospesa.')
        if voci:
            esci(f'Audio con la voce di Coco ancora nella cronologia: {len(voci)}. Prima pulisci --conferma, poi riattiva.')
    e.pop('suspendida', None)
    e.pop('suspendida_desde', None)
    with cuccia.LOCK_RAPIDA:
        scrivi_json(cuccia.ELEVEN_ESTADO, e)
    print('Riattivata: la cronologia è pulita e la voce veloce riparte' + (' (è accesa).' if c.get('activa') is True else ' quando la accendi.'))


def main():
    try:
        sys.stdout.reconfigure(errors='replace')
    except AttributeError:
        pass
    p = argparse.ArgumentParser(description="Voce veloce di Coco con ElevenLabs (istruzioni all'inizio di questo file).")
    sub = p.add_subparsers(dest='comando', required=True)
    sub.add_parser('stato', help='cosa c\'è e quanto si è usato')
    cl = sub.add_parser('clona', help='crea il clone della voce dal campione')
    cl.add_argument('--campione', nargs='+', help='uno o più file audio (predefinito: voce-locale/campione.wav)')
    cl.add_argument('--di-nuovo', action='store_true', help='rifà la voce anche se esiste già')
    pr = sub.add_parser('prova', help='una frase vera, controllata e cancellata dalla cronologia')
    pr.add_argument('--modello', help='prova un altro modello (es. eleven_flash_v2_5); se passa, diventa quello della cuccia')
    pr.add_argument('--senza-locale', action='store_true', help='salta il confronto con la voce del PC')
    ac = sub.add_parser('accendi', help='Coco parla con ElevenLabs')
    ac.add_argument('--tope', type=int, help='caratteri al mese (predefinito 25000)')
    sub.add_parser('spegni', help='torna la voce del PC')
    pu = sub.add_parser('pulisci', help='audio con la voce di Coco rimasti nella cronologia')
    pu.add_argument('--conferma', action='store_true', help='li cancella davvero (definitivo)')
    sub.add_parser('riattiva', help='toglie la sospensione, se la cronologia è pulita')
    a = p.parse_args()
    comandi = {'stato': stato, 'clona': clona, 'prova': prova, 'accendi': accendi, 'spegni': spegni, 'pulisci': pulisci, 'riattiva': riattiva}
    try:
        comandi[a.comando](a)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        esci(f'Rete: non raggiungo ElevenLabs ({e.__class__.__name__}). Controlla la connessione e riprova.')


if __name__ == '__main__':
    main()
