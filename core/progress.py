"""Kursda ketma-ketlik: qaysi dars ochiq, keyingi qadam qaysi. Barcha bo‘limlar joriy darsni shu yerdan biladi.

Hamma dars bitta tartibda o‘tiladi, tartibi steps() da:

    Eslash     oldingi darslardan savollar: qoida qayta o‘qilmaydi, xotiradan topiladi
    Ko‘rish    yangi so‘zlar, keyin qoida tanish so‘zli matnda ko‘rinadi va o‘quvchi uni o‘zi topadi
    Qoida      video va grammatika
    Mashq      5 ta mashq, eski qoidalar bilan aralash mashq, matnni to‘ldirish, eshitish
    O‘zim      gap tuzish, keyin o‘z hayoti haqida gapirish yoki yozish
    Sinov      dars sinovi

Bosqich oldingilarining minimal talabi (Step.need) bajarilganda ochiladi. Sinovdan o‘tmaguncha keyingi dars, oraliq imtihondan o‘tmaguncha undan
keyingi dars ochilmaydi. O‘tilgan dars va bajarilgan bosqich hech qachon qayta yopilmaydi.
"""
from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

from core import checkpoint, cloze, content, course, discovery, exercises, questions, sentence_bank
from core.checkpoint import Checkpoint
from core.course import Lesson
from core.items import KINDS, Item, Step

if TYPE_CHECKING:
    from core.database import Database

RECALL, WORDS, SEE, VIDEO, GRAMMAR, MIXED, CLOZE, LISTENING, SENTENCES, TALK, TEST = (
    "recall", "words", "see", "video", "grammar", "mixed", "cloze", "listening", "sentences", "talk", "test")
GROUPS = ("Eslash", "Ko‘rish", "Qoida", "Mashq", "O‘zim", "Sinov")
EXERCISE_NEED, LIGHT_NEED = 50, 60  # to‘rtta savolning yarmi, uchta savolning ikkitasi


def before(lesson: Lesson) -> Lesson | None:
    """Oldingi dars: darajaning birinchi darsidan oldin pastdagi darajaning oxirgisi turadi."""
    if lesson.number > 1:
        return course.lesson(lesson.level, lesson.number - 1)
    lower = content.levels_up_to(lesson.level)[:-1]
    return course.lessons(lower[-1])[-1] if lower and course.lessons(lower[-1]) else None


def steps(lesson: Lesson) -> list[Step]:
    """Darsning bosqichlari. Yangisini qo‘shish: shu yerga qator, ui/course.py dagi LessonView ga _step_<id> metodi."""
    remember, see, rule, practice, own, test = GROUPS
    return [
        *([Step(RECALL, "Eslab ko‘ring", "rotate-ccw", remember)] if before(lesson) else []),
        Step(WORDS, f"Yangi so‘zlar: {len(lesson.words)} ta", "layers", see),
        *([Step(SEE, "Matnda ko‘rish", "eye", see)] if discovery.of(lesson.level, lesson.number) else []),
        Step(VIDEO, "Video dars", "square-play", rule) if lesson.video else Step(VIDEO, "Kirish", "target", rule),
        Step(GRAMMAR, f"Grammatika: {lesson.grammar}", "book-open", rule),
        *(Step(f"ex{number}", f"{number}-mashq: {KINDS[exercise.kind]}", "puzzle", practice, EXERCISE_NEED)
          for number, exercise in enumerate(lesson.exercises, 1)),
        *([Step(MIXED, "Aralash mashq", "shuffle", practice, LIGHT_NEED)] if before(lesson) else []),
        *([Step(CLOZE, "Matnni to‘ldirish", "file-text", practice, exercises.PASS_SCORE)] if cloze.of(lesson.level, lesson.number) else []),
        Step(LISTENING, f"Eshitish: {lesson.listening.title}", "headphones", practice, LIGHT_NEED),
        *([Step(SENTENCES, "Gap tuzish", "pencil-line", own, LIGHT_NEED)] if _has_sentences(lesson.level, lesson.number) else []),
        Step(TALK, "O‘zingiz haqingizda", "mic", own),
        Step(TEST, f"Sinov: {exercises.TEST_SIZE} ta savol", "trophy", test, exercises.PASS_SCORE),
    ]


