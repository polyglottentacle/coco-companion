package tech.olimpo.coco;
import android.content.Context;import android.graphics.Bitmap;import android.graphics.BitmapFactory;import org.json.*;import java.io.InputStream;import java.util.*;

/** Pacchetto personaggio nel formato del Codex Pet Contract: pet.json + atlante 8x9 con celle 192x208.
 *  Lo stesso pacchetto funziona in Codex sul computer (CODEX_HOME/pets/<id>/) e qui da assets/pets/<id>/. */
public class PetPack {
 public static final int MAX_FRAMES=256;public static final double MAX_FPS=60.0;
 public static class Anim{public int[] frames;public long[] durations;public int loopStart;public String fallback;
  Anim(int[] f,long[] d,int loop,String fb){frames=f;durations=d;loopStart=loop;fallback=fb;}
  Anim copy(){return new Anim(frames.clone(),durations.clone(),loopStart,fallback);}
  long total(){long t=0;for(long d:durations)t+=d;return t;}
  /** Indice sprite al tempo trascorso; -1 se la traccia è terminata senza loop. */
  public int frameAt(long elapsed){long t=0;for(int i=0;i<frames.length;i++){t+=durations[i];if(elapsed<t)return frames[i];}
   if(loopStart<0)return -1;long tail=0;for(int i=loopStart;i<frames.length;i++)tail+=durations[i];
   if(tail<=0)return frames[frames.length-1];long extra=(elapsed-total())%tail;
   for(int i=loopStart;i<frames.length;i++){extra-=durations[i];if(extra<0)return frames[i];}return frames[frames.length-1];}
  /** Millisecondi al prossimo cambio di fotogramma: il gatto flottante ridisegna solo allora (risparmio batteria). */
  public long restante(long elapsed){long t=0;for(int i=0;i<frames.length;i++){t+=durations[i];if(elapsed<t)return t-elapsed;}
   if(loopStart<0)return 0;long tail=0;for(int i=loopStart;i<frames.length;i++)tail+=durations[i];if(tail<=0)return 1000;
   long extra=(elapsed-total())%tail,acc=0;for(int i=loopStart;i<frames.length;i++){acc+=durations[i];if(extra<acc)return acc-extra;}return 1;}}
 public String id="pet",displayName="Pet",description="";public Bitmap sheet;public int frameW=192,frameH=208,cols=8,rows=9,frameCount=72;
 public int version=1,minApp=0;
 public Map<String,Anim> animations=new HashMap<>();

 /** Da dove si leggono i file del pacchetto: gli asset dell'app o una cartella importata. */
 interface Fuente{InputStream abre(String nombre)throws java.io.IOException;}
 /** Pacchetto non valido: il messaggio è già in spagnolo, pronto per Marta. */
 static final class Invalido extends Exception{Invalido(String m){super(m);}}

