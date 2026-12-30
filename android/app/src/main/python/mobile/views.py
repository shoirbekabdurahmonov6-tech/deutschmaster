"""core/ obyektlarini sahifalar tushunadigan oddiy lug‘atlarga aylantirish."""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from core import content, dates, exercises, progress, repeat, srs
from core.items import Item, segments
from core.progress import Step

if TYPE_CHECKING:
    from core.database import Database

Results = list[tuple[Item, bool]]


def rich(text: str) -> list[list[str]]:
    return [list(pair) for pair in segments(text)]


def block(row: tuple) -> dict:
    """Grammatika bo‘lagi. example: [nemischa, o‘zbekcha], table: qatorlar, qolganida bitta matn."""
    kind, *parts = row
    if kind == "table":
        return {"kind": kind, "rows": [[rich(cell) for cell in line] for line in parts[0]]}
    if kind == "example":
        return {"kind": kind, "de": rich(parts[0]), "uz": rich(parts[1]), "say": "".join(text for text, _style in segments(parts[0]))}
    return {"kind": kind, "text": rich(parts[0])}


def item(one: Item, seed: int = 0) -> dict:
    return {
        "kind": one.kind, "prompt": one.prompt, "options": list(one.options), "answer": one.answers[0], "note": one.note, "hint": one.hint,
        "title": one.title, "lesson": one.lesson, "sound": list(one.sound), "own_sound": bool(one.say), "text": rich(one.text),
        "chips": exercises.chips(one, seed) if one.kind == "order" else [],
    }


def score_of(results: Results) -> int:
    return round(sum(ok for _item, ok in results) / len(results) * 100) if results else 0


def result(results: Results, score: int | None = None) -> dict:
    """Natija kartochkasi uchun: ball, yulduzlar va xato savollar."""
    score = score_of(results) if score is None else score
    return {"score": score, "good": sum(ok for _item, ok in results), "total": len(results), "stars": exercises.stars(score),
            "passed": score >= exercises.PASS_SCORE,
            "missed": [{"text": exercises.spoken(one) or (f"{srs.clean(one.prompt)}: {one.answers[0]}" if one.prompt else one.answers[0]), "note": one.note}
                       for one, ok in results if not ok][:8]}


def steps(rows: list[Step], done: set[str]) -> list[dict]:
    return [{"id": one.id, "title": one.title, "name": one.name, "icon": one.icon, "group": one.group, "need": one.need, "done": one.id in done} for one in rows]


# --- so‘zlar ---------------------------------------------------------------------------
def words(db: Database, rows: list[dict]) -> list[dict]:
    """state: so‘z keyingi safar qachon so‘raladi."""
    days = repeat.next_days(db, rows)
    return [{**word(row), "state": review_state(row, days)} for row in rows]


def word(row: dict) -> dict:
    topic = content.TOPICS.get(row["topic"], row["topic"])
    return {
        "id": row["id"], "head": srs.headword(row), "full": srs.full_form(row), "article": row["article"], "pos": row["pos"], "lemma": row["lemma"],
        "uz": row["uz"], "short": (srs.meanings(row["uz"]) or [row["uz"]])[0], "example_de": row["example_de"], "example_uz": row["example_uz"],
        "level": row["level"], "pos_name": content.POS.get(row["pos"], ""), "in_mistakes": bool(row["in_mistakes"]),
        "place": f"{row['lesson']}-dars" if row["lesson"] else f"{row['unit']}-suhbat" if row["unit"] else topic,
        "speak": f"{srs.headword(row)}. {row['example_de']}" if row["example_de"] else srs.headword(row),
    }


def review_state(row: dict, days: dict[int, date | None]) -> str:
    if row["in_mistakes"]:
        return "Xatolar bankida"
    if row["id"] not in days:
        return "Yangi"
    day = days[row["id"]]
    return dates.uz_due(day).capitalize() if day else "Takrori tugagan"


# --- takrorlash jadvali --------------------------------------------------------------------
def repeat_name(one: repeat.Repeat) -> str:
    """“3-dars lug‘ati (7-kun)” yoki “3-dars mavzusi (2-kun)”"""
    return f"{one.name} {'mavzusi' if one.kind == repeat.TOPIC else 'lug‘ati'} ({one.days[one.number - 1]}-kun)"


def coming(db: Database, days: int, only_words: bool = False) -> list[dict]:
    """Yaqin kunlarda qaytadigan darslar: [{"day": "ertaga", "text": "3-dars (7-kun), …"}]"""
    found = []
    for day, rows in sorted(repeat.coming(db, days).items()):
        names = [f"{one.name} ({one.days[one.number - 1]}-kun)" for one in rows if one.kind != repeat.TOPIC] if only_words else list(map(repeat_name, rows))
        if names:
            found.append({"day": dates.uz_due(day), "text": ", ".join(names)})
    return found


def repeat_days(db: Database, kind: str) -> str:
    """“1, 3, 7, 14, 30, 70-kun”"""
    return f"{', '.join(map(str, db.repeat_days(kind)))}-kun"


def checkpoint(state: progress.Progress, one) -> dict:
    return {"level": one.level, "number": one.number, "first": one.first, "title": one.title, "lessons": len(one.lessons), "score": state.score(one),
            "passed": state.passed(one), "ready": state.is_ready(one), "promise": state.promise(one)}
