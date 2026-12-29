"""Kurs darslari: data_seed/course/<daraja>/<raqam>_<nom>.md fayllarini o‘qish.

Fayl tuzilishi (namuna: data_seed/course/a1/01_*.md):

    # 5 | O‘zbekcha nomi | Deutscher Titel
    video: YouTube id      stage: A1.1      topic: KH      grammar: Präsens        (video hali yo‘q bo‘lsa: KUTILMOQDA_)
    goal: Darsdan keyin nima qila olasiz (bir nechta qator bo‘lishi mumkin)

    ## Grammatika
    Oddiy matn, **qalin**, __qo‘shimcha__ (rangli). ### sarlavha, - ro‘yxat, | jadval | qatori |
    = Deutscher Satz. = O‘zbekcha tarjima     misol
    > maslahat      ! ko‘p uchraydigan xato

    ## So‘zlar
    pos|artikl|so‘z|ko‘plik yoki shakllar|o‘zbekcha|misol_de|misol_uz

    ## Mashq: <tur> | ko‘rsatma [| toifa / toifa]
    topshiriq = javob  # izoh        (turlar: KINDS)

    ## Eshitish | sarlavha | kirish gapi
    Anna (f): gap
    ? savol = *to‘g‘ri / xato / xato

    ## Suhbat
    ustoz bilan gaplashish mavzusi
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from functools import lru_cache

from core import config, content, importer
from core.items import GAP, KINDS, TRUE_FALSE, Item, read_question, read_speech, with_options

log = logging.getLogger(__name__)
ITEMS_PER_EXERCISE = 4
EXERCISES_PER_LESSON = 5
NO_VIDEO = "KUTILMOQDA_"


class CourseError(ValueError):
    """Dars faylidagi xato: qaysi fayl va qaysi qator ekani bilan."""


@dataclass(frozen=True)
class Exercise:
    kind: str
    title: str
    items: tuple[Item, ...]


@dataclass(frozen=True)
class Listening:
    title: str
    intro: str
    lines: tuple[dict, ...]  # {"speaker", "gender", "text"}
    questions: tuple[Item, ...]


@dataclass(frozen=True)
class Lesson:
    level: str
    number: int
    title: str
    title_de: str
    video: str  # bo‘sh: darsga hali video biriktirilmagan
    stage: str
    topic: str
    grammar: str
    goals: tuple[str, ...]
    blocks: tuple[tuple, ...]
    words: tuple[dict, ...]
    exercises: tuple[Exercise, ...]
    listening: Listening
    talk: str

    @property
    def video_url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video}" if self.video else ""

    @property
    def items(self) -> list[Item]:
        return [item for exercise in self.exercises for item in exercise.items]

    @property
    def dialogue(self) -> dict:
        """Dars dialogi eshitish arenasidagi topshiriqlar bilan bir xil ko‘rinishda (ui/dialog_view.py)."""
        questions = [{"question": item.prompt, "options": list(item.options), "correct": item.options.index(item.answers[0]), "why": item.note}
                     for item in self.listening.questions]
        return {"id": f"kurs-{self.level}-{self.number}", "level": self.level, "group": self.topic, "title": self.listening.title,
                "intro": self.listening.intro, "lines": list(self.listening.lines), "questions": questions}


# --- o‘qish -----------------------------------------------------------------------
@lru_cache(maxsize=None)
def lessons(level: str) -> tuple[Lesson, ...]:
    """Darajadagi darslar tartib bilan. Buzuq fayl kursni to‘xtatmaydi: logga yoziladi va tashlab ketiladi."""
    found = []
    for path in sorted((config.SEED_DIR / "course" / level.lower()).glob("*.md")):
        try:
            found.append(parse(path.read_text(encoding="utf-8-sig"), level, path.name))
        except CourseError as error:
            log.error("Dars fayli o‘qilmadi: %s", error)
    return tuple(sorted(found, key=lambda lesson: lesson.number))


def lesson(level: str, number: int) -> Lesson | None:
    return next((item for item in lessons(level) if item.number == number), None)


def read_word(line: str, level: str, topic: str) -> dict:
    """pos|artikl|so‘z|ko‘plik yoki shakllar|o‘zbekcha|misol_de|misol_uz"""
    parts = [part.strip() for part in line.split("|")]
    if len(parts) != 7:
        raise ValueError(f"so‘z qatorida 7 ta ustun bo‘lsin, bu yerda {len(parts)}")
    pos, article, lemma, extra, uz, example_de, example_uz = parts
    plural, forms = (extra, "") if pos == "n" else ("", extra)
    return importer.check_word({"level": level, "topic": topic, "pos": pos, "article": article, "lemma": lemma, "plural": plural, "forms": forms,
                                "uz": uz, "example_de": example_de, "example_uz": example_uz})


def parse(text: str, level: str, name: str = "dars") -> Lesson:
    return Parser(text, level, name).lesson()


class Parser:
    """“## ” bo‘limli dars fayli. Yozish darslari ham shu bilan o‘qiladi (core/writing_guide.py)."""

    def __init__(self, text: str, level: str, name: str) -> None:
        self.level, self.name = level, name
        self.line_number = 0
        self.fields: dict[str, list[str]] = {}
        self.sections: list[tuple[str, list[tuple[int, str]]]] = []
        for number, raw in enumerate(text.splitlines(), 1):
            line = raw.rstrip()
            if number == 1:
                self.head = line
            elif line.startswith("## "):
                self.sections.append((line[3:].strip(), []))
            elif self.sections:
                self.sections[-1][1].append((number, line))
            elif line:
                key, _, value = line.partition(":")
                self.fields.setdefault(key.strip(), []).append(value.strip())

    def fail(self, message: str) -> CourseError:
        return CourseError(f"{self.name}, {self.line_number}-qator: {message}")

    def section(self, title: str) -> tuple[list[str], list[tuple[int, str]]]:
        for head, lines in self.sections:
            parts = [part.strip() for part in head.split("|")]
            if parts[0] == title:
                return parts, [(number, line) for number, line in lines if line]
        raise self.fail(f"“{title}” bo‘limi yo‘q")

    def field(self, name: str) -> str:
        if not self.fields.get(name):
            raise self.fail(f"“{name}:” yozilmagan")
        return self.fields[name][0]

    def lesson(self) -> Lesson:
        head = re.fullmatch(r"# (\d+) \| (.+?) \| (.+)", self.head)
        if not head:
            raise self.fail("birinchi qator “# raqam | nomi | nemischa nomi” bo‘lsin")
        self.number = int(head.group(1))
        topic = self.field("topic")
        if topic not in content.TOPICS:
            raise self.fail(f"mavzu noma’lum: {topic}")
        if not re.fullmatch(r"[\w-]{11}", self.field("video")):
            raise self.fail("video id 11 ta belgidan iborat bo‘lsin")
        exercises = tuple(self.exercise(head_, lines) for head_, lines in self.sections if head_.startswith("Mashq:"))
        kinds = [exercise.kind for exercise in exercises]
        if len(exercises) != EXERCISES_PER_LESSON or len(set(kinds)) != len(kinds):
            raise self.fail(f"{EXERCISES_PER_LESSON} ta turli mashq kerak, bu yerda: {', '.join(kinds)}")
        video = self.field("video").replace(NO_VIDEO, "")
        return Lesson(
            self.level, self.number, head.group(2), head.group(3), video, self.field("stage"), topic, self.field("grammar"),
            tuple(self.fields.get("goal", ())), tuple(self.blocks("Grammatika")), tuple(self._words(topic)), exercises, self._listening(), self._talk())

    # --- grammatika ---------------------------------------------------------------
    def blocks(self, title: str) -> list[tuple]:
        blocks: list[tuple] = []
        for self.line_number, line in self.section(title)[1]:
            if line.startswith("### "):
                blocks.append(("head", line[4:]))
            elif line.startswith("= "):
                german, _, uzbek = line[2:].partition(" = ")
                if not uzbek:
                    raise self.fail("misol “= nemischa = o‘zbekcha” ko‘rinishida bo‘lsin")
                blocks.append(("example", german.strip(), uzbek.strip()))
            elif line.startswith("> "):
                blocks.append(("tip", line[2:]))
            elif line.startswith("! "):
                blocks.append(("warning", line[2:]))
            elif line.startswith("- "):
                blocks.append(("point", line[2:]))
            elif line.startswith("|"):
                row = tuple(cell.strip() for cell in line.strip("|").split("|"))
                if blocks and blocks[-1][0] == "table":
                    if len(row) != len(blocks[-1][1][0]):
                        raise self.fail("jadval qatorlarida ustunlar soni har xil")
                    blocks[-1][1].append(row)
                else:
                    blocks.append(("table", [row]))
            else:
                blocks.append(("text", line))
        return blocks

    def _words(self, topic: str) -> list[dict]:
        words = []
        for self.line_number, line in self.section("So‘zlar")[1]:
            words.append({**self._checked(read_word, line, self.level, topic), "lesson": self.number})
        return words

    # --- mashqlar ---------------------------------------------------------------------
    def exercise(self, head: str, lines: list[tuple[int, str]]) -> Exercise:
        parts = [part.strip() for part in head.removeprefix("Mashq:").split("|")]
        kind, title = parts[0], parts[1] if len(parts) > 1 else ""
        self.line_number = lines[0][0] if lines else self.line_number
        if kind not in KINDS or not title:
            raise self.fail(f"mashq turi yoki ko‘rsatmasi yo‘q: {head}")
        groups = tuple(part.strip() for part in parts[2].split(" / ")) if len(parts) > 2 else ()
        items = []
        for self.line_number, line in lines:
            if line:
                items.append(self._item(kind, title, line, groups))
        if len(items) != ITEMS_PER_EXERCISE:
            raise self.fail(f"mashqda {ITEMS_PER_EXERCISE} ta topshiriq bo‘lsin, bu yerda {len(items)}")
        return Exercise(kind, title, tuple(items))

    def _item(self, kind: str, title: str, line: str, groups: tuple[str, ...]) -> Item:
        body, _, note = line.partition(" # ")
        split = body.rpartition if kind == "truefalse" else body.partition  # “21 = einundzwanzig = +”
        prompt, _, answer = (part.strip() for part in split(" = "))
        if not prompt or not answer:
            raise self.fail("topshiriq “savol = javob” ko‘rinishida bo‘lsin")
        base = {"kind": kind, "note": note.strip(), "level": self.level, "lesson": self.number, "title": title}
        parts = tuple(part.strip() for part in answer.split(" / "))
        if kind in ("choice", "reply"):
            return self._checked(with_options, prompt=prompt, answer=answer, **base)
        if kind == "truefalse":
            if answer not in ("+", "-"):
                raise self.fail("javob “+” yoki “-” bo‘lsin")
            return Item(prompt=prompt, answers=(TRUE_FALSE[answer == "-"],), options=TRUE_FALSE, **base)
        if kind == "sort":
            if answer not in groups:
                raise self.fail(f"“{answer}” toifalar orasida yo‘q: {groups}")
            return Item(prompt=prompt, answers=(answer,), options=groups, **base)
        if kind == "fill" and GAP not in prompt:
            raise self.fail("bo‘sh joy “___” belgisi yo‘q")
        if kind == "match":
            return Item(prompt=prompt, answers=(answer,), **base)
        if kind == "dictation":
            return Item(prompt=prompt, answers=(prompt,), hint=answer, **base)
        return Item(prompt=prompt, answers=parts, **base)

    def _checked(self, read, *args, **values):
        """O‘qish xatosiga fayl nomi va qator raqamini qo‘shadi."""
        try:
            return read(*args, **values)
        except ValueError as error:
            raise self.fail(str(error)) from error

    # --- eshitish va suhbat ---------------------------------------------------------------
    def _listening(self) -> Listening:
        parts, lines = self.section("Eshitish")
        if len(parts) != 3:
            raise self.fail("“## Eshitish | sarlavha | kirish” ko‘rinishida bo‘lsin")
        spoken, questions = [], []
        for self.line_number, line in lines:
            if line.startswith("? "):
                questions.append(self._checked(read_question, line, lesson=self.number, title="Savol"))
            else:
                spoken.append(self._checked(read_speech, line))
        if len(spoken) < 4 or len(questions) < 3:
            raise self.fail("kamida 4 qator dialog va 3 ta savol kerak")
        return Listening(parts[1], parts[2], tuple(spoken), tuple(questions))

    def _talk(self) -> str:
        return " ".join(line for _number, line in self.section("Suhbat")[1])


def seed_words() -> list[dict]:
    """Barcha darslardagi so‘zlar. Bir so‘z ikki darsda bo‘lsa, birinchisiga tegishli."""
    unique: dict[tuple, dict] = {}
    for level in content.LEVELS:
        for one in lessons(level):
            for word in one.words:
                unique.setdefault((word["pos"], word["article"], word["lemma"]), word)
    return list(unique.values())