@lru_cache(maxsize=None)
def _has_sentences(level: str, number: int) -> bool:
    return any(item.lesson == number for item in sentence_bank.bank(level))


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
        earlier = self.lessons[position - 1]
        exam = self.checkpoint_after(earlier)
        return self.finished(earlier) and (exam is None or self.passed(exam))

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

    # --- dars ichidagi bosqichlar -----------------------------------------------------------
    def step_score(self, lesson: Lesson, step_id: str) -> int | None:
        """Bosqichning eng yaxshi natijasi, hali bajarilmagan bo‘lsa None."""
        return self.done.get(lesson.number, {}).get(step_id)

    def step_done(self, lesson: Lesson, step_id: str) -> bool:
        """Bosqichning minimal talabi bajarilganmi. O‘tilgan darsda eski, past natija ham bajarilgan sanaladi."""
        if step_id == VIDEO and lesson.video_url in self._watched:  # videolar bo‘limida oldinroq ko‘rilgan
            return True
        score = self.step_score(lesson, step_id)
        return score is not None and (step_id != TEST and self.finished(lesson) or score >= _step(lesson, step_id).need)

    def blocker(self, lesson: Lesson, step_id: str) -> Step | None:
        """Shu bosqichdan oldin bajarilishi kerak bo‘lgan birinchi bosqich. None: bosqich ochiq."""
        if self.finished(lesson) or self.step_done(lesson, step_id):
            return None
        for step in steps(lesson):
            if step.id == step_id:
                return None
            if not self.step_done(lesson, step.id):
                return step
        return None

    def closed(self, lesson: Lesson) -> set[str]:
        """Hali ochilmagan bosqichlar: birinchi bajarilmaganidan keyingi hamma bajarilmaganlari."""
        waiting = [] if self.finished(lesson) else [step.id for step in steps(lesson) if not self.step_done(lesson, step.id)]
        return set(waiting[1:])

    def step_open(self, lesson: Lesson, step_id: str) -> bool:
        return self.blocker(lesson, step_id) is None

    def why_closed(self, lesson: Lesson, step_id: str) -> str:
        """Yopiq bosqich bosilganda chiqadigan gap. Ochiq bo‘lsa, bo‘sh."""
        step = self.blocker(lesson, step_id)
        if step is None:
            return ""
        score = self.step_score(lesson, step.id)
        result = "" if score is None else f" Hozirgi natija {score} %."
        return f"Avval “{step.name}” bosqichini bajaring{f', kamida {step.need} % bilan' if step.need else ''}.{result}"

    def test_open(self, lesson: Lesson) -> bool:
        return self.step_open(lesson, TEST)

    def next_step(self, lesson: Lesson) -> Step:
        plan = steps(lesson)
        return next((step for step in plan if not self.step_done(lesson, step.id)), plan[-1])

    def share(self, lesson: Lesson) -> float:
        plan = steps(lesson)
        return 1.0 if self.finished(lesson) else sum(self.step_done(lesson, step.id) for step in plan) / len(plan)

    def stars(self, lesson: Lesson) -> int:
        return exercises.stars(self.done.get(lesson.number, {}).get(TEST, 0))


def _step(lesson: Lesson, step_id: str) -> Step:
    """Darsda yo‘q bosqich (masalan, oraliq imtihon qadami) uchun talab ham yo‘q."""
    return next((step for step in steps(lesson) if step.id == step_id), Step(step_id, "", ""))


def grammar_known(db: Database, level: str) -> list[str]:
    """O‘tilgan va joriy darslar grammatikasi: ustoz shundan tashqariga chiqmaydi. Oldingi darajalar bitta yozuv bo‘lib kiradi."""
    progress = Progress(db, level)
    return [*(f"everything from {name}" for name in content.levels_up_to(level)[:-1]),
            *(lesson.grammar for lesson in progress.lessons if progress.finished(lesson) or lesson is progress.current)]


def weak_items(db: Database, due_only: bool = True) -> list[Item]:
    """Xato qilingan va takrorlash vaqti kelgan savollar: joriy va oldingi darajalardan."""
    return [questions.by_key(level, key) for level in content.levels_up_to(db.level) for key in db.weak_items(level, due_only)]
