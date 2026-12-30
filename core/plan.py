"""Bugungi reja: nima qilish kerakligini ilovaning o‘zi aytadi, foydalanuvchi tanlab o‘tirmaydi.

today() vazifalarni bajariladigan tartibda beradi, now() esa hozir qilinadigan bittasini. Bosh sahifa, chap menyu, natija oynalaridagi
“Keyingi vazifa” tugmasi va budilnik shu ro‘yxatdan foydalanadi. Tartib:

    1. Takrorlash   muddati kelgan lug‘at, mavzular va xato qilingan savollar (core/repeat.py), har 10 darsda kamchiliklar xulosasi (core/weakness.py)
    2. Yangi        oraliq imtihon vaqti kelgan bo‘lsa, avval u, keyin kursdagi navbatdagi dars
    3. Mashq        PRACTICE ro‘yxatidan har kuni ikkitasi, navbat bilan

Yangi mashq qo‘shish: vazifani qaytaradigan funksiya yozib, uni PRACTICE ga qo‘shing.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Callable

from core import checkpoint, config, content, course, dates, exam, exercises, library, listening, longtext, repeat, shelf, translation, videos, weakness, writing_guide
from core.progress import Progress, weak_items

if TYPE_CHECKING:
    from core.database import Database

REPEAT, NEW, PRACTICE_GROUP = "repeat", "new", "practice"
GROUPS = {REPEAT: "Takrorlash", NEW: "Yangi mavzu", PRACTICE_GROUP: "Mashq"}
STEPS_PER_DAY = 4
TOPICS_PER_DAY = 3
MESSAGES_PER_DAY = 5
SENTENCES_PER_DAY = 3
PRACTICE_PER_DAY = 2
LATER = "plan_later"  # bugun keyinga surilgan vazifalar: “2026-12-26 speaking library”


@dataclass(frozen=True)
class DailyTask:
    id: str
    title: str
    note: str  # nega aynan shu vazifa
    icon: str
    page: str  # ui/registry.py dagi sahifa id si
    done: int
    goal: int
    context: dict = field(default_factory=dict)  # sahifaning on_context() metodiga beriladi
    group: str = PRACTICE_GROUP
    minutes: int = 5  # taxminan qancha vaqt qolgani

    @property
    def finished(self) -> bool:
        return self.done >= self.goal


def today(db: Database) -> list[DailyTask]:
    counts, progress = db.today_counts(), Progress(db, db.level)
    return [
        *_words(db, counts.get("cards", 0)), *_topics(db), *_review(db, counts.get("review", 0)), *_summary(db),
        *_checkpoint(db, progress), *_course(db, progress, counts.get("course", 0)), *_exam(db, progress, counts.get("exam", 0)),
        *_practice(db, counts),
    ]


def now(db: Database, tasks: list[DailyTask]) -> DailyTask | None:
    """Hozir bajariladigan vazifa. Keyinga surilganlari boshqa hammasi tugagach yana keladi. Hammasi bajarilgan bo‘lsa None."""
    left = [task for task in tasks if not task.finished]
    later = _later(db)
    return next((task for task in left if task.id not in later), left[0] if left else None)


def progress(tasks: list[DailyTask]) -> tuple[int, int]:
    """(bajarilgan vazifalar, jami)"""
    return sum(task.finished for task in tasks), len(tasks)


def postpone(db: Database, task: DailyTask) -> None:
    """Vazifa bugungi ro‘yxatning oxiriga suriladi: masalan, hozir ovoz chiqarib gapirib bo‘lmaydi."""
    db.set_setting(LATER, " ".join((dates.today().isoformat(), *(name for name in _later(db) if name != task.id), task.id)))


def _later(db: Database) -> list[str]:
    day, *names = db.setting(LATER).split() or [""]
    return names if day == dates.today().isoformat() else []


# --- 1. takrorlash ----------------------------------------------------------------------
def _words(db: Database, done: int) -> list[DailyTask]:
    """Muddati kelgan hamma lug‘at: bir kunga bir nechta dars to‘g‘ri kelsa, hammasi so‘raladi."""
    due = db.count_words(only="due")
    if not due and not done:
        return []
    if not due:
        return [DailyTask("words", "Bugungi lug‘at takrorlandi", f"{done} ta so‘z so‘raldi.", "layers", "vocabulary", done, done, {"tab": "cards"}, REPEAT)]
    rounds = [one for one in repeat.schedule(db) if one.is_due and one.kind != repeat.TOPIC]
    names = _join([f"{one.name} ({one.days[one.number - 1]}-kun)" for one in rounds[:4]] + (["boshqalar"] if len(rounds) > 4 else []))
    note = f"Takrorlash vaqti keldi: {names}." if rounds else "Xatolar bankidagi va o‘zingiz qo‘shgan so‘zlar qaytdi."
    return [DailyTask("words", f"Lug‘atni takrorlang: {due} ta so‘z", note, "layers", "vocabulary", done, done + due, {"tab": "cards", "only": "due"},
                      REPEAT, math.ceil(due / 6))]


def _topics(db: Database) -> list[DailyTask]:
    """Muddati kelgan mavzular, har biri alohida vazifa. Ko‘p bo‘lsa, qolgani ertaga qoladi."""
    done = db.today_attempts(repeat.KIND)
    tasks = [DailyTask(f"topic-{row['level']}-{row['payload']['lesson']}", f"Mavzu takrorlandi: {row['title']}", f"Natija {row['score']} %.", "repeat-2",
                       "course", 1, 1, {"topic": row["payload"]["lesson"], "level": row["level"]}, REPEAT) for row in done]
    due = sorted(repeat.due(db, repeat.TOPIC), key=lambda one: not one.recalled)  # avval oraliq imtihonda zaif chiqqanlari
    for one in due[:max(0, TOPICS_PER_DAY - len(done))]:
        age = "Bu mavzuni kecha o‘tgansiz" if one.age == 1 else f"Bu mavzuni o‘tganingizga {one.age} kun bo‘ldi"
        note = "Oraliq imtihonda shu mavzuda xato ko‘p chiqdi." if one.recalled else f"{age}, {one.number}-takror vaqti keldi."
        tasks.append(DailyTask(f"topic-{one.level}-{one.lesson}", f"Mavzuni takrorlang: {one.lesson}-dars. {one.title}", note, "repeat-2", "course", 0, 1,
                               {"topic": one.lesson, "level": one.level}, REPEAT, 5))
    return tasks


def _review(db: Database, done: int) -> list[DailyTask]:
    """Mashqlarda xato qilingan va bugun qaytadigan savollar."""
    due = len(weak_items(db))
    if not due and not done:
        return []
    note = "Oldin adashgan savollaringiz. To‘g‘ri javob bersangiz, ro‘yxatdan chiqadi." if due else "Bugungi xatolar takrorlandi."
    return [DailyTask("review", f"Xato savollarni qaytaring: {due} ta" if due else "Xato savollar takrorlandi", note, "target", "course",
                      0 if due else done, 1, {"review": True}, REPEAT, min(8, math.ceil(due / 2)))]


def _summary(db: Database) -> list[DailyTask]:
    """Har 10 darsdan keyin: qaysi mavzularda ko‘p xato bo‘layotgani. Tavsiya xolos, keyingi dars bunga bog‘liq emas."""
    count, seen = weakness.due(db), db.today_attempts(weakness.KIND)
    if count:
        return [DailyTask("summary", f"Kamchiliklar xulosasi: {count} ta dars", "Qaysi mavzularda ko‘p adashganingiz va nimani takrorlash kerakligi.", "target",
                          "weakness", 0, 1, {}, REPEAT, 6)]
    return [DailyTask("summary", "Kamchiliklar xulosasi ko‘rildi", seen[0]["payload"]["text"], "target", "weakness", 1, 1, {}, REPEAT)] if seen else []


# --- 2. yangi ----------------------------------------------------------------------------
def _checkpoint(db: Database, course_progress: Progress) -> list[DailyTask]:
    """Navbatdagi darslar tugagach, oraliq imtihon. O‘tilmaguncha har kuni eslatiladi."""
    one, attempts = course_progress.checkpoint, db.today_attempts(checkpoint.KIND)
    passed = [DailyTask(f"checkpoint-{row['payload']['number']}", f"{row['title']}: o‘tdingiz", f"Natija {row['score']} %.", "list-checks", "course", 1, 1,
                        {"checkpoint": row["payload"]["number"], "level": row["level"]}, NEW)
              for row in attempts if row["score"] >= exercises.PASS_SCORE]
    if one is None:
        return passed
    count, best = len(one.lessons), course_progress.score(one)
    note = (f"Oldingi natija {best} %, o‘tish uchun {exercises.PASS_SCORE} % kerak. Qayta topshiring." if best else
            f"{count} ta mavzuni o‘tdingiz, endi oraliq imtihonni topshiring.")
    return [*passed, DailyTask(f"checkpoint-{one.number}", one.title, f"{note} {course_progress.promise(one)}".strip(), "list-checks", "course", 0, 1,
                               {"checkpoint": one.number, "level": one.level}, NEW, 20)]


def _course(db: Database, course_progress: Progress, done: int) -> list[DailyTask]:
    """Kursdagi navbatdagi dars. Daraja tugagan bo‘lsa, keyingisi taklif qilinadi."""
    following, lesson = content.next_level(db.level), course_progress.current
    if course_progress.complete:
        if not following:
            return []
        ended = f"{db.level} kursi tugadi. Endi navbat {following} darajasiga."
        if done >= STEPS_PER_DAY:
            return [DailyTask("course", "Bugungi dars bajarildi", ended, "graduation-cap", "course", done, done, {}, NEW)]
        return [DailyTask("course", f"{following} kursini boshlang", ended, "graduation-cap", "course", done, STEPS_PER_DAY, {"level": following}, NEW, 15)]
    if lesson is None or not course_progress.is_open(lesson):  # keyingi dars oraliq imtihondan keyin ochiladi
        return [DailyTask("course", "Bugungi dars bajarildi", f"{done} ta bosqich o‘tildi.", "graduation-cap", "course", done, done, {}, NEW)] if done else []
    left = STEPS_PER_DAY - done
    note = (f"Navbatdagi bosqich: {course_progress.next_step(lesson).title}." if left < 1 else
            f"Yana {left} ta bosqich. Navbatdagisi: {course_progress.next_step(lesson).title}.")
    return [DailyTask("course", f"{db.level}, {lesson.number}-dars. {lesson.title}", note, "graduation-cap", "course", done, STEPS_PER_DAY,
                      {"lesson": lesson.number}, NEW, 5 * max(1, left))]


def _exam(db: Database, course_progress: Progress, done: int) -> list[DailyTask]:
    """Kurs tugagach, har kuni imtihonning bitta bo‘limi mashq qilinadi."""
    level = db.level
    if level not in exam.FORMATS or not course_progress.complete:
        return []
    variant, section = exam.suggestion(level, exam.best_scores(db.attempts("exam", exam.HISTORY), level))
    form = exam.FORMATS[level]
    name, minutes = ("to‘liq imtihon", form.minutes) if section == exam.FULL else (form.section(section).title, form.section(section).minutes)
    return [DailyTask("exam", "Imtihonga tayyorlaning", f"Navbatdagi mashq: {variant.title}, {name}.", "trophy", "exam", done, 1,
                      {"variant": variant.number, "section": "" if section == exam.FULL else section}, NEW, minutes)]


# --- 3. mashq ---------------------------------------------------------------------------------
def _practice(db: Database, counts: dict[str, int]) -> list[DailyTask]:
    """Kunning ikki mashqi. Har kuni navbat keyingi ikkitasiga o‘tadi, bugun bajarilgani esa ro‘yxatda qoladi."""
    start = dates.today().toordinal() * PRACTICE_PER_DAY % len(PRACTICE)
    tasks = [task for make in (*PRACTICE[start:], *PRACTICE[:start]) if (task := make(db, counts))]
    chosen = tasks[:PRACTICE_PER_DAY]
    return chosen + [task for task in tasks[PRACTICE_PER_DAY:] if task.finished]


def _unit(db: Database, counts: dict[str, int]) -> DailyTask | None:
    """Suhbat kursining navbatdagi mavzusi: videosi va lug‘ati."""
    one, done = videos.suggestion(db), counts.get("unit", 0)
    if one is None or done >= 2:
        return DailyTask("unit", "Suhbat mavzusi o‘tildi", "Video va so‘zlari bajarildi.", "message-circle", "videos", done, done, {"tab": "talk"}) if done else None
    return DailyTask("unit", f"Suhbat mavzusi: {one.title}", f"{videos.TEACHERS['talk']} videosi va {len(one.words)} ta so‘z." if one.words else
                     f"{videos.TEACHERS['talk']} videosi: takrorlash.", "message-circle", "videos", done, 2 if one.words else 1, {"unit": one.number}, minutes=10)


def _extra(db: Database, counts: dict[str, int]) -> DailyTask | None:
    """Grammatika kursining darsda yo‘q videosi: vaqti kelganda qoidasi va savollari bilan."""
    one, done = videos.next_extra(db), counts.get(videos.KIND, 0)
    if done:
        return DailyTask("video", "Qo‘shimcha grammatika o‘tildi", "Video savollari bajarildi.", "square-play", "videos", done, done, {"tab": "grammar"})
    if one is None:
        return None
    return DailyTask("video", f"Qo‘shimcha video: {one.title}", f"{videos.TEACHERS['grammar']}, {one.number}-video, keyin {len(videos.extras()[one.number].items)} ta savol.",
                     "square-play", "videos", 0, 1, {"video": one.number}, minutes=12)


def _speaking(db: Database, counts: dict[str, int]) -> DailyTask | None:
    done = counts.get("speaking", 0)
    if not done and not _has_key():
        return None  # kalitsiz ustoz javob bera olmaydi
    return DailyTask("speaking", "Ustoz bilan gaplashing", f"{MESSAGES_PER_DAY} ta javob ayting. Ustoz takrorlanayotgan so‘zlaringizni so‘raydi.", "mic",
                     "speaking", done, MESSAGES_PER_DAY, {"talk": True})


def _sentence(_db: Database, counts: dict[str, int]) -> DailyTask:
    return DailyTask("sentence", f"{SENTENCES_PER_DAY} ta gap tuzing", "O‘tgan so‘z va qoidalaringizdan foydalaniladi.", "pencil-line", "sentence",
                     counts.get("sentence", 0), SENTENCES_PER_DAY, minutes=4)


def _reading(db: Database, counts: dict[str, int]) -> DailyTask | None:
    """Lesen: uzun matndan bitta qism, savollari bilan."""
    following, done = longtext.suggestion(db, longtext.LESEN), counts.get(longtext.KINDS[longtext.LESEN], 0)
    if done:
        return DailyTask("lesen", "Lesen: matn o‘qildi", "Bugungi qism savollari bajarildi.", "book-open-text", "lesen", done, done)
    if following is None:
        return None
    one, part = following
    return DailyTask("lesen", f"Lesen: {one.title}", _part_note(one, part), "book-open-text", "lesen", 0, 1, {"text": one.id, "part": part}, minutes=8)


def _part_note(one: longtext.LongText, part: str) -> str:
    if part == longtext.GAPS:
        return f"{len(one.gaps.gaps)} ta bo‘sh joyga mos so‘zni qo‘ying."
    section = one.sections[int(part) - 1]
    return f"{part}-qism: {section.title_uz}, {len(section.questions)} ta savol."


def _listening(db: Database, counts: dict[str, int]) -> DailyTask:
    """Uzun matn (Hören) va qisqa o‘yin almashib keladi."""
    done, last = counts.get("listening", 0), next(iter(db.attempts("listening", 1)), None)
    following = None if done or last and "text" in last["payload"] else longtext.suggestion(db, longtext.HOEREN)
    if following:
        one, part = following
        return DailyTask("listening", f"Hören: {one.title}", _part_note(one, part), "headphones", "listening", 0, 1, {"text": one.id, "part": part}, minutes=8)
    game = listening.suggestion(db.game_scores(), db.level, db.open_lesson())
    note = "Bugungi eshitish mashqi bajarildi." if done else f"Bugungi o‘yin: {game.title}. {game.note}."
    return DailyTask("listening", "Eshitish mashqi", note, "headphones", "listening", done, 1, {"game": game.id})


def _translate(db: Database, counts: dict[str, int]) -> DailyTask | None:
    text, done = translation.suggestion(db), counts.get(translation.KIND, 0)
    if text is None:
        return None
    note = "Bugungi matn tarjima qilindi." if done else f"{translation.KINDS[text.kind][0]}: {text.title}, {len(text.lines)} ta gap."
    return DailyTask("translate", "Matnni o‘zbekchaga o‘giring", note, "languages", "translate", done, 1, {"text": text.id}, minutes=7)


def _library(db: Database, counts: dict[str, int]) -> DailyTask | None:
    """Kitobdan bitta bob: darsi o‘tilgan tayyor kitob, u bo‘lmasa foydalanuvchining oxirgi ochgan kitobi."""
    ready, own, done = library.suggestion(db), shelf.suggestion(db), counts.get("library", 0)
    task = DailyTask("library", "Kitobdan bir bob o‘qing", "", "library", "library", done, 1, minutes=6)
    if ready:
        book, chapter = ready
        return replace(task, note=f"{book.title}, {chapter.number}-bob: {chapter.title}.", context={"book": book.id, "chapter": chapter.number})
    if own:
        return replace(task, title="Kitobingizni davom ettiring", note=f"{own['title']}, {own['chapter']}-{shelf.unit(own)}.", context={"own": own["file"]})
    return replace(task, title="Kitob o‘qildi", note="Kutubxonaga yangi kitob qo‘shishingiz mumkin.") if done else None


def _writing(db: Database, counts: dict[str, int]) -> DailyTask | None:
    """“Qanday yoziladi” darslari: oldingi darajalarniki va kursning yarmi o‘tilgach shu darajaniki. Hammasi o‘zlashtirilsa, email va esse yozish."""
    done = sum(counts.get(name, 0) for name in ("guide", *writing_guide.KINDS))
    if done:
        return DailyTask("writing", "Yozish mashqi bajarildi", "Email yoki esse ustida ishladingiz.", "mail", "email", done, done, {})
    ready = [level for level in content.levels_up_to(db.level) if level != db.level or db.open_lesson() > len(course.lessons(level)) // 2]
    for level in ready:
        for kind, name in writing_guide.KINDS.items():
            if one := writing_guide.suggestion(db, level, kind):
                return DailyTask("writing", f"{name} darsi. {one.title}", f"{level}: qoida, qolip, namuna va {len(one.items)} ta savol.",
                                 "mail" if kind == "email" else "file-text", kind, 0, 1, {"guide": one.number, "level": level}, minutes=12)
    if not ready or not _has_key():
        return None
    kind = tuple(writing_guide.KINDS)[dates.today().toordinal() // len(PRACTICE) % len(writing_guide.KINDS)]
    return DailyTask("writing", f"{writing_guide.KINDS[kind]} yozing", "Qolip va iboralar yoningizda turadi, AI matnni tekshiradi.",
                     "mail" if kind == "email" else "file-text", kind, 0, 1, {"tab": "write"}, minutes=15)


def _has_key() -> bool:
    return any(config.api_key(provider["env_key"]) for provider in config.models()["providers"].values())


PRACTICE: tuple[Callable[[Database, dict[str, int]], DailyTask | None], ...] = (
    _unit, _sentence, _reading, _speaking, _library, _listening, _translate, _extra, _writing)


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} va {names[-1]}"
