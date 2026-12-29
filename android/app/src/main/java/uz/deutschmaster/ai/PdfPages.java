package uz.deutschmaster.ai;

import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.os.ParcelFileDescriptor;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;

/** Foydalanuvchi PDF kitobining sahifasini rasm qilib beradi. PdfRenderer bir vaqtda bitta sahifa ochadi, shuning uchun metodlar navbat bilan ishlaydi. */
class PdfPages {
    private static final int MAX_WIDTH = 2400, MAX_PIXELS = 12_000_000;
    private String opened = "";
    private ParcelFileDescriptor file;
    private PdfRenderer renderer;

    synchronized InputStream draw(File folder, String name, int number, int width) throws IOException {
        open(folder, name);
        try (PdfRenderer.Page page = renderer.openPage(number - 1)) {
            float scale = Math.min(width, MAX_WIDTH) / (float) page.getWidth();
            scale = Math.min(scale, (float) Math.sqrt(MAX_PIXELS / ((float) page.getWidth() * page.getHeight())));
            Bitmap image = Bitmap.createBitmap(Math.max(1, Math.round(page.getWidth() * scale)), Math.max(1, Math.round(page.getHeight() * scale)), Bitmap.Config.ARGB_8888);
            image.eraseColor(Color.WHITE); // sahifaning foni shaffof bo‘ladi
            page.render(image, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
            ByteArrayOutputStream packed = new ByteArrayOutputStream();
            image.compress(Bitmap.CompressFormat.JPEG, 85, packed);
            image.recycle();
            return new ByteArrayInputStream(packed.toByteArray());
        }
    }

    synchronized int count(File folder, String name) {
        try {
            open(folder, name);
            return renderer.getPageCount();
        } catch (IOException | RuntimeException error) { // buzilgan yoki parol bilan yopilgan
            return 0;
        }
    }

    private void open(File folder, String name) throws IOException {
        File source = new File(folder, name);
        String key = name + source.lastModified();
        if (renderer != null && opened.equals(key)) return;
        close();
        if (!new File(name).getName().equals(name)) throw new IOException(name);
        file = ParcelFileDescriptor.open(source, ParcelFileDescriptor.MODE_READ_ONLY);
        renderer = new PdfRenderer(file);
        opened = key;
    }

    synchronized void close() {
        try {
            if (renderer != null) renderer.close();
            if (file != null) file.close();
        } catch (IOException | RuntimeException error) {
            android.util.Log.w("DeutschMaster", "PDF yopilmadi", error);
        }
        renderer = null;
        file = null;
        opened = "";
    }
}
