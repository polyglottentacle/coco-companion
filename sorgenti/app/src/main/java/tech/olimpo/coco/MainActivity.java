package tech.olimpo.coco;
import android.app.*;import android.content.*;import android.graphics.Color;import android.graphics.Typeface;import android.graphics.drawable.GradientDrawable;import android.net.Uri;import android.os.*;import android.provider.Settings;import android.speech.*;import android.speech.tts.*;import android.view.*;import android.widget.*;import org.json.*;import java.util.*;import java.util.concurrent.*;
public class MainActivity extends Activity implements TextToSpeech.OnInitListener {
 final int GREEN=Color.rgb(23,62,53),MUTED=Color.rgb(82,100,94);CocoState state;LinearLayout root,body;ScrollView scroll;boolean bajar=false;TextToSpeech tts;PetView pet;EditText entry;boolean ready=false,busy=false;String screen="Hablar";ExecutorService pool=Executors.newSingleThreadExecutor(),vozPool=Executors.newSingleThreadExecutor();final java.util.concurrent.atomic.AtomicInteger vozGen=new java.util.concurrent.atomic.AtomicInteger();Handler ui=new Handler(Looper.getMainLooper());
 int dp(float n){return (int)(getResources().getDisplayMetrics().density*n+.5f);} public void onCreate(Bundle b){super.onCreate(b);state=new CocoState(this);
 // Config pre-cotta nell'APK di consegna; un profilo diverso da quello di prima fa ripartire il telefono da zero.
 CocoState.aplicaConfig(this,state);
 pool.execute(()->ApiClient.resolve(state)); // il campanello aggiorna l'indirizzo della cuccia in sottofondo
 CompanionJobs.schedule(this); // il lavoro periodico porta promemoria E la frase del giorno, anche senza promemoria attivi
 // Il permesso delle notifiche si chiede dopo una spiegazione in spagnolo, una volta sola al primo avvio.
 if(!notificacionesOk()&&state.get("notif_explicado","no").equals("no")){state.put("notif_explicado","yes");ui.postDelayed(this::explicarNotificaciones,900);}
 tts=new TextToSpeech(this,this);manejar(getIntent());}
 /** Le richieste dall'esterno (notifiche, mini-menu del gatto flottante). Servono sia all'apertura sia con l'app
  *  già viva in sottofondo: lì Android le consegna a onNewIntent, non a onCreate. */
 void manejar(Intent in){
 // Un pacchetto toccato in WhatsApp/Archivos («Abrir con Coco») o condiviso con Coco: si importa.
 Uri paquete=Intent.ACTION_VIEW.equals(in.getAction())?in.getData():Intent.ACTION_SEND.equals(in.getAction())?(Uri)in.getParcelableExtra(Intent.EXTRA_STREAM):null;
 if(paquete!=null){show("Ajustes");importar(paquete);return;}
 // Coco come assistente digitale (gesto dell'assistente / tasto laterale): si apre pronto ad ascoltare.
 if(Intent.ACTION_ASSIST.equals(in.getAction())){android.util.Log.d("Coco","chiamato come assistente");show("Hablar");ui.postDelayed(this::dictate,350);return;}
 boolean reminders=in.getBooleanExtra("reminders",false);show(reminders?"Mi día":"Hablar");if(reminders)CocoVoice.play(this,"Marta, tienes un recordatorio en Mi día. Un pequeño paso cada vez.",null);
 else if(in.getBooleanExtra("frase",false))fraseDelDia();
 if(in.getBooleanExtra("dictate",false))ui.postDelayed(this::dictate,350); // dal mini-menu dell'overlay
 else if(in.getBooleanExtra("compose",false))ui.postDelayed(()->{if(entry!=null){entry.requestFocus();android.view.inputmethod.InputMethodManager imm=getSystemService(android.view.inputmethod.InputMethodManager.class);if(imm!=null)imm.showSoftInput(entry,0);}},350);}
 @Override protected void onNewIntent(Intent in){super.onNewIntent(in);setIntent(in);manejar(in);}
 /** Importa un pacchetto: estrae e valida in sottofondo, poi mostra l'anteprima (o perché non va, in spagnolo). */
 void importar(Uri uri){Toast.makeText(this,"Abriendo el paquete…",0).show();
  pool.execute(()->{try{java.io.File dir=Episodios.desempaqueta(this,uri);PetPack p=PetPack.valida(dir);
    long app=Build.VERSION.SDK_INT>=28?getPackageManager().getPackageInfo(getPackageName(),0).getLongVersionCode():0;
    if(p.minApp>app){Episodios.borra(dir);throw new PetPack.Invalido("Este paquete necesita una versión más nueva de Coco.");}
    android.util.Log.d("Coco","pacchetto valido: "+p.id+" v"+p.version);
    ui.post(()->{if(!isFinishing()&&!isDestroyed())anteprima(dir,p);});
   }catch(Exception e){final String porque=e instanceof PetPack.Invalido?e.getMessage():"No se ha podido abrir el paquete.";android.util.Log.d("Coco","pacchetto rifiutato: "+porque);
    ui.post(()->{if(!isFinishing()&&!isDestroyed())new AlertDialog.Builder(this).setTitle("Este paquete no sirve").setMessage(porque+"\n\nCoco sigue como estaba.").setPositiveButton("Entendido",null).show();});}});}
 /** Anteprima: il gatto del pacchetto fa tutte le sue animazioni, una dopo l'altra; poi Activar o Cancelar. */
 void anteprima(java.io.File dir,PetPack p){
  LinearLayout caja=new LinearLayout(this);caja.setOrientation(1);caja.setPadding(dp(20),dp(8),dp(20),0);
  PetView vista=new PetView(this,p);caja.addView(vista,new LinearLayout.LayoutParams(-1,dp(220)));
  TextView nombre=text("",15,false);nombre.setTextColor(MUTED);caja.addView(nombre);
  java.util.List<String> anims=vista.animaciones();final int[] i={0};
  Runnable gira=new Runnable(){public void run(){if(!vista.isAttachedToWindow()&&i[0]>0)return;String a=anims.get(i[0]%anims.size());vista.playAnim(a,2.4f);nombre.setText("Versión "+p.version+" · "+anims.size()+" animaciones · ahora: «"+a+"»");i[0]++;ui.postDelayed(this,2500);}};
  ui.post(gira);
  new AlertDialog.Builder(this).setTitle(p.displayName).setView(caja).setCancelable(false)
   .setPositiveButton("Activar",(d,w)->{ui.removeCallbacks(gira);pool.execute(()->{try{Episodios.activa(this,dir,p);android.util.Log.d("Coco","pacchetto attivato: "+p.id+" v"+p.version);ui.post(()->{Toast.makeText(this,"¡Listo! Coco ya lleva lo nuevo.",1).show();show("Hablar");});}catch(Exception e){ui.post(()->Toast.makeText(this,"No se ha podido activar el paquete.",1).show());}finally{Episodios.borra(dir);}});})
   .setNegativeButton("Cancelar",(d,w)->{ui.removeCallbacks(gira);Episodios.borra(dir);}).show();}
 boolean notificacionesOk(){NotificationManager nm=getSystemService(NotificationManager.class);return nm!=null&&nm.areNotificationsEnabled();}
 void explicarNotificaciones(){if(isFinishing()||isDestroyed())return;
  new AlertDialog.Builder(this).setTitle("¿Te aviso cada día?").setMessage("Coco quiere darte cada día unas palabras para ti y recordarte tus cosas. Para eso, Android te va a preguntar si Coco puede enviarte notificaciones.\n\nSi dices que no, Coco funciona igual y puedes cambiarlo cuando quieras en Ajustes.").setPositiveButton("Sí, avísame",(d,w)->pedirNotificaciones()).setNegativeButton("Ahora no",null).show();}
 /** Chiede il permesso finché Android può ancora mostrare la sua finestra; dopo due «no» apre la pagina giusta delle impostazioni. */
 void pedirNotificaciones(){
  boolean puede=Build.VERSION.SDK_INT>=33&&checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED&&(state.get("notif_pedido","no").equals("no")||shouldShowRequestPermissionRationale(android.Manifest.permission.POST_NOTIFICATIONS));
  if(puede){state.put("notif_pedido","yes");requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},73);return;}
  try{startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE,getPackageName()));}
  catch(Exception e){startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+getPackageName())));}}
 @Override public void onRequestPermissionsResult(int r,String[] p,int[] g){super.onRequestPermissionsResult(r,p,g);if("Ajustes".equals(screen))show("Ajustes");}
 // Tornando dalle impostazioni di Android, Ajustes mostra subito lo stato vero dei permessi.
 @Override protected void onResume(){super.onResume();OverlayService.enApp(true);CocoVoice.escuchando=false;if("Ajustes".equals(screen)&&body!=null)show("Ajustes");}
 @Override protected void onPause(){OverlayService.enApp(false);super.onPause();}
 /** Indicatore che resta visibile finché la voce di Coco è in preparazione (può volerci più di un minuto). */
 View estadoVoz;boolean vozEsperando=false;
 void marcaVoz(boolean on){vozEsperando=on;if(estadoVoz!=null)estadoVoz.setVisibility(on?View.VISIBLE:View.GONE);}
 /** Tempi misurati (nei log, senza contenuti): fino al testo e fino all'inizio della voce. */
 long tEnvio=0;
 /** Intent per aprire Coco da fuori: con l'app già aperta la richiesta arriva comunque (onNewIntent), senza doppioni. */
 static Intent abrir(Context c,String extra){Intent i=new Intent(c,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);if(extra!=null)i.putExtra(extra,true);return i;}
 public void onInit(int status){ready=status==TextToSpeech.SUCCESS;if(ready){tts.setLanguage(new Locale("es","ES"));String selected=state.get("voice","");if(!selected.isEmpty())for(Voice v:tts.getVoices())if(v.getName().equals(selected))tts.setVoice(v);tts.setOnUtteranceProgressListener(new UtteranceProgressListener(){public void onStart(String id){ui.post(()->{CocoVoice.hablando=true;if(pet!=null)pet.speaking=true;});}public void onDone(String id){ui.post(()->{CocoVoice.hablando=false;if(pet!=null)pet.speaking=false;});}public void onError(String id){onDone(id);}});}}
 void speak(String text){vozGen.incrementAndGet();marcaVoz(false); // una voce alla volta: l'ultima richiesta vince sui pezzi ancora in arrivo
  if(CocoVoice.play(this,text,pet))return;if(ready)tts.speak(text,TextToSpeech.QUEUE_FLUSH,null,"coco");else Toast.makeText(this,"La voz de Android todavía no está disponible.",0).show();}
 /** Risposta vocale con la voce vera di Coco (dalla cuccia), stile vocale di WhatsApp; TTS come riserva. */
 //  Corsia propria (vozPool): mentre la voce si prepara, una nuova domanda non resta in coda dietro di lei.
 //  Il testo va a pezzi: il primo si sente presto, gli altri arrivano mentre Coco parla.
 void voice(String text){if(state.get("server","").isEmpty()){speak(text);return;}
  final int mio=vozGen.incrementAndGet();CocoVoice.stop();
  marcaVoz(true);
  vozPool.execute(()->{int sonados=0;
   try{java.util.List<String> partes=ApiClient.trozos(text);java.util.List<String> ids=new java.util.ArrayList<>();
    // Prima si svuota la coda della cuccia: i pezzi della risposta precedente non devono far aspettare la nuova
    // (misurato il 2/12: senza questo la seconda voce arrivava dopo 241 s invece di ~100).
    ApiClient.cancelaVoces(state);
    for(String p:partes)ids.add(ApiClient.pideVoz(state,p));
    for(String id:ids){java.io.File f=ApiClient.esperaVoz(state,id,getCacheDir(),vozGen,mio);sonados++;
     ui.post(()->{if(vozGen.get()==mio&&!isFinishing()&&!isDestroyed()){if(vozEsperando)android.util.Log.d("CocoVoice","tiempo voz "+(android.os.SystemClock.elapsedRealtime()-tEnvio)+" ms desde el envío");marcaVoz(false);CocoVoice.enqueue(f,pet);}else f.delete();});}
   }catch(Exception e){final boolean nada=sonados==0;
    android.util.Log.d("CocoVoice","voz dinamica non riuscita: "+e.getClass().getSimpleName()+" "+e.getMessage());
    ui.post(()->{if(vozGen.get()==mio&&!isFinishing()&&!isDestroyed()){marcaVoz(false);if(nada)speak(text);}});}});}
 /** Silencio: ferma subito la voce, scarta i pezzi in arrivo e avvisa la cuccia di non prepararne altri. */
 void callar(){vozGen.incrementAndGet();marcaVoz(false);CocoVoice.stop();if(ready)tts.stop();if(pet!=null)pet.speaking=false;android.util.Log.d("Coco","silencio");
  if(!state.get("server","").isEmpty())new Thread(()->ApiClient.cancelaVoces(state)).start();}
 /** La frase del día con la voce di Emanuele: dal cervello se la casa risponde, dalla riserva incisa se no. */
 void fraseDelDia(){if(busy)return;busy=true;tEnvio=android.os.SystemClock.elapsedRealtime();pool.execute(()->{String texto;String file=null;
  try{String t;
   try{t=ApiClient.frase(state);}catch(ApiClient.NoLlega primo){ApiClient.resolve(state);t=ApiClient.frase(state);}
   texto=t;
  }catch(Exception e){JSONObject r=fraseReserva();texto=r.optString("text","Hoy también estoy contigo, Marta. Miau.");file=r.optString("file","");if(file.isEmpty())file=null;}
  final String ft=texto;final String ff=file;
  state.message("assistant",ft);
  ui.post(()->{busy=false;if(isFinishing()||isDestroyed())return;bajar=true;show("Hablar");
   if(pet!=null)pet.playAnim(pet.has("regalo")?"regalo":"wave",2.6f);
   if(state.get("read","no").equals("yes")){if(ff!=null)CocoVoice.playAsset(this,"frases/"+ff,pet);else voice(ft);}});});}
 JSONObject fraseReserva(){try(java.io.InputStream in=getAssets().open("frases/frases.json")){java.io.ByteArrayOutputStream b=new java.io.ByteArrayOutputStream();byte[] k=new byte[4096];int n;while((n=in.read(k))!=-1)b.write(k,0,n);JSONArray a=new JSONArray(b.toString("UTF-8"));return a.getJSONObject(Calendar.getInstance().get(Calendar.DAY_OF_YEAR)%a.length());}catch(Exception e){return new JSONObject();}}
 GradientDrawable bg(int color){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(16));return d;}
 TextView text(String t,int size,boolean bold){TextView v=new TextView(this);v.setText(t);v.setTextSize(size);v.setTextColor(GREEN);v.setPadding(0,dp(5),0,dp(5));if(bold)v.setTypeface(null,Typeface.BOLD);return v;}
 void paragraph(String t){TextView v=text(t,16,false);v.setTextColor(MUTED);body.addView(v);}
 Button button(String label,Runnable action){Button b=new Button(this);b.setText(label);b.setTextSize(15);b.setAllCaps(false);b.setTextColor(Color.WHITE);b.setBackground(bg(GREEN));b.setPadding(dp(12),dp(8),dp(12),dp(8));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,dp(49));p.setMargins(0,dp(7),0,dp(7));b.setLayoutParams(p);b.setOnClickListener(v->action.run());return b;}
 EditText field(String hint,String value){EditText v=new EditText(this);v.setHint(hint);v.setText(value);v.setTextSize(16);v.setSingleLine();v.setTextColor(GREEN);body.addView(v,new LinearLayout.LayoutParams(-1,dp(55)));return v;}
 // La bozza sopravvive alle ricostruzioni della schermata: se Marta scrive mentre arriva la risposta, non perde nulla.
 String borrador="";
 void show(String section){if(entry!=null&&"Hablar".equals(screen))borrador=entry.getText().toString();screen=section;root=new LinearLayout(this);root.setOrientation(1);root.setBackgroundColor(Color.WHITE);root.setPadding(dp(20),dp(12),dp(20),dp(8));root.setOnApplyWindowInsetsListener((v,in)->{v.setPadding(dp(20),in.getSystemWindowInsetTop()+dp(10),dp(20),in.getSystemWindowInsetBottom()+dp(8));return in;});setContentView(root);root.requestApplyInsets();
 LinearLayout head=new LinearLayout(this);head.setGravity(Gravity.CENTER_VERTICAL);TextView title=text("Coco",28,true);head.addView(title,new LinearLayout.LayoutParams(0,-2,1));TextView detail=text("Tu compañero de IA",14,false);head.addView(detail);root.addView(head);
 scroll=new ScrollView(this);scroll.setFillViewport(true);body=new LinearLayout(this);body.setOrientation(1);body.setPadding(0,dp(8),0,dp(28));scroll.addView(body);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
 if(section.equals("Hablar"))chat();else if(section.equals("Mi día")){list("tasks","Mi día","Un pequeño paso cada vez.");reminders();}else if(section.equals("Recuerdos"))list("memories","Lo que quieres recordar","Tú decides qué guardas. Estos recuerdos se conservan en este teléfono.");else settings();
 LinearLayout nav=new LinearLayout(this);for(String tab:new String[]{"Hablar","Mi día","Recuerdos","Ajustes"}){Button b=new Button(this);b.setAllCaps(false);b.setText(tab);b.setTextSize(12);b.setTextColor(tab.equals(section)?Color.WHITE:GREEN);b.setBackground(bg(tab.equals(section)?GREEN:Color.rgb(242,247,244)));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,dp(48),1);p.setMargins(dp(2),0,dp(2),0);nav.addView(b,p);b.setOnClickListener(v->show(tab));}root.addView(nav);
 }
 void chat(){TextView greeting=text("Hola, "+state.get("name","Marta")+".",30,false);greeting.setTypeface(Typeface.SERIF,Typeface.ITALIC);body.addView(greeting);paragraph("¿Qué hacemos hoy?");pet=new PetView(this);pet.outfit=Integer.parseInt(state.get("outfit","0"));body.addView(pet,new LinearLayout.LayoutParams(-1,dp(230)));pet.setOnClickListener(v->{if(pet.has("caricia"))pet.playAnim("caricia",2.5f);speak("Miau. Estoy aquí, "+state.get("name","Marta"));});
 // Mentre la voce si prepara il testo è già lì: Marta può leggere subito, o rinunciare all'audio.
 LinearLayout filaVoz=new LinearLayout(this);filaVoz.setOrientation(1);filaVoz.setGravity(Gravity.CENTER_HORIZONTAL);
 TextView avisoVoz=text("🎙️ Coco está grabando su audio… (puede tardar un poco)",15,false);avisoVoz.setTextColor(MUTED);avisoVoz.setGravity(Gravity.CENTER_HORIZONTAL);filaVoz.addView(avisoVoz);
 Button cancelaVoz=new Button(this);cancelaVoz.setText("Cancelar el audio");cancelaVoz.setAllCaps(false);cancelaVoz.setTextSize(14);cancelaVoz.setTextColor(GREEN);cancelaVoz.setBackground(bg(Color.rgb(232,241,236)));cancelaVoz.setOnClickListener(v->{callar();android.util.Log.d("CocoVoice","audio annullato da Marta");});
 filaVoz.addView(cancelaVoz,new LinearLayout.LayoutParams(-2,dp(44)));
 estadoVoz=filaVoz;estadoVoz.setVisibility(vozEsperando?View.VISIBLE:View.GONE);
 if(state.get("server","").isEmpty())paragraph("Coco está en modo local. Puedes animarlo, escuchar su saludo y organizar tu día. La conversación con IA necesita conexión con su casa.");
 JSONArray messages=state.array("messages");View ultima=null;for(int i=Math.max(0,messages.length()-20);i<messages.length();i++){JSONObject m=messages.optJSONObject(i);TextView bubble=text((m.optString("role").equals("user")?"Tú: ":"Coco: ")+m.optString("text"),16,false);bubble.setPadding(dp(12),dp(9),dp(12),dp(9));bubble.setBackground(bg(Color.rgb(241,246,243)));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.setMargins(0,dp(4),0,dp(4));body.addView(bubble,p);ultima=bubble;}
 // L'avviso e «Cancelar el audio» stanno SOTTO l'ultima risposta: la schermata scende lì, quindi si vedono senza scorrere
 // (provato il 2/12: sopra i messaggi, in una conversazione lunga, restavano fuori schermo).
 body.addView(estadoVoz);
 // Dopo uno scambio la schermata scende fino all'ultimo messaggio: Marta legge subito la risposta, senza scorrere.
 if(bajar&&ultima!=null){final View u=ultima;scroll.post(()->scroll.scrollTo(0,Math.max(0,u.getTop()-dp(8))));}bajar=false;
 entry=field("Escribe a Coco…",borrador);entry.setSelection(borrador.length());entry.setSingleLine(false);entry.setMaxLines(4);entry.setMinHeight(dp(52));Button send=button(busy?"Coco está pensando…":"Enviar",()->send(entry.getText().toString()));send.setEnabled(!busy);body.addView(send);body.addView(button("Hablar con el dictado de Android",()->dictate()));body.addView(button("Escuchar a Coco",()->speak("Miau. Soy Coco. Vamos paso a paso. ¿Qué hacemos hoy?")));
 body.addView(button("Silencio",()->callar()));
 Switch leer=new Switch(this);leer.setText("Leer las respuestas en voz alta");leer.setTextSize(15);leer.setTextColor(MUTED);leer.setChecked(state.get("read","no").equals("yes"));leer.setOnCheckedChangeListener((v2,on)->state.put("read",on?"yes":"no"));body.addView(leer);
 }
 void send(String t){t=t.trim();if(t.isEmpty()||busy)return;if(state.get("server","").isEmpty()||state.get("pair","").isEmpty()){new AlertDialog.Builder(this).setTitle("Conectar a Coco").setMessage("La IA aún no está conectada. Puedes configurar la dirección segura de su casa y el código de vinculación en Ajustes. No se ha enviado tu mensaje.").setPositiveButton("Ajustes",(d,w)->show("Ajustes")).setNegativeButton("Volver",null).show();return;}
 busy=true;final String message=t;
 // Stesso messaggio rimasto senza risposta (taglio di rete): stesso numero di richiesta, così la cuccia
 // restituisce la risposta già pagata invece di rifarla, e il messaggio non si ripete nella chat.
 final boolean reintento=message.equals(state.get("pendiente",""))&&!state.get("pendiente_id","").isEmpty();
 final String rid=reintento?state.get("pendiente_id",""):java.util.UUID.randomUUID().toString();
 if(!reintento)state.message("user",t);if(entry!=null&&entry.getText().toString().trim().equals(t)){entry.setText("");borrador="";}bajar=true;show("Hablar");tEnvio=android.os.SystemClock.elapsedRealtime();pool.execute(()->{try{String raw;
 try{raw=ApiClient.chat(state,message,rid);}
 catch(ApiClient.NoLlega primo){ // la richiesta non è mai arrivata: la cuccia può aver cambiato indirizzo, si risuona il campanello e si riprova UNA volta
  ApiClient.resolve(state);raw=ApiClient.chat(state,message,rid);}
 if(reintento)android.util.Log.d("Coco","reintento con lo stesso numero di richiesta");
 state.put("pendiente","");state.put("pendiente_id","");android.util.Log.d("Coco","tiempo texto "+(android.os.SystemClock.elapsedRealtime()-tEnvio)+" ms");
 String act=null;java.util.regex.Matcher mt=java.util.regex.Pattern.compile("\\[\\[do:\\s*(\\p{L}+)\\s*\\]\\]").matcher(raw);if(mt.find())act=mt.group(1).toLowerCase();
 final String reply=raw.replaceAll("\\[\\[do:[^\\]]*\\]\\]","").trim();final String anim=act;
 state.message("assistant",reply);ui.post(()->{busy=false;if(!isFinishing()&&!isDestroyed()){bajar=true;show("Hablar");if(pet!=null&&anim!=null)pet.playAnim(pet.has(anim)?anim:anim.equals("saltar")?"bounce":anim.equals("dormir")?"sad":"wave",2.6f);if(state.get("read","no").equals("yes"))voice(reply);}});}catch(Exception e){state.put("pendiente",message);state.put("pendiente_id",rid);final String motivo=e instanceof ApiClient.Aviso?e.getMessage():"Coco no ha podido contestar ahora. Inténtalo de nuevo en un ratito.";android.util.Log.d("Coco","chat fallita: "+e.getClass().getSimpleName());ui.post(()->{busy=false;if(!isFinishing()&&!isDestroyed()){bajar=true;show("Hablar");new AlertDialog.Builder(this).setTitle("No he podido responder").setMessage("Tu mensaje se conserva en este teléfono. "+motivo).setPositiveButton("Reintentar",(d,w)->send(message)).setNegativeButton("Entendido",null).show();}});}});
 }
 void dictate(){callar();try{Intent i=new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);i.putExtra(RecognizerIntent.EXTRA_LANGUAGE,"es-ES");i.putExtra(RecognizerIntent.EXTRA_PROMPT,"Habla con Coco. Cuando termines, se lo envío.");CocoVoice.escuchando=true;startActivityForResult(i,11);}catch(ActivityNotFoundException e){CocoVoice.escuchando=false;Toast.makeText(this,"Este teléfono no tiene dictado disponible.",1).show();}}
 @Override protected void onActivityResult(int r,int c,Intent i){super.onActivityResult(r,c,i);if(r==11&&c==RESULT_OK&&i!=null){ArrayList<String> a=i.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);show("Hablar");
  // A Marta piace parlare: il dettato parte subito verso Coco, senza chiederle di premere Enviar.
  if(a!=null&&!a.isEmpty())send(a.get(0));}else if(r==14&&c==RESULT_OK&&i!=null&&i.getData()!=null){try(java.io.OutputStream out=getContentResolver().openOutputStream(i.getData())){out.write(state.export().getBytes(java.nio.charset.StandardCharsets.UTF_8));Toast.makeText(this,"Copia exportada",0).show();}catch(Exception e){Toast.makeText(this,"No se pudo exportar la copia",1).show();}}else if(r==15){if(c==RESULT_OK&&i!=null&&i.getData()!=null)importar(i.getData());}else if(r==12){if(Settings.canDrawOverlays(this))startPet();else Toast.makeText(this,"Puedes activar a Coco en pantalla cuando quieras.",1).show();}}
 void list(String key,String title,String intro){body.addView(text(title,27,true));paragraph(intro);JSONArray a=state.array(key);if(a.length()==0)paragraph("Todavía no hay nada guardado.");for(int i=0;i<a.length();i++){final int index=i;JSONObject item=a.optJSONObject(i);LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);if(key.equals("tasks")){CheckBox b=new CheckBox(this);b.setText(item.optString("text"));b.setTextSize(16);b.setChecked(item.optBoolean("done"));row.addView(b,new LinearLayout.LayoutParams(0,-2,1));b.setOnCheckedChangeListener((v,checked)->{JSONArray next=state.array(key);try{next.getJSONObject(index).put("done",checked);state.put(key,next.toString());}catch(Exception ignored){}});}else{TextView t=text(item.optString("text"),16,false);row.addView(t,new LinearLayout.LayoutParams(0,-2,1));}Button del=new Button(this);del.setText("×");del.setContentDescription("Eliminar elemento");row.addView(del,new LinearLayout.LayoutParams(dp(48),dp(48)));del.setOnClickListener(v->new AlertDialog.Builder(this).setMessage("¿Eliminar este elemento?").setPositiveButton("Eliminar",(d,w)->{state.remove(key,index);show(screen);}).setNegativeButton("Cancelar",null).show());body.addView(row);}
 EditText input=field(key.equals("tasks")?"Añadir una tarea":"Añadir un recuerdo","");input.setSingleLine(false);body.addView(button("Guardar",()->{String t=input.getText().toString().trim();if(!t.isEmpty()){state.append(key,state.item(t));show(screen);}}));}
 void reminders(){
  body.addView(text("Recordatorios",22,true));
  EditText label=field("¿Qué quieres recordar?","");
  String[] choices={"En una hora","Mañana a esta hora","Cada 30 días"};
  body.addView(button("Programar recordatorio",()->{
   String note=label.getText().toString().trim();
   if(note.isEmpty()){label.setError("Escribe un recordatorio");return;}
   new AlertDialog.Builder(this).setTitle(note).setItems(choices,(dialog,index)->{
    if(!CompanionJobs.schedule(this)){Toast.makeText(this,"Android no pudo programarlo.",1).show();return;}
    long period=index==2?30*CompanionJobs.DAY:0;
    long delay=index==0?3600000L:index==1?CompanionJobs.DAY:period;
    try(CompanionJobs.Store store=new CompanionJobs.Store(this)){
     store.getWritableDatabase().execSQL("INSERT INTO timers(label,due,period) VALUES(?,?,?)",new Object[]{note,System.currentTimeMillis()+delay,period});
    }
    if(android.os.Build.VERSION.SDK_INT>=33 && checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED)
      requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},73);
    show("Mi día");
   }).setNegativeButton("Cancelar",null).show();
  }));
  try(CompanionJobs.Store store=new CompanionJobs.Store(this)){
   store.tick(System.currentTimeMillis());
   for(String table:new String[]{"timers","outbox"}){
    boolean pending=table.equals("timers");
    try(android.database.Cursor rows=store.getReadableDatabase().rawQuery("SELECT id,label,due FROM "+table+" ORDER BY due "+(pending?"ASC":"DESC"),null)){
     if(rows.moveToFirst()){body.addView(text(pending?"Programados":"Avisos recibidos",18,true));
      do{long id=rows.getLong(0);String message=rows.getString(1);
       paragraph(message+" · "+java.text.DateFormat.getDateTimeInstance().format(new java.util.Date(rows.getLong(2))));
       if(!pending)body.addView(button("Compartir por WhatsApp",()->{
        Intent share=new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,message).setPackage("com.whatsapp");
        try{startActivity(share);}catch(ActivityNotFoundException unavailable){
         share.setPackage(null);startActivity(Intent.createChooser(share,"Compartir recordatorio"));
        }
       }));
       body.addView(button(pending?"Cancelar recordatorio":"Marcar como leído",()->{
        try(CompanionJobs.Store db=new CompanionJobs.Store(this)){db.getWritableDatabase().delete(table,"id=?",new String[]{String.valueOf(id)});}
        show("Mi día");
       }));
      }while(rows.moveToNext());
     }
    }
   }
  }
 }
 void settings(){body.addView(text("A tu manera",27,true));paragraph("Coco es tu compañero. Tú eliges cómo aparece y qué recuerdas.");EditText name=field("Tu nombre",state.get("name","Marta"));body.addView(button("Guardar nombre",()->{state.put("name",name.getText().toString().trim());Toast.makeText(this,"Guardado",0).show();}));
 body.addView(text("Armario",20,true));Spinner wardrobe=new Spinner(this);wardrobe.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,new String[]{"Coco clásico","Pañuelo verde","Pañuelo azul"}));wardrobe.setSelection(Integer.parseInt(state.get("outfit","0")));wardrobe.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){public void onNothingSelected(android.widget.AdapterView<?> p){}public void onItemSelected(android.widget.AdapterView<?> p,View v,int pos,long id){state.put("outfit",String.valueOf(pos));}});body.addView(wardrobe);
 body.addView(text("Coco en pantalla",20,true));paragraph("Coco puede caminar sobre otras apps. Necesita tu permiso. Tócalo para abrir la app o arrástralo para moverlo.");body.addView(button("Mostrar Coco sobre otras apps",()->{if(Settings.canDrawOverlays(this)){startPet();return;}
  new AlertDialog.Builder(this).setTitle("Coco sobre otras apps").setMessage("Android te va a mostrar una pantalla. Si ves una lista de apps, toca «Coco». Activa el interruptor y luego vuelve atrás: Coco aparecerá.\n\nPuedes ocultarlo cuando quieras.").setPositiveButton("Entendido",(d,w)->startActivityForResult(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,Uri.parse("package:"+getPackageName())),12)).setNegativeButton("Ahora no",null).show();}));body.addView(button("Ocultar Coco",()->stopService(new Intent(this,OverlayService.class))));
 body.addView(text("Voz",20,true));Switch read=new Switch(this);read.setText("Leer las respuestas en voz alta");read.setTextSize(16);read.setChecked(state.get("read","no").equals("yes"));read.setOnCheckedChangeListener((b,on)->state.put("read",on?"yes":"no"));body.addView(read);
 Switch frasedia=new Switch(this);frasedia.setText("Frase del día cada mañana");frasedia.setTextSize(16);frasedia.setChecked(state.get("frase_on","yes").equals("yes"));frasedia.setOnCheckedChangeListener((b,on)->state.put("frase_on",on?"yes":"no"));body.addView(frasedia);
 Spinner horaFrase=new Spinner(this);horaFrase.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,new String[]{"Por la mañana (9:00)","A mediodía (12:00)","Por la tarde (17:00)"}));String fh=state.get("frase_hora","9");horaFrase.setSelection(fh.equals("12")?1:fh.equals("17")?2:0);horaFrase.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){public void onNothingSelected(android.widget.AdapterView<?> p){}public void onItemSelected(android.widget.AdapterView<?> p,View v,int pos,long id){state.put("frase_hora",pos==1?"12":pos==2?"17":"9");}});body.addView(horaFrase);
 if(!notificacionesOk()){paragraph("Las notificaciones están apagadas: Coco no puede darte su frase del día ni avisarte de tus recordatorios.");body.addView(button("Activar notificaciones",()->pedirNotificaciones()));}if(ready){List<Voice> voices=new ArrayList<>();for(Voice v:tts.getVoices())if(v.getLocale().getLanguage().equals("es")&&!v.isNetworkConnectionRequired())voices.add(v);voices.sort((a,b)->a.getName().compareTo(b.getName()));if(!voices.isEmpty()){String[] labels=new String[voices.size()];for(int i=0;i<labels.length;i++)labels[i]=voices.get(i).getName();Spinner choose=new Spinner(this);choose.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,labels));for(int i=0;i<labels.length;i++)if(labels[i].equals(state.get("voice","")))choose.setSelection(i);choose.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){public void onNothingSelected(android.widget.AdapterView<?> p){}public void onItemSelected(android.widget.AdapterView<?> p,View v,int pos,long id){state.put("voice",voices.get(pos).getName());tts.setVoice(voices.get(pos));}});body.addView(choose);}}
 paragraph("La voz y el dictado dependen del motor de Android. Esta versión no escucha continuamente ni se activa con una palabra clave.");
 body.addView(text("La casa de Coco",20,true));paragraph("Conexión privada con su servidor. El código de vinculación no es una clave de Anthropic.");EditText server=field("https://tu-servidor",state.get("server",""));server.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI);EditText token=field("Código de vinculación",state.get("pair",""));token.setInputType(129);body.addView(button("Guardar conexión",()->{String url=server.getText().toString().trim().replaceAll("/+$","");try{java.net.URI uri=new java.net.URI(url);if(!uri.getScheme().equals("https")||uri.getHost()==null||uri.getUserInfo()!=null||uri.getQuery()!=null||uri.getFragment()!=null)throw new Exception();state.put("server",url);state.put("pair",token.getText().toString().trim());Toast.makeText(this,"Conexión guardada",0).show();}catch(Exception e){Toast.makeText(this,"Usa una dirección HTTPS válida, sin parámetros ni contraseña.",1).show();}}));
 Switch memories=new Switch(this);memories.setText("Compartir mis recuerdos con mi IA al conversar");memories.setTextSize(16);memories.setChecked(state.get("share_memories","no").equals("yes"));memories.setOnCheckedChangeListener((b,on)->{if(on)new AlertDialog.Builder(this).setTitle("Tus recuerdos").setMessage("Los recuerdos guardados se enviarán a tu servidor y al proveedor de IA con tus próximos mensajes. ¿Quieres activarlo?").setPositiveButton("Activar",(d,w)->state.put("share_memories","yes")).setNegativeButton("Cancelar",(d,w)->{state.put("share_memories","no");memories.setChecked(false);}).show();else state.put("share_memories","no");});body.addView(memories);
 Switch aviso=new Switch(this);aviso.setText("Aviso de bienestar a Emanuele si lo paso muy mal");aviso.setTextSize(16);aviso.setChecked(state.get("guardian","no").equals("yes"));aviso.setOnCheckedChangeListener((b2,on)->{if(on)new AlertDialog.Builder(this).setTitle("Aviso de bienestar").setMessage("Si escribes algo que suene a estar muy mal, Emanuele recibirá solo una señal con tu nombre. Nunca verá tus palabras ni la conversación. ¿Quieres activarlo?").setPositiveButton("Activar",(d,w)->state.put("guardian","yes")).setNegativeButton("Cancelar",(d,w)->{state.put("guardian","no");aviso.setChecked(false);}).show();else state.put("guardian","no");});body.addView(aviso);
 body.addView(text("Trajes y episodios",20,true));paragraph("Emanuele puede mandarte trajes, juegos o episodios nuevos para Coco. Tócalos en WhatsApp y elige «Coco», o ábrelos desde aquí.");
 PetPack puesto=Episodios.activo(this);paragraph("Ahora: "+(puesto!=null?puesto.displayName+" (versión "+puesto.version+")":"Coco de siempre"+(PetView.NATALE?", con su traje de Navidad":"")));
 body.addView(button("Abrir un paquete…",()->{Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("*/*");i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/zip","application/x-zip-compressed","application/octet-stream"});try{startActivityForResult(i,15);}catch(ActivityNotFoundException e){Toast.makeText(this,"Este teléfono no puede abrir archivos.",1).show();}}));
 if(puesto!=null||!state.get("episodio_anterior","").isEmpty())body.addView(button("Volver al anterior",()->{Episodios.vuelveAtras(this);Toast.makeText(this,"Hecho: Coco vuelve a lo de antes.",0).show();show("Ajustes");}));
 if(puesto!=null)body.addView(button("Volver al Coco de siempre",()->{Episodios.cocoDeSiempre(this);Toast.makeText(this,"Hecho: el Coco de siempre.",0).show();show("Ajustes");}));
 body.addView(text("Mis datos",20,true));paragraph("Los datos locales se conservan al cerrar la app. Desinstalarla los elimina: puedes exportar una copia. No se envían avisos personales automáticamente a otra persona.");body.addView(button("Exportar mis datos",()->{Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("application/json");i.putExtra(Intent.EXTRA_TITLE,"coco-mis-datos.json");startActivityForResult(i,14);}));body.addView(button("Borrar historial de este teléfono",()->new AlertDialog.Builder(this).setMessage("¿Borrar las conversaciones locales? Los recuerdos y tareas se conservarán.").setPositiveButton("Borrar",(d,w)->{state.put("messages","[]");Toast.makeText(this,"Historial local borrado",0).show();}).setNegativeButton("Cancelar",null).show()));}
 void startPet(){try{startForegroundService(new Intent(this,OverlayService.class));Toast.makeText(this,"Coco aparecerá en tu pantalla",0).show();}catch(Exception e){Toast.makeText(this,"No se pudo activar. Vuelve a abrir la app e inténtalo de nuevo.",1).show();}}
 @Override public void onDestroy(){CocoVoice.stop();if(tts!=null){tts.stop();tts.shutdown();}pool.shutdownNow();vozPool.shutdownNow();super.onDestroy();}
}