 /** Carica assets/pets/<petId>/pet.json. Restituisce null se il pacchetto manca o non rispetta il contratto. */
 public static PetPack load(Context c,String petId){
  try{return carga(n->c.getAssets().open("pets/"+petId+"/"+n),petId);}catch(Exception e){return null;}
 }
 /** Carica un pacchetto importato (cartella con pet.json). null se non valido. */
 public static PetPack loadDir(java.io.File dir){
  try{return carga(n->new java.io.FileInputStream(new java.io.File(dir,n)),dir.getName());}catch(Exception e){return null;}
 }
 /** Valida un pacchetto importato e lo restituisce; se non va, spiega perché (in spagnolo). */
 public static PetPack valida(java.io.File dir)throws Invalido{
  try{return carga(n->new java.io.FileInputStream(new java.io.File(dir,n)),dir.getName());}
  catch(Invalido e){throw e;}catch(Exception e){throw new Invalido("El paquete no se puede leer: está dañado o incompleto.");}
 }
 static PetPack carga(Fuente f,String petId)throws Exception{
  PetPack p=new PetPack();JSONObject m;
  try(InputStream in=f.abre("pet.json")){byte[] buf=new byte[8192];int n=0,r;while((r=in.read(buf,n,buf.length-n))>0){n+=r;if(n==buf.length){if(buf.length>=262144)throw new Invalido("pet.json es demasiado grande.");buf=Arrays.copyOf(buf,buf.length*2);}}m=new JSONObject(new String(buf,0,n,java.nio.charset.StandardCharsets.UTF_8));}
  catch(java.io.FileNotFoundException e){throw new Invalido("Falta pet.json: no es un paquete de Coco.");}
  catch(JSONException e){throw new Invalido("pet.json no es válido.");}
  p.id=m.optString("id",petId);p.displayName=m.optString("displayName",p.id);p.description=m.optString("description","");
  p.version=m.optInt("version",1);p.minApp=m.optInt("minApp",0);
  String sheetName=m.optString("spritesheetPath","spritesheet.webp").trim();
  if(sheetName.isEmpty())sheetName="spritesheet.webp";
  if(sheetName.startsWith("/")||sheetName.contains("..")||sheetName.contains("\\"))throw new Invalido("La ruta de la imagen no es válida."); // percorso figlio relativo
  JSONObject frame=m.optJSONObject("frame");
  if(frame!=null){p.frameW=frame.optInt("width");p.frameH=frame.optInt("height");p.cols=frame.optInt("columns");p.rows=frame.optInt("rows");}
  if(p.frameW<=0||p.frameH<=0||p.cols<=0||p.rows<=0)throw new Invalido("La cuadrícula (frame) no es válida.");
  long px=(long)p.frameW*p.cols*p.frameH*p.rows;if(px>4096L*4096L)throw new Invalido("La imagen es demasiado grande.");
  try(InputStream in=f.abre(sheetName)){p.sheet=BitmapFactory.decodeStream(in);}catch(java.io.FileNotFoundException e){throw new Invalido("Falta la imagen del personaje.");}
  if(p.sheet==null)throw new Invalido("La imagen del personaje está dañada.");
  if(p.frameW*p.cols!=p.sheet.getWidth()||p.frameH*p.rows!=p.sheet.getHeight())throw new Invalido("La imagen ("+p.sheet.getWidth()+"×"+p.sheet.getHeight()+") no coincide con la cuadrícula declarada ("+(p.frameW*p.cols)+"×"+(p.frameH*p.rows)+").");
  p.frameCount=p.cols*p.rows;if(p.frameCount>MAX_FRAMES)throw new Invalido("Demasiados fotogramas.");
  Map<String,Anim> custom=new HashMap<>();JSONObject specs=m.optJSONObject("animations");
  if(specs!=null)for(Iterator<String> it=specs.keys();it.hasNext();){String name=it.next();JSONObject s=specs.optJSONObject(name);if(s==null)throw new Invalido("La animación «"+name+"» no es válida.");
   JSONArray fr=s.optJSONArray("frames");if(fr==null||fr.length()==0)throw new Invalido("La animación «"+name+"» no tiene fotogramas.");
   int[] frames=new int[fr.length()];for(int i=0;i<frames.length;i++){frames[i]=fr.optInt(i,-1);if(frames[i]<0||frames[i]>=p.frameCount)throw new Invalido("La animación «"+name+"» usa fotogramas que no existen.");}
   double fps=s.optDouble("fps",8.0);if(!(fps>0)||fps>MAX_FPS)throw new Invalido("La velocidad de «"+name+"» no es válida.");
   long dur=Math.max(1,Math.round(1000.0/fps));long[] durations=new long[frames.length];Arrays.fill(durations,dur);
   String fb=s.optString("fallback","");if(fb.isEmpty())fb="idle";
   custom.put(name,new Anim(frames,durations,s.optBoolean("loop",true)?0:-1,fb));}
  p.animations=withDefaults(custom,p.cols);
  for(Map.Entry<String,Anim> e:p.animations.entrySet()){for(int fr:e.getValue().frames)if(fr>=p.frameCount)throw new Invalido("Faltan animaciones básicas para esta cuadrícula (por ejemplo «"+e.getKey()+"»): decláralas en pet.json.");if(!p.animations.containsKey(e.getValue().fallback))throw new Invalido("La animación «"+e.getKey()+"» vuelve a una que no existe.");}
  return p;
 }

 // Animazioni predefinite identiche a codex-rs tui/src/pets/model.rs
 static Anim idleAnim(){return new Anim(new int[]{0,1,2,3,4,5},new long[]{1680,660,660,840,840,1920},0,"idle");}
 static Anim rowAnim(int row,int count,long dur,long last,int cols){int[] f=new int[count];long[] d=new long[count];
  for(int i=0;i<count;i++){f[i]=row*cols+i;d[i]=i==count-1?last:dur;}return new Anim(f,d,0,"idle");}
 static void settleIntoIdle(Anim a,Anim idle){int n=a.frames.length; // tre ripetizioni, poi riposo in loop
  int[] f=new int[n*3+idle.frames.length];long[] d=new long[f.length];
  for(int rep=0;rep<3;rep++)for(int i=0;i<n;i++){f[rep*n+i]=a.frames[i];d[rep*n+i]=a.durations[i];}
  System.arraycopy(idle.frames,0,f,n*3,idle.frames.length);System.arraycopy(idle.durations,0,d,n*3,idle.durations.length);
  a.frames=f;a.durations=d;a.loopStart=n*3;}
 static Map<String,Anim> withDefaults(Map<String,Anim> custom,int cols){
  Map<String,Anim> out=new HashMap<>(custom);Anim idle=out.containsKey("idle")?out.remove("idle"):idleAnim();
  String[][] names={{"running-right","1","8","120","220"},{"running-left","2","8","120","220"},{"waving","3","4","140","280"},
   {"jumping","4","5","140","280"},{"failed","5","8","140","240"},{"waiting","6","6","150","260"},{"running","7","6","120","220"},
   {"review","8","6","150","280"},{"move_right","1","8","120","220"},{"move_left","2","8","120","220"},{"wave","3","4","140","280"},
   {"bounce","4","5","140","280"},{"sad","5","8","140","240"}};
  for(String[] n:names){String name=n[0];boolean wasCustom=out.containsKey(name);
   Anim a=wasCustom?out.get(name):rowAnim(Integer.parseInt(n[1]),Integer.parseInt(n[2]),Long.parseLong(n[3]),Long.parseLong(n[4]),cols);
   if(name.equals("running")||name.equals("waiting")||name.equals("failed"))a.loopStart=0;
   else if(name.equals("review"))settleIntoIdle(a,idle);
   else if(!wasCustom)settleIntoIdle(a,idleAnim());
   out.put(name,a);}
  out.put("idle",idle);return out;}
}
