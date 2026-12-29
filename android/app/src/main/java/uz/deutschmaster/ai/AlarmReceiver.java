package uz.deutschmaster.ai;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.util.Log;

/** Budilnik vaqti keldi: ilova yopiq bo‘lsa ham tizim shu yerni chaqiradi. */
public class AlarmReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        if (!intent.getBooleanExtra(Alarms.SNOOZED, false)) Alarms.schedule(context);
        if (!intent.getBooleanExtra(Alarms.TEST, false) && !Alarms.needed(context)) return;
        Intent ring = new Intent(context, RingService.class).putExtra(Alarms.TRY, intent.getIntExtra(Alarms.TRY, 0));
        try {
            if (Build.VERSION.SDK_INT >= 26) context.startForegroundService(ring);
            else context.startService(ring);
        } catch (RuntimeException error) {
            Log.e("DeutschMaster", "Budilnik boshlanmadi", error);
            RingService.showOnly(context); // hech bo‘lmasa bildirishnoma chiqadi
        }
    }
}
