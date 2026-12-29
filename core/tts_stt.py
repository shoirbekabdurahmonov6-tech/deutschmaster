"""Matndan ovozga (edge-tts): iboralar, ustoz ovozi, dialog ovozlari va disk keshi.

Mikrofon va karnay ui/audio.py da, nutqni matnga aylantirish ai_engine.AIEngine.transcribe da.
Bu fayl oynaga ham, ovoz qurilmasiga ham bog‘liq emas, shuning uchun boshqa platformada ham ishlaydi.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import threading
from dataclasses import dataclass
from pathlib import Path

from core import config

log = logging.getLogger(__name__)
CACHE_LIMIT_BYTES = 150 * 1024 * 1024
MP3_BYTES_PER_SECOND = 48_000 / 8  # edge-tts: 48 kbit/s, mono


class AudioError(Exception):
    """Foydalanuvchiga ko‘rsatish mumkin bo‘lgan ovoz xatosi."""


@dataclass(frozen=True)
class Phrase:
    text: str
    voice: str
    rate: str = "+0%"
    pitch: str = "+0Hz"
    # Ovoz tembri: 0.9 yo‘g‘onroq, 1.1 ingichkaroq. Ijro paytida ui/audio.py qo‘llaydi, keshdagi faylga ta’sir qilmaydi.
    timbre: float = 1.0

    def cache_path(self) -> Path:
        key = "|".join((self.voice, self.rate, self.pitch, self.text))
        return config.AUDIO_CACHE_DIR / f"{hashlib.sha1(key.encode('utf-8')).hexdigest()}.mp3"


# --- ustoz va dialog ovozlari ------------------------------------------------
def tutor_phrase(text: str, tutor_id: str, lang: str) -> Phrase:
    """Ustoz ovozi. Bir ovozni bir nechta ustoz ishlatsa (o‘zbek va rus tili), tembr to‘liq qo‘llanadi, aks holda yarmi yetadi."""
    tutor = config.tutor(tutor_id)
    voice = tutor["voices"][lang]
    shared = sum(other["voices"][lang] == voice for other in config.tutors()["tutors"].values()) > 1
    timbre = tutor["timbre"] if shared else 1 + (tutor["timbre"] - 1) / 2
    # Tembr audio tezligini ham o‘zgartiradi, shuning uchun edge-tts dan teskari tuzatilgan tezlik so‘raladi.
    rate = round(((1 + tutor["rate"] / 100) / timbre - 1) * 100)
    return Phrase(text, voice, f"{rate:+d}%", tutor["pitch"], round(timbre, 3))


def tutor_phrases(segments: list[dict], tutor_id: str) -> list[Phrase]:
    """Aralash gapning har bir bo‘lagini o‘z tilidagi ovoz o‘qiydi."""
    return [tutor_phrase(segment["text"], tutor_id, segment["lang"]) for segment in segments]


def speed_rate(speed: float) -> str:
    return f"{round((speed - 1) * 100):+d}%"


def german_phrase(text: str, speed: float = 1.0, gender: str = "female", index: int = 0) -> Phrase:
    """Mashq va so‘zlar uchun aniq nemischa ovoz."""
    voices = config.tutors()["narration"][gender]
    return Phrase(text, voices[index % len(voices)], speed_rate(speed))


def dialogue_phrases(lines: list[dict], speed: float) -> list[Phrase]:
    """Eshitish dialogi: har bir so‘zlovchiga alohida ovoz."""
    pools = config.tutors()["narration"]
    chosen: dict[str, str] = {}
    phrases = []
    for line in lines:
        name, gender = line.get("speaker", ""), line.get("gender", "female")
        if name not in chosen:
            pool = pools.get(gender, pools["female"])
            free = [voice for voice in pool if voice not in chosen.values()]
            chosen[name] = free[0] if free else pool[0]
        phrases.append(Phrase(line["text"], chosen[name], speed_rate(speed)))
    return phrases


# --- sintez --------------------------------------------------------------------
async def _speak(phrase: Phrase, gate: asyncio.Semaphore) -> bytes:
    path = phrase.cache_path()
    if path.exists():
        path.touch()
        return path.read_bytes()
    import edge_tts
    async with gate:
        audio = bytearray()
        stream = edge_tts.Communicate(phrase.text, phrase.voice, rate=phrase.rate, pitch=phrase.pitch)
        async for chunk in stream.stream():
            if chunk["type"] == "audio":
                audio.extend(chunk["data"])
    if not audio:
        raise AudioError("Ovoz yaratilmadi. Qayta urinib ko‘ring.")
    temporary = path.with_suffix(f".{threading.get_ident()}.tmp")
    temporary.write_bytes(audio)
    temporary.replace(path)
    return bytes(audio)


def synthesize_parts(phrases: list[Phrase]) -> list[bytes]:
    """Iboralarni parallel o‘qitadi: har biri uchun bitta MP3. Fon oqimida chaqiring."""
    async def everything() -> list[bytes]:
        gate = asyncio.Semaphore(4)
        return await asyncio.gather(*(_speak(phrase, gate) for phrase in phrases))

    config.ensure_dirs()
    try:
        return asyncio.run(everything())
    except AudioError:
        raise
    except Exception as error:  # noqa: BLE001 - tarmoq yoki edge-tts xatosi
        log.exception("edge-tts xatosi")
        raise AudioError("Ovoz xizmatiga ulanib bo‘lmadi. Internetni tekshiring.") from error


def prefetch(phrases: list[Phrase]) -> None:
    """Keyin kerak bo‘ladigan ovozni keshga oldindan yuklaydi. Internet bo‘lmasa indamaydi: xabarni ijro paytida beramiz."""
    try:
        synthesize_parts(phrases)
    except AudioError as error:
        log.info("Ovoz oldindan yuklanmadi: %s", error)


def prune_cache() -> None:
    """Audio kesh 150 MB dan oshsa, eng eski fayllarni o‘chiradi."""
    files = sorted(config.AUDIO_CACHE_DIR.glob("*.mp3"), key=lambda f: f.stat().st_mtime, reverse=True)
    total = 0
    for file in files:
        total += file.stat().st_size
        if total > CACHE_LIMIT_BYTES:
            file.unlink(missing_ok=True)
