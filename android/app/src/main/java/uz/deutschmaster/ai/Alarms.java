package uz.deutschmaster.ai;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.Calendar;
import java.util.Locale;

/** Budilnik jadvali. Ma’lumotni mobile/settings_pages.py dagi alarm_state() beradi, bu yerda u ilova yopiq paytda ham turadi. */
final class Alarms {
    static final String TEST = "test", TRY = "try", SNOOZED = "snoozed";
    private static final int DAILY = 1, ONCE = 2;

    private Alarms() {
    }

    private static SharedPreferences memory(Context context) {
        return context.getSharedPreferences("budilnik", Context.MODE_PRIVATE);
    }

    static JSONObject state(Context context) {
        try {
            return new JSONObject(memory(context).getString("state", "{}"));
        } catch (JSONException error) {
            return new JSONObject();
        }
    }

    static void store(Context context, String state) {
        memory(context).edit().putString("state", state).apply();
        schedule(context);
    }

    /** Keyingi jiringlashni tizimga yozadi. Telefon yoqilganda, vaqt o‘zgarganda va har jiringlashdan keyin qayta chaqiriladi. */
    static void schedule(Context context) {
        PendingIntent ring = ring(context, DAILY, new Intent());
        long next = next(state(context).optJSONArray("alarms"), Calendar.getInstance());
        if (next > 0) set(context, next, ring);
        else context.getSystemService(AlarmManager.class).cancel(ring);
    }

    /** “Keyinroq” va sinov uchun bir martalik jiringlash. attempt: nechanchi marta o‘zi keyinga surilgani. */
    static void ringIn(Context context, long delay, boolean test, int attempt) {
        set(context, System.currentTimeMillis() + delay, ring(context, ONCE, new Intent().putExtra(TEST, test).putExtra(TRY, attempt).putExtra(SNOOZED, true)));
    }

    static void cancelOnce(Context context) {
        context.getSystemService(AlarmManager.class).cancel(ring(context, ONCE, new Intent()));
    }

    private static PendingIntent ring(Context context, int code, Intent extras) {
        Intent intent = new Intent(context, AlarmReceiver.class).putExtras(extras);
        return PendingIntent.getBroadcast(context, code, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    static boolean exact(Context context) {
        return Build.VERSION.SDK_INT < 31 || context.getSystemService(AlarmManager.class).canScheduleExactAlarms();
    }

    private static void set(Context context, long moment, PendingIntent ring) {
        AlarmManager manager = context.getSystemService(AlarmManager.class);
        PendingIntent open = PendingIntent.getActivity(context, 0, new Intent(context, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        try {
            if (exact(context)) {
                manager.setAlarmClock(new AlarmManager.AlarmClockInfo(moment, open), ring); // telefon uyquda bo‘lsa ham aniq chaladi
                return;
            }
        } catch (SecurityException error) {
            Log.w("DeutschMaster", "Aniq budilnikka ruxsat yo‘q", error);
        }
        manager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, moment, ring);
    }

    /** Eng yaqin jiringlash (ms) yoki yoqilgan budilnik bo‘lmasa 0. days: 1 — dushanba, 7 — yakshanba. */
    static long next(JSONArray alarms, Calendar now) {
        long best = 0;
        for (int index = 0; alarms != null && index < alarms.length(); index++) {
            JSONObject alarm = alarms.optJSONObject(index);
            if (alarm == null || !alarm.optBoolean("on")) continue;
            String[] time = alarm.optString("time", "19:00").split(":");
            String days = String.valueOf(alarm.optJSONArray("days"));
            for (int gap = 0; gap < 8; gap++) {
                Calendar moment = (Calendar) now.clone();
                moment.add(Calendar.DAY_OF_YEAR, gap);
                moment.set(Calendar.HOUR_OF_DAY, Integer.parseInt(time[0]));
                moment.set(Calendar.MINUTE, Integer.parseInt(time[1]));
                moment.set(Calendar.SECOND, 0);
                moment.set(Calendar.MILLISECOND, 0);
                int day = (moment.get(Calendar.DAY_OF_WEEK) + 5) % 7 + 1;
                if (moment.after(now) && days.contains(String.valueOf(day))) {
                    if (best == 0 || moment.getTimeInMillis() < best) best = moment.getTimeInMillis();
                    break;
                }
            }
        }
        return best;
    }

    // --- bugungi holat -------------------------------------------------------------------
    static String today() {
        Calendar now = Calendar.getInstance();
        return String.format(Locale.ROOT, "%04d-%02d-%02d", now.get(Calendar.YEAR), now.get(Calendar.MONTH) + 1, now.get(Calendar.DAY_OF_MONTH));
    }

    static void quietToday(Context context) {
        memory(context).edit().putString("quiet", today()).apply();
    }

    /** “Bugun yetarli” bosilgan yoki bugungi vazifalar bajarilgan bo‘lsa, budilnik chalmaydi. */
    static boolean needed(Context context) {
        if (today().equals(memory(context).getString("quiet", ""))) return false;
        JSONObject state = state(context);
        boolean finished = today().equals(state.optString("day")) && state.optInt("total") > 0 && state.optInt("done") >= state.optInt("total");
        return !(finished && state.optBoolean("skip_done"));
    }

    /** Bugun qolgan vazifalar. Ma’lumot kechagi bo‘lsa, kunlik vazifalarning hammasi. */
    static JSONArray tasks(JSONObject state) {
        JSONArray tasks = state.optJSONArray(today().equals(state.optString("day")) ? "tasks" : "all_tasks");
        return tasks == null ? new JSONArray() : tasks;
    }
}
