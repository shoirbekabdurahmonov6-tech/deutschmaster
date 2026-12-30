"""Email va esse yozish."""
from __future__ import annotations

from core import content, writing_guide
from mobile.guide_pages import guide_of, sheet
from mobile.state import State, api
from mobile.state import level as now_level

GROUPS = {"email": content.EMAIL_SITUATIONS, "essay": content.ESSAY_THEMES}


def _with_limits(kind: str, task: dict) -> dict:
    spec = content.LEVEL_SPECS[task["level"]]
    words, minutes = (spec.email_words, spec.email_minutes) if kind == "email" else (spec.essay_words, spec.essay_minutes)
    return {"task": task, "words": task.get("words") or words, "minutes": minutes, "sheet": sheet(task, kind)}


@api
def writing_groups(kind: str) -> dict:
    return GROUPS[kind]


@api
def writing_ready(kind: str, group: str, level: str = "") -> dict:
    task = content.ready_task(kind, level or now_level(), group, State.db.seen_task_ids(kind))
    if task is None:
        raise ValueError("Bu darajada tayyor topshiriq yo‘q. “AI topshiriq” tugmasini bosing.")
    return _with_limits(kind, task)


@api
def writing_guided(kind: str, number: int, level: str) -> dict:
    """Yozish darsining oxirgi bosqichi: shu qolip bilan yoziladigan topshiriq."""
    task = writing_guide.writing_task(State.db, guide_of(kind, level, number))
    if task is None:
        raise ValueError("Bu darajada tayyor topshiriq yo‘q.")
    return _with_limits(kind, task)


@api
def writing_ai(kind: str, group: str, last: str = "", level: str = "") -> dict:
    avoid = [row["title"] for row in State.db.attempts(kind, 8)] + [last]
    return _with_limits(kind, State.engine.make_writing_task(kind, level or now_level(), group, avoid))


@api
def writing_grade(kind: str, task: dict, text: str, count: int, minutes: int = 0) -> dict:
    words = _with_limits(kind, task)["words"]
    grade = State.engine.grade_writing(kind, task, text, task["level"], words, count)
    State.db.add_attempt(kind, task["level"], task["title"], grade["total"],
                         {"task_id": task["id"], "task": task, "text": text, "grade": grade, "minutes": minutes})
    if one := writing_guide.guide(task["level"], kind, task.get("guide", 0)):
        writing_guide.save(State.db, one, writing_guide.WRITE, grade["total"])
    return grade
