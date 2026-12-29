"""Kutubxona: darajaga moslangan tayyor kitoblar, boblar bo‘yicha savollar va o‘qilgan joy.

Yangi kitob: data_seed/library/<daraja>/<raqam>_<nomi>.md fayl yozing, kod o‘zgarmaydi. Fayl qatorlari:
    # Die Katze | Mushuk                 nemischa | o‘zbekcha sarlavha
    lesson: 14                           shu darsdan keyin o‘qish mumkin (so‘z va grammatikasi o‘tilgan bo‘ladi)
    author: Aka-uka Grimmlar ertagi asosida
    about: Bir gapda nima haqida.
    icon: cat                            muqovadagi rasm: assets/icons dagi nom
    ## 1 | Der alte Esel                 bob
    Ein Mann hat einen Esel.             bitta xatboshi
    ? Savol = *a / b / c  # izoh         bob oxiridagi savollar (qoidasi items.py da)
    ## So‘zlar                           shu darsgacha o‘tilmagan so‘zlar (qoidasi glossary.py dagi read_words da)
Foydalanuvchining o‘z kitoblari core/ebooks.py va core/shelf.py da.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from core import config, content, course, glossary
from core.items import Item, read_question
from core.progress import Progress

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
KIND = "library"  # attempts jadvalidagi turi
WORDS_TITLE = "So‘zlar"
HEAD = ("lesson", "author", "about", "icon")


class BookError(ValueError):
    """Kitob faylidagi xato."""


@dataclass(frozen=True)
class Chapter:
    number: int
    title: str
    paragraphs: tuple[str, ...]
    questions: tuple[Item, ...] = ()

    @property
    def size(self) -> int:
        return sum(len(text.split()) for text in self.paragraphs)


@dataclass(frozen=True)
class Book:
    id: str  # "a1/2"
    level: str
    title: str
    title_uz: str
    lesson: int
    author: str
    about: str
    icon: str
    chapters: tuple[Chapter, ...]
    word_lines: tuple[str, ...]

    @property
    def size(self) -> int:
        return sum(chapter.size for chapter in self.chapters)

    @property
    def words(self) -> glossary.Glossary:
        return _word_list(self)

    def chapter(self, number: int) -> Chapter:
        return next(one for one in self.chapters if one.number == number)


@lru_cache(maxsize=None)
def _word_list(book: Book) -> glossary.Glossary:
    return glossary.Glossary(*glossary.read_words(book.word_lines, book.level))


@lru_cache(maxsize=None)
def books(level: str) -> tuple[Book, ...]:
    """Darajadagi kitoblar, osonidan boshlab. Xato fayl ilovani to‘xtatmaydi, data/xatolar.log ga yoziladi."""
    found = []
    for path in sorted((config.SEED_DIR / "library" / level.lower()).glob("*.md"), key=_number):
        try:
            found.append(parse(path.read_text(encoding="utf-8-sig"), level, _number(path)))
        except ValueError as error:
            log.error("Kitob o‘qilmadi: %s: %s", path.name, error)
    return tuple(found)


def _number(path: Path) -> int:
    return int(path.stem.split("_")[0])


def book(book_id: str) -> Book | None:
    level = book_id.partition("/")[0].upper()
    return next((one for one in books(level) if one.id == book_id), None) if level in content.LEVELS else None


def parse(text: str, level: str, number: int) -> Book:
    head: dict[str, str] = {}
    chapters: list[Chapter] = []
    words: list[str] = []
    rows: list[str] | None = None
    for line in filter(None, (line.strip() for line in text.splitlines())):
        if line.startswith("# "):
            head["title"], _, head["title_uz"] = (part.strip() for part in line[2:].partition("|"))
        elif line == f"## {WORDS_TITLE}":
            rows = words
        elif line.startswith("## "):
            place, _, title = (part.strip() for part in line[3:].partition("|"))
            if place != str(len(chapters) + 1) or not title:
                raise BookError(f"bob “## {len(chapters) + 1} | Sarlavha” ko‘rinishida bo‘lsin: {line}")
            rows = []
            chapters.append(Chapter(int(place), title, rows))  # qatorlar oxirida ajratiladi
        elif rows is None:
            key, _, value = (part.strip() for part in line.partition(":"))
            if key not in HEAD or not value:
                raise BookError(f"kitob boshida tushunarsiz qator: {line}")
            head[key] = value
        else:
            rows.append(line)
    missing = [key for key in ("title", "title_uz", *HEAD[:3]) if not head.get(key)]
    if missing or not chapters:
        raise BookError(f"yetishmaydi: {', '.join(missing) or 'boblar'}")
    if len(course.lessons(level)) < int(head["lesson"]):
        raise BookError(f"{level} kursida {head['lesson']}-dars yo‘q")
    return Book(f"{level.lower()}/{number}", level, head["title"], head["title_uz"], int(head["lesson"]), head["author"], head["about"],
                head.get("icon", "book-open"), tuple(_chapter(one, level) for one in chapters), tuple(words))


def _chapter(draft: Chapter, level: str) -> Chapter:
    paragraphs = tuple(line for line in draft.paragraphs if not line.startswith("? "))
    if not paragraphs:
        raise BookError(f"{draft.number}-bobda matn yo‘q")
    questions = tuple(read_question(line, level=level, title=f"{draft.number}-bob. Matnga qarab javob bering")
                      for line in draft.paragraphs if line.startswith("? "))
    return Chapter(draft.number, draft.title, paragraphs, questions)


# --- o‘qilgan joy -------------------------------------------------------------------------
def scores(db: Database) -> dict[str, dict[int, int]]:
    """{kitob: {bob: savollarning eng yaxshi natijasi}}"""
    found: dict[str, dict[int, int]] = {}
    for row in db.attempts(KIND, limit=2000):
        chapters = found.setdefault(row["payload"].get("book", ""), {})
        number = row["payload"].get("chapter", 0)
        chapters[number] = max(row["score"], chapters.get(number, 0))
    return found


def finish_chapter(db: Database, one: Book, chapter: Chapter, score: int, unit: str = "bob") -> None:
    """unit: PDF kitobda “sahifa”."""
    db.add_attempt(KIND, one.level, f"{one.title}, {chapter.number}-{unit}", score, {"book": one.id, "chapter": chapter.number})


def next_chapter(one: Book, read: dict[int, int]) -> Chapter | None:
    """Kitobning birinchi o‘qilmagan bobi. Hammasi o‘qilgan bo‘lsa None."""
    return next((chapter for chapter in one.chapters if chapter.number not in read), None)


def is_ready(one: Book, db: Database) -> bool:
    """Kitobning so‘z va grammatikasi o‘tilganmi. Oldingi darajalar kitoblari doim tayyor."""
    if one.level != db.level:
        return one.level in content.levels_up_to(db.level)
    progress = Progress(db, one.level)
    return sum(progress.finished(lesson) for lesson in progress.lessons if lesson.number <= one.lesson) == one.lesson


def suggestion(db: Database) -> tuple[Book, Chapter] | None:
    """Kunlik vazifa uchun: boshlangan kitobning davomi, bo‘lmasa darsi o‘tilgan birinchi kitob. Joriy darajada bo‘lmasa, oldingisidan."""
    read = scores(db)
    for level in reversed(content.levels_up_to(db.level)):
        ready = [(one, next_chapter(one, read.get(one.id, {}))) for one in books(level) if is_ready(one, db)]
        ready = sorted((pair for pair in ready if pair[1]), key=lambda pair: pair[0].id not in read)
        if ready:
            return ready[0]
    return None
