"""Mashqlar kitobi (PDF): kalit fayli, javoblarni tekshirish va natijalar. Kitob qog‘ozda yoki PDF da ishlanadi, ilova javobni kalit bilan solishtiradi.

Yangi kitob: data_seed/books/ ga uchta fayl qo‘ying, kod o‘zgarmaydi. 06 = kitobdagi oxirgi dars raqami:
    mashqlar_a1_06.pdf             rangli
    mashqlar_a1_06_oq-qora.pdf     rangsiz printer uchun
    mashqlar_a1_06.md              kalit:

    # A1 mashqlar kitobi, 1–6-darslar
    ## 2.2 | fill | “sein” fe’lini kerakli shaklda yozing | 5       kod | tur | ko‘rsatma | PDF dagi bet
    Ich ___ Student. = bin  # izoh                                   qatorlar kurs mashqlaridagi kabi, qabul qilinadigan boshqa javob “ / ” bilan
    Wir ___ jung. = bin / *sind / ist                                testda variantlar kitobdagi tartibda (a, b, c), to‘g‘risi yulduzchali
    der Name = ism / b                                               juftlashda oxirida to‘g‘ri harf

L6.1, L6.2 (Lesen) va H6.1, H6.2 (Hören) mashqlari oxirgi darsning uzun matnidan olinadi (core/longtext.py), kalitga yozilmaydi.
Rasmdan faqat yozilgani o‘qiladi (AIEngine.read_page), to‘g‘ri-noto‘g‘rini shu fayl hal qiladi: AI kalitni bilmaydi va xatoni tuzatib yubormaydi.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from core import config, course, exercises, lexicon, longtext
from core.items import GAP, KINDS, TRUE_FALSE, Item, with_options

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
KIND = "workbook"  # attempts jadvalidagi turi
GRAY = "_oq-qora"
LETTERS = "abcdefgh"
SIGNS = {"+": TRUE_FALSE[0], "-": TRUE_FALSE[1]}
OTHER_KINDS = {"questions": "Savollar", "gaps": "Bo‘sh joylar"}  # Lesen va Hören varaqlari


class KeyFileError(ValueError):
    """Kalit faylidagi xato."""


@dataclass(frozen=True)
class Task:
    """Kitobdagi bitta mashq. Savollari 1 dan raqamlanadi."""
    code: str
    kind: str
    title: str
    page: int  # rangli PDF dagi bet, noma’lum bo‘lsa 0
    items: tuple[Item, ...]

    @property
    def name(self) -> str:
        return {**KINDS, **OTHER_KINDS}[self.kind]

    @property
    def by_letter(self) -> bool:
        """Javobi harf yoki belgi: a, b, c yoki +, −."""
        return self.kind in ("choice", "match", "questions", "truefalse")

    @property
    def advice(self) -> str:
        """Javob maydonida nima yozilishi."""
        return ("+ yoki −" if self.kind == "truefalse" else "harf: a, b, c" if self.by_letter else "yozgan so‘zingiz" if self.kind in ("fill", "gaps") else
                "yozgan gapingiz")

    def question(self, number: int) -> str:
        """Savolning qisqa ko‘rinishi. Lesen bo‘sh joylarida gapning o‘zi."""
        return self.items[number - 1].prompt.replace(GAP, "……")


@dataclass(frozen=True)
class Mark:
    number: int
    given: str
    ok: bool
    right: str
    note: str


@dataclass(frozen=True, eq=False)
class Workbook:
    level: str
    first: int
    last: int
    title: str
    color: Path
    gray: Path
    tasks: tuple[Task, ...]

    @property
    def id(self) -> str:
        return f"{self.level.lower()}_{self.last:02}"

    @property
    def size(self) -> int:
        return sum(len(task.items) for task in self.tasks)

    def task(self, code: str) -> Task | None:
        """Kodi bo‘yicha. O‘quvchi yoki AI yozgan “2.3.”, “l6.1” ham topiladi."""
        wanted = re.sub(r"[^\w.]", "", code).strip(".").upper()
        return next((task for task in self.tasks if task.code == wanted), None)


# --- kalit --------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def shelf(level: str) -> tuple[Workbook, ...]:
    """Darajadagi mashqlar kitoblari. PDF lari to‘liq bo‘lmagani yoki kaliti xatosi ko‘rinmaydi, sababi data/xatolar.log da."""
    found = []
    for path in sorted((config.SEED_DIR / "books").glob(f"mashqlar_{level.lower()}_[0-9]*.md")):
        try:
            found.append(parse(path.read_text(encoding="utf-8-sig"), level, path))
        except ValueError as error:
            log.error("Mashqlar kitobi o‘qilmadi: %s: %s", path.name, error)
    return tuple(found)


def before(level: str, lesson: int) -> Workbook | None:
    """Shu darsdan keyingi oraliq imtihonga tayyorlaydigan kitob."""
    return next((one for one in shelf(level) if one.last == lesson), None)


def parse(text: str, level: str, path: Path) -> Workbook:
    last = int(path.stem.rpartition("_")[2])
    title, drafts = "", []
    for line in filter(None, map(str.strip, text.splitlines())):
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            drafts.append(([part.strip() for part in line[3:].split("|")], []))
        elif drafts:
            drafts[-1][1].append(line)
    span = re.search(r"(\d+)–(\d+)-darslar", title)
    if not span or int(span.group(2)) != last:
        raise KeyFileError(f"sarlavhada “1–{last}-darslar” bo‘lsin")
    color, gray = path.with_suffix(".pdf"), path.with_name(f"{path.stem}{GRAY}.pdf")
    if not color.exists() or not gray.exists():
        raise KeyFileError("rangli va oq-qora PDF yonida tursin")
    tasks = [_task(head, lines, level) for head, lines in drafts]
    for section, letter in ((longtext.LESEN, "L"), (longtext.HOEREN, "H")):
        for one in longtext.texts(section, level):
            if one.lesson == last:
                questions = tuple(item for part in one.sections for item in part.questions)
                tasks += [Task(f"{letter}{last}.1", "questions", f"{one.title}: savollar", 0, questions),
                          Task(f"{letter}{last}.2", "gaps", f"{one.title}: bo‘sh joylar", 0, one.gaps.gaps)]
    if len({task.code for task in tasks}) != len(tasks):
        raise KeyFileError("mashq kodlari takrorlangan")
    return Workbook(level, int(span.group(1)), last, title, color, gray, tuple(tasks))


def _task(head: list[str], lines: list[str], level: str) -> Task:
    if len(head) != 4 or head[1] not in KINDS or not re.fullmatch(r"\d+\.\d+", head[0]) or not head[3].isdigit() or not lines:
        raise KeyFileError(f"“## 2.3 | tur | ko‘rsatma | bet” va savollari kerak: {' | '.join(head)}")
    code, kind, title, page = head
    lesson = course.lesson(level, int(code.partition(".")[0]))
    if lesson is None:
        raise KeyFileError(f"{code}: {level} kursida bunday dars yo‘q")
    base = {"level": level, "lesson": lesson.number, "title": title}
    return Task(code, kind, title, int(page), tuple(_item(kind, line, base) for line in lines))


def _item(kind: str, line: str, base: dict) -> Item:
    body, _, note = line.partition(" # ")
    prompt, _, answer = (part.strip() for part in body.rpartition(" = "))
    if not prompt or not answer:
        raise KeyFileError(f"savol “savol = javob” ko‘rinishida bo‘lsin: {line}")
    base = {**base, "note": note.strip()}
    if kind == "choice":
        return with_options(kind, prompt, answer, **base)
    if kind == "truefalse":
        return Item(kind, prompt, (SIGNS[answer],), TRUE_FALSE, **base)
    if kind == "match":
        text, _, letter = (part.strip() for part in answer.rpartition(" / "))
        if letter not in LETTERS or not text:
            raise KeyFileError(f"juftlashda javob “matn / harf” bo‘lsin: {line}")
        return Item(kind, prompt, (letter,), **{**base, "hint": text})
    return Item(kind, prompt, tuple(part.strip() for part in answer.split(" / ")), **base)


# --- tekshirish ----------------------------------------------------------------------------
def right(task: Task, item: Item) -> str:
    """To‘g‘ri javobning kitobdagi ko‘rinishi."""
    if task.kind == "match":
        return f"{item.answers[0]}) {item.hint}"
    if task.kind in ("choice", "questions"):
        return f"{LETTERS[item.options.index(item.answers[0])]}) {item.answers[0]}"
    return next((sign for sign, name in SIGNS.items() if name == item.answers[0]), "") if task.kind == "truefalse" else item.answers[0]


def check(db: Database, task: Task, answers: dict[int, str]) -> list[Mark]:
    """answers: {savol raqami: yozilgani}. Yozilmagan savol xato hisoblanadi."""
    marks = []
    for number, item in enumerate(task.items, 1):
        given = answers.get(number, "").strip()
        ok, note = _judge(db, task, item, given)
        marks.append(Mark(number, given, ok, right(task, item), item.note if not note or ok else f"{note} {item.note}".strip()))
    return marks


def _judge(db: Database, task: Task, item: Item, given: str) -> tuple[bool, str]:
    if not given:
        return False, ""
    if task.kind == "truefalse":
        return SIGNS.get(re.sub("[–—−]", "-", given)[0], given) == item.answers[0], ""
    if task.by_letter:
        letter = given.strip("()., ").lower()
        if len(letter) == 1:
            return letter == right(task, item)[0], ""
        return exercises.tidy(given).lower() == exercises.tidy(item.hint if task.kind == "match" else item.answers[0]).lower(), ""
    if task.kind == "gaps":
        return lexicon.tokens(given) == lexicon.tokens(item.answers[0]), ""
    if _about_spelling(item):
        return exercises.tidy(given) in map(exercises.tidy, item.answers), "Bosh harflarga qarang."
    verdict = exercises.judge(db, item, given)
    return verdict.ok, verdict.message


def _about_spelling(item: Item) -> bool:
    """“Das ist ein buch.” kabi savol: faqat bosh harfi noto‘g‘ri, odatdagi tekshiruv esa bosh harfga qaramaydi."""
    return item.kind == "fix" and lexicon.tokens(item.prompt) == lexicon.tokens(item.answers[0])


def score_of(marks: list[Mark]) -> int:
    return round(100 * sum(mark.ok for mark in marks) / len(marks)) if marks else 0


# --- natijalar --------------------------------------------------------------------------------
def save(db: Database, book: Workbook, task: Task, marks: list[Mark]) -> None:
    """Xato qilingan savollar takrorlash ro‘yxatiga ham tushadi va “Kamchiliklarim” sahifasida ko‘rinadi."""
    _keep(db, book, task, marks)
    for mark, item in zip(marks, task.items):
        if repeatable(item) and mark.given:
            db.answer_item(book.level, item.key, mark.ok)


def _keep(db: Database, book: Workbook, task: Task, marks: list[Mark]) -> None:
    db.add_attempt(KIND, book.level, f"Mashqlar kitobi, {task.code}", score_of(marks),
                   {"book": book.id, "code": task.code, "answers": {str(mark.number): mark.given for mark in marks}})


def accept(db: Database, book: Workbook, task: Task, marks: list[Mark], number: int) -> None:
    """AI rad etilgan javobni to‘g‘ri dedi: natija qayta yoziladi, savol takrorlash ro‘yxatidan chiqadi."""
    exercises.accept(db, book.level, task.items[number - 1], marks[number - 1].given)
    _keep(db, book, task, marks)


def repeatable(item: Item) -> bool:
    """Savol ilovadagi mashq oynasida ham yakka so‘ralishi mumkinmi (core/questions.py)."""
    return bool(item.lesson) and item.kind in ("choice", "truefalse", "fill", "order", "translate", "fix") and not _about_spelling(item)


def scores(db: Database, book: Workbook) -> dict[str, int]:
    """{mashq kodi: oxirgi natija}"""
    found: dict[str, int] = {}
    for row in db.attempts(KIND, 1000):
        if row["payload"].get("book") == book.id:
            found.setdefault(row["payload"]["code"], row["score"])
    return found
