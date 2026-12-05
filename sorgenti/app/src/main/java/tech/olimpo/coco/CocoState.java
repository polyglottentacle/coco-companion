package tech.olimpo.coco;
import android.content.*;import org.json.*;
final class CocoState {
 final SharedPreferences prefs; CocoState(Context c){prefs=c.getSharedPreferences("coco_private",0);}
 String get(String k,String fallback){return prefs.getString(k,fallback);} void put(String k,String v){prefs.edit().putString(k,v).apply();}
 JSONArray array(String k){try{return new JSONArray(get(k,"[]"));}catch(Exception e){return new JSONArray();}}
 void append(String k,JSONObject o){JSONArray a=array(k);a.put(o);put(k,a.toString());}
 JSONObject item(String text){JSONObject o=new JSONObject();try{o.put("id",java.util.UUID.randomUUID().toString());o.put("text",text);o.put("done",false);o.put("created",System.currentTimeMillis());}catch(Exception ignored){}return o;}
 void message(String role,String text){JSONObject o=item(text);try{o.put("role",role);}catch(Exception ignored){}append("messages",o);}
 void remove(String k,int i){JSONArray a=array(k);a.remove(i);put(k,a.toString());}
 String export(){JSONObject o=new JSONObject();try{o.put("format","coco-export-v1");o.put("memories",array("memories"));o.put("tasks",array("tasks"));o.put("messages",array("messages"));}catch(Exception ignored){}return o.toString();}
 /** La configurazione cotta nell'APK (profilo, campanello): Marta non vede mai server né codici.
  *  Se l'APK porta un profilo DIVERSO da quello che il telefono usava (es. dal profilo di prova a quello di Marta),
  *  il telefono riparte da zero come appena installato: cronologia, ricordi, impegni, consensi e trajes erano del
  *  profilo vecchio. Stesso profilo = aggiornamento normale: non si tocca nulla. I permessi di Android restano. */
 static void aplicaConfig(Context c,CocoState s){
  JSONObject cfg;
  try(java.io.InputStream in=c.getAssets().open("config.json")){java.io.ByteArrayOutputStream bu=new java.io.ByteArrayOutputStream();byte[] k=new byte[4096];int n;while((n=in.read(k))!=-1)bu.write(k,0,n);cfg=new JSONObject(bu.toString("UTF-8"));}
  catch(Exception e){return;}
  String huella=huella(cfg.optString("pair",""));
  if(!huella.isEmpty()&&!huella.equals(s.get("perfil_apk",""))){
   String actual=s.get("pair","");
   if(!actual.isEmpty()&&!huella.equals(huella(actual))){
    s.prefs.edit().clear().commit();c.deleteDatabase("companion.db");Episodios.borra(new java.io.File(c.getFilesDir(),"episodios"));
    android.util.Log.d("Coco","perfil nuevo en el APK: datos locales del perfil anterior borrados");
   }
   s.put("perfil_apk",huella);
  }
  for(String key:new String[]{"server","pair","name","read","pointer"})if(s.get(key,"").isEmpty()&&cfg.has(key))s.put(key,cfg.optString(key,""));
 }
 /** Impronta corta del codice (mai il codice stesso): serve solo a capire se il profilo è cambiato. */
 static String huella(String pair){
  if(pair==null||pair.isEmpty())return "";
  try{byte[] d=java.security.MessageDigest.getInstance("SHA-256").digest(pair.getBytes("UTF-8"));StringBuilder b=new StringBuilder();for(int i=0;i<8;i++)b.append(String.format("%02x",d[i]&0xff));return b.toString();}catch(Exception e){return "";}
 }
}
