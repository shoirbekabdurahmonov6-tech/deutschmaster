package uz.deutschmaster.ai;

import android.annotation.SuppressLint;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.util.Log;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Mikrofon: 16 kHz, bitta kanal, WAV. Past yozilgan ovoz nutqni tanish uchun kuchaytiriladi. */
class Recorder {
    private static final int RATE = 16_000, MAX_BYTES = RATE * 2 * 90;
    private AudioRecord source;
    private Thread reader;
    private ByteArrayOutputStream sound;
    private volatile boolean live;

    @SuppressLint("MissingPermission") // ruxsatni MainActivity tekshiradi
    synchronized boolean start() {
        stop(null);
        int size = Math.max(AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT), 8192);
        AudioRecord record;
        try {
            record = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, size);
            if (record.getState() != AudioRecord.STATE_INITIALIZED) {
                record.release();
                return false;
            }
            record.startRecording();
        } catch (RuntimeException error) {
            Log.w("DeutschMaster", "Mikrofon ochilmadi", error);
            return false;
        }
        ByteArrayOutputStream target = new ByteArrayOutputStream();
        source = record;
        sound = target;
        live = true;
        reader = new Thread(() -> {
            byte[] buffer = new byte[4096];
            while (live && target.size() < MAX_BYTES) {
                int count = record.read(buffer, 0, buffer.length);
                if (count <= 0) break;
                target.write(buffer, 0, count);
            }
        });
        reader.start();
        return true;
    }

    /** file null bo‘lsa, yozuv tashlab yuboriladi. Qaytadi: eng baland tovush. */
    synchronized int stop(File file) {
        if (source == null) return 0;
        live = false;
        try {
            reader.join(1000);
            source.stop();
        } catch (InterruptedException | IllegalStateException error) {
            Log.w("DeutschMaster", "Mikrofon yopilmadi", error);
        }
        source.release();
        source = null;
        if (file == null) return 0;
        byte[] data = sound.toByteArray();
        ByteBuffer samples = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
        int peak = 0;
        for (int place = 0; place + 1 < data.length; place += 2) peak = Math.max(peak, Math.abs((int) samples.getShort(place)));
        float gain = peak == 0 ? 1 : Math.min(8f, 29_000f / peak);
        if (gain > 1.1f) for (int place = 0; place + 1 < data.length; place += 2) samples.putShort(place, (short) (samples.getShort(place) * gain));
        if (data.length < RATE * 2 * 0.4) return 0;
        try (OutputStream out = new FileOutputStream(file)) {
            out.write(header(data.length));
            out.write(data);
        } catch (IOException error) {
            Log.w("DeutschMaster", "Yozuv saqlanmadi", error);
            return 0;
        }
        return peak;
    }

    static byte[] header(int length) {
        return ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN)
                .put(new byte[]{'R', 'I', 'F', 'F'}).putInt(36 + length).put(new byte[]{'W', 'A', 'V', 'E', 'f', 'm', 't', ' '})
                .putInt(16).putShort((short) 1).putShort((short) 1).putInt(RATE).putInt(RATE * 2).putShort((short) 2).putShort((short) 16)
                .put(new byte[]{'d', 'a', 't', 'a'}).putInt(length).array();
    }
}
