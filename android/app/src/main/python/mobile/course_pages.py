"""Kurs: yo‘l xaritasi va dars bosqichlari. Mavzu takrori va oraliq imtihon stage_pages.py da."""
from __future__ import annotations

from core import content, course, dates, discovery, exam, exercises, flow, progress, repeat, srs, video_info, videos
from core.ai_client import AIError
from core.progress import TALK, TEST, VIDEO, Progress
from mobile import views
from mobile.state import State, api
from mobile.state import level as now_level

STAGES = {
    "A1.1": "Birinchi qadamlar", "A1.2": "Kundalik hayot", "A1.3": "Erkin suhbat sari",
    "A2.1": "Hikoya va sabablar", "A2.2": "Taqqoslash va tasvirlash", "A2.3": "Rejalar va muloyim nutq",
    "B1.1": "Hikoya qilish", "B1.2": "Shart va jarayonlar", "B1.3": "Fikr bildirish va rasmiy xat",
    "B2.1": "Taxmin va birovning gapi", "B2.2": "Yozma va rasmiy uslub", "B2.3": "Ravon nutq va insho",
}


@api
def course_path() -> dict:
    db, state = State.db, Progress(State.db, now_level())
    current, one = state.current, state.checkpoint
    repeats = {(row.kind, row.lesson): row for row in repeat.schedule(db) if row.level == state.level and row.kind != repeat.TALK}
    stages: dict[str, list[dict]] = {}
    for lesson in state.lessons:
        finished, is_open, after = state.finished(lesson), state.is_open(lesson), state.checkpoint_after(lesson)
        note = _repeat_note(repeats.get((repeat.TOPIC, lesson.number)), repeats.get((repeat.WORDS, lesson.number))) if finished else ""
        stages.setdefault(lesson.stage, []).append({
            "number": lesson.number, "title": lesson.title, "note": note or lesson.title_de, "finished": finished, "open": is_open,
            "current": lesson is current and is_open and not state.complete, "stars": state.stars(lesson), "exam": after and views.checkpoint(state, after)})
    due = repeat.due(db, repeat.TOPIC)
    waiting = one and current and (not state.is_open(current) or state.finished(current))
    return {
        "level": state.level, "levels": list(content.ACTIVE_LEVELS), "complete": state.complete, "after": _after(state.level),
        "weak": len(progress.weak_items(db)), "due": len(due), "topic": {"level": due[0].level, "number": due[0].lesson, "title": due[0].title} if due else None,
        "stages": [{"id": stage, "title": STAGES.get(stage, ""), "done": sum(row["finished"] for row in rows), "lessons": rows} for stage, rows in stages.items()],
        "exam": views.checkpoint(state, one) if waiting else None,
        "current": current and {"number": current.number, "title": current.title, "share": state.share(current), "step": state.next_step(current).title},
    }


def _repeat_note(topic: repeat.Repeat | None, words: repeat.Repeat | None) -> str:
    """O‘tilgan darsning yozuvi: “Mavzu ertaga, lug‘at 29-dekabr” yoki ikkalasi bir kunda bo‘lsa, “Takror: ertaga”."""
    days = {name: dates.uz_due(one.due) for name, one in (("mavzu", topic), ("lug‘at", words)) if one and one.due}
    if len(days) == 2 and len(set(days.values())) == 1:
        return f"Takror: {days['mavzu']}"
    return ", ".join(f"{name} {day}" for name, day in days.items()).capitalize() if days else "To‘liq mustahkamlangan" if topic and words else ""


def _after(level: str) -> dict:
    """Daraja tugagandan keyin nima taklif qilinadi."""
    return {"level": level, "following": content.next_level(level), "exam": exam.level_for(level) == level}


@api
def course_level(level: str) -> None:
    """Butun ilova shu darajaga o‘tadi: kurs, kunlik vazifalar, eshitish, gap tuzish va lug‘at. Natijalar saqlanadi."""
    if level in content.ACTIVE_LEVELS:
        State.db.set_setting("level", level)


# --- dars -----------------------------------------------------------------------------
def lesson_of(number: int, level: str = "") -> course.Lesson:
    """level bo‘sh bo‘lsa, joriy daraja. Takrorlanadigan dars boshqa darajaniki ham bo‘ladi."""
    found = course.lesson(level or now_level(), number)
    if found is None:
        raise ValueError("Bu dars topilmadi.")
    return found


def lesson_steps(lesson: course.Lesson) -> dict:
    state, rows = Progress(State.db, lesson.level), progress.steps(lesson)
    following, one = course.lesson(lesson.level, lesson.number + 1), state.checkpoint
    shown = views.steps(rows, {step.id for step in rows if state.step_done(lesson, step.id)})
    return {
        "steps": [{**step, "score": state.step_score(lesson, step["id"]), "closed": state.why_closed(lesson, step["id"])} for step in shown], "next": state.next_step(lesson).id,
        "finished": state.finished(lesson), "best": state.done.get(lesson.number, {}).get(TEST, 0), "test_open": state.test_open(lesson),
        "following": following and {"number": following.number, "title": following.title, "open": state.is_open(following)},
        "exam": one and views.checkpoint(state, one), "after": _after(lesson.level),
    }


def video(one: videos.Video, note: str) -> dict:
    return {"id": one.id, "url": one.url, "title": one.title, "note": note}


