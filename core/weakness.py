"""Kamchiliklar tahlili: ilova o‘quvchi qayerda ko‘p xato qilayotganini o‘zi topadi va nimani takrorlashni aytadi.

Alohida hisob yuritilmaydi, bor natijalar o‘qiladi: xato savollar ro‘yxati, Xatolar banki, gap tuzish, eshitish, email va esse ballari.

    report(db, "A1")      mavzular (zaifi birinchi) va ko‘nikmalar
    due(db)               har 10 darsdan keyin chiqadigan xulosa vaqti kelganmi
    practice(db, …)       zaif mavzulardan tuzilgan mashq
"""
from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import TYPE_CHECKING

from core import checkpoint, cloze, course, discovery, exercises, questions, sentence_bank
from core.course import Lesson
from core.items import Item
from core.progress import CLOZE, SEE, SENTENCES, Progress

if TYPE_CHECKING:
    from core.database import Database

KIND = "summary"  # attempts jadvalidagi turi
EVERY = 10  # shuncha darsdan keyin xulosa chiqadi, darajaning oxirida ham
OPEN, HEALING = 1.0, 0.5  # hali xato turgan va bir marta tuzatilgan savolning og‘irligi
WORD = 0.5  # Xatolar bankidagi bitta so‘zning og‘irligi
WEAK, SHARE = 2.0, 0.12  # mavzuda shuncha yig‘ilsa va u so‘ralgan savollarning shuncha ulushidan oshsa, mavzu zaif hisoblanadi
SAMPLES, PRACTICE = 3, 12
RECENT = 10  # eshitish va yozishda oxirgi shuncha natija qaraladi


@dataclass(frozen=True)
class Topic:
    """Xatosi bor bitta dars mavzusi. page va context: takrorlash uchun ochiladigan sahifa (kunlik reja vazifalaridagi kabi)."""
    level: str
    lesson: int
    title: str
    grammar: str
    weight: float
    open: int  # hali tuzatilmagan savollar
    asked: int  # shu mavzuda so‘ralgan savollar
    samples: tuple[Item, ...]
    words: tuple[dict, ...]  # Xatolar bankidagi so‘zlari

    @property
    def weak(self) -> bool:
        return self.weight >= max(WEAK, SHARE * self.asked)

    @property
    def note(self) -> str:
        parts = [f"{self.open} ta savolda xato tuzatilmagan"] if self.open else []
        parts += [f"{len(self.words)} ta so‘zi Xatolar bankida"] if self.words else []
        return (", ".join(parts) or "Xatolar tuzatilgan, yana bir marta so‘raladi") + "."

    page: str = "course"

    @property
    def context(self) -> dict:
        return {"topic": self.lesson, "level": self.level}


@dataclass(frozen=True)
class Skill:
    id: str
    title: str
    score: int | None  # foizda, hali ma’lumot bo‘lmasa None
    note: str
    page: str  # shu ko‘nikma mashq qilinadigan sahifa


@dataclass(frozen=True)
class Report:
    level: str
    lessons: int  # o‘tilgan darslar soni
    topics: tuple[Topic, ...]  # xatosi bor hamma mavzular, zaifi birinchi
    skills: tuple[Skill, ...]

    @property
    def weak(self) -> list[Topic]:
        return [topic for topic in self.topics if topic.weak]

    @property
    def weakest_skill(self) -> Skill | None:
        """O‘tish balidan past ko‘nikmalarning eng pasti."""
        low = [skill for skill in self.skills if skill.score is not None and skill.score < exercises.PASS_SCORE]
        return min(low, key=lambda skill: skill.score, default=None)

    @property
    def text(self) -> str:
        """Xulosa ikki gapda."""
        if not self.lessons and not self.topics:
            return "Birinchi darsni o‘ting: xatolaringiz shu yerda yig‘ilib boradi."
        names = ", ".join(f"“{topic.title}”" for topic in self.weak[:3])
        first = f"Shu mavzularga ehtiyot bo‘ling: {names}." if names else "O‘tilgan mavzularda jiddiy kamchilik yo‘q."
        skill = self.weakest_skill
        return f"{first} Ko‘nikmalardan {skill.title.lower()} orqada qolyapti ({skill.score} %)." if skill else first


