"""Mening so‘zlarim: dars, suhbat mavzusi yoki grammatika videosining o‘zida qo‘shilgan so‘zlar. Qoidasi core/own_words.py da, ko‘rinishi js/own.js da."""
from __future__ import annotations

from core import own_words, srs
from core.own_words import Spot
from mobile import views
from mobile.course_pages import lesson_of
from mobile.state import State, api
from mobile.video_pages import unit_of


def spot_of(lesson: int = 0, level: str = "", unit: int = 0, video: int = 0) -> Spot | None:
    if unit:
        return own_words.of_unit(unit_of(unit).number)
    if video:
        return own_words.of_video(video)
    return own_words.of_lesson(lesson_of(lesson, level).level, lesson) if lesson else None


def _shown(word: dict) -> dict:
    """Topilgan so‘z: ro‘yxatda ko‘rinishi va own_add ga qaytariladigan o‘zi (raw)."""
    return {"full": srs.full_form(word), "uz": word["uz"], "article": word["article"], "raw": word}


@api
def own_list(spot: dict) -> dict:
    db, place = State.db, spot_of(**spot)
    return {"name": place.name, "course": [views.word(row) for row in own_words.course(db, place)], "mine": [views.word(row) for row in own_words.mine(db, place)]}


@api
def own_find(spot: dict, text: str) -> dict:
    """how: exact, form, uzbek, close, ai yoki bo‘sh. words bo‘sh bo‘lsa, draft bilan qo‘lda to‘ldiriladi."""
    found = own_words.look_up(State.db, State.engine, spot_of(**spot), text)
    return {"words": [_shown(word) for word in found.words], "how": found.how, "draft": found.draft, "problem": found.problem, "has_key": State.client.has_any_key()}


@api
def own_add(spot: dict, word: dict) -> dict:
    result = own_words.add(State.db, spot_of(**spot), word)
    text = {own_words.HERE: "Bu so‘z shu mavzuda allaqachon bor.", own_words.KNOWN: "Lug‘atda bor edi, mavzuga ulandi, ertadan so‘raladi."}.get(result, "Qo‘shildi, ertadan so‘raladi.")
    return {"added": result != own_words.HERE, "text": f"“{srs.headword(word)}”: {word['uz']}. {text}"}


@api
def own_remove(spot: dict, id: int) -> str:
    word = State.db.word(id)
    if word is None:
        return ""
    deleted = own_words.remove(State.db, spot_of(**spot), word)
    return f"“{srs.headword(word)}” olib tashlandi." if deleted else f"“{srs.headword(word)}” mavzudan olindi, lug‘atda qoldi."
