package uz.deutschmaster.ai;

import android.app.Activity;
import android.app.KeyguardManager;
import android.content.Intent;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextClock;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;

/** Qulflangan ekran ustida chiqadigan budilnik oynasi: soat, ustozning gapi va bugungi vazifalar. */
public class AlarmActivity extends Activity {
    private static final int TEXT = 0xFFE9EDF3, MUTED = 0xFF9BA7B8, ACCENT = 0xFFF4B740, CARD = 0xFF232B38;
    private final Runnable close = this::finishAndRemoveTask;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(true);
            setTurnScreenOn(true);
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON | WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON);
        RingService.closeScreen = close;
        JSONObject state = Alarms.state(this);

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setGravity(Gravity.CENTER_HORIZONTAL);
        page.setPadding(px(24), px(36), px(24), px(24));
        TextClock clock = new TextClock(this);
        clock.setFormat12Hour("HH:mm");
        clock.setFormat24Hour("HH:mm");
        style(clock, 64, ACCENT, true);
        page.addView(clock);
        ImageView face = new ImageView(this);
        face.setImageBitmap(BitmapFactory.decodeFile(new File(App.resources(this), "assets/avatars/" + state.optString("tutor", "teacher_m") + "/talking.png").getPath()));
        page.addView(face, new LinearLayout.LayoutParams(px(130), px(130)));
        text(page, state.optString("text", "Nemis tili vaqti bo‘ldi!"), 20, TEXT, true);
        JSONArray tasks = Alarms.tasks(state);
        for (int index = 0; index < tasks.length(); index++) text(page, "•  " + tasks.optString(index), 16, MUTED, false);
        if (!state.optString("word").isEmpty()) text(page, state.optString("word"), 18, 0xFF6DB3FF, true);
        button(page, "Boshlash", ACCENT, 0xFF1B1405, view -> begin());
        button(page, RingService.snooze(this) + " daqiqadan keyin", CARD, TEXT, view -> send(RingService.SNOOZE));
        button(page, "Bugun yetarli", Color.TRANSPARENT, MUTED, view -> send(RingService.QUIET));

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.addView(page);
        setContentView(scroll);
    }

    private void begin() {
        if (Build.VERSION.SDK_INT >= 26) getSystemService(KeyguardManager.class).requestDismissKeyguard(this, null);
        startActivity(new Intent(this, MainActivity.class).putExtra(RingService.FROM_ALARM, true).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        send(RingService.STOP);
    }

    private void send(String action) {
        startService(RingService.command(this, action));
        close.run();
    }

    @Override
    public void onBackPressed() {
        send(RingService.SNOOZE);
    }

    @Override
    protected void onDestroy() {
        if (RingService.closeScreen == close) RingService.closeScreen = null;
        super.onDestroy();
    }

    // --- vidjetlar -----------------------------------------------------------------------
    private int px(int size) {
        return Math.round(size * getResources().getDisplayMetrics().density);
    }

    private void style(TextView view, int size, int color, boolean bold) {
        view.setTextSize(size);
        view.setTextColor(color);
        if (bold) view.setTypeface(Typeface.DEFAULT_BOLD);
        view.setGravity(Gravity.CENTER);
    }

    private void text(LinearLayout page, String value, int size, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        style(view, size, color, bold);
        view.setPadding(0, px(8), 0, 0);
        page.addView(view);
    }

    private void button(LinearLayout page, String title, int background, int color, View.OnClickListener action) {
        Button view = new Button(this);
        view.setText(title);
        view.setAllCaps(false);
        style(view, 17, color, true);
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(background);
        shape.setCornerRadius(px(12));
        view.setBackground(shape);
        view.setOnClickListener(action);
        LinearLayout.LayoutParams place = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, px(54));
        place.topMargin = px(12);
        page.addView(view, place);
    }
}
