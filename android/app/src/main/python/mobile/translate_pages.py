"""Tarjima arenasi: nemischa matnni gapma-gap o‘zbekchaga o‘girish. Matnlar, navbat va baholash qoidasi core/translation.py da."""
from __future__ import annotations

from core import content, exercises, srs, translation
from core.translation import Text
from mobile.state import State, api, level

GROUPS = {"ertak": "Ertaklar", "hikoya": "Hikoyalar", "gazeta": "Gazeta xabarlari"}


@api
def translate_home(chosen: str = "") -> dict:
    db, chosen = State.db, chosen or level()
    scores, following = translation.scores(db), translation.suggestion(db)
    return {
        "levels": list(content.ACTIVE_LEVELS), "level": chosen, "next": _head(following) if following and chosen == level() else None,
        "groups": [{"title": title, "texts": [_row(text, scores.get(text.id)) for text in translation.texts(chosen) if text.kind == kind]}
                   for kind, title in GROUPS.items()],
    }


def _head(text: Text) -> dict:
    name, icon = translation.KINDS[text.kind]
    return {"id": text.id, "title": text.title, "title_uz": text.title_uz, "icon": icon, "note": f"{name}, {text.level}, {len(text.lines)} ta gap"}


def _row(text: Text, best: int | None) -> dict:
    opened = translation.is_ready(text, State.db)
    note = f"Eng yaxshi natija {best} %" if best is not None else f"{len(text.lines)} ta gap" if opened else f"{text.lesson}-darsdan keyin ochiladi"
    return {**_head(text), "open": opened, "note": f"{text.title_uz}. {note}" if opened else note, "best": best, "level": text.level, "lesson": text.lesson,
            "stars": exercises.stars(best) if best is not None else 0}


def text_of(id: str) -> Text:
    found = next((text for text in translation.texts(id.partition("/")[0].upper()) if text.id == id), None)
    if found is None:
        raise ValueError("Bu matn topilmadi.")
    return found


@api
def translate_open(id: str) -> dict:
    text = text_of(id)
    return {**_head(text), "level": text.level, "lines": [line.de for line in text.lines], "has_key": State.client.has_any_key()}


@api
def translate_check(id: str, answers: list[str]) -> dict:
    """AI butun matnni bitta so‘rovda baholaydi. Tushunilmagan so‘zlar ertaga kartochkada so‘raladi."""
    text = text_of(id)
    grade = State.engine.check_translation(text, answers)
    words = translation.remember(State.db, text, [line["missed"] for line in grade["lines"]])
    lines = [{**line, "better": line["better"] or ("" if line["result"] == "full" else text.lines[place].uz[0])} for place, line in enumerate(grade["lines"])]
    names = ", ".join(f"{srs.headword(word)} ({srs.meanings(word['uz'])[0]})" for word in words)
    return {**translate_finish(id, [line["result"] for line in lines]), "lines": lines, "summary": grade["summary"], "words": names}


@api
def translate_compare(id: str, answers: list[str]) -> list[dict]:
    """Kalit yoki internet yo‘q: namuna va taxminiy baho, uni o‘quvchining o‘zi tasdiqlaydi yoki almashtiradi."""
    return [{"model": line.uz[0], "guess": translation.guess(answer, line.uz)} for line, answer in zip(text_of(id).lines, answers)]


@api
def translate_finish(id: str, results: list[str]) -> dict:
    points = translation.finish(State.db, text_of(id), results)
    return {"score": points, "stars": exercises.stars(points), "missed": [], "title": f"{len(results)} ta gapdan {results.count('full')} tasi to‘g‘ri tarjima qilindi"}
