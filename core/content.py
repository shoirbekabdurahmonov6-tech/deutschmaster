"""O‘quv mazmuni: darajalar, mavzular, vaziyatlar va tayyor topshiriqlar.

Yangi mavzu yoki vaziyat qo‘shish uchun faqat shu fayl yoki data_seed/ o‘zgaradi.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from functools import lru_cache

from core import config

LEVELS = ("A1", "A2", "B1", "B2")
# Kursi tayyor va menyularda ko‘rinadigan darajalar. O‘quvchi hozir qaysi birida ekani: Database.level.
ACTIVE_LEVELS = ("A1", "A2", "B1", "B2")


def levels_up_to(level: str) -> tuple[str, ...]:
    """Shu daraja va undan oldingilari."""
    return LEVELS[:LEVELS.index(level) + 1]


def next_level(level: str) -> str:
    """Keyingi ochiq daraja. Oxirgisida bo‘sh matn."""
    return dict(zip(ACTIVE_LEVELS, ACTIVE_LEVELS[1:])).get(level, "")


@dataclass(frozen=True)
class LevelSpec:
    email_words: int
    essay_words: int
    email_minutes: int
    essay_minutes: int
    listening_words: str
    grammar: tuple[str, ...]


LEVEL_SPECS = {
    "A1": LevelSpec(40, 40, 15, 20, "60–80", (
        "Präsens", "der/die/das va Akkusativ", "Modalverben (können, müssen)", "Trennbare Verben",
        "Negation (nicht / kein)", "W-Fragen")),
    "A2": LevelSpec(65, 65, 20, 25, "90–120", (
        "Perfekt", "Dativ", "Wechselpräpositionen", "Nebensatz: weil / dass / wenn",
        "Komparativ va Superlativ", "Reflexive Verben", "Adjektivdeklination")),
    "B1": LevelSpec(120, 120, 30, 35, "140–180", (
        "Präteritum", "Relativsätze", "Konjunktiv II", "Passiv Präsens", "Infinitiv mit zu",
        "Nebensatz: obwohl / damit / nachdem", "Genitiv", "Verben mit Präpositionen")),
    "B2": LevelSpec(200, 200, 40, 50, "200–250", (
        "Konjunktiv I (indirekte Rede)", "Passiv mit Modalverben", "Partizipialattribute",
        "Nominalisierung", "Zweiteilige Konnektoren", "Subjektive Modalverben", "Konjunktiv II der Vergangenheit")),
}

TOPICS = {
    "KH": "Kundalik hayot",
    "TA": "Talabalik",
    "TI": "Tibbiyot/Stomatologiya",
    "MR": "Mehmonxona-restoran",
    "IK": "Ish va karyera",
    "UJ": "Uy-joy",
    "XA": "Xarid va pul",
    "SA": "Sayohat va transport",
    "TE": "Texnologiya va media",
    "TB": "Tabiat va atrof-muhit",
    "HM": "His-tuyg‘u va munosabat",
    "SU": "Suhbatdan olingan",
    "KI": "Kitoblardan olingan",
}
TOPIC_BY_NAME = {name: code for code, name in TOPICS.items()}

POS = {"n": "ot", "v": "fe’l", "a": "sifat", "d": "ravish", "x": "ibora"}

LANGUAGES = {"de": "Nemis tili", "en": "Ingliz tili", "ru": "Rus tili", "uz": "O‘zbek tili"}
LANGUAGE_EN = {"de": "German", "en": "English", "ru": "Russian", "uz": "Uzbek (Latin script)"}

EMAIL_SITUATIONS = {
    "imtihon": "Imtihon va kurs",
    "ish": "Ishga kirish",
    "klinika": "Klinika",
    "kvartira": "Kvartira ijarasi",
}

ESSAY_THEMES = {
    "talim": "Ta’lim va til o‘rganish",
    "texnologiya": "Texnologiya va ijtimoiy tarmoqlar",
    "salomatlik": "Salomatlik va turmush tarzi",
    "ish": "Ish va kelajak",
    "muhit": "Atrof-muhit va shahar",
}

LISTENING_SCENES = {
    "KH": ("ikki qo‘shni zinapoyada gaplashadi", "do‘stlar dam olish kunini rejalashtiradi", "telefondagi ovozli xabar"),
    "TA": ("talaba domladan maslahat so‘raydi", "ikki talaba imtihonga tayyorlanadi", "til kursi ma’muriyatida suhbat"),
    "TI": ("bemor tish shifokori qabulida", "klinikaga telefon qilib qabulga yozilish", "dorixonada maslahat"),
    "MR": ("mehmon mehmonxona qabulxonasida", "restoranda buyurtma va shikoyat", "stol band qilish uchun qo‘ng‘iroq"),
    "IK": ("ish suhbati", "hamkasblar smenani almashadi", "yangi xodimning birinchi kuni"),
    "UJ": ("kvartirani ko‘rish va ijara shartlari", "uy egasiga nosozlik haqida qo‘ng‘iroq", "yangi kvartiraga ko‘chish"),
    "XA": ("do‘konda kiyim almashtirish", "bozorda xarid", "onlayn buyurtma bo‘yicha qo‘ng‘iroq"),
    "SA": ("vokzalda e’lon va savol", "yo‘l so‘rash", "aeroportda ro‘yxatdan o‘tish"),
    "TE": ("internet ulanmayapti: yordam xizmati", "telefon ta’mirlash ustaxonasida"),
    "TB": ("ob-havo ma’lumoti va reja", "chiqindini saralash haqida suhbat"),
    "HM": ("do‘stlar janjaldan keyin yarashadi", "hamkasbga dalda berish"),
}


@dataclass(frozen=True)
class Criterion:
    id: str
    title: str
    max_score: int
    rubric: str


EMAIL_CRITERIA = (
    Criterion("inhalt", "Mazmun va Leitpunkte", 30, "all Leitpunkte handled, fits the situation, word count close to the target"),
    Criterion("aufbau", "Tuzilish va uslub", 20, "greeting, closing, logical order, connectors, right register (du/Sie)"),
    Criterion("wortschatz", "Lug‘at boyligi", 25, "range and precision of vocabulary for the level, spelling"),
    Criterion("grammatik", "Grammatika", 25, "articles, cases, verb forms, word order for the level"),
)
ESSAY_CRITERIA = (
    Criterion("grammatik", "Grammatika", 25, "articles, cases, verb forms, word order for the level"),
    Criterion("wortschatz", "Lug‘at boyligi", 25, "range and precision of vocabulary for the level, spelling"),
    Criterion("konnektoren", "Bog‘lovchilar (Konnektoren)", 25, "variety and correct use of connectors, clear structure Einleitung-Hauptteil-Schluss"),
    Criterion("inhalt", "Mazmun va dalillar", 25, "clear opinion, arguments with examples, on topic, word count close to the target"),
)


@lru_cache(maxsize=None)
def _seed(name: str) -> list[dict]:
    path = config.SEED_DIR / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def ready_tasks(kind: str, level: str) -> list[dict]:
    """Internet va kalitsiz ishlaydigan tayyor topshiriqlar. kind: email | essay | listening."""
    return [task for task in _seed(f"{kind}.json") if task["level"] == level]


def ready_task(kind: str, level: str, group: str, exclude: set[str] | None = None) -> dict | None:
    """Shu guruhdagi hali ishlanmagan tayyor topshiriq, bo‘lmasa shu darajadagi boshqasi."""
    items = ready_tasks(kind, level)
    exact = [t for t in items if t["group"] == group] or items
    fresh = [t for t in exact if t["id"] not in (exclude or set())] or exact
    return random.choice(fresh) if fresh else None
