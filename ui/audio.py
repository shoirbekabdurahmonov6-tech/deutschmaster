"""Ovoz qurilmalari: mikrofondan yozish, audio ijrosi va ustoz ovozi tembri."""
from __future__ import annotations

import io
import logging
import os
import threading
import wave

import numpy as np

from core.tts_stt import MP3_BYTES_PER_SECOND, AudioError, Phrase, synthesize_parts

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
log = logging.getLogger(__name__)

SAMPLE_RATE = 16_000
MAX_RECORD_SECONDS = 90
SILENCE_PEAK = 0.012  # bundan past bo‘lsa, mikrofonga hech narsa gapirilmagan
MIXER_RATE = 44_100
PAUSE_SECONDS = 0.14  # aralash gapda til almashgandagi tabiiy to‘xtash


# --- mikrofon ----------------------------------------------------------------
def input_devices() -> list[str]:
    """Mikrofonlar nomi (takrorlarsiz). Ovoz tizimi bo‘lmasa bo‘sh ro‘yxat."""
    try:
        import sounddevice
        devices = sounddevice.query_devices()
    except Exception:  # noqa: BLE001 - PortAudio topilmasligi mumkin
        log.exception("Mikrofonlar ro‘yxati olinmadi")
        return []
    names: list[str] = []
    for device in devices:
        if device["max_input_channels"] > 0 and device["name"] not in names:
            names.append(device["name"])
    return names


class Recorder:
    def __init__(self) -> None:
        self._stream = None
        self._chunks: list[np.ndarray] = []
        self._rate = SAMPLE_RATE
        self._seconds = 0.0
        self._lock = threading.Lock()  # tez bosilganda stop() start() tugashini kutadi
        self.level = 0.0

    @property
    def seconds(self) -> float:
        return self._seconds

    def start(self, device: str = "") -> None:
        """Yozishni boshlaydi. Tanlangan mikrofon ochilmasa, tizimdagi asosiysi sinab ko‘riladi."""
        with self._lock:
            self._open(device)

    def _open(self, device: str) -> None:
        self._chunks, self._seconds, self.level = [], 0.0, 0.0
        try:
            import sounddevice
        except Exception as error:  # noqa: BLE001
            raise AudioError("Ovoz drayveri topilmadi. Kompyuterda mikrofon ishlashini tekshiring.") from error

        attempts = [(device, SAMPLE_RATE)] if device else []
        attempts += [(None, SAMPLE_RATE), (None, None)]
        last_error: Exception | None = None
        for name, rate in attempts:
            try:
                rate = rate or int(sounddevice.query_devices(name, "input")["default_samplerate"])
                stream = sounddevice.InputStream(samplerate=rate, channels=1, dtype="float32", device=name,
                                                 blocksize=0, callback=self._on_audio)
                self._rate, self._stream = rate, stream
                stream.start()
                return
            except Exception as error:  # noqa: BLE001 - keyingi variant sinaladi
                last_error = error
                log.warning("Mikrofon ochilmadi (%s, %s): %s", name, rate, error)
        raise AudioError(
            "Mikrofon ochilmadi. Windows: Sozlamalar → Maxfiylik → Mikrofon bo‘limida ruxsat berilganini tekshiring."
        ) from last_error

    def _on_audio(self, data: np.ndarray, frames: int, _time, _status) -> None:
        if self._seconds >= MAX_RECORD_SECONDS:
            return
        self._chunks.append(data[:, 0].copy())
        self._seconds += frames / self._rate
        self.level = min(1.0, float(np.sqrt(np.mean(np.square(data)))) * 9)

    def stop(self) -> bytes:
        """Yozishni tugatadi va 16 kHz mono WAV qaytaradi. Jimlik bo‘lsa AudioError."""
        with self._lock:
            stream, self._stream = self._stream, None
            if stream is not None:
                stream.stop()
                stream.close()
        self.level = 0.0
        samples = np.concatenate(self._chunks) if self._chunks else np.zeros(0, dtype=np.float32)
        self._chunks = []
        if samples.size < self._rate * 0.4:
            raise AudioError("Yozuv juda qisqa bo‘ldi. Tugmani bosib, gapirib bo‘lgach yana bosing.")
        if float(np.percentile(np.abs(samples), 99.5)) < SILENCE_PEAK:
            raise AudioError("Ovoz eshitilmadi. Mikrofon yoqilganini tekshiring.")
        return to_wav(louder(resample(samples, self._rate)), SAMPLE_RATE)


