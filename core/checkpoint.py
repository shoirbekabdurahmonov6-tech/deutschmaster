"""Oraliq imtihon: bir nechta (odatda 6 ta) darsdan keyin topshiriladi. O‘tilmaguncha keyingi dars ochilmaydi (core/progress.py).

Fayl: data_seed/checkpoint/<daraja>/<oxirgi dars raqami>.md, shuning uchun qaysi darslardan keyin kelishini fayl nomi belgilaydi:

    ## grammatik
    ? Ich … müde. = *bin / bist / ist  # 2 | izoh      izoh boshida savol qaysi darsdan ekani turadi
    ## lesen
    > Lieber Timur, …                                  o‘qiladigan matn, keyin savollari
    ? Wer schreibt? = *Anna. / Timur. / Rustam.  # izoh
    ## hoeren
    Anna (f): Hallo!                                   dialog, keyin savollari
    ## schreiben
    > vaziyat    - yoritiladigan band    = namunaviy javob

So‘z savollari va to‘ldiriladigan matn shu darslarning o‘zidan olinadi: har urinish boshqacha chiqadi.
"""
from __future__ import annotations

import logging
import random
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import TYPE_CHECKING

from core import cloze, config, course, exam, exam_formats, exercises
from core.cloze import Cloze
from core.course import Lesson
from core.items import GAP, Item, read_question, read_speech

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
KIND = STEP = "checkpoint"  # attempts jadvalidagi turi va oxirgi dars yonida saqlanadigan qadami
SECTIONS = ("grammatik", "lesen", "hoeren", "schreiben")
LETTER_POINTS = 5  # yozma ish shuncha savolga teng
WEAK = (2, 0.5)  # mavzuda shuncha xato yoki xatolarning shuncha ulushi bo‘lsa, u takrorlashga qaytariladi
Results = list[tuple[Item, bool]]


@dataclass(frozen=True)
class Checkpoint:
    level: str
    first: int  # birinchi va oxirgi darsi
    number: int
    grammar: tuple[Item, ...]
    reading: tuple[Item, ...]
    listening: tuple[Item, ...]
    letter: exam.Part

    @property
    def title(self) -> str:
        return f"Oraliq imtihon: {self.first}–{self.number}-darslar"

    @property
    def lessons(self) -> list[Lesson]:
        return [one for one in course.lessons(self.level) if self.first <= one.number <= self.number]


@dataclass(frozen=True)
class Paper:
    """Bitta urinish: avval so‘z va grammatika, keyin matnni to‘ldirish, o‘qish bilan eshitish, oxirida yozma ish (Checkpoint.letter)."""
    questions: list[Item]
    text: Cloze | None
    tasks: list[Item]


@lru_cache(maxsize=None)
def of_level(level: str) -> tuple[Checkpoint, ...]:
    """Darajadagi oraliq imtihonlar, tartib bilan. Xato fayl ilovani to‘xtatmaydi: logga yoziladi va bu joyda imtihon bo‘lmaydi."""
    found: list[Checkpoint] = []
    for path in sorted((config.SEED_DIR / "checkpoint" / level.lower()).glob("*.md"), key=lambda path: int(path.stem)):
        try:
            found.append(parse(path.read_text(encoding="utf-8-sig"), level, found[-1].number + 1 if found else 1, int(path.stem)))
        except ValueError as error:
            log.error("Oraliq imtihon o‘qilmadi: %s: %s", path.name, error)
    return tuple(found)


def of_number(level: str, number: int) -> Checkpoint | None:
    return next((one for one in of_level(level) if one.number == number), None)


def parse(text: str, level: str, first: int, number: int) -> Checkpoint:
    blocks = {block[0]: block[1:] for block in cloze.split(text)}
    if tuple(blocks) != SECTIONS:
        raise ValueError(f"bo‘limlar tartibi shunday bo‘lsin: {', '.join(SECTIONS)}")
    grammar = tuple(_grammar(line, level) for line in blocks["grammatik"])
    if {item.lesson for item in grammar} - set(range(first, number + 1)):
        raise ValueError(f"grammatika savollari {first}–{number}-darslardan bo‘lsin")
    passage = "\n".join(line[2:] for line in blocks["lesen"] if line.startswith("> "))
    speech = tuple(read_speech(line) for line in blocks["hoeren"] if not line.startswith("? "))
    reading = _tasks(blocks["lesen"], level, title="Matnni o‘qing va javobni toping", text=passage)
    listening = _tasks(blocks["hoeren"], level, title="Tinglang va javobni toping", say=speech)
    if not passage or not speech or not reading or not listening:
        raise ValueError("o‘qish va eshitish bo‘limlarida matn va savollar bo‘lsin")
    return Checkpoint(level, first, number, grammar, reading, listening, exam.read_letter(exam.Part("schreiben", 1), blocks["schreiben"], LETTER))


LETTER = exam_formats.Teil("letter", "Yozish", "")


def _grammar(line: str, level: str) -> Item:
    item = read_question(line, level=level, title="Mos javobni tanlang")
    number, _, note = (part.strip() for part in item.note.partition("|"))
    if not number.isdigit() or not note:
        raise ValueError(f"izoh “# dars raqami | izoh” ko‘rinishida bo‘lsin: {line}")
    return replace(item, prompt=item.prompt.replace("…", GAP), lesson=int(number), note=note)


def _tasks(lines: list[str], level: str, **base) -> tuple[Item, ...]:
    return tuple(read_question(line, level=level, **base) for line in lines if line.startswith("? "))


# --- topshirish ----------------------------------------------------------------------------
def paper(one: Checkpoint, seed: int | None = None) -> Paper:
    """Har darsdan bittadan so‘z, grammatika savollari va darslardan birining matni."""
    mixer = random.Random(seed)
    words = [word for lesson in one.lessons for word in lesson.words]
    vocabulary = [replace(item, lesson=lesson.number, level=one.level) for lesson in one.lessons
                  for item in exercises.word_items(list(lesson.words), 1, mixer, words)]
    questions = [*vocabulary, *one.grammar]
    mixer.shuffle(questions)
    texts = [text for text in (cloze.of(one.level, lesson.number) for lesson in one.lessons) if text]
    return Paper(questions, mixer.choice(texts) if texts else None, [*one.reading, *one.listening])


def score(results: Results, letter: float | None = None) -> int:
    """letter: yozma ishning bajarilgan ulushi (0 dan 1 gacha). None: AI yo‘qligi uchun baholanmadi va hisobga kirmaydi."""
    right, most = sum(ok for _item, ok in results), len(results)
    if letter is not None:
        right, most = right + letter * LETTER_POINTS, most + LETTER_POINTS
    return exam.percent(right, most) if most else 0


def weak_lessons(results: Results) -> list[int]:
    """Qayta ko‘rish kerak bo‘lgan mavzular: savollarining ko‘pida xato qilingan darslar."""
    asked: dict[int, list[bool]] = {}
    for item, ok in results:
        if item.lesson:
            asked.setdefault(item.lesson, []).append(ok)
    return sorted(number for number, marks in asked.items() if marks.count(False) >= WEAK[0] or marks.count(False) >= WEAK[1] * len(marks))


def finish(db: Database, one: Checkpoint, points: int, results: Results) -> list[int]:
    """Natijani yozadi. Zaif mavzular bugungi takrorga qaytadi. Qaytaradi: shu mavzularning dars raqamlari."""
    weak = weak_lessons(results)
    db.finish_step(one.level, one.number, STEP, points)
    db.add_attempt(KIND, one.level, one.title, points, {"number": one.number, "weak": weak})
    for number in weak:
        db.recall_topic(one.level, number)
    return weak
