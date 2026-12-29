package uz.deutschmaster.ai;

import android.app.Application;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.util.Log;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/** Python (core/ va mobile/) shu yerda bir marta ishga tushadi. Budilnik jiringlaganda Python kerak emas, shuning uchun u kutilmaydi. */
public class App extends Application {
    private final ExecutorService workers = Executors.newFixedThreadPool(8);
    private Future<PyObject> backend;

    /** Python’dan chaqiriladi: Google’ga kirish sahifasini ochadi. */
    public class Host {
        public void openUrl(String url) {
            MainActivity window = MainActivity.shown;
            if (window != null) window.signIn(url);
            else App.openUrl(App.this, url);
        }

        /** Google’da ruxsat berildi: brauzer yopilib, ilova oynasi qaytadi. */
        public void signedIn() {
            MainActivity window = MainActivity.shown;
            if (window != null) window.comeBack();
        }

        /** Google’ga ulanish qadami. Brauzer ochiq turganda tizim ilovani muzlatib qo‘ymasin. Bo‘sh matn: tugadi. */
        public void connecting(String text) {
            ConnectService.show(App.this, "Google bilan kirish", text);
        }

        /** Yangi versiya yuklanmoqda. Bo‘sh matn: tugadi. */
        public void downloading(String text) {
            ConnectService.show(App.this, "Yangi versiya", text);
        }
    }

    /** Faqat ilova oynasi ochilganda chaqiriladi. */
    synchronized void startBackend() {
        if (backend != null) return;
        backend = workers.submit(() -> {
            File resources = resources(this);
            unpack(resources);
            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            PyObject state = Python.getInstance().getModule("mobile.state");
            state.callAttr("start", getFilesDir().getPath(), resources.getPath(), new Host());
            return state;
        });
    }

    interface Reply {
        void send(String json);
    }

    void call(String method, String arguments, Reply reply) {
        workers.execute(() -> {
            String answer;
            try {
                answer = backend.get().callAttr("call", method, arguments).toString();
            } catch (Exception error) {
                Log.e("DeutschMaster", method, error);
                answer = "{\"kind\": \"bug\", \"error\": " + JSONObject.quote("Ilova ishga tushmadi. Uni yopib, qayta oching. Sabab: " + error.getMessage()) + "}";
            }
            reply.send(answer);
        });
    }

    /** Ilova fonga o‘tdi: natijalar bulutga saqlanadi. */
    void leaving() {
        if (backend != null) workers.execute(() -> {
            try {
                backend.get().callAttr("leaving");
            } catch (Exception error) {
                Log.w("DeutschMaster", "leaving", error);
            }
        });
    }

    static void openUrl(Context context, String url) {
        Uri address = Uri.parse(url);
        if (!"https".equals(address.getScheme()) && !"http".equals(address.getScheme())) return;
        try {
            context.startActivity(new Intent(Intent.ACTION_VIEW, address).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (RuntimeException error) {
            Log.w("DeutschMaster", "Havola ochilmadi", error);
        }
    }

    // --- o‘zgarmas fayllar ------------------------------------------------------------
    static File resources(Context context) {
        return new File(context.getFilesDir(), "res");
    }

    /** Darslar va rasmlar APK ichidan telefon xotirasiga ochiladi. Faqat birinchi marta va ilova yangilanganda. */
    private void unpack(File target) throws Exception {
        String version = String.valueOf(getPackageManager().getPackageInfo(getPackageName(), 0).lastUpdateTime);
        File mark = new File(target, "version.txt");
        if (mark.exists() && version.equals(read(mark))) return;
        delete(target);
        delete(new File(getFilesDir(), "data/yangilanish")); // o‘rnatib bo‘lingan APK
        try (BufferedReader names = new BufferedReader(new InputStreamReader(getAssets().open("res/files.txt"), StandardCharsets.UTF_8))) {
            for (String name = names.readLine(); name != null; name = names.readLine()) {
                File file = new File(target, name);
                file.getParentFile().mkdirs();
                try (InputStream in = getAssets().open("res/" + name); OutputStream out = new FileOutputStream(file)) {
                    copy(in, out);
                }
            }
        }
        try (OutputStream out = new FileOutputStream(mark)) {
            out.write(version.getBytes(StandardCharsets.UTF_8));
        }
    }

    private static String read(File file) throws IOException {
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(new java.io.FileInputStream(file), StandardCharsets.UTF_8))) {
            return reader.readLine();
        }
    }

    static void copy(InputStream in, OutputStream out) throws IOException {
        byte[] buffer = new byte[16384];
        for (int count = in.read(buffer); count > 0; count = in.read(buffer)) out.write(buffer, 0, count);
    }

    private static void delete(File file) {
        File[] children = file.listFiles();
        if (children != null) for (File child : children) delete(child);
        file.delete();
    }
}
