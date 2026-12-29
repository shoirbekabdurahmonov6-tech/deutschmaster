"""Gap tuzish arenasining topshiriqlari. Gap tayyor bazadan olinadi: kutilmaydi va faqat o‘tilgan darslarning so‘z va grammatikasi chiqadi.

Baza: data_seed/sentences/<daraja>.md va darslardagi tarjima mashqlari. Gap qo‘shish uchun o‘sha faylga bitta qator yozing:

    ## 9                          shu dars va undan oldingilar so‘zlari ishlatiladi (tests/test_sentences.py tekshiradi)
    Menga stol kerak. = Ich brauche einen Tisch. / boshqa to‘g‘ri variant # maslahat
"""
from __future__ import annotations

import logging
import random
import re
from functools import lru_cache
from typing import TYPE_CHECKING

from core import config, content, course, exercises, lexicon, srs
from core.items import Item
from core.progress import Progress

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
KIND = "sentence"  # attempts jadvalidagi turi
SCORES = {"correct": 100, "minor": 80, "wrong": 30}
SOLVED = 70
RECENT = 6  # oxirgi shuncha gap darrov qaytarilmaydi
NEW_LESSONS = 3  # oxirgi shuncha dars gaplari ko‘proq chiqadi
AI_WORDS = 400  # AI ga oxirgi shuncha o‘tilgan so‘z beriladi: ro‘yxat uzun bo‘lsa, javob sekinlashadi
# “uni, ularni” Akkusativ olmoshlari (ihn), “unga, ularga” esa Dativ olmoshlari (ihm) o‘tilgandan keyin so‘raladi.
PRONOUNS = (("ihn", re.compile(r"\b(uni|ularni|meni|seni|bizni|sizni|sizlarni)\b", re.IGNORECASE)),
            ("ihm", re.compile(r"\b(unga|ularga|bizga|sizga|sizlarga|senga)\b(?!.*kerak)", re.IGNORECASE)))


# --- baza --------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def bank(level: str) -> tuple[Item, ...]:
    """Darajadagi barcha gaplar, dars tartibida. Item.lesson: gap qaysi darsdan keyin chiqadi."""
    items = [item for lesson in course.lessons(level) for exercise in lesson.exercises if exercise.kind == "translate" for item in exercise.items]
    path = config.SEED_DIR / "sentences" / f"{level.lower()}.md"
    if path.exists():
        items += read(path.read_text(encoding="utf-8-sig"))
    unique = {item.prompt: item for item in items}
    return tuple(sorted(unique.values(), key=lambda item: item.lesson))


def read(text: str) -> list[Item]:
    items, lesson = [], 0
    for line in map(str.strip, text.splitlines()):
        if line.startswith("## "):
            lesson = int(line[3:])
        elif line and not line.startswith("# "):
            body, _, hint = line.partition(" # ")
            uzbek, _, german = (part.strip() for part in body.partition(" = "))
            if not german:
                log.error("Gap “o‘zbekcha = nemischa” ko‘rinishida bo‘lsin: %s", line)
                continue
            items.append(Item(KIND, uzbek, tuple(part.strip() for part in german.split(" / ")), hint=hint.strip(), lesson=lesson))
    return items


@lru_cache(maxsize=None)
def _topics(level: str) -> dict[str, frozenset[str]]:
    """Gap -> mavzular: darsning mavzusi va gapdagi otlarning mavzulari."""
    lessons = {lesson.number: lesson.topic for lesson in course.lessons(level)}
    nouns: dict[str, set[str]] = {}
    for word in lexicon.all_words():
        if word["pos"] == "n":
            for pattern in lexicon.patterns(word):
                nouns.setdefault(pattern[0], set()).add(word["topic"])
    return {item.prompt: frozenset({lessons.get(item.lesson, "")}.union(*(nouns.get(token, ()) for token in lexicon.tokens(item.answers[0]))))
            for item in bank(level)}


# --- tanlash -------------------------------------------------------------------------------
def reached(db: Database, level: str) -> int:
    """Qaysi dargacha so‘raladi: o‘tilgan darslar, joriysi esa grammatikasi va so‘zlari ko‘rilgan bo‘lsa."""
    progress = Progress(db, level)
    lesson = progress.current
    if lesson is None:
        return 0
    if level in content.levels_up_to(db.level)[:-1]:
        return progress.lessons[-1].number
    seen = progress.finished(lesson) or all(progress.step_done(lesson, step) for step in ("grammar", "words"))
    return lesson.number if seen else max(1, lesson.number - 1)


def grammars(db: Database, level: str) -> list[str]:
    """Mashq qilsa bo‘ladigan mavzular, yangisi birinchi."""
    ready = {item.lesson for item in bank(level)}
    last = reached(db, level)
    return [lesson.grammar for lesson in reversed(course.lessons(level)) if lesson.number <= last and lesson.number in ready]