def resample(samples: np.ndarray, rate: int) -> np.ndarray:
    if rate == SAMPLE_RATE:
        return samples
    length = int(samples.size * SAMPLE_RATE / rate)
    window = max(1, rate // SAMPLE_RATE)
    if window > 1:
        samples = np.convolve(samples, np.ones(window) / window, mode="same")
    return np.interp(np.linspace(0, samples.size - 1, length), np.arange(samples.size), samples).astype(np.float32)


def louder(samples: np.ndarray) -> np.ndarray:
    """Past yozilgan ovozni ko‘taradi: noutbuk mikrofoni ko‘pincha sekin yozadi, bu esa nutqni tanishni qiyinlashtiradi."""
    peak = float(np.percentile(np.abs(samples), 99.8))
    return samples * min(8.0, 0.7 / peak) if 0 < peak < 0.7 else samples


def to_wav(samples: np.ndarray, rate: int) -> bytes:
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(pcm)
    return buffer.getvalue()


# --- ustoz ovozi ------------------------------------------------------------------
def change_timbre(samples: np.ndarray, factor: float) -> np.ndarray:
    """Tovush balandligi va tembrini birga siljitadi. Tezlikdagi farqni Phrase.rate oldindan qoplagan bo‘ladi."""
    if abs(factor - 1) < 0.005 or samples.size < 2:
        return samples
    positions = np.arange(int((samples.size - 1) / factor), dtype=np.float64) * factor
    return np.interp(positions, np.arange(samples.size), samples).astype(np.float32)


def trim_silence(samples: np.ndarray, rate: int, threshold: float = 0.008) -> np.ndarray:
    """Bo‘lak boshi va oxiridagi jimlikni qisqartiradi, aks holda til almashganda gap uzilib qoladi."""
    loud = np.flatnonzero(np.abs(samples) > threshold)
    if loud.size == 0:
        return samples
    margin = int(rate * 0.03)
    return samples[max(0, loud[0] - margin):loud[-1] + margin]


class Player:
    """Bitta umumiy pleyer: yangi audio boshlansa, eskisi to‘xtaydi.

    play() raqam (token) qaytaradi. active(token) shu audio hali ijroda ekanini bildiradi.
    """

    def __init__(self) -> None:
        self._token = 0
        self._pygame = None
        self._music = None
        self._data = b""
        self._offset = 0.0
        self._paused = False
        self._init_lock = threading.Lock()

    def open(self):
        """Ovoz qurilmasini ochadi. Bluetooth quloqchinda bu soniyalab cho‘zilishi mumkin, shuning uchun birinchi marta fon oqimida ochiladi."""
        with self._init_lock:
            if self._music is None:
                try:
                    import pygame
                    pygame.mixer.init(frequency=MIXER_RATE, size=-16, channels=2, buffer=2048, allowedchanges=0)
                    self._pygame, self._music = pygame, pygame.mixer.music
                except Exception as error:  # noqa: BLE001 - ovoz qurilmasi yo‘q
                    raise AudioError("Ovoz chiqaradigan qurilma topilmadi. Karnay yoki quloqchinni tekshiring.") from error
        return self._music

    def decode(self, mp3: bytes) -> np.ndarray:
        """MP3 -> mono tovush namunalari (-1..1), MIXER_RATE chastotada."""
        self.open()
        try:
            raw = self._pygame.mixer.Sound(file=io.BytesIO(mp3)).get_raw()
        except Exception as error:  # noqa: BLE001 - buzilgan audio
            raise AudioError("Audio faylni o‘qib bo‘lmadi.") from error
        return np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).mean(axis=1).astype(np.float32) / 32768

    def prepare(self, phrases: list[Phrase]) -> bytes:
        """Iboralarni ovozga aylantirib, play() uchun tayyor audio qaytaradi va qurilmani ochib qo‘yadi. Fon oqimida chaqiring."""
        parts = synthesize_parts(phrases)
        self.open()
        return b"".join(parts) if all(phrase.timbre == 1 for phrase in phrases) else self.render(phrases, parts)

    def render(self, phrases: list[Phrase], parts: list[bytes]) -> bytes:
        """Ustoz gapi: har bo‘lakka o‘z tembri beriladi, orasidagi ortiqcha jimlik olinadi. Natija WAV."""
        pause = np.zeros(int(MIXER_RATE * PAUSE_SECONDS), dtype=np.float32)
        pieces: list[np.ndarray] = []
        for phrase, mp3 in zip(phrases, parts):
            pieces += [change_timbre(trim_silence(self.decode(mp3), MIXER_RATE), phrase.timbre), pause]
        return to_wav(np.concatenate(pieces), MIXER_RATE)

    def play(self, data: bytes, start: float = 0.0, repeat: bool = False, fade_ms: int = 0) -> int:
        music = self.open()
        music.stop()
        self._data, self._offset, self._paused = data, start, False
        try:
            music.load(io.BytesIO(data), "wav" if data[:4] == b"RIFF" else "mp3")
            music.play(loops=-1 if repeat else 0, start=start, fade_ms=fade_ms)
        except Exception as error:  # noqa: BLE001 - buzilgan audio
            raise AudioError("Audio faylni ijro etib bo‘lmadi.") from error
        self._token += 1
        return self._token

    def active(self, token: int) -> bool:
        return token == self._token and self._music is not None and (self._paused or self._music.get_busy())

    def paused(self, token: int) -> bool:
        return token == self._token and self._paused

    def toggle_pause(self, token: int) -> bool:
        """Pauza/davom. Pauzaga o‘tgan bo‘lsa True."""
        if not self.active(token):
            return False
        self._paused = not self._paused
        if self._paused:
            self._music.pause()
        else:
            self._music.unpause()
        return self._paused

    def stop(self) -> None:
        self._token += 1
        self._paused = False
        if self._music is not None:
            self._music.stop()

    def position(self) -> float:
        if self._music is None:
            return 0.0
        return self._offset + max(0, self._music.get_pos()) / 1000

    @staticmethod
    def duration(data: bytes) -> float:
        return len(data) / MP3_BYTES_PER_SECOND
