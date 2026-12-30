"""Bosh sahifa: hozirgi vazifa, bugungi reja, yo‘l xaritasi, yaqin takrorlar va oxirgi natijalar. Tanlov core/plan.py da."""
from __future__ import annotations

from datetime import datetime

from core import checkpoint, dates, library, longtext, plan, reminders, repeat, shelf, translation, videos, workbooks
from core.plan import DailyTask
from core.progress import Progress
from mobile import views
from mobile.state import State, api, level, notice

KINDS = {"sentence": "Gap tuzish", "email": "Email", "essay": "Esse", "listening": "Eshitish", "exam": "Imtihon", library.KIND: "Kutubxona",
         repeat.KIND: "Mavzu takrori", checkpoint.KIND: "Oraliq imtihon", translation.KIND: "Tarjima", videos.KIND: "Video savollari",
         longtext.KINDS[longtext.LESEN]: "Lesen", workbooks.KIND: "Kitob"}
COMING_DAYS = 7


def _task(task: DailyTask | None) -> dict | None:
    return task and {"id": task.id, "title": task.title, "note": task.note, "icon": task.icon, "page": task.page, "done": min(task.done, task.goal),
                     "goal": task.goal, "finished": task.finished, "context": task.context, "group": task.group, "minutes": task.minutes,
                     "started": bool(task.done) and task.group != plan.REPEAT}


@api
def home() -> dict:
    db, now = State.db, datetime.now()
    tasks, progress = plan.today(db), Progress(db, level())
    done, total = plan.progress(tasks)
    following = plan.now(db, tasks)
    State.fresh = False
    return {
        "notice": notice(), "date": dates.uz_date(now.date()), "german_date": dates.de_date(now.date()), "alarm": reminders.next_text(reminders.load(db), now),
        "has_key": State.client.has_any_key(), "signed_in": State.sync.account.signed_in, "done": done, "total": total, "stats": db.summary(),
        "now": _task(following), "can_wait": bool(following) and following.group == plan.PRACTICE_GROUP and total - done > 1,
        "groups": [{"id": group, "title": title, "tasks": [_task(task) for task in tasks if task.group == group]} for group, title in plan.GROUPS.items()],
        "road": _road(progress), "coming": views.coming(db, COMING_DAYS), "tomorrow": _tomorrow(), "more": _more(progress), "results": _results(),
    }


def _tomorrow() -> str:
    names = [views.repeat_name(one) for rows in repeat.coming(State.db, 1).values() for one in rows]
    return f"Ertaga takrorlanadi: {', '.join(names)}." if names else "Dam oling, ertaga davom etamiz."


def _more(progress: Progress) -> int:
    """Reja tugagach ham o‘rganmoqchi bo‘lganga navbatdagi dars."""
    lesson = progress.current
    return lesson.number if lesson and progress.is_open(lesson) and not progress.complete else 0


def _road(progress: Progress) -> dict | None:
    """Hozirgi bo‘lak: oldingi oraliq imtihondan keyingisigacha bo‘lgan darslar."""
    if progress.current is None:
        return None
    one = next((one for one in progress.checkpoints if not progress.passed(one)), None)
    lessons = one.lessons if one else progress.lessons[-6:]
    done = f"{progress.level} kursi: {progress.finished_count} / {len(progress.lessons)} dars."
    left = sum(not progress.finished(lesson) for lesson in progress.lessons if lesson.number <= one.number) if one else 0
    if one is None:
        text = f"{done} Oraliq imtihonlarning hammasi o‘tilgan." if progress.checkpoints else done
    else:
        text = f"{done} Oraliq imtihongacha yana {left} ta dars bor." if left else f"{done} Oraliq imtihon vaqti keldi. {progress.promise(one)}".strip()
    return {
        "lessons": [{"number": lesson.number, "state": "done" if progress.finished(lesson) else
                     "now" if lesson is progress.current and progress.is_open(lesson) else "locked"} for lesson in lessons],
        "exam": one and views.checkpoint(progress, one), "text": text,
    }


def _results() -> list[dict]:
    rows = [row for row in State.db.attempts(limit=20) if row["kind"] in KINDS][:5]
    return [{"kind": KINDS[row["kind"]], "title": row["title"], "level": row["level"], "score": row["score"],
             "own": str(row["payload"].get("book", "")).startswith(shelf.ID),  # o‘z kitobida savollar yo‘q, ball ham qo‘yilmaydi
             "when": datetime.fromisoformat(row["created_at"]).strftime("%d.%m %H:%M")} for row in rows]


@api
def next_task() -> dict | None:
    """Natija oynalaridagi “Keyingisi” tugmasi uchun. None: bugungi reja bajarilgan."""
    return _task(plan.now(State.db, plan.today(State.db)))


@api
def task_later(id: str) -> None:
    for task in plan.today(State.db):
        if task.id == id:
            plan.postpone(State.db, task)


@api
def fresh() -> bool:
    return State.fresh