def pick(db: Database, level: str, topic: str = "", grammar: str = "", mixer: random.Random | None = None) -> dict | None:
    """Navbatdagi topshiriq: {"uz", "de", "answers", "hint", "note", "left", "vocab", "words"}. left: yana nechta yechilmagan gap borligi.

    Xato yozilgan gap keyinroq yana chiqadi. Darajaning gaplari tugasa, oldingi darajada yechilmagani beriladi, u ham qolmasa, eng eskisi qaytadi.
    Tanlovga mos gap yo‘q bo‘lsa, None.
    """
    scores = db.last_scores(KIND)
    order = {title: place for place, title in enumerate(scores)}
    recent = set(list(scores)[-RECENT:])
    pool, fresh = [], []
    for name in reversed(content.levels_up_to(level)):
        last = reached(db, name)
        grammar_of = {lesson.number: lesson.grammar for lesson in course.lessons(name)}
        found = [item for item in bank(name) if item.lesson <= last and (not topic or topic in _topics(name)[item.prompt])
                 and (not grammar or grammar_of.get(item.lesson) == grammar)]
        pool += found
        fresh = [item for item in found if scores.get(item.prompt, 0) < SOLVED and item.prompt not in recent]
        if fresh:
            break
    if not pool:
        return None
    if not fresh:
        return as_task(db, min(pool, key=lambda item: order.get(item.prompt, -1)), 0)
    weak = {token for word in db.words(only="mistakes") for pattern in lexicon.patterns(word) for token in pattern[:1]}
    weights = [(3 if item.lesson > last - NEW_LESSONS else 1) * (3 if weak.intersection(lexicon.tokens(item.answers[0])) else 1) for item in fresh]
    return as_task(db, (mixer or random).choices(fresh, weights)[0], len(fresh) - 1)


def as_task(db: Database, item: Item, left: int = 0) -> dict:
    """hint tekshirishdan oldin, note keyin ko‘rsatiladi."""
    return with_words(db, {"uz": item.prompt, "de": item.answers[0], "answers": list(item.answers), "hint": item.hint, "note": item.note, "left": left})


def with_words(db: Database, task: dict) -> dict:
    """Gapdagi lug‘at so‘zlarini qo‘shadi. vocab: bazadagi yozuvlar (yordam tugmalari uchun), words: ularning nomlari."""
    vocab = lexicon.words_in(task["de"], db.words(limit=10_000))
    return {**task, "vocab": vocab, "words": [srs.headword(word) for word in vocab]}


# --- tekshirish ---------------------------------------------------------------------------------
def check(task: dict, answer: str) -> dict:
    """Namunalar bilan solishtirish: internetsiz va darhol. {"status", "message", "natural", "wrong_words"}"""
    verdict = exercises.check(Item("translate", task["uz"], tuple(task["answers"])), answer)
    used = lexicon.words_in(answer, task["vocab"])
    missing = [] if verdict.ok else [srs.headword(word) for word in task["vocab"] if word not in used]
    return {"status": verdict.status, "message": verdict.message, "natural": verdict.answer, "wrong_words": missing}


def save(db: Database, level: str, task: dict, answer: str, result: dict) -> None:
    """Natija tarixga yoziladi, xato ishlatilgan so‘zlar esa Xatolar bankiga tushadi."""
    short = {key: task[key] for key in ("uz", "de", "answers")}
    db.add_attempt(KIND, level, task["uz"], SCORES[result["status"]], {"task": short, "answer": answer, "result": result})
    if task.get("graded"):
        return
    task["graded"] = True  # qayta tekshirish takrorlash jadvaliga ikkinchi marta ta’sir qilmasin
    for word in task["vocab"]:
        if srs.headword(word) in result["wrong_words"]:
            db.review_word(word["id"], 2, KIND, answer, "gapda")


# --- AI tuzgan gap --------------------------------------------------------------------------------
def known_words(level: str, lesson: int) -> list[str]:
    """Shu dargacha o‘tilgan so‘zlar: AI faqat shulardan gap tuzadi."""
    return [srs.headword(word) for name in content.levels_up_to(level) for one in course.lessons(name)
            if name != level or one.number <= lesson for word in one.words][-AI_WORDS:]


def untaught(uz: str, de: str, level: str, lesson: int, words: list[dict] = ()) -> list[str]:
    """Gapdagi hali o‘tilmagan narsalar. words: foydalanuvchining o‘z so‘zlari, ular darsda bo‘lmasa ham mumkin."""
    allowed = {token for word in words for pattern in lexicon.patterns(word) for token in pattern}
    known = lexicon.taught(level, lesson)
    found = [token for token in lexicon.unknown(de, level, lesson) if token not in allowed]
    return found + [match.group() for german, pattern in PRONOUNS if german not in known for match in pattern.finditer(uz)]
