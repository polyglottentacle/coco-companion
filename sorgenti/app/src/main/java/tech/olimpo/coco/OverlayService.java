package tech.olimpo.coco;
import android.app.*;import android.content.*;import android.content.res.Configuration;import android.graphics.Color;import android.graphics.PixelFormat;import android.graphics.drawable.GradientDrawable;import android.os.*;import android.provider.Settings;import android.view.*;import android.widget.*;
/** Coco sopra le altre app. Attivazione volontaria (permesso «mostra sopra le altre app»), si nasconde dalla notifica.
 *  La finestra è grande quanto il gatto (e il mini-menu quando è aperto): fuori da lì i tocchi vanno all'app sotto. */
public class OverlayService extends Service {
 WindowManager manager;WindowManager.LayoutParams params;LinearLayout root;PetView pet;LinearLayout menu;
 AppOpsManager ops;AppOpsManager.OnOpChangedListener vigia;final Handler ui=new Handler(Looper.getMainLooper());
 // La rotazione si ascolta dal display: onConfigurationChanged da solo arrivava con le misure vecchie
 // (tornando in verticale Coco restava per un terzo fuori dallo schermo).
 android.hardware.display.DisplayManager dm;android.hardware.display.DisplayManager.DisplayListener giro;
 public IBinder onBind(Intent i){return null;}
 /** Il gatto flottante si nasconde mentre l'app Coco è in primo piano: c'è già il gatto grande, e quello
  *  piccolo copriva i pulsanti (Escuchar, Silencio). Ricompare appena Marta passa a un'altra app. */
 static OverlayService activo;static volatile boolean appDavanti=false;
 static void enApp(boolean dentro){appDavanti=dentro;OverlayService s=activo;if(s!=null&&s.root!=null){s.root.setVisibility(dentro?View.GONE:View.VISIBLE);if(!dentro)s.root.post(s::clamp);}}
 int dp(float n){return (int)(getResources().getDisplayMetrics().density*n+.5f);}
 Button chip(String label){Button b=new Button(this);b.setText(label);b.setTextSize(14);b.setAllCaps(false);b.setTextColor(Color.WHITE);
  GradientDrawable bg=new GradientDrawable();bg.setColor(Color.rgb(23,62,53));bg.setCornerRadius(dp(14));b.setBackground(bg);
  b.setPadding(dp(10),0,dp(10),0);LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(dp(92),dp(44));p.setMargins(dp(2),0,dp(2),0);b.setLayoutParams(p);return b;}
 void open(String extra){menu.setVisibility(View.GONE);root.post(this::clamp);
  startActivity(MainActivity.abrir(this,extra));}
 /** Zona utilizzabile, nelle coordinate della finestra: queste partono già sotto la barra di stato
  *  (la finestra rispetta le barre di sistema), quindi l'origine è 0 e la misura è lo schermo meno le barre. */
 int[] area(){
  if(Build.VERSION.SDK_INT>=30){WindowMetrics m=manager.getCurrentWindowMetrics();android.graphics.Insets in=m.getWindowInsets().getInsetsIgnoringVisibility(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());android.graphics.Rect b=m.getBounds();
   return new int[]{0,0,b.width()-in.left-in.right,b.height()-in.top-in.bottom};}
  android.util.DisplayMetrics d=getResources().getDisplayMetrics();return new int[]{0,0,d.widthPixels,d.heightPixels};}
 /** Tiene Coco dentro la zona utilizzabile (dopo un trascinamento, l'apertura del menu o una rotazione). */
 void clamp(){if(root==null||manager==null)return;int[] a=area();int w=Math.max(root.getWidth(),dp(120)),h=Math.max(root.getHeight(),dp(120));
  params.x=Math.max(a[0],Math.min(a[2]-w,params.x));params.y=Math.max(a[1],Math.min(a[3]-h,params.y));
  try{manager.updateViewLayout(root,params);}catch(Exception e){stopSelf();}}
 @Override public void onConfigurationChanged(Configuration c){super.onConfigurationChanged(c);ui.postDelayed(this::clamp,300);}
 @Override public int onStartCommand(Intent i,int flags,int id){if(i!=null&&"STOP".equals(i.getAction())){stopSelf();return START_NOT_STICKY;}if(pet!=null)return START_NOT_STICKY;
 NotificationManager nm=getSystemService(NotificationManager.class);nm.createNotificationChannel(new NotificationChannel("coco_pet","Coco en pantalla",NotificationManager.IMPORTANCE_LOW));
 PendingIntent open=PendingIntent.getActivity(this,0,MainActivity.abrir(this,null),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);PendingIntent stop=PendingIntent.getService(this,1,new Intent(this,OverlayService.class).setAction("STOP"),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
 Notification n=new Notification.Builder(this,"coco_pet").setSmallIcon(tech.olimpo.coco.R.drawable.ic_stat_coco).setContentTitle("Coco está en tu pantalla").setContentText("Tócame para hablar conmigo. Puedes ocultarme aquí.").setOngoing(true).setContentIntent(open).addAction(new Notification.Action.Builder(null,"Ocultar Coco",stop).build()).build();
 // startForeground SUBITO (entro 5 s dalla richiesta), anche se poi il permesso manca e ci si ferma.
 if(Build.VERSION.SDK_INT>=34)startForeground(8,n,android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);else startForeground(8,n);
 if(!Settings.canDrawOverlays(this)){stopSelf();return START_NOT_STICKY;}
 manager=(WindowManager)getSystemService(WINDOW_SERVICE);
 root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);
 pet=new PetView(this);pet.ahorro=true;try{pet.outfit=Integer.parseInt(new CocoState(this).get("outfit","0"));}catch(Exception ignored){}
 root.addView(pet,new LinearLayout.LayoutParams(dp(120),dp(120)));
 // Il mini-menu della graffetta: due scelte sotto Coco, senza aprire l'app intera.
 menu=new LinearLayout(this);menu.setOrientation(LinearLayout.HORIZONTAL);menu.setVisibility(View.GONE);
 Button write=chip("Escribe"),talk=chip("Habla");menu.addView(write);menu.addView(talk);
 root.addView(menu,new LinearLayout.LayoutParams(-2,dp(46)));
 write.setOnClickListener(v->open("compose"));talk.setOnClickListener(v->open("dictate"));
 params=new WindowManager.LayoutParams(WindowManager.LayoutParams.WRAP_CONTENT,WindowManager.LayoutParams.WRAP_CONTENT,WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE|WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED,PixelFormat.TRANSLUCENT);params.gravity=Gravity.TOP|Gravity.LEFT;params.x=0;params.y=dp(260);
 pet.setOnTouchListener(new View.OnTouchListener(){float downX,downY;int ox,oy;boolean moved;public boolean onTouch(View v,android.view.MotionEvent e){switch(e.getAction()){case MotionEvent.ACTION_DOWN:downX=e.getRawX();downY=e.getRawY();ox=params.x;oy=params.y;moved=false;return true;case MotionEvent.ACTION_MOVE:float dx=e.getRawX()-downX,dy=e.getRawY()-downY;if(Math.abs(dx)+Math.abs(dy)>12)moved=true;params.x=ox+(int)dx;params.y=oy+(int)dy;clamp();return true;case MotionEvent.ACTION_UP:
  if(!moved){ // un tocco: Coco saluta con la sua voce e offre le due scelte
   boolean showing=menu.getVisibility()==View.VISIBLE;
   menu.setVisibility(showing?View.GONE:View.VISIBLE);root.post(OverlayService.this::clamp);
   if(!showing)CocoVoice.play(OverlayService.this,"Miau. Estoy aquí, "+new CocoState(OverlayService.this).get("name","Marta"),pet);
  }return true;}return false;}});
 if(appDavanti)root.setVisibility(View.GONE); // acceso da Ajustes: compare quando Marta esce dall'app
 try{manager.addView(root,params);}catch(Exception e){pet=null;root=null;stopSelf();return START_NOT_STICKY;}
 activo=this;
 // Se Marta toglie il permesso mentre Coco è a schermo, il servizio si chiude da solo (niente finestre orfane).
 ops=getSystemService(AppOpsManager.class);
 vigia=(op,pkg)->{if(getPackageName().equals(pkg))ui.postDelayed(()->{if(!Settings.canDrawOverlays(this)){android.util.Log.d("Coco","permesso overlay revocato: chiudo");stopSelf();}},500);};
 try{ops.startWatchingMode(AppOpsManager.OPSTR_SYSTEM_ALERT_WINDOW,getPackageName(),vigia);}catch(Exception ignored){}
 dm=getSystemService(android.hardware.display.DisplayManager.class);
 giro=new android.hardware.display.DisplayManager.DisplayListener(){public void onDisplayAdded(int d){}public void onDisplayRemoved(int d){}
  public void onDisplayChanged(int d){ui.postDelayed(OverlayService.this::clamp,300);ui.postDelayed(OverlayService.this::clamp,1200);}};
 try{dm.registerDisplayListener(giro,ui);}catch(Exception ignored){}
 return START_NOT_STICKY;
 }
 @Override public void onDestroy(){if(activo==this)activo=null;if(ops!=null&&vigia!=null){try{ops.stopWatchingMode(vigia);}catch(Exception ignored){}}
  if(dm!=null&&giro!=null){try{dm.unregisterDisplayListener(giro);}catch(Exception ignored){}}ui.removeCallbacksAndMessages(null);
  if(root!=null&&manager!=null){try{manager.removeView(root);}catch(Exception ignored){}}pet=null;root=null;super.onDestroy();}
}
