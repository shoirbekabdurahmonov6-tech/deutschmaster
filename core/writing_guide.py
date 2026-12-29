"""“Qanday yoziladi” darslari: email va esse yozish qoidalari, qolipi, iboralari, namunasi va mashqlari.

Yangi dars: data_seed/writing/<daraja>/<email yoki essay>_<raqam>.md. Kod o‘zgarmaydi. Fayl tuzilishi (namuna: a1/email_1.md):

    # 1 | O‘zbekcha nomi | Deutscher Titel
    register: formell                       (formell | informell | neutral)
    words: 30                               yozma ishda so‘raladigan so‘zlar soni
    goal: Darsdan keyin nima qila olasiz    (bir nechta qator bo‘lishi mumkin)

    ## Qoidalar                             dars grammatikasidagi qatorlar (core/course.py)
    ## Qolip
    Anrede | nemischa, to‘ldiriladigan joyi “…” | o‘zbekcha | izoh (ixtiyoriy)
    ## Iboralar
    ### vazifasi                            keyin “= nemischa = o‘zbekcha” qatorlari
    ## Namuna
    > topshiriq matni        - yoritiladigan band        Anrede | nemischa | o‘zbekcha
    ## Mashq: <tur> | ko‘rsatma             darsdagi mashq qatorlari
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from core import config, content
from core.course import CourseError, Exercise, Parser
from core.exercises import PASS_SCORE
from core.items import Item, Step

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
KINDS = {"email": "Email", "essay": "Esse"}  # tur: ui/registry.py dagi sahifa id si ham shu
REGISTERS = ("formell", "informell", "neutral")
RULES, FRAME, PHRASES, SAMPLE, PRACTICE, WRITE = "rules", "frame", "phrases", "sample", "practice", "write"
GAP = "…"


@dataclass(frozen=True)
class Line:
    """Qolip yoki namunaning bitta bo‘lagi."""
    part: str  # Anrede, Einleitung, Gruß …
    de: str
    uz: str
    note: str = ""


@dataclass(frozen=True)
class Guide:
    kind: str
    level: str
    number: int
    title: str
    title_de: str
    register: str
    words: int
    goals: tuple[str, ...]
    rules: tuple[tuple, ...]
    frame: tuple[Line, ...]
    phrases: tuple[tuple, ...]
    task: str  # namunadagi topshiriq
    points: tuple[str, ...]
    sample: tuple[Line, ...]
    exercises: tuple[Exercise, ...]

    @property
    def items(self) -> list[Item]:
        return [item for exercise in self.exercises for item in exercise.items]

    @property
    def steps(self) -> list[Step]:
        return [Step(RULES, "Qoidalar", "book-open"), Step(FRAME, "Qolip", "layers"), Step(PHRASES, "Iboralar", "message-circle"),
                Step(SAMPLE, "Namuna", "file-text"), Step(PRACTICE, f"Mashq: {len(self.items)} ta savol", "puzzle"), Step(WRITE, "O‘zingiz yozing", "pencil-line")]

    @property
    def outline(self) -> str:
        """Matn maydoniga qo‘yiladigan bo‘sh qolip: o‘quvchi “…” o‘rnini to‘ldiradi."""
        return "\n".join(line.de for line in self.frame)

    def blocks(self, step: str) -> tuple[tuple, ...]:
        """Matnli bosqich dars grammatikasidagi bo‘laklar ko‘rinishida (Lesson.blocks): head, text, point, example, tip, warning, table."""
        if step in (RULES, PHRASES):
            return self.rules if step == RULES else self.phrases
        blocks: list[tuple] = [("text", self.task), *(("point", point) for point in self.points)] if step == SAMPLE else []
        previous = ""
        for line in self.frame if step == FRAME else self.sample:
            blocks += [("head", line.part)] if line.part != previous else []
            blocks += [("example", line.de, line.uz), *([("text", line.note)] if line.note else [])]
            previous = line.part
        return tuple(blocks)


# --- o‘qish -----------------------------------------------------------------------
@lru_cache(maxsize=None)
def guides(level: str, kind: str) -> tuple[Guide, ...]:
    """Darajadagi darslar tartib bilan. Xato fayl tashlab ketiladi va logga tushadi."""
    found = []
    for path in (config.SEED_DIR / "writing" / level.lower()).glob(f"{kind}_*.md"):
        try:
            found.append(parse(path.read_text(encoding="utf-8-sig"), kind, level, path.name))
        except CourseError as error:
            log.error("Yozish darsi o‘qilmadi: %s", error)
    return tuple(sorted(found, key=lambda one: one.number))


def guide(level: str, kind: str, number: int) -> Guide | None:
    return next((one for one in guides(level, kind) if one.number == number), None)


def parse(text: str, kind: str, level: str, name: str = "dars") -> Guide:
    return _Parser(text, level, name).guide(kind)


class _Parser(Parser):
    def guide(self, kind: str) -> Guide:
        head = re.fullmatch(r"# (\d+) \| (.+?) \| (.+)", self.head)
        if not head:
            raise self.fail("birinchi qator “# raqam | nomi | nemischa nomi” bo‘lsin")
        self.number = 0  # savollar kurs darsiga tegishli emas
        register, words = self.field("register"), self.field("words")
        if register not in REGISTERS or not words.isdigit():
            raise self.fail(f"“register:” shulardan biri bo‘lsin: {', '.join(REGISTERS)}, “words:” esa son")
        exercises = tuple(self.exercise(title, lines) for title, lines in self.sections if title.startswith("Mashq:"))
        if not exercises:
            raise self.fail("kamida bitta “## Mashq: tur | ko‘rsatma” kerak")
        rows = [line for _number, line in self.section("Namuna")[1]]
        guide = Guide(
            kind, self.level, int(head.group(1)), head.group(2), head.group(3), register, int(words), tuple(self.fields.get("goal", ())),
            tuple(self.blocks("Qoidalar")), self._lines("Qolip"), tuple(self.blocks("Iboralar")), "\n".join(line[2:] for line in rows if line.startswith("> ")),
            tuple(line[2:] for line in rows if line.startswith("- ")), self._lines("Namuna"), exercises)
        if not guide.task or not guide.points:
            raise self.fail("“Namuna” da “> ” topshiriq va “- ” bandlar bo‘lsin")
        return guide

    def _lines(self, title: str) -> tuple[Line, ...]:
        lines = []
        for self.line_number, line in self.section(title)[1]:
            if line.startswith(("> ", "- ")):
                continue
            parts = [part.strip() for part in line.split("|")]
            if len(parts) not in (3, 4) or not all(parts[:3]):
                raise self.fail("bo‘lak “nomi | nemischa | o‘zbekcha | izoh” ko‘rinishida bo‘lsin")
            lines.append(Line(*parts))
        if len(lines) < 3:
            raise self.fail(f"“{title}” da kamida 3 ta bo‘lak bo‘lsin")
        return tuple(lines)


# --- natijalar -----------------------------------------------------------------------
def place(one: Guide) -> tuple[str, int]:
    """lesson_steps jadvalidagi o‘rni: (“EMAIL A1”, dars raqami)."""
    return f"{one.kind.upper()} {one.level}", one.number


def done(db: Database, one: Guide) -> dict[str, int]:
    """{bajarilgan bosqich: natijasi}"""
    level, number = place(one)
    return db.lesson_steps(level).get(number, {})


def save(db: Database, one: Guide, step: str, score: int = 100) -> None:
    db.finish_step(*place(one), step, score)


def finished(db: Database, one: Guide) -> bool:
    """Dars o‘zlashtirildimi: mashqidan o‘tilgan. O‘zi yozishi ixtiyoriy, chunki uni faqat AI tekshira oladi."""
    return done(db, one).get(PRACTICE, 0) >= PASS_SCORE


def next_step(db: Database, one: Guide) -> str:
    """Davom ettiriladigan bosqich: birinchi bajarilmagani, mashqdan o‘tilmagan bo‘lsa, yana mashq."""
    steps = done(db, one)
    left = [step.id for step in one.steps if step.id not in steps or step.id == PRACTICE and steps[PRACTICE] < PASS_SCORE]
    return left[0] if left else RULES


def suggestion(db: Database, level: str, kind: str) -> Guide | None:
    """Shu darajadagi navbatdagi dars, hammasi o‘zlashtirilgan bo‘lsa None."""
    return next((one for one in guides(level, kind) if not finished(db, one)), None)


def for_task(task: dict, kind: str) -> Guide | None:
    """Topshiriqqa mos dars: qolipi shu uslubda va hajmi yaqin bo‘lgani."""
    found = guides(task["level"], kind)
    return next((one for one in found if one.number == task.get("guide")), None) or next(
        (one for one in found if one.register == task["register"]), found[0] if found else None)


def writing_task(db: Database, one: Guide) -> dict | None:
    """Dars oxirida yoziladigan tayyor topshiriq: uslubi darsniki bilan bir xil, iloji bo‘lsa hali ishlanmagani."""
    ready = content.ready_tasks(one.kind, one.level)
    same = [task for task in ready if task["register"] == one.register] or ready
    seen = db.seen_task_ids(one.kind)
    chosen = next((task for task in same if task["id"] not in seen), same[0] if same else None)
    return {**chosen, "guide": one.number, "words": one.words} if chosen else None
