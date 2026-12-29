package uz.deutschmaster.ai;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Telefon qayta yoqilganda, ilova yangilanganda yoki soat o‘zgarganda budilniklar qaytadan yoziladi. */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        if (intent.getAction() != null) Alarms.schedule(context);
    }
}
