package uz.deutschmaster.ai;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.Vibrator;
import android.util.Log;

import org.json.JSONObject;

import java.io.File;
import java.io.IOException;

/** Jiringlash: ohang, tebranish va qulflangan ekran ustidagi oyna. Javob bo‘lmasa, o‘zi uch martagacha keyinga suriladi. */
public class RingService extends Service {
    static final String FROM_ALARM = "from_alarm", SNOOZE = "snooze", QUIET = "quiet", STOP = "stop";
    static final int MAX_TRIES = 3; // sinovda surilmaydi: u shu sondan boshlanadi
    private static final String CHANNEL = "budilnik";
    private static final int NOTE = 7, RING_MS = 120_000;
    static Runnable closeScreen; // ochiq turgan AlarmActivity ni yopadi
    private final Handler clock = new Handler(Looper.getMainLooper());
    private MediaPlayer player;
    private int attempt;

    @Override
    public int onStartCommand(Intent intent, int flags, int id) {
        String action = intent == null ? STOP : intent.getAction();
        if (action == null) {
            ring(intent.getIntExtra(Alarms.TRY, 0));
            return START_NOT_STICKY;
        }
        if (action.equals(SNOOZE)) Alarms.ringIn(this, snooze(this) * 60_000L, false, 0);
        if (action.equals(QUIET)) {
            Alarms.quietToday(this);
            Alarms.cancelOnce(this);
        }
        stopSelf();
        return START_NOT_STICKY;
    }

    static int snooze(Context context) {
        return Alarms.state(context).optInt("snooze", 10);
    }

    static Intent command(Context context, String action) {
        return new Intent(context, RingService.class).setAction(action);
    }

    private void ring(int number) {
        attempt = number;
        Notification note = note(this);
        if (Build.VERSION.SDK_INT >= 29) startForeground(NOTE, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        else startForeground(NOTE, note);
        silence();
        AudioAttributes sound = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
        File file = new File(App.resources(this), "assets/sounds/" + Alarms.state(this).optString("sound", "budilnik") + ".wav");
        if (!play(Uri.fromFile(file), sound)) play(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM), sound);
        Vibrator vibrator = getSystemService(Vibrator.class);
        if (vibrator != null && vibrator.hasVibrator()) vibrator.vibrate(new long[]{0, 500, 700}, 0, sound);
        clock.postDelayed(this::unanswered, RING_MS);
    }

    private boolean play(Uri address, AudioAttributes sound) {
        MediaPlayer fresh = new MediaPlayer();
        try {
            fresh.setAudioAttributes(sound);
            fresh.setDataSource(this, address);
            fresh.setLooping(true);
            fresh.setWakeMode(this, PowerManager.PARTIAL_WAKE_LOCK);
            fresh.prepare();
        } catch (IOException | RuntimeException error) {
            Log.w("DeutschMaster", "Ohang ochilmadi", error);
            fresh.release();
            return false;
        }
        player = fresh;
        fresh.start();
        louder(0.2f);
        return true;
    }

    /** Ovoz asta-sekin balandlaydi. */
    private void louder(float volume) {
        if (player == null) return;
        player.setVolume(volume, volume);
        if (volume < 1) clock.postDelayed(() -> louder(Math.min(1, volume + 0.1f)), 350);
    }

    private void unanswered() {
        if (attempt < MAX_TRIES) Alarms.ringIn(this, snooze(this) * 60_000L, false, attempt + 1);
        stopSelf();
    }

    private void silence() {
        clock.removeCallbacksAndMessages(null);
        if (player != null) {
            player.release();
            player = null;
        }
        Vibrator vibrator = getSystemService(Vibrator.class);
        if (vibrator != null) vibrator.cancel();
    }

    @Override
    public void onDestroy() {
        silence();
        getSystemService(NotificationManager.class).cancel(NOTE);
        if (closeScreen != null) closeScreen.run();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    // --- bildirishnoma ---------------------------------------------------------------------
    static void showOnly(Context context) {
        try {
            context.getSystemService(NotificationManager.class).notify(NOTE, note(context));
        } catch (SecurityException error) {
            Log.w("DeutschMaster", "Bildirishnomaga ruxsat yo‘q", error);
        }
    }

    private static Notification note(Context context) {
        JSONObject state = Alarms.state(context);
        int fixed = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        PendingIntent screen = PendingIntent.getActivity(context, 1, new Intent(context, AlarmActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), fixed);
        PendingIntent begin = PendingIntent.getActivity(context, 2, new Intent(context, MainActivity.class).putExtra(FROM_ALARM, true).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), fixed);
        PendingIntent later = PendingIntent.getService(context, 3, command(context, SNOOZE), fixed);
        PendingIntent stop = PendingIntent.getService(context, 4, command(context, STOP), fixed);
        Notification.Builder note;
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel channel = new NotificationChannel(CHANNEL, "Budilnik", NotificationManager.IMPORTANCE_HIGH);
            channel.setSound(null, null); // ohangni xizmatning o‘zi chaladi
            channel.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
            context.getSystemService(NotificationManager.class).createNotificationChannel(channel);
            note = new Notification.Builder(context, CHANNEL);
        } else {
            note = new Notification.Builder(context).setPriority(Notification.PRIORITY_MAX);
        }
        return note.setSmallIcon(R.drawable.ic_alarm).setColor(0xFFF4B740).setContentTitle("Nemis tili vaqti bo‘ldi")
                .setContentText(state.optString("text", "Bugungi vazifalar sizni kutyapti.")).setCategory(Notification.CATEGORY_ALARM)
                .setVisibility(Notification.VISIBILITY_PUBLIC).setOngoing(true).setContentIntent(screen).setDeleteIntent(stop).setFullScreenIntent(screen, true)
                .addAction(new Notification.Action.Builder(null, "Boshlash", begin).build())
                .addAction(new Notification.Action.Builder(null, snooze(context) + " daqiqadan keyin", later).build()).build();
    }
}
