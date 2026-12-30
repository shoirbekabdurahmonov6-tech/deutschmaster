"""“Kamchiliklarim”: hisobi core/weakness.py da, ko‘rinishi web/js/weakness.js da. Mashqi: exercise_start(type="weak")."""
from __future__ import annotations

from datetime import date

from core import content, course, dates, exercises, srs, weakness
from mobile.state import State, api
from mobile.state import level as now_level


def _right(item) -> str:
    """Xato qilingan savolning to‘g‘ri ko‘rinishi: to‘liq gap yoki “savol: javob”."""
    return exercises.spoken(item) or f"{srs.clean(item.prompt)}: {item.answers[0]}"


@api
def weakness_report(level: str = "") -> dict:
    """Har 10 darsdan keyingi xulosa shu sahifa ochilganda tarixga yoziladi."""
    db, level = State.db, level or now_level()
    one = weakness.report(db, level)
    change = weakness.save(db, one) if weakness.due(db, level) else None
    left = weakness.EVERY - one.lessons % weakness.EVERY
    return {
        "level": level, "levels": content.levels_up_to(now_level()), "lessons": one.lessons, "text": one.text, "change": change, "weak": len(one.weak),
        "left": min(left, len(course.lessons(level)) - one.lessons), "names": ", ".join(topic.title for topic in (one.weak or one.topics)[:3]),
        "skills": [{"title": skill.title, "score": skill.score, "note": skill.note, "page": skill.page} for skill in one.skills],
        "topics": [{"level": topic.level, "lesson": topic.lesson, "title": topic.title, "weak": topic.weak, "note": topic.note, "page": topic.page,
                    "context": topic.context, "samples": list(map(_right, topic.samples)), "words": list(map(srs.full_form, topic.words[:6]))} for topic in one.topics],
        "history": [{"title": row["title"], "day": dates.uz_date(date.fromisoformat(row["created_at"][:10])), "weak": len(row["payload"]["weak"])}
                    for row in weakness.summaries(db, level)],
    }
