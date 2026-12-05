import unittest, tempfile, pathlib, os, json, threading, urllib.request, urllib.error
from unittest.mock import patch
import server
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();server.DB=pathlib.Path(self.tmp.name)/'test.sqlite3';server.init();self.pid,self.token=server.add_pet('Marta',1);self.other,self.other_token=server.add_pet('Otra persona',1);self.pet=server.authenticate(self.token)
  # Las pruebas nunca ven la voz rápida de verdad (~/.coco): configuración y estado en la carpeta temporal.
  server.ELEVEN_CFG=pathlib.Path(self.tmp.name)/'voz-elevenlabs.json';server.ELEVEN_ESTADO=pathlib.Path(self.tmp.name)/'voz-elevenlabs-estado.json'
  url_vera=server.ELEVEN_URL;self.addCleanup(setattr,server,'ELEVEN_URL',url_vera);server.ELEVEN_URL='http://127.0.0.1:9'
 def tearDown(self):self.tmp.cleanup()
 def response(self,payload):return {'content':[{'type':'text','text':'Miau. Vamos paso a paso.'}],'usage':{'input_tokens':100,'output_tokens':20}}
 def test_auth(self):
  self.assertIsNone(server.authenticate(''));self.assertIsNone(server.authenticate('wrong'));self.assertEqual(server.authenticate(self.token)['id'],self.pid);self.assertNotEqual(server.authenticate(self.other_token)['id'],self.pid)
 @patch.dict(os.environ,{'ANTHROPIC_API_KEY':'fake-test-only'})
 def test_chat_and_memory_isolation_persist(self):
  code,result=server.process(self.pet,{'message':'Hola','memories':[{'id':'m1','text':'Prefiero turno de mañana'}]},self.response);self.assertEqual(code,200)
  with server.connect() as c:
   self.assertEqual(c.execute('SELECT COUNT(*) FROM messages WHERE pet_id=?',(self.pid,)).fetchone()[0],2)
   self.assertEqual(c.execute('SELECT COUNT(*) FROM messages WHERE pet_id=?',(self.other,)).fetchone()[0],0)
   self.assertEqual(c.execute('SELECT COUNT(*) FROM memories WHERE pet_id=?',(self.other,)).fetchone()[0],0)
  server.init()
  with server.connect() as c:self.assertEqual(c.execute('SELECT text FROM memories WHERE pet_id=?',(self.pid,)).fetchone()[0],'Prefiero turno de mañana')
 @patch.dict(os.environ,{'ANTHROPIC_API_KEY':'fake-test-only'})
 def test_conservative_failed_request_reservation(self):
  def fail(p):raise TimeoutError()
  code,result=server.process(self.pet,{'message':'Hola'},fail);self.assertEqual(code,502)
  with server.connect() as c:
   row=c.execute('SELECT * FROM usage').fetchone();self.assertGreater(row['reserved'],0);self.assertEqual(row['status'],'unconfirmed');self.assertEqual(c.execute('SELECT COUNT(*) FROM messages').fetchone()[0],0)
 def test_global_budget_is_atomic(self):
  server.reserve(self.pid,.7,1)
  with self.assertRaises(ValueError):server.reserve(self.other,.4,1)
  with server.connect() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM usage').fetchone()[0],1)
 def test_per_pet_budget(self):
  with self.assertRaises(ValueError):server.reserve(self.pid,1.01,1000)
 @patch.dict(os.environ,{'ANTHROPIC_API_KEY':'fake-test-only'})
 def test_bad_data_does_not_contact_provider(self):
  def must_not_call(p):raise AssertionError('Provider must not run')
  self.assertEqual(server.process(self.pet,{'message':'x'*4001},must_not_call)[0],400)
  self.assertEqual(server.process(self.pet,{'message':'hi','memories':'bad'},must_not_call)[0],400)
 def test_missing_key(self):
  with patch.dict(os.environ,{},clear=True):self.assertEqual(server.process(self.pet,{'message':'hi'})[0],503)
 @patch.dict(os.environ,{'ANTHROPIC_API_KEY':'fake-test-only'})
 def test_misma_peticion_no_se_paga_dos_veces(self):
  '''Taglio di rete: l'app rimanda lo STESSO numero di richiesta. Mai una risposta vecchia per un "Hola" nuovo.'''
  def must_not_call(p):raise AssertionError('Provider must not run')
  def other(p):return {'content':[{'type':'text','text':'Segunda respuesta.'}],'usage':{'input_tokens':10,'output_tokens':5}}
  def fail(p):raise TimeoutError()
  self.assertEqual(server.process(self.pet,{'message':'Hola','id':'r1'},self.response),(200,{'reply':'Miau. Vamos paso a paso.','model':server.MODEL}))
  # stessa richiesta rimandata: stessa risposta, nessuna nuova chiamata, nessun nuovo addebito
  code,result=server.process(self.pet,{'message':'Hola','id':'r1'},must_not_call);self.assertEqual((code,result['reply'],result.get('repetido')),(200,'Miau. Vamos paso a paso.',True))
  # un secondo "Hola" (altro numero) che non arriva al cervello: al nuovo tentativo NON riceve la risposta del primo
  self.assertEqual(server.process(self.pet,{'message':'Hola','id':'r2'},fail)[0],502)
  self.assertEqual(server.process(self.pet,{'message':'Hola','id':'r2'},other)[1]['reply'],'Segunda respuesta.')
  with server.connect() as c:self.assertEqual(c.execute("SELECT COUNT(*) FROM usage WHERE status='complete'").fetchone()[0],2)
  # in lavorazione: un doppione contemporaneo riceve 409 invece di pagare due volte
  with server.LOCK_CURSO:server.EN_CURSO.add((self.pid,'r3'))
  try:self.assertEqual(server.process(self.pet,{'message':'Hola','id':'r3'},must_not_call)[0],409)
  finally:
   with server.LOCK_CURSO:server.EN_CURSO.discard((self.pid,'r3'))
  self.assertEqual(server.process(self.pet,{'message':'Hola','id':'x'*65},must_not_call)[0],400)
 @patch.dict(os.environ,{'ANTHROPIC_API_KEY':'fake-test-only'})
 def test_frase_del_dia(self):
  code,result=server.frase(self.pet,self.response);self.assertEqual(code,200);self.assertEqual(result['frase'],'Miau. Vamos paso a paso.')
  with server.connect() as c:
   self.assertEqual(c.execute('SELECT role FROM messages WHERE pet_id=?',(self.pid,)).fetchone()['role'],'assistant')
   self.assertEqual(c.execute('SELECT status FROM usage').fetchone()['status'],'complete')
  # tras la frase el chat sigue válido: la historia se normaliza (empieza por 'user', turnos alternados)
  seen={}
  def check(p):seen['messages']=p['messages'];return self.response(p)
  self.assertEqual(server.process(self.pet,{'message':'Hola'},check)[0],200)
  self.assertEqual(seen['messages'][0]['role'],'user')
  for a,b in zip(seen['messages'],seen['messages'][1:]):self.assertNotEqual(a['role'],b['role'])
 @patch.dict(os.environ,{'ANTHROPIC_API_KEY':'fake-test-only'})
 def test_frase_fallida_conserva_reserva(self):
  def fail(p):raise TimeoutError()
  self.assertEqual(server.frase(self.pet,fail)[0],502)
  with server.connect() as c:row=c.execute('SELECT * FROM usage').fetchone();self.assertEqual(row['status'],'unconfirmed');self.assertGreater(row['reserved'],0)
 def test_voz_por_encargo(self):
  '''La app encarga el audio y lo recoge con peticiones cortas: ninguna espera larga atraviesa el túnel.'''
  import http.server,time
  class FakeVoz(http.server.BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_POST(self):
    self.rfile.read(int(self.headers['Content-Length']));time.sleep(0.4) # voz lenta
    b=b'RIFF-audio-de-prueba';self.send_response(200);self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  voz=http.server.HTTPServer(('127.0.0.1',0),FakeVoz);threading.Thread(target=voz.serve_forever,daemon=True).start()
  http_=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=http_.serve_forever,daemon=True).start()
  old=server.VOZ_URL;server.VOZ_URL='http://127.0.0.1:'+str(voz.server_port)+'/voz';server.VOCES.clear()
  url='http://127.0.0.1:'+str(http_.server_port)
  def call(path,token,body=None):
   req=urllib.request.Request(url+path,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+token,'content-type':'application/json'},method='GET' if body is None else 'POST')
   try:
    with urllib.request.urlopen(req) as r:return r.status,r.read()
   except urllib.error.HTTPError as e:return e.code,e.read()
  try:
   st,b=call('/api/voz/pedir',self.token,{'text':'Hola Marta.'});self.assertEqual(st,200);vid=json.loads(b)['id']
   self.assertEqual(call('/api/voz/'+vid,self.other_token)[0],404) # el audio de otra persona no se entrega
   first,_=call('/api/voz/'+vid,self.token);self.assertEqual(first,202) # todavía en preparación: respuesta inmediata
   for _ in range(50):
    st,b=call('/api/voz/'+vid,self.token)
    if st!=202:break
    time.sleep(0.1)
   self.assertEqual((st,b),(200,b'RIFF-audio-de-prueba'))
   self.assertEqual(call('/api/voz/'+vid,self.token)[0],404) # se entrega una sola vez
   self.assertEqual(call('/api/voz/pedir',self.token,{'text':'x'*601})[0],400)
   st,b=call('/api/voz/pedir',self.token,{'text':'Uno.'});st2,b2=call('/api/voz/pedir',self.token,{'text':'Dos.'})
   self.assertEqual(call('/api/voz/cancelar',self.token,{})[0],200)
   self.assertEqual(call('/api/voz/'+json.loads(b2)['id'],self.token)[0],404) # cancelado antes de empezar
  finally:server.VOZ_URL=old;http_.shutdown();http_.server_close();voz.shutdown();voz.server_close()
 @patch.dict(os.environ,{'COCO_ADMIN_TOKEN':'admin-test-token'})
 def test_http_access(self):
  http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start();url='http://127.0.0.1:'+str(http.server_port)
  try:
   def get(path,token=''):
    req=urllib.request.Request(url+path,headers={'Authorization':'Bearer '+token})
    try:
     with urllib.request.urlopen(req) as r:return r.status,json.load(r)
    except urllib.error.HTTPError as e:return e.code,json.load(e)
   self.assertEqual(get('/api/memory')[0],401);self.assertEqual(get('/api/memory',self.token),(200,{'memories':[]}));self.assertEqual(get('/admin/status',self.token)[0],401)
   status,data=get('/admin/status','admin-test-token');self.assertEqual(status,200);self.assertFalse(data['content_access']);self.assertNotIn('messages',data)
   self.assertEqual(get('/health')[0],200)
  finally:http.shutdown();http.server_close()
 # --- Voz rápida (ElevenLabs): siempre contra un ElevenLabs falso, nunca el de verdad ---------------------
 def _eleven_falso(self,tts_status=200,cabecera=True,borrado_status=200):
  import http.server
  visto={'tts':[],'borrados':[],'listas':0}
  class Falso(http.server.BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_POST(self):
    body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
    visto['tts'].append({'path':self.path,'body':body,'clave':self.headers.get('xi-api-key')})
    if tts_status!=200:self.send_response(tts_status);self.send_header('Content-Length','0');self.end_headers();return
    pcm=b'\x01\x00'*2400 # 0,1 s de PCM a 24 kHz
    self.send_response(200)
    if cabecera:self.send_header('history-item-id','hist-1')
    self.send_header('Content-Length',str(len(pcm)));self.end_headers();self.wfile.write(pcm)
   def do_GET(self):
    visto['listas']+=1;texto=visto['tts'][-1]['body']['text'] if visto['tts'] else ''
    b=json.dumps({'history':[{'history_item_id':'hist-2','text':texto},{'history_item_id':'otro','text':'otra cosa'}],'has_more':False}).encode()
    self.send_response(200);self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
   def do_DELETE(self):
    visto['borrados'].append(self.path);self.send_response(borrado_status);self.send_header('Content-Length','0');self.end_headers()
  srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),Falso);threading.Thread(target=srv.serve_forever,daemon=True).start()
  self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
  server.ELEVEN_URL='http://127.0.0.1:'+str(srv.server_port)
  return visto
 def _config_rapida(self,**extra):
  cfg={'voice_id':'voz-de-prueba','activa':True,'modelo':'eleven_v4_turbo','formato':'pcm_24000','idioma':'es','tope_caracteres_mes':1000};cfg.update(extra)
  server.ELEVEN_CFG.write_text(json.dumps(cfg),encoding='utf-8')
 def _estado(self):return json.loads(server.ELEVEN_ESTADO.read_text(encoding='utf-8'))
 def test_voz_rapida_inerte(self):
  '''Sin configuración, apagada o sin clave: ninguna llamada a ElevenLabs y habla la voz local.'''
  visto=self._eleven_falso()
  with patch.object(server,'_clave_rapida',return_value='clave-de-prueba'):
   self.assertEqual(server.voz_rapida('Hola.'),(None,None)) # sin fichero de configuración
   self._config_rapida(activa=False);self.assertEqual(server.voz_rapida('Hola.'),(None,None))
  self._config_rapida()
  with patch.object(server,'_clave_rapida',return_value=''):self.assertEqual(server.voz_rapida('Hola.'),(None,None))
  self.assertEqual(visto['tts'],[])
 def test_voz_rapida_entrega_wav_y_borra_la_cronologia(self):
  import io,wave
  visto=self._eleven_falso();self._config_rapida()
  with patch.object(server,'_clave_rapida',return_value='clave-de-prueba'):wav,limpia=server.voz_rapida('Hola, Marta.')
  with wave.open(io.BytesIO(wav)) as w:self.assertEqual((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()),(1,2,24000,2400))
  p=visto['tts'][0];self.assertEqual(p['path'],'/v1/text-to-speech/voz-de-prueba?output_format=pcm_24000')
  self.assertEqual((p['body']['model_id'],p['body']['language_code'],p['clave']),('eleven_v4_turbo','es','clave-de-prueba'))
  limpia();self.assertEqual(visto['borrados'],['/v1/history/hist-1'])
  e=self._estado();self.assertEqual(e['caracteres'],len('Hola, Marta.'));self.assertNotIn('suspendida',e)
  self.assertNotIn('Marta',server.ELEVEN_ESTADO.read_text(encoding='utf-8')) # el estado nunca guarda textos
 def test_voz_rapida_sin_cabecera_busca_el_audio_en_la_cronologia(self):
  visto=self._eleven_falso(cabecera=False);self._config_rapida()
  with patch.object(server,'_clave_rapida',return_value='clave-de-prueba'):wav,limpia=server.voz_rapida('Buenos días.')
  limpia();self.assertGreaterEqual(visto['listas'],1);self.assertEqual(visto['borrados'],['/v1/history/hist-2']) # solo el suyo
 def test_voz_rapida_borrado_fallido_suspende(self):
  '''Si un audio no se puede quitar de la cronología, la voz rápida se para: vuelve la local hasta «riattiva».'''
  visto=self._eleven_falso(borrado_status=500);self._config_rapida()
  with patch.object(server,'_clave_rapida',return_value='clave-de-prueba'):
   wav,limpia=server.voz_rapida('Hola.');self.assertIsNotNone(wav);limpia()
   self.assertIn('suspendida',self._estado())
   self.assertEqual(server.voz_rapida('Otra frase.'),(None,None))
  self.assertEqual(len(visto['tts']),1)
 def test_voz_rapida_tope_y_errores_vuelven_a_la_local(self):
  visto=self._eleven_falso();self._config_rapida(tope_caracteres_mes=10)
  with patch.object(server,'_clave_rapida',return_value='clave-de-prueba'):
   self.assertEqual(server.voz_rapida('Un texto de más de diez letras.'),(None,None))
   self.assertEqual(visto['tts'],[]);self.assertEqual(self._estado()['fallos'],{'tope':1})
   visto=self._eleven_falso(tts_status=500);self._config_rapida()
   self.assertEqual(server.voz_rapida('Hola.'),(None,None));self.assertEqual(self._estado()['fallos'].get('http_500'),1)
   self.assertNotIn('suspendida',self._estado())
 def test_voz_por_encargo_con_voz_rapida(self):
  '''De punta a punta por HTTP: el audio de ElevenLabs llega a la app como WAV y la voz local no se toca.'''
  import time
  visto=self._eleven_falso();self._config_rapida()
  http_=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=http_.serve_forever,daemon=True).start()
  old=server.VOZ_URL;server.VOZ_URL='http://127.0.0.1:9/voz' # si se llamara a la voz local, fallaría
  url='http://127.0.0.1:'+str(http_.server_port)
  def call(path,body=None):
   req=urllib.request.Request(url+path,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+self.token,'content-type':'application/json'},method='GET' if body is None else 'POST')
   try:
    with urllib.request.urlopen(req) as r:return r.status,r.read()
   except urllib.error.HTTPError as e:return e.code,e.read()
  try:
   with patch.object(server,'_clave_rapida',return_value='clave-de-prueba'):
    st,b=call('/api/voz/pedir',{'text':'Hola Marta.'});self.assertEqual(st,200);vid=json.loads(b)['id']
    for _ in range(50):
     st,b=call('/api/voz/'+vid)
     if st!=202:break
     time.sleep(0.1)
    self.assertEqual(st,200);self.assertEqual(b[:4],b'RIFF')
    for _ in range(30):
     if visto['borrados']:break
     time.sleep(0.1)
    self.assertEqual(visto['borrados'],['/v1/history/hist-1'])
  finally:server.VOZ_URL=old;http_.shutdown();http_.server_close()
if __name__=='__main__':unittest.main(verbosity=2)
