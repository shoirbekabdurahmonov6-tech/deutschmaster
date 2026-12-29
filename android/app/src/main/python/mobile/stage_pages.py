"""Bir nechta qismli mashqlar: matnni to‘ldirish, mavzu takrori va oraliq imtihon. Qoidalari core/cloze.py, repeat.py va checkpoint.py da.

Boshlangan takror yoki imtihonning qismlari orasidagi javoblar shu yerda (Run) turadi, exercise_finish() va cloze_check() ularga qo‘shib boradi.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from core import checkpoint, cloze, course, dates, exercises, repeat
from core.ai_client import AIError
from core.items import Item
from core.progress import Progress
from mobile import views
from mobile.course_pages import lesson_of
from mobile.state import State, api

MINUTES = 20
TOPIC, QUESTIONS, TASKS = "topic", "questions", "tasks"  # exercise_start() turlari
KINDS = (TOPIC, QUESTIONS, TASKS)


@dataclass
class Run:
    level: str
    number: int  # dars yoki oraliq imtihon raqami
    items: dict[str, list[Item]]
    text: cloze.Cloze | None
    results: views.Results = field(default_factory=list)


_run: list[Run] = []  # hozir bajarilayotgani, ko‘pi bilan bitta


def run() -> Run:
    if not _run:
        raise ValueError("Mashq eskirgan. Uni qaytadan oching.")
    return _run[0]


# --- matnni to‘ldirish --------------------------------------------------------------------
@api
def cloze_text(level: str = "", number: int = 0) -> dict:
    """Darsning matni. number ko‘rsatilmasa, boshlangan takror yoki imtihonniki."""
    one = cloze.of(level, number) if number else run().text
    return {"level": one.level, "number": one.lesson, "title": one.title, "parts": list(one.parts), "bank": one.bank(), "extra": len(one.extra), "uz": one.uz}


@api
def cloze_check(level: str, number: int, answers: list[str], record: bool = True, in_run: bool = False) -> dict:
    """record: takrorlash ro‘yxatiga faqat birinchi urinish ta’sir qiladi."""
    one = cloze.of(level, number)
    results = one.check(answers)
    if record:
        for answer, (item, ok) in zip(answers, results):
            exercises.record(State.db, level, item, ok, answer)
    if in_run:
        run().results += results
    return {**views.result(results), "gaps": [{"ok": ok, "answer": item.answers[0]} for item, ok in results], "text": one.text}


# --- mavzu takrori -----------------------------------------------------------------------
@api
def topic_start(level: str, number: int) -> dict:
    lesson = lesson_of(number, level)
    one = repeat.find(State.db, repeat.TOPIC, lesson.level, number)
    _run[:] = [Run(lesson.level, number, {TOPIC: repeat.questions(State.db, lesson, one.done if one else 0)}, cloze.of(lesson.level, number))]
    note = f"{one.number}-takror, jami {one.total} ta" if one and one.due else "Jadvaldan tashqari mashq"
    return {"title": f"{number}-dars. {lesson.title}", "note": note, "text": run().text is not None}


@api
def topic_finish() -> dict:
    """Natija jadvaldagi keyingi sanani belgilaydi."""
    current = run()
    result = views.result(current.results)
    one = repeat.finish(State.db, lesson_of(current.number, current.level), result["score"])
    _run.clear()
    if not result["passed"]:
        title, note = "Bu mavzu hali mustahkam emas", "Qoidani yana bir o‘qib chiqing. Mavzu ertaga qayta so‘raladi."
    elif one and one.due:
        title, note = "Mavzu takrorlandi", f"Keyingi takror: {dates.uz_due(one.due)} ({one.number}-takror, jami {one.total} ta)."
    else:
        title, note = "Mavzu to‘liq mustahkamlandi", "Hamma takrorlari bajarildi, bu mavzu boshqa so‘ralmaydi."
    return {**result, "title": title, "note": note}


# --- oraliq imtihon -------------------------------------------------------------------------
@api
def checkpoint_page(level: str, number: int) -> dict:
    """Kirish: nimalar so‘raladi va o‘tilsa nima bo‘ladi."""
    one, state = _checkpoint(level, number), Progress(State.db, level)
    count = len(one.lessons)
    return {**views.checkpoint(state, one), "minutes": MINUTES, "pass_score": exercises.PASS_SCORE, "parts": [
        {"icon": "puzzle", "text": f"{count} ta so‘z va {len(one.grammar)} ta grammatika savoli"}, {"icon": "file-text", "text": "Matnni to‘ldirish"},
        {"icon": "headphones", "text": f"O‘qish va eshitish: {len(one.reading) + len(one.listening)} ta savol"},
        {"icon": "pencil-line", "text": "Bir nechta gapli qisqa xat yoki xabar"}]}


def _checkpoint(level: str, number: int) -> checkpoint.Checkpoint:
    one = checkpoint.of_number(level, number)
    if one is None:
        raise ValueError("Bu oraliq imtihon topilmadi.")
    return one


@api
def checkpoint_begin(level: str, number: int) -> dict:
    """Har urinishda savollar boshqacha chiqadi."""
    one = _checkpoint(level, number)
    paper = checkpoint.paper(one)
    _run[:] = [Run(level, number, {QUESTIONS: paper.questions, TASKS: paper.tasks}, paper.text)]
    return {"text": paper.text is not None, "letter": {"text": one.letter.text, "points": list(one.letter.points),
                                                       "words": max(20, len(one.letter.model.split()) // 10 * 10)}}


@api
def checkpoint_finish(text: str) -> dict:
    """Yozma ishni AI baholaydi. AI bo‘lmasa, natija qolgan qismlardan hisoblanadi. Bo‘sh yozma ish 0 ball."""
    current, db = run(), State.db
    one, text, error = _checkpoint(current.level, current.number), text.strip(), ""
    share, grade = (None, None) if text else (0.0, None)
    if text and State.client.has_any_key():
        try:
            grade = State.engine.grade_letter(one.letter, text, one.level)
            share = grade["share"]
        except AIError as problem:
            error = str(problem)
    score = checkpoint.score(current.results, share)
    lesson = Progress(db, one.level).opened_by(one)  # hali yopiq dars: imtihondan o‘tilsa ochiladi
    weak = checkpoint.finish(db, one, score, current.results)
    _run.clear()
    return {
        **views.result(current.results, score), "level": one.level, "number": one.number, "pass_score": exercises.PASS_SCORE, "error": error,
        "opened": lesson and {"number": lesson.number, "title": lesson.title}, "complete": Progress(db, one.level).complete,
        "weak": [{"number": number, "title": course.lesson(one.level, number).title} for number in weak],
        "letter": {"text": text, "graded": grade is not None, "model": one.letter.model, "corrected": grade["corrected"] if grade else "",
                   "summary": grade["summary"] if grade else "",
                   "marks": [{"title": title, "result": mark, "comment": comment} for title, mark, comment in grade["marks"]] if grade else []},
    }
