"""Lesen va Hören: uzun matnlar. Matn va natijalar core/longtext.py da, ko‘rinishi web/js/longtext.js da."""
from __future__ import annotations

from core import content, exercises, longtext
from core.items import radio
from core.longtext import GAPS, LongText
from mobile import views
from mobile.state import State, api
from mobile.state import level as now_level


def _text(text_id: str) -> LongText:
    found = longtext.find(text_id)
    if found is None:
        raise ValueError("Bu matn topilmadi.")
    return found


def _place(one: LongText) -> dict:
    done = longtext.scores(State.db, one.section, one.level).get(one.number, {})
    return {"scores": done, "next": longtext.next_part(one, done), "mean": longtext.total(one, done)}


@api
def longtexts(section: str, level: str = "") -> dict:
    """Daraja matnlari. level bo‘sh bo‘lsa, navbatdagi matnning darajasi."""
    following = longtext.suggestion(State.db, section)
    level = level or (following[0].level if following else now_level())
    rows = [(one, _place(one)) for one in longtext.texts(section, level)]
    return {"level": level, "levels": list(content.ACTIVE_LEVELS),
            "following": following and {"id": following[0].id, "part": following[1], "title": following[0].title, "title_uz": following[0].title_uz},
            "texts": [{"id": one.id, "title": one.title, "title_uz": one.title_uz, "lesson": one.lesson, "size": one.size, "ready": longtext.is_ready(one, State.db),
                       "done": len(state["scores"]), "parts": len(one.parts), "mean": state["mean"], "stars": exercises.stars(state["mean"] or 0)}
                      for one, state in rows]}


@api
def longtext_open(id: str) -> dict:
    one = _text(id)
    return {"id": one.id, "section": one.section, "level": one.level, "title": one.title, "title_uz": one.title_uz, "about": one.about, "size": one.size,
            "sections": [{"part": str(part.number), "title": part.title, "title_uz": part.title_uz, "lines": list(part.lines), "text": part.text, "uz": part.uz,
                          "questions": [radio(item) for item in part.questions]} for part in one.sections], **_place(one)}


@api
def longtext_done(id: str, part: str, score: int, answers: list[int]) -> dict:
    one = _text(id)
    longtext.save(State.db, one, part, score, answers)
    return _place(one)


@api
def longtext_gaps(id: str) -> dict:
    """Matn bo‘sh joylari bilan, stage.js dagi runCloze uchun. Hören’da eshittiriladigan qismlari ham beriladi."""
    one, gaps = _text(id), _text(id).gaps
    return {"level": one.level, "number": one.number, "title": one.title, "parts": list(gaps.parts), "bank": gaps.bank(), "extra": len(gaps.extra), "uz": gaps.uz,
            "sections": [list(part.lines) for part in one.sections] if one.section == longtext.HOEREN else None}


@api
def longtext_check(id: str, answers: list[str]) -> dict:
    one = _text(id)
    results = one.gaps.check(answers)
    result = views.result(results)
    longtext.save(State.db, one, GAPS, result["score"], [item.answers[0] for item, ok in results if not ok])
    return {**result, "gaps": [{"ok": ok, "answer": item.answers[0]} for item, ok in results], "text": one.gaps.text, **_place(one)}
