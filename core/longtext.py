"""Lesen va Hören bo‘limlarining uzun matnlari: qismlarga bo‘lingan 60–100 gapli matn, savollari va so‘zlari tushirib qoldirilgan ko‘rinishi.

Yangi matn: data_seed/lesen/<daraja>/<raqam>.md yoki data_seed/hoeren/<daraja>/<raqam>.md fayl yozing, kod o‘zgarmaydi. Fayl qatorlari:
    # Ein Tag in Samarkand | Samarqandda bir kun       nemischa | o‘zbekcha sarlavha
    lesson: 6                                          shu darsdan keyin ochiladi (so‘z va grammatikasi o‘tilgan bo‘ladi)
    about: Bir gapda nima haqida.
    ## Am Morgen | Ertalab                             qism
    > Um 6 Uhr [steht] Ali auf.                        abzas, bo‘sh joyga qo‘yiladigan so‘z kvadrat qavsda
    Anna (f): Guten [Morgen]!                          dialogda har replika alohida qator
    = Ali soat oltida turadi. …                        qismning tarjimasi
    ? Wann steht Ali auf? = Um 7 Uhr. / *Um 6 Uhr.     savollari (qoidasi items.py da)
    ## So‘zlar                                         shu darsgacha o‘tilmagan so‘zlar (qoidasi glossary.py dagi read_words da)
    + geht, Abend                                      ortiqcha so‘zlar, faylning oxirgi qatori

Mashqlar kitobidagi L6.1, L6.2, H6.1, H6.2 varaqlari ham shu fayldan olinadi (core/workbooks.py).
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from core import config, content, course, german, glossary
from core.cloze import WORD, Cloze, make_gaps
from core.items import Item, read_question, read_speech

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
LESEN, HOEREN = "lesen", "hoeren"
KINDS = {LESEN: "reading", HOEREN: "listening"}  # attempts jadvalidagi turlari
TITLES = {LESEN: "Lesen (o‘qish)", HOEREN: "Hören (eshitish)"}
GAPS = "gaps"  # oxirgi bosqich: bo‘sh joylar. Qolgan bosqichlar nomi qism raqami: “1”, “2”
LEAST = {"A1": 60, "A2": 70, "B1": 75, "B2": 95}  # matndagi gaplar soni kamida
WORDS_TITLE = "So‘zlar"
REPLY = re.compile(r"[.!?]“ – „")


class TextError(ValueError):
    """Matn faylidagi xato."""


@dataclass(frozen=True)
class Section:
    number: int
    title: str
    title_uz: str
    lines: tuple[dict, ...]  # {"speaker", "gender", "text"}, abzasda speaker bo‘sh
    uz: str
    questions: tuple[Item, ...]

    @property
    def text(self) -> str:
        return joined(self.lines)


@dataclass(frozen=True, eq=False)
class LongText:
    section: str  # LESEN yoki HOEREN
    level: str
    number: int
    lesson: int
    title: str
    title_uz: str
    about: str
    sections: tuple[Section, ...]
    gaps: Cloze
    word_lines: tuple[str, ...]

    @property
    def id(self) -> str:
        return f"{self.section}/{self.level.lower()}/{self.number}"

    @property
    def size(self) -> int:
        """Gaplar soni. Bitta xatboshidagi savol va javob (“… ?“ – „ …”) ikkita gap."""
        return sum(len(german.spans(line["text"])) + len(REPLY.findall(line["text"])) for one in self.sections for line in one.lines)

    @property
    def parts(self) -> tuple[str, ...]:
        return (*(str(one.number) for one in self.sections), GAPS)

    @property
    def words(self) -> glossary.Glossary:
        return _word_list(self)


def joined(lines: tuple[dict, ...]) -> str:
    """Ekrandagi ko‘rinishi: har abzas va replika alohida qatorda."""
    return "\n".join(f"{line['speaker']}: {line['text']}" if line["speaker"] else line["text"] for line in lines)


@lru_cache(maxsize=None)
def _word_list(one: LongText) -> glossary.Glossary:
    return glossary.Glossary(*glossary.read_words(one.word_lines, one.level))


# --- fayllar ------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def texts(section: str, level: str) -> tuple[LongText, ...]:
    """Darajadagi matnlar tartibi bilan. Xato fayl ilovani to‘xtatmaydi, data/xatolar.log ga yoziladi."""
    found = []
    for path in sorted((config.SEED_DIR / section / level.lower()).glob("*.md"), key=_number):
        try:
            found.append(parse(path.read_text(encoding="utf-8-sig"), section, level, _number(path)))
        except ValueError as error:
            log.error("Matn o‘qilmadi: %s/%s: %s", section, path.name, error)
    return tuple(found)


def _number(path: Path) -> int:
    return int(path.stem.split("_")[0])


def find(text_id: str) -> LongText | None:
    section, _, place = text_id.partition("/")
    level, _, number = place.partition("/")
    return next((one for one in texts(section, level.upper()) if str(one.number) == number), None) if section in KINDS else None


def parse(text: str, section: str, level: str, number: int) -> LongText:
    head: dict[str, str] = {}
    drafts: list[tuple[str, list[str]]] = []
    words: list[str] = []
    extra: tuple[str, ...] = ()
    rows: list[str] | None = None
    for line in filter(None, map(str.strip, text.splitlines())):
        if line.startswith("# "):
            head["title"], _, head["title_uz"] = (part.strip() for part in line[2:].partition("|"))
        elif line.startswith("+ "):
            extra = tuple(word.strip() for word in line[2:].split(",") if word.strip())
        elif line == f"## {WORDS_TITLE}":
            rows = words
        elif line.startswith("## "):
            rows = []
            drafts.append((line[3:], rows))
        elif rows is None:
            key, _, value = (part.strip() for part in line.partition(":"))
            head[key] = value
        else:
            rows.append(line)
    if missing := [key for key in ("title", "title_uz", "lesson", "about") if not head.get(key)]:
        raise TextError(f"yetishmaydi: {', '.join(missing)}")
    if not head["lesson"].isdigit() or not 0 < int(head["lesson"]) <= len(course.lessons(level)):
        raise TextError(f"{level} kursida {head['lesson']}-dars yo‘q")
    if not drafts:
        raise TextError("matnning qismlari yo‘q")
    marked, sections = [], []
    for place, (title, lines) in enumerate(drafts, 1):
        one = _section(place, title, lines, level)
        marked.append(joined(one.lines))
        sections.append(Section(one.number, one.title, one.title_uz, tuple({**line, "text": _whole(line["text"])} for line in one.lines), one.uz, one.questions))
    gaps = _gaps("\n\n".join(marked), extra, level, head["title"], "\n\n".join(one.uz for one in sections))
    return LongText(section, level, number, int(head["lesson"]), head["title"], head["title_uz"], head["about"], tuple(sections), gaps, tuple(words))


def _section(number: int, title: str, rows: list[str], level: str) -> Section:
    german_title, _, uzbek_title = (part.strip() for part in title.partition("|"))
    lines, questions = [], []
    uz = " ".join(row[2:].strip() for row in rows if row.startswith("= "))
    for row in rows:
        if row.startswith("> "):
            lines.append({"speaker": "", "gender": "female", "text": row[2:].strip()})
        elif row.startswith("? "):
            questions.append(read_question(row, level=level, title=german_title))
        elif not row.startswith("= "):
            lines.append(read_speech(row))
    if not lines or not questions or not uz or not uzbek_title:
        raise TextError(f"{number}-qismda sarlavha tarjimasi, matn, “= ” tarjima va “? ” savollar bo‘lsin")
    return Section(number, german_title, uzbek_title, tuple(lines), uz, tuple(questions))


def _whole(text: str) -> str:
    """Bo‘sh joylari to‘ldirilgan matn."""
    return WORD.sub(lambda match: match.group(1).partition("/")[0].strip(), text)


def _gaps(text: str, extra: tuple[str, ...], level: str, title: str, uz: str) -> Cloze:
    """Hamma qism bitta matn bo‘lib. lesson = 0: xatolari kursdagi takrorlash ro‘yxatiga tushmaydi, matn yaxlit qayta to‘ldiriladi."""
    parts, gaps = make_gaps(text, extra, level, 0)
    if not gaps or len(extra) < len(gaps):
        raise TextError(f"{len(gaps)} ta bo‘sh joy va {len(extra)} ta ortiqcha so‘z bor: ortiqchasi kamida bo‘sh joylarcha bo‘lsin")
    return Cloze(level, 0, title, parts, gaps, extra, uz)


# --- natijalar -----------------------------------------------------------------------------
def scores(db: Database, section: str, level: str) -> dict[int, dict[str, int]]:
    """{matn raqami: {bosqich: eng yaxshi natija}}"""
    return db.lesson_steps(_place(section, level))


def save(db: Database, one: LongText, part: str, score: int, answers: list | None = None) -> None:
    """part: LongText.parts dan biri."""
    db.finish_step(_place(one.section, one.level), one.number, part, score)
    name = "bo‘sh joylar" if part == GAPS else f"{part}-qism"
    db.add_attempt(KINDS[one.section], one.level, f"{one.title}, {name}", score, {"text": one.id, "part": part, "answers": answers or []})


def _place(section: str, level: str) -> str:
    return f"{section.upper()} {level}"  # lesson_steps jadvalida kurs darslaridan alohida “daraja” ostida turadi


def total(one: LongText, done: dict[str, int]) -> int | None:
    """Hamma bosqichi bajarilgan matnning o‘rtacha natijasi, aks holda None."""
    return round(sum(done[part] for part in one.parts) / len(one.parts)) if all(part in done for part in one.parts) else None


def next_part(one: LongText, done: dict[str, int]) -> str | None:
    return next((part for part in one.parts if part not in done), None)


def is_ready(one: LongText, db: Database) -> bool:
    """So‘z va grammatikasi o‘tilganmi. Oldingi darajalar matnlari doim ochiq."""
    if one.level != db.level:
        return one.level in content.levels_up_to(db.level)
    from core.progress import Progress  # progress savollar ro‘yxatini, u esa shu faylni o‘qiydi

    state = Progress(db, one.level)
    return sum(state.finished(lesson) for lesson in state.lessons if lesson.number <= one.lesson) == one.lesson


def suggestion(db: Database, section: str) -> tuple[LongText, str] | None:
    """Kunlik vazifa uchun: boshlangan matnning davomi, bo‘lmasa darsi o‘tilgan birinchisi. Joriy darajada bo‘lmasa, oldingisidan."""
    for level in reversed(content.levels_up_to(db.level)):
        done = scores(db, section, level)
        ready = [(one, part) for one in texts(section, level) if is_ready(one, db) and (part := next_part(one, done.get(one.number, {})))]
        if ready:
            return min(ready, key=lambda pair: (pair[0].number not in done, pair[0].number))
    return None
