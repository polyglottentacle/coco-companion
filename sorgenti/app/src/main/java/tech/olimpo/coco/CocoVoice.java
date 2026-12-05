package tech.olimpo.coco;
import android.content.Context;import android.content.res.AssetFileDescriptor;import android.media.MediaPlayer;
/** La voce di Coco: frasi fisse incise (assets/voice, assets/frases, funzionano offline) e pezzi di voce
 *  dinamica dalla cuccia, in coda e mai sovrapposti. Per il resto resta il TTS Android. */
public class CocoVoice {
 private static MediaPlayer player;
 /** Stato condiviso da tutti i Coco a schermo (app e gatto flottante). */
 static volatile boolean hablando=false,escuchando=false;
 static final boolean NATALE=java.util.Calendar.getInstance().get(java.util.Calendar.MONTH)==java.util.Calendar.DECEMBER;
 static String fileFor(String text){
  if(text.startsWith("Miau. Soy Coco"))return NATALE?"voice/navidad.mp3":"voice/saludo.mp3";
  if(text.equals("Miau. Estoy aquí, Marta"))return "voice/aqui.mp3";
  if(text.startsWith("Marta, tienes un recordatorio"))return "voice/recordatorio.mp3";
  return null;}
 static boolean play(Context c,String text,PetView pet){
  String file=fileFor(text);if(file==null)return false;
  return playAsset(c,file,pet);}
 private static PetView ultimo; // l'ultimo gatto che ha parlato: lo stop lo riporta a riposo
 private static void fine(PetView pet){hablando=false;if(pet!=null)pet.speaking=false;}
 /** Riproduce un asset audio qualsiasi (frasi fisse o frasi del giorno di riserva). */
 static boolean playAsset(Context c,String file,PetView pet){
  stop();
  try{AssetFileDescriptor fd=c.getAssets().openFd(file);MediaPlayer p=new MediaPlayer();
   p.setDataSource(fd.getFileDescriptor(),fd.getStartOffset(),fd.getLength());fd.close();
   p.setOnCompletionListener(m->{m.release();if(player==m){player=null;fine(pet);}});
   p.setOnErrorListener((m,a,b)->{m.release();if(player==m){player=null;fine(pet);}return true;});
   p.prepare();if(pet!=null)pet.speaking=true;ultimo=pet;hablando=true;android.util.Log.d("CocoVoice","play "+file+" pet="+(pet!=null));p.start();player=p;return true;
  }catch(Exception e){fine(pet);return false;}}
 /** Pezzi della voce dinamica in attesa: suonano uno dopo l'altro, mai sovrapposti. */
 private static final java.util.ArrayDeque<java.io.File> cola=new java.util.ArrayDeque<>();
 /** Mette in coda un pezzo di voce dinamica (dal thread UI). Se non suona niente, parte subito. */
 static void enqueue(java.io.File f,PetView pet){if(player==null)playFile(f,pet);else cola.add(f);}
 /** Riproduce un file audio scaricato (la voce dinamica dalla cuccia), animando il gatto. */
 static void playFile(java.io.File f,PetView pet){
  if(player!=null){try{player.stop();player.release();}catch(Exception ignored){}player=null;}
  try{MediaPlayer p=new MediaPlayer();p.setDataSource(f.getAbsolutePath());
   p.setOnCompletionListener(m->{m.release();f.delete();if(player==m){player=null;siguiente(pet);}});
   p.setOnErrorListener((m,a,b)->{m.release();f.delete();if(player==m){player=null;siguiente(pet);}return true;});
   p.prepare();if(pet!=null)pet.speaking=true;ultimo=pet;hablando=true;android.util.Log.d("CocoVoice","playFile voz dinamica "+f.length()+" byte");p.start();player=p;
  }catch(Exception e){f.delete();siguiente(pet);}}
 private static void siguiente(PetView pet){java.io.File n=cola.poll();if(n!=null)playFile(n,pet);else fine(pet);}
 /** Silenzio immediato: ferma l'audio, svuota la coda e riporta il gatto a riposo. */
 static void stop(){java.io.File f;while((f=cola.poll())!=null)f.delete();if(player!=null){try{player.stop();player.release();}catch(Exception ignored){}player=null;android.util.Log.d("CocoVoice","stop");}hablando=false;if(ultimo!=null){ultimo.speaking=false;ultimo=null;}}
}
