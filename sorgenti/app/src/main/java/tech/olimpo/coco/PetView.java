package tech.olimpo.coco;
import android.content.*;import android.graphics.*;import android.view.*;
public class PetView extends View {
 private PetPack pack;private Paint paint=new Paint(3);private long start=android.os.SystemClock.uptimeMillis();
 public boolean speaking=false;public int outfit=0;private boolean running=false;
 /** Modalità risparmio (gatto flottante, acceso tutto il giorno): niente passeggiata né dondolio,
  *  si ridisegna solo quando cambia il fotogramma invece di 16 volte al secondo. */
 public boolean ahorro=false;
 private String animName="idle";private long animStart=start;
 private String force;private long forceUntil;private long ritualeAt=start+15000;
 static final boolean NATALE=java.util.Calendar.getInstance().get(java.util.Calendar.MONTH)==java.util.Calendar.DECEMBER;
 /** Una reazione chiesta dalla chat ([[do:]]): vince sul ciclo normale per qualche secondo. */
 public void playAnim(String name,float seconds){force=name;forceUntil=android.os.SystemClock.uptimeMillis()+(long)(seconds*1000);}
 public PetView(Context c){super(c);setContentDescription("Coco, gato animado");setDefaultFocusHighlightEnabled(false);
  pack=Episodios.activo(c); // un pacchetto importato e attivato vince sul Natale automatico
  if(pack==null)pack=PetPack.load(c,NATALE?"coco-navidad":"coco");if(pack==null)pack=PetPack.load(c,"coco");}
 /** Anteprima di un pacchetto prima di attivarlo. */
 public PetView(Context c,PetPack anteprima){super(c);setContentDescription("Vista previa del paquete");setDefaultFocusHighlightEnabled(false);pack=anteprima;}
 /** Nomi delle animazioni del pacchetto (per l'anteprima). */
 public java.util.List<String> animaciones(){java.util.List<String> l=new java.util.ArrayList<>();if(pack!=null)l.addAll(new java.util.TreeSet<>(pack.animations.keySet()));return l;}
 /** Dice se il pacchetto attuale conosce un'animazione: cosi' la chat puo' chiedere i giochi per nome. */
 public boolean has(String n){return pack!=null&&pack.animations.containsKey(n);}
 private boolean navidad(){return pack!=null&&"coco-navidad".equals(pack.id);}
 @Override protected void onAttachedToWindow(){super.onAttachedToWindow();running=true;invalidate();}
 @Override protected void onDetachedFromWindow(){running=false;super.onDetachedFromWindow();}
 @Override protected void onDraw(Canvas c){super.onDraw(c);if(pack==null)return;
  long now=android.os.SystemClock.uptimeMillis();long t=now-start;
  // Lo stato vale per tutti i Coco: anche il gatto flottante parla quando parla l'app, e ascolta durante il dettato.
  boolean talking=speaking||CocoVoice.hablando,listening=!talking&&CocoVoice.escuchando;
  int phase=(int)(t/1000)%16;boolean walk=!talking&&!listening&&!ahorro&&phase<6&&!navidad();boolean right=Math.cos(t/1800.0)>0;
  String want=talking?"review":listening?"waiting":walk?"running":"idle"; // parlando, Coco miagola; ascoltando, sta attento
  if(!talking&&!listening&&force!=null){if(now<forceUntil)want=force;else force=null;}
  // Piccoli riti spontanei quando riposa: un saluto, un saltello, uno sguardo in giro.
  if(!talking&&!listening&&force==null&&!walk&&now>ritualeAt){ritualeAt=now+20000+(long)(Math.random()*25000);String[] riti=navidad()?new String[]{"wave","pelota","regalo","cucu"}:new String[]{"bounce","waiting","wave"};force=riti[(int)(Math.random()*riti.length)];forceUntil=now+(navidad()?3000:2200);want=force;}
  if(!want.equals(animName)){animName=want;animStart=now;android.util.Log.d("PetView","anim="+animName);}
  PetPack.Anim a=pack.animations.get(animName);if(a==null){animName="idle";animStart=now;a=pack.animations.get("idle");}
  int f=a.frameAt(now-animStart);
  if(f<0){animName=a.fallback;animStart=now;a=pack.animations.get(animName);f=a.frameAt(0);}
  int col=f%pack.cols,row=f/pack.cols;
  Rect src=new Rect(col*pack.frameW,row*pack.frameH,(col+1)*pack.frameW,(row+1)*pack.frameH);
  float size=Math.min(getWidth()*.85f,getHeight()*.85f);
  float h=size,w=size*pack.frameW/(float)pack.frameH,x=(getWidth()-w)/2f,y=(getHeight()-h)/2f;
  if(walk)x=(float)(getWidth()-w)*(.5f+.5f*(float)Math.sin(t/1800.0));else if(!ahorro)y+=(float)Math.sin(t/800.0)*2;
  RectF dst=new RectF(x,y,x+w,y+h);
  if(walk&&!right){c.save();c.scale(-1f,1f,x+w/2f,0f);c.drawBitmap(pack.sheet,src,dst,paint);c.restore();}
  else c.drawBitmap(pack.sheet,src,dst,paint);
  if(outfit>0&&!walk&&!navidad()){paint.setColor(outfit==1?Color.rgb(23,86,64):Color.rgb(45,98,173));Path bandana=new Path();bandana.moveTo(x+w*.40f,y+h*.48f);bandana.lineTo(x+w*.63f,y+h*.48f);bandana.lineTo(x+w*.52f,y+h*.63f);bandana.close();c.drawPath(bandana,paint);}
  if(walk){paint.setColor(Color.rgb(218,151,88));c.drawCircle(getWidth()*.82f,(y+h)*.9f,Math.max(5,h*.035f),paint);}
  if(running&&getWindowVisibility()==VISIBLE){
   long next=60;
   if(ahorro){next=a.restante(now-animStart);if(next<=0)next=1000;
    if(force!=null)next=Math.min(next,forceUntil-now);else if(!talking&&!listening)next=Math.min(next,ritualeAt-now);
    next=Math.max(40,Math.min(1000,next));} // al massimo un secondo: così coglie anche quando inizia a parlare
   postInvalidateDelayed(next);}
 }
}
