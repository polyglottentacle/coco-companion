package tech.olimpo.coco;
import org.json.*;import java.net.*;import java.io.*;import java.nio.charset.StandardCharsets;
final class ApiClient {
 /** Un errore con un messaggio già pronto, in spagnolo, da mostrare a Marta così com'è. */
 static class Aviso extends IOException{Aviso(String m){super(m);}}
 /** La richiesta NON è mai arrivata alla cuccia (DNS, connessione rifiutata, tunnel morto):
  *  solo in questo caso è sicuro risuonare il campanello e riprovare, senza rischio di doppio addebito. */
 static final class NoLlega extends Aviso{NoLlega(String m){super(m);}}
 static final String SIN_CASA="La casa de Coco no responde ahora. Inténtalo de nuevo en un ratito.";
 static final String LENTO="Coco ha tardado demasiado en contestar. Inténtalo de nuevo en un ratito.";

 /** Apre e connette. Gli errori di questa fase significano che la cuccia non ha ricevuto nulla. */
 static HttpURLConnection abre(CocoState s,String path,int readMs)throws IOException{
  URL url=new URL(s.get("server","")+path);if(!url.getProtocol().equals("https"))throw new Aviso("La conexión necesita HTTPS.");
  HttpURLConnection c=(HttpURLConnection)url.openConnection();c.setInstanceFollowRedirects(false);c.setConnectTimeout(12000);c.setReadTimeout(readMs);c.setRequestMethod("POST");c.setRequestProperty("Content-Type","application/json");c.setRequestProperty("Authorization","Bearer "+s.get("pair",""));c.setDoOutput(true);
  try{c.connect();}
  catch(UnknownHostException|ConnectException|NoRouteToHostException|SocketTimeoutException e){c.disconnect();throw new NoLlega(SIN_CASA);}
  return c;
 }
 /** Legge la risposta JSON della cuccia. Una pagina non-JSON è di Cloudflare, non della cuccia. */
 static JSONObject lee(HttpURLConnection c)throws IOException{
  int status;
  try{status=c.getResponseCode();}catch(SocketTimeoutException e){throw new Aviso(LENTO);} // la cuccia può aver già lavorato: niente riprova automatica
  InputStream in=status==200?c.getInputStream():c.getErrorStream();ByteArrayOutputStream buf=new ByteArrayOutputStream();
  try{if(in!=null)try(InputStream r=in){byte[] b=new byte[4096];int n;while((n=r.read(b))!=-1){buf.write(b,0,n);if(buf.size()>131072)throw new Aviso(SIN_CASA);}}}
  catch(SocketTimeoutException e){throw new Aviso(LENTO);}
  JSONObject answer;
  try{answer=new JSONObject(buf.toString("UTF-8"));}
  catch(JSONException e){
   // 502 = cloudflared non raggiunge la cuccia; 530 = tunnel inesistente: in entrambi la cuccia non ha ricevuto nulla.
   if(status==502||status==530)throw new NoLlega(SIN_CASA);
   throw new Aviso(SIN_CASA);}
  if(status!=200)throw new Aviso(answer.optString("error",SIN_CASA));
  return answer;
 }
 static void escribe(HttpURLConnection c,String body)throws IOException{try(OutputStream o=c.getOutputStream()){o.write(body.getBytes(StandardCharsets.UTF_8));}}

