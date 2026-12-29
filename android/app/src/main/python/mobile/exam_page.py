"""Imtihon: variantlar, topshirish va natija. Ballash qoidasi core/exam.py da."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from core import course, exam, exercises
from core.ai_client import AIError
from core.exam import FULL, Attempt, Part, Teil, Unit
from mobile.state import State, api, level

_run: dict = {}  # joriy topshirish: {"attempt": Attempt, "notes": {...}}


def _level() -> str:
    """Shu darajaning imtihoni hali yo‘q bo‘lsa, oldingi daraja imtihoni topshiriladi."""
    return exam.level_for(level())


@api
def exam_hub() -> dict:
    chosen = _level()
    form, best = exam.FORMATS[chosen], exam.best_scores(State.db.attempts("exam", exam.HISTORY), chosen)
    opened, total = State.db.open_lesson(), len(course.lessons(chosen))
    return {
        "level": chosen, "course": level(),
        "name": form.name, "rule": form.rule, "pass_score": form.pass_score, "minutes": form.minutes, "open_lesson": opened, "lessons": total,
        "passed": exam.passed(best, chosen), "suggested": exam.suggestion(chosen, best)[0].number,
        "variants": [{"number": one.number, "title": one.title, "full": best.get((one.number, FULL)), "sections": [
            {"id": section.id, "title": section.title, "uz": section.uz, "minutes": section.minutes, "icon": section.icon,
             "best": best.get((one.number, section.id))} for section in form.sections]} for one in exam.variants(chosen)],
    }


@api
def exam_start(variant: int, section: str = "") -> dict:
    attempt = Attempt(exam.variant(_level(), variant), section)
    _run.clear()
    _run.update(attempt=attempt, notes={})
    return {"title": attempt.variant.title, "sections": [{
        "id": one.id, "title": one.title, "uz": one.uz, "minutes": one.minutes, "icon": one.icon, "nonstop": not section and one.id in attempt.format.nonstop,
        "points": sum(unit.most for part in attempt.variant.of(one.id) for unit in part.units),
        "teile": [{"view": teil.view, "title": teil.title, "note": teil.note, "plays": teil.plays, "words": teil.words, "least": teil.least, **_part(attempt, part, teil)}
                  for teil, part in zip(one.teile, attempt.variant.of(one.id))]} for one in attempt.sections]}


def _part(attempt: Attempt, part: Part, teil: Teil) -> dict:
    # “Kim aytdi?” savollarida variantlar hamma savolda bir xil: o‘rni almashmaydi
    steady = teil.view == "match" or len(part.units) > 1 and len({unit.item.options if unit.item else () for unit in part.units}) == 1
    return {
        "key": part.key, "text": part.text, "points": list(part.points), "keys": attempt.keys(part),
        "passages": [{"key": one.key, "text": one.text, "say": list(one.say), "units": [_unit(attempt, unit, teil, steady) for unit in one.units]}
                     for one in part.passages],
        "cards": [{"letter": letter, "title": title, "text": text} for letter, title, text in part.cards],
        "fields": [{"name": name, "value": value, "key": unit.key if unit else ""} for name, value, unit in part.fields],
        "units": [_unit(attempt, unit, teil, steady) for unit in part.units] if teil.view == "speaking" else [],
    }


def _unit(attempt: Attempt, unit: Unit, teil: Teil, steady: bool) -> dict:
    shown = {"key": unit.key, "title": unit.title}
    if unit.item:
        item = unit.item if steady else exercises.shuffled(unit.item, attempt.seed)
        names = teil.names if item.kind == "truefalse" else {}
        shown.update(options=[{"value": option, "text": names.get(option, option)} for option in item.options])
    if unit.task:
        shown.update(kind=unit.task.kind, card=unit.task.card, heard=unit.task.heard, most=unit.most)
    return shown


@api
def exam_submit(answers: dict[str, str]) -> dict:
    """Aniq javoblar shu yerda, xat va gapirish AI da baholanadi. AI ishlamasa, o‘quvchi o‘zi baholaydi."""
    attempt: Attempt = _run["attempt"]
    attempt.answers.update(answers)
    attempt.check()
    waiting, error = list(attempt.waiting()), ""

    def grade(group: str) -> str:
        try:
            _run["notes"][group] = State.engine.grade_exam(attempt, group)
            return ""
        except AIError as problem:
            return str(problem)

    if waiting:
        with ThreadPoolExecutor(len(waiting)) as pool:
            error = next(filter(None, pool.map(grade, waiting)), "")
    left = attempt.waiting()
    if not left:
        return _finish()
    rows = []
    for group, units in left.items():
        letter = attempt.letter(group)
        if letter:
            rows.append({"title": attempt.group_name(group), "mine": attempt.answers[letter.key], "model": letter.model, "units": [{"key": u.key, "title": u.title} for u in units]})
        else:
            rows += [{"title": f"{u.title}: {u.task.card}", "mine": attempt.answers[u.key], "model": u.task.model,
                      "units": [{"key": u.key, "title": "Topshiriq bajarildimi?"}]} for u in units]
    return {"self": rows, "error": error}


@api
def exam_self(shares: dict[str, float]) -> dict:
    attempt: Attempt = _run["attempt"]
    for units in attempt.waiting().values():
        for unit in units:
            attempt.mark(unit, float(shares[unit.key]), "O‘zingiz baholadingiz.", unit.task.model if unit.task else "")
    return _finish()


def _finish() -> dict:
    attempt: Attempt = _run["attempt"]
    notes, full, score = _run["notes"], attempt.mode == FULL, attempt.score()
    name = attempt.variant.title if full else f"{attempt.variant.title}, {attempt.sections[0].title}"
    State.db.add_attempt("exam", attempt.variant.level, name, score, attempt.payload())
    german, uzbek = attempt.format.grade(score)
    weakest = attempt.weakest()
    points, most = attempt.points(weakest.id)
    total, highest = attempt.certificate([one.id for one in attempt.sections])
    return {
        "name": name, "full": full, "score": score, "certificate": {"points": total, "most": highest, "sections": {one.id: attempt.certificate([one.id])[0] for one in attempt.sections}, "each": attempt.format.most}, "passed": attempt.passed, "grade": f"{german} ({uzbek})",
        "rule": attempt.format.rule if full else f"O‘tish chegarasi {attempt.format.pass_score} %.",
        "notes": [{"title": attempt.group_name(group), "text": note["summary"]} for group, note in notes.items() if note.get("summary")],
        "variant": attempt.variant.number, "mode": "" if full else attempt.mode,
        "weakest": {"id": weakest.id, "title": weakest.title, "uz": weakest.uz, "page": weakest.page} if points < most * 0.9 else None, "review": weakest.id,
        "sections": [{"id": one.id, "title": one.title, "uz": one.uz, "points": attempt.points(one.id)[0], "most": attempt.points(one.id)[1],
                      "review": _review(attempt, one.id, notes)} for one in attempt.sections],
    }


def _review(attempt: Attempt, section: str, notes: dict) -> list[dict]:
    """Bo‘limdagi xato va baholangan javoblar. To‘g‘ri topilgan test savollari ko‘rsatilmaydi."""
    rows, read = [], None
    for part in attempt.variant.of(section):
        if attempt.is_letter(part):
            marks = [(unit, attempt.marks[unit.key]) for unit in part.units]
            lines = [[f"{unit.title} ({mark.points:g} / {unit.most:g} ball)", mark.comment, ""] for unit, mark in marks]
            lines.append(["Sizning matningiz", attempt.answers.get(part.key, "").strip() or "—", ""])
            if notes.get(part.key, {}).get("corrected"):
                lines.append(["Tuzatilgan varianti", notes[part.key]["corrected"], "good"])
            lines.append(["Namuna", part.model, "good"])
            rows.append({"head": f"Teil {part.number}, yozma ish", "points": sum(mark.points for _unit, mark in marks), "most": sum(unit.most for unit in part.units),
                         "text": part.text, "points_list": list(part.points), "say": [], "title": "", "lines": lines, "comment": ""})
            continue
        names = attempt.teil(part).names
        for number, unit in enumerate(part.units, 1):
            mark, given = attempt.marks[unit.key], attempt.answers.get(unit.key, "").strip()
            if not unit.task and mark.points >= unit.most:
                continue
            row = {"head": f"Teil {part.number}, {number}-topshiriq", "points": mark.points, "most": unit.most, "comment": mark.comment, "text": "", "say": []}
            if unit.task:
                row.update(title=f"{unit.title}: {unit.task.card}", lines=[["Sizning javobingiz", given or "—", ""], ["Namuna", mark.better or unit.task.model, "good"]])
            else:
                right = unit.item.answers[0]
                passage = next((one for one in part.passages if unit in one.units), None)
                if passage and passage is not read:  # uzun matn bir marta, shu matndagi birinchi xato ustida chiqadi
                    read = passage
                    row.update(text=passage.text, say=list(passage.say))
                row.update(title=unit.title, lines=[["Sizning javobingiz", names.get(given) or part.named(given) or "—", "bad"],
                                                    ["To‘g‘ri javob", names.get(right) or part.named(right), "good"]])
            rows.append(row)
    return rows
