package uz.deutschmaster.ai;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.util.Log;

/** Google’ga kirish yoki yangi versiyani yuklash ketayotganda ilovani uyg‘oq tutadi. Kirishda Google javobini ilova ichidagi kichik server kutadi. Bildirishnomada navbatdagi qadam turadi. */
public class ConnectService extends Service {
    private static final String CHANNEL = "google", TITLE = "title", TEXT = "text";
    private static final int NOTE = 8;

    static void show(Context context, String title, String text) {
        Intent intent = new Intent(context, ConnectService.class);
        try {
            if (text.isEmpty()) context.stopService(intent);
            else context.startService(intent.putExtra(TITLE, title).putExtra(TEXT, text));
        } catch (RuntimeException error) { // ilova fonda: xizmatsiz ham davom etadi
            Log.w("DeutschMaster", "Ulanish xizmati ochilmadi", error);
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int id) {
        if (intent == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        try {
            Notification note = note(intent.getStringExtra(TITLE), intent.getStringExtra(TEXT));
            if (Build.VERSION.SDK_INT >= 29) startForeground(NOTE, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
            else startForeground(NOTE, note);
        } catch (RuntimeException error) {
            Log.w("DeutschMaster", "Ulanish xizmati ochilmadi", error);
            stopSelf();
        }
        return START_NOT_STICKY;
    }

    private Notification note(String title, String text) {
        PendingIntent open = PendingIntent.getActivity(this, 5, new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder note;
        if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager.class).createNotificationChannel(new NotificationChannel(CHANNEL, "Google va yangilanish", NotificationManager.IMPORTANCE_LOW));
            note = new Notification.Builder(this, CHANNEL);
        } else {
            note = new Notification.Builder(this);
        }
        return note.setSmallIcon(R.drawable.ic_alarm).setColor(0xFFF4B740).setContentTitle(title).setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text)).setOngoing(true).setContentIntent(open).build();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