 /** rid = numero della richiesta: rimandando lo stesso numero (Reintentar) la cuccia non paga due volte. */
 static String chat(CocoState s,String text,String rid)throws Exception{
  // Lettura 90 s: più dei 55 s che la cuccia concede al cervello, così la cuccia risponde sempre per prima.
  HttpURLConnection c=abre(s,"/api/chat",90000);
  try{JSONObject payload=new JSONObject();payload.put("message",text);payload.put("id",rid); // Local memories are uploaded only after a separate explicit opt-in.
   if(s.get("share_memories","no").equals("yes"))payload.put("memories",s.array("memories"));
   if(s.get("guardian","no").equals("yes"))payload.put("guardian",true); // consenso esplicito di Marta al segnale di benessere
   escribe(c,payload.toString());
   String reply=lee(c).optString("reply","");if(reply.isEmpty())throw new Aviso(SIN_CASA);return reply;
  }finally{c.disconnect();}
 }
 /** La frase del día: la prepara il cervello nella cuccia e resta anche nella sua memoria. */
 static String frase(CocoState s)throws Exception{
  HttpURLConnection c=abre(s,"/api/frase",90000);
  try{escribe(c,"{}");String f=lee(c).optString("frase","");if(f.isEmpty())throw new Aviso(SIN_CASA);return f;}finally{c.disconnect();}
 }
 /** Il campanello: un indirizzo fisso che dice dove sta la cuccia oggi (il tunnel cambia nome ai riavvii). */
 static void resolve(CocoState s){
  String pointer=s.get("pointer","");if(pointer.isEmpty())return;
  // Prima l'API di GitHub (cache 60 s): la copia "raw" resta in cache fino a 5 minuti e, dopo un riavvio
  // del PC, darebbe l'indirizzo vecchio (provato il 2/12). La "raw" resta come riserva (limite 60 letture/ora per IP).
  java.util.regex.Matcher m=java.util.regex.Pattern.compile("^https://raw\\.githubusercontent\\.com/([^/]+)/([^/]+)/([^/]+)/(.+)$").matcher(pointer);
  if(m.matches()&&leeCampanello(s,"https://api.github.com/repos/"+m.group(1)+"/"+m.group(2)+"/contents/"+m.group(4)+"?ref="+m.group(3),true))return;
  leeCampanello(s,pointer,false);
 }
 private static boolean leeCampanello(CocoState s,String direccion,boolean api){
  try{URL url=new URL(direccion);if(!url.getProtocol().equals("https"))return false;
   HttpURLConnection c=(HttpURLConnection)url.openConnection();c.setConnectTimeout(8000);c.setReadTimeout(8000);
   c.setUseCaches(false);c.setRequestProperty("Cache-Control","no-cache");c.setRequestProperty("User-Agent","Coco-app");
   if(api)c.setRequestProperty("Accept","application/vnd.github.raw+json");
   try{if(c.getResponseCode()!=200)return false;ByteArrayOutputStream buf=new ByteArrayOutputStream();
    try(InputStream in=c.getInputStream()){byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1){buf.write(b,0,n);if(buf.size()>8192)return false;}}
    String home=new JSONObject(buf.toString("UTF-8")).optString("url","");
    if(!home.startsWith("https://"))return false;
    s.put("server",home.replaceAll("/+$",""));android.util.Log.d("Coco","campanello letto "+(api?"(API)":"(raw)"));return true;
   }finally{c.disconnect();}
  }catch(Exception e){return false;} // senza campanello si usa l'ultimo indirizzo noto
 }
 /** Spezza il testo in pezzi di frasi intere (max ~170 caratteri l'uno, ~900 in tutto):
  *  il primo pezzo si sente presto mentre la voce prepara i successivi. */
 static java.util.List<String> trozos(String text){
  java.util.List<String> out=new java.util.ArrayList<>();StringBuilder cur=new StringBuilder();int total=0;
  for(String f:text.trim().split("(?<=[.!?…])\\s+")){
   if(f.isEmpty())continue;
   if(total+f.length()>900)break;total+=f.length();
   while(f.length()>170){int cut=f.lastIndexOf(' ',170);if(cut<60)cut=170; // frase lunghissima: si taglia tra parole
    if(cur.length()>0){out.add(cur.toString());cur.setLength(0);}out.add(f.substring(0,cut).trim());f=f.substring(cut).trim();}
   if(cur.length()>0&&(out.isEmpty()||cur.length()+1+f.length()>170)){out.add(cur.toString());cur.setLength(0);} // il primo pezzo è la sola prima frase: si sente prima
   if(cur.length()>0)cur.append(' ');cur.append(f);}
  if(cur.length()>0)out.add(cur.toString());
  // Prima frase lunga: si spezza alla prima pausa (virgola, punto e virgola, due punti) tra 15 e 60 caratteri.
  // Ogni pezzo costa ~25 s fissi + ~0,36 s per carattere: un primo pezzo corto fa sentire Coco prima.
  if(!out.isEmpty()&&out.get(0).length()>60){String p=out.get(0);int cut=-1;
   for(int i=15;i<Math.min(60,p.length()-10);i++){char ch=p.charAt(i);if(ch==','||ch==';'||ch==':'){cut=i;break;}}
   if(cut>0){out.set(0,p.substring(cut+1).trim());out.add(0,p.substring(0,cut+1).trim());}}
  return out;
 }
 /** Ordina un audio alla cuccia: risposta immediata con il numero di ritiro. */
 static String pideVoz(CocoState s,String text)throws Exception{
  HttpURLConnection c=abre(s,"/api/voz/pedir",30000);
  try{JSONObject p=new JSONObject();p.put("text",text);escribe(c,p.toString());return lee(c).getString("id");}finally{c.disconnect();}
 }
 /** Ritira l'audio ordinato con tante richieste brevi (Cloudflare taglia quelle oltre i 100 s).
  *  Si ferma da solo se nel frattempo Marta ha chiesto silenzio (vigente != mio). */
 static java.io.File esperaVoz(CocoState s,String id,java.io.File dir,java.util.concurrent.atomic.AtomicInteger vigente,int mio)throws Exception{
  long fin=System.currentTimeMillis()+8*60_000L;
  while(System.currentTimeMillis()<fin){
   if(vigente.get()!=mio)throw new Aviso("cancelado");
   URL url=new URL(s.get("server","")+"/api/voz/"+URLEncoder.encode(id,"UTF-8"));
   HttpURLConnection c=(HttpURLConnection)url.openConnection();c.setInstanceFollowRedirects(false);c.setConnectTimeout(12000);c.setReadTimeout(30000);c.setRequestProperty("Authorization","Bearer "+s.get("pair",""));
   try{int st=c.getResponseCode();
    if(st==200){java.io.File f=java.io.File.createTempFile("voz",".wav",dir);
     try(InputStream in=c.getInputStream();OutputStream o=new java.io.FileOutputStream(f)){byte[] b=new byte[8192];int n;long tot=0;while((n=in.read(b))!=-1){tot+=n;if(tot>16_000_000)throw new Aviso("Audio demasiado grande.");o.write(b,0,n);}}
     return f;}
    if(st!=202)throw new Aviso("La voz de Coco no está disponible ahora.");
   }finally{c.disconnect();}
   Thread.sleep(2500);
  }
  throw new Aviso("La voz de Coco tarda demasiado.");
 }
 /** Silencio: la cuccia butta i pezzi non ancora iniziati, così la voce non lavora a vuoto. */
 static void cancelaVoces(CocoState s){
  try{HttpURLConnection c=abre(s,"/api/voz/cancelar",15000);try{escribe(c,"{}");c.getResponseCode();}finally{c.disconnect();}}catch(Exception ignored){}
 }
}
