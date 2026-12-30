package uz.deutschmaster.ai;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.NotificationManager;
import android.content.ClipData;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.provider.MediaStore;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

/** Yagona oyna: assets/web sahifalarini ko‘rsatadi va ularga telefon imkoniyatlarini (window.Native) beradi. */
public class MainActivity extends Activity {
    private static final String HOST = "app.deutschmaster.local"; // haqiqiy sayt emas: javobni ilovaning o‘zi beradi
    private static final int PICK_FILE = 1, ASK_MIC = 2, ASK_NOTIFY = 3, SAVE_PDF = 4, TAKE_PHOTO = 5, MAX_CLIENT = 20_000;
    /** Hozir mavjud oyna. Google sahifasi uning ustida ochiladi. */
    static volatile MainActivity shown;
    private final Recorder recorder = new Recorder();
    private final PdfPages pdf = new PdfPages();
    private App app;
    private WebView web;
    private ValueCallback<Uri[]> picked;
    private String saving = ""; // saqlash joyi so‘ralgan PDF
    private volatile String shared = ""; // boshqa ilovadan yuborilgan Google ulanish fayli

    @SuppressLint("SetJavaScriptEnabled")
    /** Foydalanuvchining o‘z kitobi javonda, mashqlar kitobining nusxasi esa ulashiladigan PDF lar yonida turadi (workbook_pages.py). */
    private File pdfFolder(String name) {
        File shelf = new File(getFilesDir(), "data/kitoblar");
        return new File(shelf, name).isFile() ? shelf : new File(getFilesDir(), "data/pdf");
    }

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        shown = this;
        if (saved != null) saving = saved.getString("saving", "");
        app = (App) getApplication();
        app.startBackend();
        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.bg));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new Chooser());
        web.addJavascriptInterface(new Bridge(), "Native");
        setContentView(web);
        web.loadUrl("https://" + HOST + "/");
        fromAlarm(getIntent());
        if (saved == null) receive(getIntent());
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, ASK_NOTIFY);
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        fromAlarm(intent);
        receive(intent);
    }

    /** Budilnikdagi “Boshlash” bosildi: jiringlash to‘xtaydi. */
    private void fromAlarm(Intent intent) {
        if (intent != null && intent.getBooleanExtra(RingService.FROM_ALARM, false)) stopService(new Intent(this, RingService.class));
    }

    /** Telegram yoki Fayllar ilovasidan “Ulashish” yoki “Ochish” bilan kelgan fayl. Sahifa uni sharedFile() orqali oladi. */
    @SuppressWarnings("deprecation")
    private void receive(Intent intent) {
        if (intent == null) return;
        Uri file = Intent.ACTION_SEND.equals(intent.getAction()) ? (Uri) intent.getParcelableExtra(Intent.EXTRA_STREAM) : Intent.ACTION_VIEW.equals(intent.getAction()) ? intent.getData() : null;
        if (file == null || !"content".equals(file.getScheme())) return;
        try (InputStream in = getContentResolver().openInputStream(file)) {
            byte[] data = new byte[MAX_CLIENT];
            int size = 0;
            for (int count = in.read(data); count > 0 && size < MAX_CLIENT; count = in.read(data, size, MAX_CLIENT - size)) size += count;
            shared = new String(data, 0, size, StandardCharsets.UTF_8);
        } catch (IOException | RuntimeException error) {
            android.util.Log.w("DeutschMaster", "Yuborilgan fayl o‘qilmadi", error);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("saving", saving);
    }

    @Override
    protected void onResume() {
        super.onResume();
        script("window.__resumed && window.__resumed()");
    }

    @Override
    protected void onStop() {
        super.onStop();
        script("window.__hidden && window.__hidden()");
        app.leaving();
    }

    @Override
    protected void onDestroy() {
        if (shown == this) shown = null;
        recorder.stop(null);
        pdf.close();
        web.destroy();
        web = null;
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("window.__back ? window.__back() : false", handled -> {
            if (!"true".equals(handled)) moveTaskToBack(true);
        });
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        if (request == PICK_FILE && picked != null) {
            picked.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result, data));
            picked = null;
        }
        if (request == TAKE_PHOTO && picked != null) {
            boolean taken = result == RESULT_OK && SharedFiles.photo(this).length() > 0;
            picked.onReceiveValue(taken ? new Uri[]{SharedFiles.address(SharedFiles.PHOTO)} : null);
            picked = null;
        }
        if (request == SAVE_PDF && result == RESULT_OK && data != null && data.getData() != null) save(data.getData());
    }

    private void save(Uri target) {
        String message = "PDF saqlandi.";
        boolean ok = true;
        try (InputStream in = new FileInputStream(SharedFiles.file(this, saving)); OutputStream out = getContentResolver().openOutputStream(target)) {
            App.copy(in, out);
        } catch (IOException | RuntimeException error) {
            android.util.Log.w("DeutschMaster", "PDF saqlanmadi", error);
            message = "PDF saqlanmadi. Boshqa papkani tanlab ko‘ring yoki “Ulashish”ni bosing.";
            ok = false;
        }
        script("window.toast && toast(" + JSONObject.quote(message) + ", '" + (ok ? "good" : "bad") + "')");
    }

    /** Google sahifasi ilova ustidagi brauzer oynasida (Custom Tab) ochiladi, uni qo‘llamaydigan brauzerda esa odatdagidek. */
    void signIn(String url) {
        Bundle tab = new Bundle();
        tab.putBinder("android.support.customtabs.extra.SESSION", null);
        Intent page = new Intent(Intent.ACTION_VIEW, Uri.parse(url)).putExtras(tab).putExtra("android.support.customtabs.extra.TOOLBAR_COLOR", getColor(R.color.bg));
        runOnUiThread(() -> {
            try {
                startActivity(page);
            } catch (RuntimeException error) {
                App.openUrl(this, url);
            }
        });
    }

    /** Ustida ochilgan brauzer oynasini yopib, oldinga chiqadi. */
    void comeBack() {
        runOnUiThread(() -> {
            try {
                startActivity(new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP));
            } catch (RuntimeException error) { // ilova fonda: foydalanuvchi o‘zi qaytadi
                android.util.Log.w("DeutschMaster", "Oyna oldinga chiqmadi", error);
            }
        });
    }

    private void script(String text) {
        if (web != null) web.evaluateJavascript(text, null);
    }

    // --- sahifa fayllari -----------------------------------------------------------------
    private class Client extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri address = request.getUrl();
            if (!HOST.equals(address.getHost())) return null;
            String path = address.getPath() == null ? "/" : address.getPath();
            try {
                InputStream body;
                if (path.startsWith("/pdf/")) return new WebResourceResponse("image/jpeg", null, pdf.draw(pdfFolder(path.substring(5)), path.substring(5),
                        Integer.parseInt(request.getUrl().getQueryParameter("page")), Integer.parseInt(request.getUrl().getQueryParameter("width"))));
                if (path.startsWith("/audio/")) body = open(new File(getFilesDir(), "data/audio_cache"), path.substring(7));
                else if (path.startsWith("/res/")) body = getAssets().open(path.substring(1));
                else body = getAssets().open("web" + (path.equals("/") ? "/index.html" : path));
                String kind = kind(path);
                return new WebResourceResponse(kind, kind.startsWith("text") ? "utf-8" : null, body);
            } catch (IOException | RuntimeException error) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", null, new ByteArrayInputStream(new byte[0]));
            }
        }

        private InputStream open(File folder, String name) throws IOException {
            if (!name.matches("[\\w-]+\\.mp3")) throw new IOException(name);
            return new FileInputStream(new File(folder, name));
        }

        private String kind(String path) {
            String end = path.substring(path.lastIndexOf('.') + 1);
            switch (end) {
                case "css": return "text/css";
                case "js": return "text/javascript";
                case "png": return "image/png";
                case "mp3": return "audio/mpeg";
                case "wav": return "audio/wav";
                default: return "text/html";
            }
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            if (HOST.equals(request.getUrl().getHost())) return false;
            App.openUrl(MainActivity.this, request.getUrl().toString()); // begona sahifa ilova ichida ochilmaydi
            return true;
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            recreate(); // xotira yetmay sahifa yopilgan bo‘lsa, qaytadan ochiladi
            return true;
        }
    }

    private class Chooser extends WebChromeClient {
        @Override
        public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
            if (picked != null) picked.onReceiveValue(null);
            picked = callback;
            if (params.isCaptureEnabled()) return camera();
            String[] kinds = params.getAcceptTypes();
            boolean image = kinds != null && kinds.length > 0 && kinds[0].startsWith("image/"); // qolganida hamma fayl: telefon EPUB va JSON turini ko‘pincha tanimaydi
            Intent intent = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType(image ? "image/*" : "*/*");
            try {
                startActivityForResult(intent, PICK_FILE);
            } catch (RuntimeException error) {
                picked = null;
                callback.onReceiveValue(null);
            }
            return true;
        }
    }

    /** Rasmni telefonning o‘z kamera ilovasi oladi, shuning uchun bizga kamera ruxsati kerak emas. */
    private boolean camera() {
        try {
            SharedFiles.newPhoto(this);
            Uri target = SharedFiles.address(SharedFiles.PHOTO);
            Intent intent = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, target);
            intent.setClipData(ClipData.newRawUri(SharedFiles.PHOTO, target));
            startActivityForResult(intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION), TAKE_PHOTO);
        } catch (IOException | RuntimeException error) {
            android.util.Log.w("DeutschMaster", "Kamera ochilmadi", error);
            picked.onReceiveValue(null);
            picked = null;
            script("window.toast && toast('Kamera ochilmadi. Rasmni galereyadan tanlang.', 'bad')");
        }
        return true;
    }

    // --- window.Native -------------------------------------------------------------------------
    private class Bridge {
        @JavascriptInterface
        public void call(int id, String method, String arguments) {
            app.call(method, arguments, answer -> runOnUiThread(() -> script("window.__reply(" + id + "," + JSONObject.quote(answer) + ")")));
        }

        @JavascriptInterface
        public void openUrl(String url) {
            App.openUrl(MainActivity.this, url);
        }

        /** Himoyalangan PDF ni Python o‘qiy olmasa, sahifalarini Android sanaydi. 0: umuman ochilmadi. */
        @JavascriptInterface
        public int pdfPages(String name) {
            return pdf.count(new File(getFilesDir(), "data/kitoblar"), name);
        }

        /** Python tayyorlagan PDF bilan nima qilish: open | share | save. Qaytadi: false bo‘lsa, telefonda buni qiladigan ilova yo‘q. */
        @JavascriptInterface
        public boolean pdfSend(String name, String action) {
            Uri file = SharedFiles.address(name);
            Intent intent;
            if (action.equals("save")) {
                saving = name;
                intent = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/pdf").putExtra(Intent.EXTRA_TITLE, name);
            } else if (action.equals("share")) {
                intent = new Intent(Intent.ACTION_SEND).setType("application/pdf").putExtra(Intent.EXTRA_STREAM, file);
                intent.setClipData(ClipData.newRawUri(name, file)); // ruxsat tanlangan ilovaga shu orqali o‘tadi
                intent = Intent.createChooser(intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), name);
            } else {
                intent = new Intent(Intent.ACTION_VIEW).setDataAndType(file, "application/pdf").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            }
            try {
                if (action.equals("save")) startActivityForResult(intent, SAVE_PDF);
                else startActivity(intent);
                return true;
            } catch (RuntimeException error) {
                return false;
            }
        }

        /** Yuklangan yangi versiya uchun Android’ning o‘rnatish oynasini ochadi. Ruxsat (“noma’lum manba”) kerak bo‘lsa, uni ham o‘sha oyna so‘raydi. Qaytadi: xato matni yoki bo‘sh. */
        @JavascriptInterface
        public String installUpdate(String name) {
            try {
                PackageInfo fresh = getPackageManager().getPackageArchiveInfo(SharedFiles.file(MainActivity.this, name).getPath(), 0);
                if (fresh == null || !getPackageName().equals(fresh.packageName) || fresh.versionCode <= getPackageManager().getPackageInfo(getPackageName(), 0).versionCode)
                    return "Yuklangan fayl yangi versiya emas. Qayta yuklab ko‘ring.";
                startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(SharedFiles.address(name), SharedFiles.APK).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
                return "";
            } catch (IOException | PackageManager.NameNotFoundException | RuntimeException error) {
                android.util.Log.w("DeutschMaster", "Yangi versiya o‘rnatilmadi", error);
                return "Telefon o‘rnatish oynasini ochmadi. Ilovani yopib, qayta urinib ko‘ring.";
            }
        }

        /** Boshqa ilovadan yuborilgan ulanish fayli matni, bir marta beriladi. */
        @JavascriptInterface
        public String sharedFile() {
            String text = shared;
            shared = "";
            return text;
        }

        /** Kitob ovozda o‘qilayotganda ekran o‘chib qolmaydi. */
        @JavascriptInterface
        public void awake(boolean on) {
            runOnUiThread(() -> { if (web != null) web.setKeepScreenOn(on); });
        }

        /** ok | ask (ruxsat so‘raldi) | error */
        @JavascriptInterface
        public String recStart() {
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                runOnUiThread(() -> requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, ASK_MIC));
                return "ask";
            }
            return recorder.start() ? "ok" : "error";
        }

        /** Yozuvni nutq.wav fayliga saqlaydi. Qaytadi: eng baland tovush (0–32767), jimlikda juda kichik. */
        @JavascriptInterface
        public int recStop() {
            return recorder.stop(new File(getFilesDir(), "data/nutq.wav"));
        }

        @JavascriptInterface
        public void setAlarms(String state) {
            Alarms.store(MainActivity.this, state);
        }

        @JavascriptInterface
        public void testAlarm() {
            Alarms.ringIn(MainActivity.this, 10_000, true, RingService.MAX_TRIES);
        }

        @JavascriptInterface
        public String alarmPermits() {
            NotificationManager notes = getSystemService(NotificationManager.class);
            try {
                return new JSONObject()
                        .put("notify", notes.areNotificationsEnabled())
                        .put("exact", Alarms.exact(MainActivity.this))
                        .put("screen", Build.VERSION.SDK_INT < 34 || notes.canUseFullScreenIntent())
                        .put("battery", getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(getPackageName())).toString();
            } catch (JSONException error) {
                throw new IllegalStateException(error);
            }
        }

        @SuppressLint("BatteryLife")
        @JavascriptInterface
        public void askPermit(String name) {
            Uri self = Uri.parse("package:" + getPackageName());
            Intent details = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, self), wanted = details;
            if (name.equals("notify") && Build.VERSION.SDK_INT >= 26) wanted = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName());
            if (name.equals("exact") && Build.VERSION.SDK_INT >= 31) wanted = new Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, self);
            if (name.equals("screen") && Build.VERSION.SDK_INT >= 34) wanted = new Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, self);
            if (name.equals("battery")) wanted = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, self);
            try {
                startActivity(wanted);
            } catch (RuntimeException error) {
                startActivity(details);
            }
        }
    }
}
