package uz.deutschmaster.ai;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;

/** Tayyor PDF ni foydalanuvchi tanlagan ilovaga (Telegram, PDF o‘quvchi), yuklangan yangi versiyani esa Android o‘rnatuvchisiga faqat o‘qish uchun beradi. */
public class SharedFiles extends ContentProvider {
    static final String APK = "application/vnd.android.package-archive";
    private static final String AUTHORITY = "uz.deutschmaster.ai.files";

    static Uri address(String name) {
        return new Uri.Builder().scheme("content").authority(AUTHORITY).appendPath(name).build();
    }

    static File file(Context context, String name) throws FileNotFoundException {
        File file = new File(context.getFilesDir(), (name.endsWith(".apk") ? "data/yangilanish/" : "data/pdf/") + name);
        if (!name.matches("[\\w-]+\\.pdf|\\w[\\w.-]*\\.apk") || !file.isFile()) throw new FileNotFoundException(name);
        return file;
    }

    private File file(Uri uri) throws FileNotFoundException {
        return file(getContext(), String.valueOf(uri.getLastPathSegment()));
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        return ParcelFileDescriptor.open(file(uri), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public Cursor query(Uri uri, String[] columns, String where, String[] values, String order) {
        String[] names = columns == null ? new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE} : columns;
        MatrixCursor answer = new MatrixCursor(names);
        try {
            File file = file(uri);
            Object[] row = new Object[names.length];
            for (int i = 0; i < names.length; i++) row[i] = OpenableColumns.DISPLAY_NAME.equals(names[i]) ? file.getName() : OpenableColumns.SIZE.equals(names[i]) ? (Object) file.length() : null;
            answer.addRow(row);
        } catch (FileNotFoundException error) {
            return answer;
        }
        return answer;
    }

    @Override
    public String getType(Uri uri) {
        return String.valueOf(uri.getLastPathSegment()).endsWith(".apk") ? APK : "application/pdf";
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        throw new UnsupportedOperationException();
    }

    @Override
    public int delete(Uri uri, String where, String[] values) {
        throw new UnsupportedOperationException();
    }

    @Override
    public int update(Uri uri, ContentValues values, String where, String[] arguments) {
        throw new UnsupportedOperationException();
    }
}
