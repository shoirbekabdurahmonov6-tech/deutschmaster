"""Takrorlash jadvali: o‘tilgan har bir darsning lug‘ati va mavzusi belgilangan kunlarda o‘zi qaytadi.

    lug‘at (words)   1, 3, 7, 14, 30, 70-kun   dars so‘zlari yodlangan kundan sanaladi
    suhbat (talk)    xuddi shu kunlar          suhbat kursidagi mavzuning so‘zlari (core/videos.py)
    mavzu (topic)    1, 2, 7-kun               dars sinovidan o‘tilgan kundan sanaladi

Takror kechiksa, qolganlari ham shuncha kunga suriladi: hech biri yo‘qolmaydi va ustma-ust tushmaydi. Oxirgisidan keyin dars boshqa so‘ralmaydi.
Har darsning o‘z qatori bor (bazadagi repeats jadvali): bir kunga bir nechta dars to‘g‘ri kelsa, hammasi so‘raladi.
Kunlar config.DEFAULT_SETTINGS da (repeat_words, repeat_topic), foydalanuvchi ularni Sozlamalarda almashtira oladi.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from random import Random
from typing import TYPE_CHECKING

from core import course, dates, exercises, own_words, videos
from core.course import Lesson
from core.items import Item

if TYPE_CHECKING:
    from core.database import Database

WORDS, TALK, TOPIC = "words", "talk", "topic"
SETTINGS = {WORDS: "repeat_words", TALK: "repeat_words", TOPIC: "repeat_topic"}  # kunlari qaysi sozlamada
KIND = "topic"  # attempts jadvalidagi turi: mavzu takrorining natijasi
QUESTIONS = 10  # mavzu takroridagi savollar, ustiga darsning to‘ldiriladigan matni ham qo‘shiladi
LATE_PER_DAY = {WORDS: 2, TOPIC: 1}  # ancha oldin o‘tilgan darslar birdan emas, kuniga shunchadan boshlanadi
MOST_REPEATS, LAST_DAY = 12, 730
EASY_ROUND = 3  # shuncha takrorni xatosiz o‘tgan so‘z keyingisida (14-kun) o‘z o‘rnini darsning qiyin so‘zlariga beradi (Database, EASY)


def read_days(text: str) -> tuple[int, ...]:
    """“1, 3, 7” -> (1, 3, 7): dars o‘tilgandan keyin nechanchi kunlari takrorlanadi."""
    parts = [part for part in re.split(r"[\s,;–-]+", text.strip()) if part]
    days = tuple(int(part) for part in parts if part.isdigit())
    if not days or len(days) != len(parts) or len(days) > MOST_REPEATS or list(days) != sorted(set(days)) or not 1 <= days[0] <= days[-1] <= LAST_DAY:
        raise ValueError(f"Kunlarni kichigidan boshlab, vergul bilan yozing, masalan: 1, 3, 7. Ko‘pi bilan {MOST_REPEATS} ta son.")
    return days


def gaps(days: tuple[int, ...]) -> tuple[int, ...]:
    """(1, 3, 7) -> (1, 2, 4): bir takrordan keyingisigacha necha kun."""
    return tuple(day - before for before, day in zip((0, *days), days))


@dataclass(frozen=True)
class Repeat:
    """Bitta dars yoki suhbat mavzusi jadvalda qayerda turgani."""
    kind: str
    level: str
    lesson: int  # dars yoki suhbat mavzusining raqami
    title: str
    days: tuple[int, ...]  # takror kunlari: (1, 3, 7, …)
    done: int  # bajarilgan takrorlar
    due: date | None  # None: hamma takrori tugagan
    start: date  # dars o‘tilgan kun
    last: date  # oxirgi takror kuni, hali bo‘lmagan bo‘lsa, dars o‘tilgan kun

    @property
    def name(self) -> str:
        return f"{self.lesson}-suhbat" if self.kind == TALK else f"{self.lesson}-dars"

    @property
    def is_due(self) -> bool:
        return self.due is not None and self.due <= dates.today()

    @property
    def total(self) -> int:
        return len(self.days)

    @property
    def number(self) -> int:
        """Navbatdagi takror nechanchisi: 1 dan total gacha."""
        return min(self.done + 1, self.total)

    @property
    def age(self) -> int:
        """Dars o‘tilganiga necha kun bo‘ldi."""
        return (dates.today() - self.start).days

    @property
    def recalled(self) -> bool:
        """Takror muddati kelgani uchun emas, oraliq imtihondagi xato tufayli bugunga qaytarilgan."""
        return self.is_due and self.last >= self.due


def schedule(db: Database, kind: str = "") -> list[Repeat]:
    """Hamma o‘tilgan darslar, muddati yaqini birinchi. Kursdan olib tashlangan dars ko‘rinmaydi."""
    days = {name: db.repeat_days(name) for name in SETTINGS}
    found = []
    for row in db.repeats(kind):
        source = videos.unit(row["lesson"]) if row["kind"] == TALK else course.lesson(row["level"], row["lesson"])
        if source:
            due = date.fromisoformat(row["due_date"]) if row["due_date"] else None
            start, last = (date.fromisoformat(row[name][:10]) for name in ("started_at", "last_at"))
            found.append(Repeat(row["kind"], row["level"], row["lesson"], source.title, days[row["kind"]], row["done"], due, start, last))
    return found


def due(db: Database, kind: str) -> list[Repeat]:
    """Bugun takrorlanadiganlar, eng kechikkani birinchi."""
    return [one for one in schedule(db, kind) if one.is_due]


def coming(db: Database, days: int = 7) -> dict[date, list[Repeat]]:
    """Ertadan boshlab shuncha kun ichidagi takrorlar: {kun: [...]}. Bosh sahifa keyingi kunlarni shundan ko‘rsatadi."""
    found: dict[date, list[Repeat]] = {}
    today = dates.today()
    for one in schedule(db):
        if one.due and today < one.due <= today + timedelta(days=days):
            found.setdefault(one.due, []).append(one)
    return found


def next_days(db: Database, words: list[dict]) -> dict[int, date | None]:
    """{so‘z id: keyingi so‘raladigan kuni}. None: hamma takrori tugagan. Hali o‘rganilmagan so‘z natijaga kirmaydi."""
    rows = {(row["kind"], row["level"] if row["kind"] == WORDS else "", row["lesson"]): row for row in db.repeats() if row["kind"] != TOPIC}
    intervals, today, found, own = db.gaps(WORDS), dates.today(), {}, db.own_places()
    for word in words:
        places = [(WORDS, word["level"], word["lesson"]), (TALK, "", word["unit"])]
        places += [(WORDS, *place) if isinstance(place, tuple) else (TALK, "", place) for place in own.get((word["pos"], word["article"], word["lemma"]), ())]
        rounds = [rows[place] for place in dict.fromkeys(places) if place in rows]
        days = [date.fromisoformat(word["due_date"])] if word["due_date"] else []
        for row in (row for row in rounds if row["due_date"]):
            day, done = date.fromisoformat(row["due_date"]), row["done"] + 1
            if day > today or (word["last_review"] or "")[:10] < row["due_date"]:
                days.append(day)
            elif done < len(intervals):  # shu takrorda so‘ralgan, darsining qolgan so‘zlari kutilyapti
                days.append(today + timedelta(days=intervals[done]))
        if days or rounds or word["last_review"]:
            found[word["id"]] = min(days, default=None)
    return found


# --- mavzu takrori ---------------------------------------------------------------------
def questions(db: Database, lesson: Lesson, done: int = 0, seed: int | None = None) -> list[Item]:
    """Har mashqdan ikkitadan savol. Oldin xato qilingani albatta kiradi, qolgani har takrorda almashadi. Ustiga o‘z so‘zlaringizdan savollar."""
    mixer = Random(seed)
    weak = set(db.weak_items(lesson.level, due_only=False))
    chosen, rest = [], []
    for exercise in lesson.exercises:
        if exercise.kind == "dictation":  # takror internetsiz ham bajarilsin
            continue
        size = len(exercise.items)
        order = sorted(range(size), key=lambda place: (exercise.items[place].key not in weak, (place - 2 * done) % size))
        items = [exercises.as_question(exercise, exercise.items[place], mixer) for place in order]
        chosen += items[:2]
        rest += items[2:]
    chosen += rest[:max(0, QUESTIONS - len(chosen))]
    chosen += own_words.questions(db, lesson, mixer)
    mixer.shuffle(chosen)
    return chosen


def finish(db: Database, lesson: Lesson, score: int) -> Repeat | None:
    """Mavzu takrori tugadi. O‘tish balidan past bo‘lsa, shu takror ertaga yana keladi. Muddatidan oldingi mashq jadvalni surmaydi."""
    one = find(db, TOPIC, lesson.level, lesson.number)
    if one and one.is_due:
        db.finish_repeat(lesson.level, lesson.number, TOPIC, score >= exercises.PASS_SCORE)
    db.add_attempt(KIND, lesson.level, f"{lesson.number}. {lesson.title}", score, {"lesson": lesson.number})
    return find(db, TOPIC, lesson.level, lesson.number)


def find(db: Database, kind: str, level: str, lesson: int) -> Repeat | None:
    return next((one for one in schedule(db, kind) if (one.level, one.lesson) == (level, lesson)), None)