def report(db: Database, level: str) -> Report:
    progress = Progress(db, level)
    asked = {lesson.number: _asked(progress, lesson) for lesson in progress.lessons}
    marks, words = _marks(db, level), _mistaken(db, level)
    topics = [topic for lesson in progress.lessons if (topic := _topic(lesson, asked[lesson.number], marks, words.get(lesson.number, [])))]
    topics.sort(key=lambda topic: (-topic.weight, -topic.open / max(1, topic.asked)))
    every = {key for keys in asked.values() for key in keys} | marks.keys()
    return Report(level, progress.finished_count, tuple(topics), tuple(_skills(db, level, len(every), sum(marks.values()))))


# --- mavzular -------------------------------------------------------------------------------
def _marks(db: Database, level: str) -> dict[str, float]:
    """{savol belgisi: og‘irligi}: xato savollar ro‘yxati va arenada yechilmay qolgan gaplar."""
    marks = {key: OPEN if streak == 0 else HEALING for key, streak in db.weak_marks(level).items() if questions.by_key(level, key)}
    scores = db.last_scores(sentence_bank.KIND)
    for item in sentence_bank.bank(level):
        if scores.get(item.prompt, 100) < exercises.PASS_SCORE:
            marks.setdefault(item.key, OPEN)
    return marks


def _asked(progress: Progress, lesson: Lesson) -> set[str]:
    """Shu darsda o‘quvchi javob bergan savollar: bajarilgan bosqichlari bo‘yicha."""
    done = progress.done.get(lesson.number, {})
    items = [item for number, exercise in enumerate(lesson.exercises, 1) if f"ex{number}" in done for item in exercise.items]
    text, seen = cloze.of(lesson.level, lesson.number), discovery.of(lesson.level, lesson.number)
    items += text.gaps if text and CLOZE in done else ()
    items += seen.questions if seen and SEE in done else ()
    items += [item for item in sentence_bank.bank(lesson.level) if item.lesson == lesson.number][:5] if SENTENCES in done else []
    items += [item for one in progress.checkpoints if checkpoint.STEP in progress.done.get(one.number, {}) for item in one.grammar if item.lesson == lesson.number]
    return {item.key for item in items}


def _mistaken(db: Database, level: str) -> dict[int, list[dict]]:
    found: dict[int, list[dict]] = {}
    for word in db.words(level=level, only="mistakes"):
        if word["lesson"]:
            found.setdefault(word["lesson"], []).append(word)
    return found


def _topic(lesson: Lesson, asked: set[str], marks: dict[str, float], words: list[dict]) -> Topic | None:
    wrong = {key: weight for key, weight in marks.items() if questions.by_key(lesson.level, key).lesson == lesson.number}
    if not wrong and not words:
        return None
    first = sorted(wrong, key=lambda key: -wrong[key])
    return Topic(lesson.level, lesson.number, lesson.title, lesson.grammar, sum(wrong.values()) + WORD * len(words),
                 sum(weight == OPEN for weight in wrong.values()), len(asked | wrong.keys()),
                 tuple(questions.by_key(lesson.level, key) for key in first[:SAMPLES]), tuple(words))