def _source(one: videos.LessonVideo) -> str:
    note = "" if one.exact else "Aynan shu mavzuga alohida video yo‘q, bu mavzusi yaqin video. "
    return f"{note}Ibrat Farzandlari, {one.number}-video, o‘qituvchi {videos.TEACHERS['grammar']}."


def _videos(one: course.Lesson) -> list[dict]:
    """Kursdagi videolar, birinchisi asosiy. Bo‘lmasa, foydalanuvchi biriktirgani."""
    found = videos.of_lesson(one.level, one.number)
    row = None if found else State.db.lesson_video(one.level, one.number)
    if row:
        return [{"id": video_info.video_id(row["url"]), "url": row["url"], "title": row["title"], "note": "Bu videoni darsga o‘zingiz biriktirgansiz."}]
    return [video(item, _source(item)) for item in found]


def notes_of(url: str) -> str:
    row = State.db.video_by_url(url)
    return row["notes"] if row else ""


@api
def lesson(number: int, level: str = "") -> dict:
    one, db = lesson_of(number, level), State.db
    found, seen = _videos(one), discovery.of(one.level, one.number)
    return {
        "goal": seen.result if seen else "",
        "see": seen and {"title": seen.title, "text": views.rich(seen.text), "plain": seen.plain, "uz": seen.uz},
        "own": {"prompts": flow.own_prompts(one), "sample": flow.own_sample(one), "draft": _draft(one), "words": [srs.headword(word) for word in one.words]},
        "number": one.number, "title": one.title, "title_de": one.title_de, "stage": one.stage, "goals": list(one.goals), "level": one.level, "topic": one.topic,
        "videos": found, "notes": notes_of(found[0]["url"]) if found else "",
        "search_url": "" if videos.of_lesson(one.level, one.number) else video_info.search_url(f"Ibrat Farzandlari nemis tili {one.grammar}"),
        "talk": one.talk, "dialogue": one.dialogue, "blocks": [views.block(row) for row in one.blocks],
        "test_size": exercises.TEST_SIZE, "pass_score": exercises.PASS_SCORE,
        "days": {kind: views.repeat_days(db, kind) for kind in (repeat.WORDS, repeat.TOPIC)}, **lesson_steps(one),
    }


@api
def finish_step(number: int, step: str, score: int = 100, level: str = "") -> dict:
    one = lesson_of(number, level)
    State.db.finish_step(one.level, one.number, step, score)
    if step == VIDEO:
        for found in _videos(one)[:1]:
            State.db.watch_video(found["url"], found["title"], one.topic, one.level)
    return lesson_steps(one)


# --- “O‘zingiz haqingizda” bosqichi: yozma javob ----------------------------------------------
DRAFT = "own_draft"  # sozlama, kompyuterdagi bilan bir xil: birinchi qatori qaysi dars ekani, keyin tugatilmagan matn


def _draft(one: course.Lesson) -> str:
    place, _, text = State.db.setting(DRAFT).partition("\n")
    return text if place == f"{one.level}/{one.number}" else ""


@api
def own_draft(number: int, text: str, level: str = "") -> None:
    one = lesson_of(number, level)
    if text != _draft(one):
        State.db.set_setting(DRAFT, f"{one.level}/{one.number}\n{text}")


@api
def own_check(number: int, text: str, level: str = "") -> list[dict]:
    """Minimal talablar, yozish paytida ham ko‘rinib turadi. Ilovaning o‘zi tekshiradi, internet kerak emas."""
    return [{"text": check.text, "ok": check.ok} for check in flow.check_own(lesson_of(number, level), text)]


@api
def own_send(number: int, text: str, level: str = "") -> dict:
    """Talablar bajarilgan matn. AI tuzatib beradi, u javob bermasa ham bosqich bajariladi: namuna bilan solishtiriladi."""
    one, review, note = lesson_of(number, level), None, "AI kaliti kiritilmagan, shuning uchun matningizni namuna bilan o‘zingiz solishtiring."
    if not all(check.ok for check in flow.check_own(one, text)):
        raise ValueError("Avval to‘rtta talabni bajaring: qaysilari qolgani ko‘rinib turibdi.")
    if State.client.has_any_key():
        try:
            review = State.engine.review_own(one, flow.own_prompts(one), text)
        except AIError:
            note = "AI hozir javob bermadi. Matningiz qabul qilindi, uni namuna bilan solishtiring."
    flow.save_own(State.db, one, text, review)
    State.db.finish_step(one.level, one.number, TALK, 100)
    return {"review": review, "note": "" if review else note, "lesson": lesson_steps(one)}


@api
def lesson_video(number: int, url: str, level: str = "") -> dict:
    """Videosi yo‘q darsga foydalanuvchi topgan videoni biriktiradi."""
    one, address = lesson_of(number, level), video_info.normalize_url(url)
    if not video_info.video_id(address):
        raise ValueError("Bu pleylist havolasi. Bitta videoni ochib, uning havolasini qo‘ying.")
    if not State.db.video_by_url(address):
        State.db.add_video(address, video_info.fetch_title(address) or f"{one.level}, {number}-dars. {one.title}", one.topic, one.level)
    State.db.attach_video(one.level, number, address)
    return lesson(number, one.level)


@api
def save_notes(url: str, notes: str, title: str, topic: str, level: str) -> None:
    State.db.save_video_notes(url, notes, title, topic, level)
