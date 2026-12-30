"""Darsning yangi bosqichlari uchun savollar: eslash, so‘zlarni bilishini ko‘rsatish, aralash mashq, gap tuzish va o‘zi haqida yozish.

Bosqichlar tartibi va talabi core/progress.py da, “Matnda ko‘rish” matnlari core/discovery.py da, ko‘rinishi ui/course.py da.
Savollar tayyor mazmundan olinadi: AI ham, internet ham kerak emas.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from random import Random
from typing import TYPE_CHECKING

from core import content, course, discovery, exercises, lexicon, sentence_bank
from core.course import Lesson
from core.items import Item

if TYPE_CHECKING:
    from core.database import Database

RECALL_BACK = ((1, 2), (3, 1), (7, 1))  # nechta dars orqaga: undan nechta savol. Ustiga oldingi darsning bitta so‘zi
MIXED_NEW, MIXED_OLD = 3, 5  # aralash mashqda shu darsdan va oldingilaridan nechta savol
SENTENCES = 5
KNOWN_WORDS = 6  # “Bilaman” degan o‘quvchidan shuncha so‘z so‘raladi
WRITTEN = ("translate", "order", "fix", "fill")  # javobni o‘zi tuzadigan savollar xotirani ko‘proq ishlatadi
OWN = "own"  # attempts jadvalidagi turi: o‘zi haqida yozgan matni
OWN_SENTENCES, OWN_WORDS = 3, 2  # yozma javobda kamida shuncha gap va dars so‘zi
OWN_SIZE = {"A1": 12, "A2": 18, "B1": 25, "B2": 30}  # kamida shuncha so‘z


# --- eslash va aralash mashq --------------------------------------------------------------
def earlier(lesson: Lesson) -> list[Lesson]:
    """Oldingi darslar, yaqini birinchi. Pastdagi darajalar to‘liq kiradi."""
    lower = [one for level in content.levels_up_to(lesson.level)[:-1] for one in course.lessons(level)]
    return [*lower, *(one for one in course.lessons(lesson.level) if one.number < lesson.number)][::-1]


def recall_items(db: Database, lesson: Lesson, seed: int | None = None) -> list[Item]:
    """Dars boshidagi savollar: qoida ko‘rsatilmasdan, oldingi, 3 va 7 dars oldingi mavzulardan. Oldin xato qilingani birinchi."""
    mixer, past, weak = Random(seed), earlier(lesson), _weak(db, lesson)
    if not past:
        return []
    chosen: list[Item] = []
    for back, count in RECALL_BACK:
        chosen += _from(past[min(back, len(past)) - 1], count, weak, mixer, chosen)
    return [*chosen, *_named(exercises.word_items(list(past[0].words), 1, mixer), past[0])]


def mixed_items(db: Database, lesson: Lesson, seed: int | None = None) -> list[Item]:
    """Yangi qoida eskilari bilan aralash: qaysi biri kerakligini o‘quvchi o‘zi topadi. Bitta darsning savollari yonma-yon turmaydi."""
    mixer, past, weak = Random(seed), earlier(lesson), _weak(db, lesson)
    new = _from(lesson, MIXED_NEW, weak, mixer)
    chosen = _to_mix(past, weak)[:MIXED_OLD]
    old = [item for one in chosen for item in _from(one, math.ceil(MIXED_OLD / len(chosen)), weak, mixer)][:MIXED_OLD]
    mixer.shuffle(old)
    gap = max(1, len(old) // max(1, len(new)))
    for place, item in enumerate(new):
        old.insert(place * (gap + 1) + 1, item)
    return old


def _to_mix(past: list[Lesson], weak: set[str]) -> list[Lesson]:
    """Avval xatosi bor mavzular, keyin eng yaqinlari."""
    near = past[:2 * MIXED_OLD]
    return sorted(near, key=lambda one: not any(item.key in weak for item in one.items))


def _from(lesson: Lesson, count: int, weak: set[str], mixer: Random, taken: list[Item] = ()) -> list[Item]:
    """Darsdan savollar: avval xato qilingani, keyin javobi o‘zi yoziladigani. Diktant kirmaydi, internetsiz ham o‘tsin."""
    used = {item.key for item in taken}
    pool = [(exercise, item) for exercise in lesson.exercises if exercise.kind != "dictation" for item in exercise.items if item.key not in used]
    mixer.shuffle(pool)
    pool.sort(key=lambda pair: (pair[1].key not in weak, pair[0].kind not in WRITTEN))
    return [exercises.as_question(exercise, item, mixer) for exercise, item in pool[:count]]


def _weak(db: Database, lesson: Lesson) -> set[str]:
    return {key for level in content.levels_up_to(lesson.level) for key in db.weak_items(level, due_only=False)}


# --- so‘zlar ----------------------------------------------------------------------------------
def known_items(lesson: Lesson, seed: int | None = None) -> list[Item]:
    """“Bilaman” degan o‘quvchi so‘zlarni kartochkasiz o‘tkazib yuborishi uchun qisqa tekshiruv."""
    return _named(exercises.word_items(list(lesson.words), KNOWN_WORDS, Random(seed)), lesson)


def _named(items: list[Item], lesson: Lesson) -> list[Item]:
    return [replace(item, lesson=lesson.number, level=lesson.level) for item in items]


# --- gap tuzish ---------------------------------------------------------------------------------
def sentence_items(db: Database, lesson: Lesson, seed: int | None = None) -> list[Item]:
    """Shu dars qoidasi va so‘zlari bilan tuziladigan gaplar. Hali yechilmagani va oldin xato yozilgani birinchi."""
    scores = db.last_scores(sentence_bank.KIND)
    drilled = {item.prompt for exercise in lesson.exercises for item in exercise.items}  # shu darsning tarjima mashqida so‘ralgani
    pool = [item for item in sentence_bank.bank(lesson.level) if item.lesson == lesson.number]
    Random(seed).shuffle(pool)
    pool.sort(key=lambda item: (item.prompt in drilled, scores.get(item.prompt, 0)))
    return [sentence_bank.as_exercise(item, lesson.level) for item in pool[:SENTENCES]]


def save_sentences(db: Database, lesson: Lesson, results: list[tuple[Item, bool]]) -> None:
    """Natija gap tuzish arenasining tarixiga ham tushadi: yechilgan gap u yerda darrov qaytarilmaydi va kunlik mashq ham bajariladi."""
    for item, ok in results:
        task = {"uz": item.prompt, "de": item.answers[0], "answers": list(item.answers)}
        db.add_attempt(sentence_bank.KIND, lesson.level, item.prompt, 100 if ok else 30, {"task": task, "lesson": lesson.number})


# --- o‘zi haqida yozish ----------------------------------------------------------------------------
@dataclass(frozen=True)
class Check:
    text: str
    ok: bool


def own_prompts(lesson: Lesson) -> tuple[str, ...]:
    """O‘z hayoti haqida savollar. Matni yozilmagan darsda ustoz bilan suhbat mavzusi."""
    found = discovery.of(lesson.level, lesson.number)
    return found.asks if found else (lesson.talk,)


def own_sample(lesson: Lesson) -> str:
    found = discovery.of(lesson.level, lesson.number)
    return found.sample if found else " ".join(word["example_de"] for word in lesson.words if word["example_de"].startswith("Ich "))


def check_own(lesson: Lesson, text: str) -> list[Check]:
    """Yozma javobning minimal talablari. Hammasi ilovaning o‘zida tekshiriladi, shuning uchun AI bo‘lmasa ham dars to‘xtab qolmaydi."""
    parts = [part for part in re.split(r"[.!?\n]+", text) if len(lexicon.tokens(part)) > 1]
    size, least = len(lexicon.tokens(text)), OWN_SIZE[lesson.level]
    used = lexicon.words_in(text, list(lesson.words))
    copied = set(map(_plain, re.split(r"[.!?\n]+", own_sample(lesson)))) & set(map(_plain, parts))
    return [Check(f"Kamida {OWN_SENTENCES} ta gap (hozir {len(parts)})", len(parts) >= OWN_SENTENCES),
            Check(f"Kamida {least} ta so‘z (hozir {size})", size >= least),
            Check(f"Dars so‘zlaridan kamida {OWN_WORDS} tasi (hozir {len(used)})", len(used) >= OWN_WORDS),
            Check("Namunadan ko‘chirilmagan, o‘zingiz haqingizda", bool(parts) and len(copied) < 2)]


def save_own(db: Database, lesson: Lesson, text: str, review: dict | None = None) -> None:
    """review: AI tuzatishi (AIEngine.review_own), AI bo‘lmasa None."""
    db.add_attempt(OWN, lesson.level, f"{lesson.number}. {lesson.title}", 100, {"lesson": lesson.number, "text": text, "review": review or {}})


def _plain(text: str) -> str:
    return " ".join(lexicon.tokens(text))