# --- ko‘nikmalar ------------------------------------------------------------------------------
def _skills(db: Database, level: str, asked: int, wrong: float) -> list[Skill]:
    learned, mistaken = db.count_words(level=level, only="learned"), db.count_words(level=level, only="mistakes")
    scores = db.last_scores(sentence_bank.KIND)
    built = [scores[item.prompt] for item in sentence_bank.bank(level) if item.prompt in scores]
    heard = _recent(db, level, "listening")
    written = [*_recent(db, level, "email"), *_recent(db, level, "essay")]
    return [
        Skill("grammar", "Grammatika", _percent(asked - wrong, asked), f"{asked} ta savol so‘raldi" if asked else "", "course"),
        Skill("words", "So‘zlar", _percent(learned - mistaken, learned), f"{learned} ta so‘zdan {mistaken} tasi Xatolar bankida" if learned else "", "vocabulary"),
        Skill("sentences", "Gap tuzish", _percent(sum(score >= exercises.PASS_SCORE for score in built), len(built)), f"{len(built)} ta gap tuzildi" if built else "",
              "sentence"),
        Skill("reading", "O‘qish", _mean(read := _recent(db, level, "reading")), f"oxirgi {len(read)} ta matn qismi" if read else "", "lesen"),
        Skill("listening", "Eshitish", _mean(heard), f"oxirgi {len(heard)} ta mashq" if heard else "", "listening"),
        Skill("writing", "Yozish", _mean(written), f"oxirgi {len(written)} ta matn" if written else "", "email"),
    ]


def _recent(db: Database, level: str, kind: str) -> list[int]:
    return [row["score"] for row in db.attempts(kind, 3 * RECENT) if row["level"] == level][:RECENT]


def _percent(right: float, whole: int) -> int | None:
    return round(100 * max(0.0, right) / whole) if whole else None


def _mean(scores: list[int]) -> int | None:
    return round(sum(scores) / len(scores)) if scores else None


# --- har 10 darsdan keyingi xulosa ---------------------------------------------------------------
def summaries(db: Database, level: str) -> list[dict]:
    """Shu darajaning oldingi xulosalari, yangisi birinchi."""
    return [row for row in db.attempts(KIND, 50) if row["level"] == level]


def due(db: Database, level: str = "") -> int:
    """Xulosa vaqti kelgan bo‘lsa, u nechta dars bo‘yicha ekani, aks holda 0."""
    level = level or db.level
    lessons, done = course.lessons(level), Progress(db, level).finished_count
    marks = [*range(EVERY, len(lessons), EVERY), len(lessons)]
    mark = max((one for one in marks if one <= done), default=0)
    return done if mark and mark > max((row["payload"]["count"] for row in summaries(db, level)), default=0) else 0


def save(db: Database, one: Report) -> dict:
    """Xulosani tarixga yozadi. Qaytaradi: {"closed": oldingi xulosadan beri yopilgan mavzular, "before": undagi zaif mavzular soni}."""
    past = next(iter(summaries(db, one.level)), None)
    before = set(past["payload"]["weak"]) if past else set()
    weak = [topic.lesson for topic in one.weak]
    mean = [skill.score for skill in one.skills if skill.score is not None]
    db.add_attempt(KIND, one.level, f"1–{one.lessons}-darslar xulosasi", _mean(mean) or 0,
                   {"count": one.lessons, "weak": weak, "skills": {skill.id: skill.score for skill in one.skills}, "text": one.text})
    return {"closed": len(before - set(weak)), "before": len(before)}


# --- mashq ------------------------------------------------------------------------------------------
def practice(db: Database, one: Report, seed: int | None = None) -> list[Item]:
    """Zaif mavzulardan aralash mashq: avval xato qilingan savollar, keyin shu mavzularning boshqa savollari."""
    mixer, marks = Random(seed), _marks(db, one.level)
    topics = one.weak or list(one.topics[:3])
    lessons = [course.lesson(one.level, topic.lesson) for topic in topics]
    wrong = [questions.by_key(one.level, key) for key in sorted(marks, key=lambda key: -marks[key])]
    numbers = {lesson.number for lesson in lessons}
    chosen = [item for item in wrong if item.lesson in numbers and item.kind not in ("match", "dictation")][:PRACTICE]
    taken = {item.key for item in chosen}
    pool = [exercises.as_question(exercise, item, mixer) for lesson in lessons for exercise in lesson.exercises if exercise.kind != "dictation"
            for item in exercise.items if item.key not in taken]
    mixer.shuffle(pool)
    chosen += pool[:PRACTICE - len(chosen)]
    mixer.shuffle(chosen)
    return [sentence_bank.as_exercise(item, one.level) if item.kind == sentence_bank.KIND else item for item in chosen]
