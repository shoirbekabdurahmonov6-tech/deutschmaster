"""Lug‘at: kartochkalar, takrorlash jadvali, ro‘yxat, xatolar banki va so‘z qo‘shish."""
from __future__ import annotations

from core import content, dates, importer, own_words, repeat, srs
from mobile import views
from mobile.state import State, api, level

SESSION_SIZE = 15  # qo‘shimcha mashqda. Bugungi takror chegaralanmaydi: muddati kelgan hamma so‘z so‘raladi
TODAY = "due"


@api
def word_filters() -> dict:
    return {"topics": content.TOPICS, "check_plural": State.db.setting("check_plural") == "1"}


@api
def words(search: str = "", topic: str = "") -> dict:
    rows = State.db.words(topic=topic, search=search.strip())
    return {"count": len(rows), "words": views.words(State.db, rows[:300])}


@api
def mistakes() -> list[dict]:
    return [{**views.word(row), "answer": row["last_answer"] or ""} for row in State.db.recent_mistakes()]


@api
def word_delete(id: int) -> None:
    State.db.delete_word(id)


@api
def word_add(pos: str, lemma: str, uz: str, article: str = "", plural: str = "", example_de: str = "", topic: str = "KH") -> None:
    State.db.add_word(level=level(), topic=topic, pos=pos, article=article, lemma=lemma, plural=plural, uz=uz, example_de=example_de)


@api
def words_add_list(text: str, topic: str = "KH") -> dict:
    parsed = importer.parse_word_list(text, level(), topic)
    if not parsed.words and not parsed.bad_lines:
        raise ValueError("Avval ro‘yxatni joylang.")
    added = State.db.add_words(parsed.words)
    return {"added": added, "known": len(parsed.words) - added, "bad": parsed.bad_lines, "error": parsed.first_error}


# --- takrorlash ------------------------------------------------------------------------
@api
def cards_today() -> dict:
    """Bugun qaysi darslarning navbati kelgani va keyingi kunlarda nimalar qaytishi."""
    db = State.db
    due = db.count_words(only=TODAY)
    rounds = [f"{one.name} ({one.days[one.number - 1]}-kun)" for one in repeat.schedule(db) if one.is_due and one.kind != repeat.TOPIC]
    text = f"Bugun: {', '.join(rounds)}." if rounds else "Xatolar banki va o‘zingiz qo‘shgan so‘zlar." if due else ""
    return {"due": due, "text": text, "coming": views.coming(db, 14, only_words=True)[:5]}


@api
def schedule() -> dict:
    """Har bir o‘tilgan darsning lug‘ati jadvalda qayerda turgani."""
    db = State.db
    return {"days": views.repeat_days(db, repeat.WORDS), "rows": [
        {"name": f"{one.level}, {one.name}. {one.title}", "done": one.done, "total": one.total, "start": dates.uz_short(one.start), "is_due": one.is_due,
         "due": f"{dates.uz_due(one.due)} ({one.days[one.number - 1]}-kun)" if one.due else ""} for one in repeat.schedule(db) if one.kind != repeat.TOPIC]}


@api
def cards(only: str = TODAY, topic: str = "") -> list[dict]:
    db = State.db
    return [{**views.word(row), "place": own_words.place_name(db, row) or content.TOPICS.get(row["topic"], "")} for row in (db.card_session() if only == TODAY else db.card_session(topic=topic, only=only, limit=SESSION_SIZE))]


@api
def card_check(id: int, answer: str, hint: bool = False, first: bool = True, source: str = "cards") -> dict:
    """source: “cards” takrorlash, “lesson” yangi so‘zlarni yodlash. status “twin”: boshqa to‘g‘ri tarjima yozilgan, xato hisoblanmaydi."""
    db = State.db
    row = db.word(id)
    check = srs.check_answer(answer, row, hint, source == "cards" and db.setting("check_plural") == "1")
    if check.status == "wrong":
        twin = next((other for other in db.synonyms(row) if srs.check_answer(answer, other).is_correct), None)
        if twin:
            return {"status": "twin", "message": f"“{srs.headword(twin)}” ham to‘g‘ri tarjima, lekin bu kartochkada boshqa so‘z so‘ralgan. Yana urinib ko‘ring."}
    if first:
        row = db.review_word(id, check.quality, source, answer.strip(), check.error_type)
    return {"status": check.status, "correct": check.is_correct, "message": "" if check.message == "To‘g‘ri!" else check.message, "word": views.word(row),
            "when": _when(row, check.is_correct, first, source)}


def _when(row: dict, ok: bool, first: bool, source: str) -> str:
    """Kartochka tagidagi yozuv: so‘z keyingi safar qachon so‘raladi."""
    if not ok:
        return "Bu so‘z hozir yana bir marta chiqadi."
    if not first:
        return "Endi esda qoldi."
    if source == "lesson":
        return ""
    day = repeat.next_days(State.db, [row])[row["id"]]
    return f"Keyingi takror: {dates.uz_due(day)}." if day else "Hamma takrori tugadi, bu so‘z boshqa so‘ralmaydi."
