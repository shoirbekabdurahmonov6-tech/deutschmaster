"""Kursda ketma-ketlik: qaysi dars ochiq, keyingi qadam qaysi. Barcha bo‘limlar joriy darsni shu yerdan biladi.

Daraja oshishining uch sharti: matnni to‘ldirmaguncha dars sinovi, sinovdan o‘tmaguncha keyingi dars, oraliq imtihondan o‘tmaguncha
undan keyingi dars ochilmaydi.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from core import checkpoint, cloze, content, course, exercises, questions
from core.checkpoint import Checkpoint
from core.course import Lesson
from core.items import KINDS, Item

if TYPE_CHECKING:
    from core.database import Database

VIDEO, CLOZE, TEST = "video", "cloze", "test"


@dataclass(frozen=True)
class Step:
    id: str
    title: str
    icon: str


def steps(lesson: Lesson) -> list[Step]:
    """Darsning qadamlari: video (yo‘q bo‘lsa, maqsadlar bilan kirish), grammatika, so‘zlar, 5 ta mashq, matn, eshitish, suhbat va sinov."""
    text = cloze.of(lesson.level, lesson.number)
    return [
        Step(VIDEO, "Video dars", "square-play") if lesson.video else Step(VIDEO, "Kirish", "target"),
        Step("grammar", f"Grammatika: {lesson.grammar}", "book-open"),
        Step("words", f"Yangi so‘zlar: {len(lesson.words)} ta", "layers"),
        *(Step(f"ex{number}", f"{number}-mashq: {KINDS[exercise.kind]}", "puzzle") for number, exercise in enumerate(lesson.exercises, 1)),
        *([Step(CLOZE, "Matnni to‘ldirish", "file-text")] if text else []),
        Step("listening", f"Eshitish: {lesson.listening.title}", "headphones"),
        Step("talk", "Ustoz bilan suhbat", "mic"),
        Step(TEST, f"Sinov: {exercises.TEST_SIZE} ta savol", "trophy"),
    ]


class Progress:
    """Bitta darajadagi natijalar surati. Yangilash kerak bo‘lsa, qaytadan yarating."""

    def __init__(self, db: Database, level: str) -> None:
        self.level = level
        self.lessons = course.lessons(level)
        self.checkpoints = checkpoint.of_level(level)
        self.done = db.lesson_steps(level)
        self._watched = db.watched_urls()

    def finished(self, lesson: Lesson) -> bool:
        return self.done.get(lesson.number, {}).get(TEST, 0) >= exercises.PASS_SCORE

    def is_open(self, lesson: Lesson) -> bool:
        """Birinchi dars doim ochiq, keyingisi oldingi darsning sinovi va oradagi oraliq imtihondan o‘tilganda ochiladi. Boshlangani ochiq qoladi.

        Faqat videosi ko‘rilgan dars boshlangan sanalmaydi: videolarni kursdan oldinlab ham ko‘rish mumkin.
        """
        position = self.lessons.index(lesson)
        if position == 0 or self.done.get(lesson.number, {}).keys() - {VIDEO}:
            return True
        before = self.lessons[position - 1]
        exam = self.checkpoint_after(before)
        return self.finished(before) and (exam is None or self.passed(exam))

    def checkpoint_after(self, lesson: Lesson) -> Checkpoint | None:
        """Shu darsdan keyin topshiriladigan oraliq imtihon."""
        return next((one for one in self.checkpoints if one.number == lesson.number), None)

    def passed(self, one: Checkpoint) -> bool:
        return self.score(one) >= exercises.PASS_SCORE

    def score(self, one: Checkpoint) -> int:
        """Oraliq imtihonning eng yaxshi natijasi."""
        return self.done.get(one.number, {}).get(checkpoint.STEP, 0)

    def is_ready(self, one: Checkpoint) -> bool:
        """Imtihondagi hamma dars o‘tilganmi."""
        return all(self.finished(lesson) for lesson in self.lessons if lesson.number <= one.number)

    @property
    def checkpoint(self) -> Checkpoint | None:
        """Topshirish vaqti kelgan oraliq imtihon: darslari tugagan, o‘zi hali o‘tilmagan."""
        return next((one for one in self.checkpoints if self.is_ready(one) and not self.passed(one)), None)

    def opened_by(self, one: Checkpoint) -> Lesson | None:
        """Shu oraliq imtihon ochadigan dars. Imtihonlar qo‘shilishidan oldin boshlangan dars yopilmaydi, unda None."""
        lesson = course.lesson(self.level, one.number + 1)
        return lesson if lesson and not self.is_open(lesson) else None

    def promise(self, one: Checkpoint) -> str:
        """Oraliq imtihondan o‘tilsa nima bo‘lishi, bitta gapda. Hech narsa ochilmasa, bo‘sh."""
        if self.opened_by(one):
            return "Keyingi dars shundan keyin ochiladi."
        return f"Shu bilan {self.level} kursi tugaydi." if one.number == self.lessons[-1].number else ""

    @property
    def current(self) -> Lesson | None:
        """Navbatdagi dars. Hammasi tugagan bo‘lsa, oxirgisi."""
        return next((lesson for lesson in self.lessons if not self.finished(lesson)), self.lessons[-1] if self.lessons else None)

    @property
    def finished_count(self) -> int:
        return sum(self.finished(lesson) for lesson in self.lessons)

    @property
    def complete(self) -> bool:
        return bool(self.lessons) and self.finished_count == len(self.lessons) and all(map(self.passed, self.checkpoints))

    def step_done(self, lesson: Lesson, step_id: str) -> bool:
        if step_id == VIDEO and lesson.video_url in self._watched:  # videolar bo‘limida oldinroq ko‘rilgan
            return True
        score = self.done.get(lesson.number, {}).get(step_id)
        return score is not None and (step_id not in (CLOZE, TEST) or score >= exercises.PASS_SCORE)

    def test_open(self, lesson: Lesson) -> bool:
        """Sinov matn to‘ldirilgandan keyin ochiladi. O‘tilgan darsning sinovi doim ochiq."""
        return self.finished(lesson) or cloze.of(lesson.level, lesson.number) is None or self.step_done(lesson, CLOZE)

    def next_step(self, lesson: Lesson) -> Step:
        plan = steps(lesson)
        return next((step for step in plan if not self.step_done(lesson, step.id)), plan[-1])

    def share(self, lesson: Lesson) -> float:
        plan = steps(lesson)
        return 1.0 if self.finished(lesson) else sum(self.step_done(lesson, step.id) for step in plan) / len(plan)

    def stars(self, lesson: Lesson) -> int:
        return exercises.stars(self.done.get(lesson.number, {}).get(TEST, 0))


def grammar_known(db: Database, level: str) -> list[str]:
    """O‘tilgan va joriy darslar grammatikasi: ustoz shundan tashqariga chiqmaydi. Oldingi darajalar bitta yozuv bo‘lib kiradi."""
    progress = Progress(db, level)
    return [*(f"everything from {name}" for name in content.levels_up_to(level)[:-1]),
            *(lesson.grammar for lesson in progress.lessons if progress.finished(lesson) or lesson is progress.current)]


def weak_items(db: Database, due_only: bool = True) -> list[Item]:
    """Xato qilingan va takrorlash vaqti kelgan savollar: joriy va oldingi darajalardan."""
    return [questions.by_key(level, key) for level in content.levels_up_to(db.level) for key in db.weak_items(level, due_only)]
