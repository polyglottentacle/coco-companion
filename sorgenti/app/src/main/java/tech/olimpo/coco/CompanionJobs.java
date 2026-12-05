package tech.olimpo.coco;

import android.app.*;
import android.app.job.*;
import android.content.*;
import android.database.Cursor;
import android.database.sqlite.*;

/** All timer-to-inbox and inbox-to-outbox transitions commit atomically. */
public final class CompanionJobs extends JobService {
    static final long DAY = 86400000L;
    static final String CHANNEL = "coco_reminders";

    static class Store extends SQLiteOpenHelper {
        Store(Context context) { super(context, "companion.db", null, 1); }
        public void onCreate(SQLiteDatabase db) {
            db.execSQL("CREATE TABLE timers(id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL,due INTEGER NOT NULL,period INTEGER NOT NULL)");
            db.execSQL("CREATE TABLE inbox(timer INTEGER,due INTEGER,label TEXT,PRIMARY KEY(timer,due))");
            db.execSQL("CREATE TABLE outbox(id INTEGER PRIMARY KEY AUTOINCREMENT,timer INTEGER,due INTEGER,label TEXT,posted INTEGER DEFAULT 0,UNIQUE(timer,due))");
        }
        public void onUpgrade(SQLiteDatabase db,int from,int to) { throw new IllegalStateException("Unknown schema"); }

        void tick(long now) {
            SQLiteDatabase db = getWritableDatabase();
            db.beginTransaction();
            try {
                db.execSQL("INSERT OR IGNORE INTO inbox SELECT id,due,label FROM timers WHERE due<=?",new Object[]{now});
                db.execSQL("DELETE FROM timers WHERE due<=? AND period=0",new Object[]{now});
                db.execSQL("UPDATE timers SET due=due+((?-due)/period+1)*period WHERE due<=? AND period>0",new Object[]{now,now});
                db.execSQL("INSERT OR IGNORE INTO outbox(timer,due,label) SELECT timer,due,label FROM inbox");
                db.execSQL("DELETE FROM inbox");
                db.setTransactionSuccessful();
            } finally { db.endTransaction(); }
        }
    }

    static boolean schedule(Context context) {
        JobInfo job = new JobInfo.Builder(4071,new ComponentName(context,CompanionJobs.class))
            .setPeriodic(15*60*1000L).setPersisted(true).build();
        JobScheduler scheduler = context.getSystemService(JobScheduler.class);
        return scheduler.getPendingJob(4071)!=null || scheduler.schedule(job)==JobScheduler.RESULT_SUCCESS;
    }

    static void dispatch(Context context, Store store) {
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL,"Recordatorios de Coco",NotificationManager.IMPORTANCE_DEFAULT));
        if (!manager.areNotificationsEnabled() || manager.getNotificationChannel(CHANNEL).getImportance()==NotificationManager.IMPORTANCE_NONE) return;
        SQLiteDatabase db = store.getWritableDatabase();
        try (Cursor c = db.rawQuery("SELECT id FROM outbox WHERE posted=0 ORDER BY id DESC LIMIT 1",null)) {
            if (!c.moveToFirst()) return;
            long last = c.getLong(0);
            Intent open = MainActivity.abrir(context,"reminders");
            PendingIntent intent = PendingIntent.getActivity(context,4071,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
            Notification notice = new Notification.Builder(context,CHANNEL).setSmallIcon(tech.olimpo.coco.R.drawable.ic_stat_coco)
                .setContentTitle("Coco").setContentText("Tienes recordatorios en Mi día.")
                .setOnlyAlertOnce(true).setAutoCancel(true).setContentIntent(intent).build();
            manager.notify(4071,notice);
            db.execSQL("UPDATE outbox SET posted=1 WHERE id<=?",new Object[]{last});
        }
    }
    /** La frase del día: una sola notifica al giorno, dalle 9 in poi, al primo giro utile del lavoro periodico. */
    static void fraseDelDia(Context context) {
        java.util.Calendar cal = java.util.Calendar.getInstance();
        String hoy = cal.get(java.util.Calendar.YEAR)+"-"+cal.get(java.util.Calendar.DAY_OF_YEAR);
        CocoState state = new CocoState(context);
        if (!state.get("frase_on","yes").equals("yes")) return; // Marta puo' spegnerla in Ajustes
        int hora = 9; try { hora = Integer.parseInt(state.get("frase_hora","9")); } catch (Exception ignored) {}
        if (cal.get(java.util.Calendar.HOUR_OF_DAY) < hora) return; // all'ora scelta in Ajustes, non prima
        if (hoy.equals(state.get("frase_last",""))) return;
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel("coco_frase","Frase del día de Coco",NotificationManager.IMPORTANCE_DEFAULT));
        if (!manager.areNotificationsEnabled() || manager.getNotificationChannel("coco_frase").getImportance()==NotificationManager.IMPORTANCE_NONE) return;
        Intent open = MainActivity.abrir(context,"frase");
        PendingIntent intent = PendingIntent.getActivity(context,4072,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        Notification notice = new Notification.Builder(context,"coco_frase").setSmallIcon(tech.olimpo.coco.R.drawable.ic_stat_coco)
            .setContentTitle("Coco").setContentText("Tengo unas palabras para ti. ☀").setAutoCancel(true).setContentIntent(intent).build();
        manager.notify(4072,notice);
        state.put("frase_last",hoy); // segnata subito: una al giorno anche se non la apre
    }
    public boolean onStartJob(JobParameters params) {
        try (Store store = new Store(this)) {
            store.tick(System.currentTimeMillis());
            dispatch(this,store);
        }
        fraseDelDia(this);
        return false;
    }
    public boolean onStopJob(JobParameters params) { return true; }
}
