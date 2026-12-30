"""Mashqlar kitobi: PDF lari va javoblarni kalit bilan tekshirish. Mazmuni core/workbooks.py da, ko‘rinishi web/js/workbook.js da."""
from __future__ import annotations

import base64
import shutil

from core import content, course, workbooks
from core.ai_client import AIError
from core.workbooks import LETTERS, Mark, Task, Workbook
from mobile import pdf_text
from mobile.handout_pages import FOLDER
from mobile.state import State, api
from mobile.state import level as now_level


def _book(book: str) -> Workbook:
    found = next((one for level in content.LEVELS for one in workbooks.shelf(level) if one.id == book), None)
    if found is None:
        raise ValueError("Bu kitob topilmadi.")
    return found


def _task(book: str, code: str) -> Task:
    found = _book(book).task(code)
    if found is None:
        raise ValueError("Bu mashq topilmadi.")
    return found


@api
def workbook_shelf(level: str = "") -> dict:
    level, rows = level or now_level(), []
    for one in workbooks.shelf(level):
        done = workbooks.scores(State.db, one)
        rows.append({"id": one.id, "title": one.title, "size": one.size, "last": one.last, "tasks": len(one.tasks), "done": len(done),
                     "score": round(sum(done.values()) / len(done)) if done else None})
    return {"level": level, "levels": list(content.ACTIVE_LEVELS), "books": rows}


@api
def workbook_pdf(book: str, gray: bool = False) -> dict:
    """PDF nusxasini ochish, saqlash va ulashish uchun umumiy papkaga qo‘yadi (SharedFiles.java)."""
    one = _book(book)
    source, name = one.gray if gray else one.color, f"DeutschMaster_mashqlar_{one.level}_{one.first}-{one.last}{'_oq-qora' if gray else ''}.pdf"
    FOLDER.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, FOLDER / name)
    return {"name": name, "pages": pdf_text.pages(source)}


@api
def workbook(book: str) -> dict:
    """Mashqlar ro‘yxati darslar bo‘yicha va oxirgi natijalar."""
    one = _book(book)
    done, groups = workbooks.scores(State.db, one), {}
    for task in one.tasks:
        first = task.code.partition(".")[0]
        name = f"{first}. {course.lesson(one.level, int(first)).title}" if first.isdigit() else "Lesen (o‘qish)" if first[0] == "L" else "Hören (eshitish)"
        groups.setdefault(name, []).append({"code": task.code, "score": done.get(task.code)})
    return {"id": one.id, "title": one.title, "has_key": State.client.has_any_key(), "groups": [{"title": name, "tasks": rows} for name, rows in groups.items()]}


def _letters(task: Task, number: int) -> dict[str, str]:
    """{harf: variant matni}. Yozma mashqda bo‘sh."""
    if task.kind == "truefalse":
        return {"+": "", "-": ""}
    if task.kind == "match":
        return {item.answers[0]: item.hint for item in sorted(task.items, key=lambda item: item.answers[0])}
    return dict(zip(LETTERS, task.items[number - 1].options)) if task.by_letter else {}


@api
def workbook_task(book: str, code: str) -> dict:
    task = _task(book, code)
    return {"code": task.code, "title": task.title, "name": task.name, "page": task.page, "advice": task.advice,
            "questions": [{"number": number, "text": task.question(number), "letters": _letters(task, number)} for number in range(1, len(task.items) + 1)]}


@api
def workbook_read(book: str, image: str) -> list[dict]:
    """Varaq suratidagi (JPEG, base64) javoblar. Kalit AI ga berilmaydi, o‘qilganini o‘quvchi tasdiqlaydi."""
    return State.engine.read_page(base64.b64decode(image), _book(book))


def _marks(task: Task, marks: list[Mark]) -> dict:
    return {"score": workbooks.score_of(marks), "good": sum(mark.ok for mark in marks), "total": len(marks), "marks": [
        {"number": mark.number, "given": mark.given, "ok": mark.ok, "right": mark.right, "note": mark.note,
         "appeal": bool(mark.given) and not mark.ok and item.kind in ("translate", "order", "fix")} for mark, item in zip(marks, task.items)]}


def _check(task: Task, answers: dict[str, str]) -> list[Mark]:
    return workbooks.check(State.db, task, {int(number): text for number, text in answers.items()})


@api
def workbook_check(book: str, code: str, answers: dict[str, str]) -> dict:
    task = _task(book, code)
    marks = _check(task, answers)
    workbooks.save(State.db, _book(book), task, marks)
    return _marks(task, marks)


@api
def workbook_appeal(book: str, code: str, answers: dict[str, str], accepted: list[int], number: int) -> dict:
    """“Javobim ham to‘g‘ri”: AI qayta ko‘radi. accepted: shu urinishda avval qabul qilingan savollar."""
    one, task = _book(book), _task(book, code)
    try:
        opinion = State.engine.second_opinion(task.items[number - 1], answers[str(number)], one.level)
    except AIError as error:
        raise ValueError(f"AI hozir tekshira olmadi. {error}") from error
    taken = {*accepted, number} if opinion["ok"] else set(accepted)
    marks = [Mark(mark.number, mark.given, mark.ok or mark.number in taken, mark.right, mark.note) for mark in _check(task, answers)]
    if opinion["ok"]:
        workbooks.accept(State.db, one, task, marks, number)
    return {**_marks(task, marks), "ok": opinion["ok"], "note": opinion["note"]}
