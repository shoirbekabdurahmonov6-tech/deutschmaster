"""Video darslar: grammatika kursi, suhbat kursi va foydalanuvchining o‘z videolari. Tartib va navbat qoidasi core/videos.py da."""
from __future__ import annotations

from core import content, course, dates, own_words, repeat, video_info, videos
from core.progress import Progress, Step
from core.videos import GrammarVideo, Unit
from mobile import views
from mobile.course_pages import notes_of, video
from mobile.state import State, api, level


@api
def video_home() -> dict:
    return {"grammar": _grammar(), "talk": _talk(), "own": [
        {"id": row["id"], "title": row["title"], "url": row["url"], "level": row["level"], "topic": content.TOPICS.get(row["topic"], ""), "notes": row["notes"],
         "watched": bool(row["watched"])} for row in videos.own(State.db)]}


@api
def videos_opened() -> dict:
    """Ochilgan darslar va suhbat mavzularining videolari. links: hammasini ketma-ket ochadigan pleylistlar."""
    db = State.db
    watched, groups = db.watched_urls(), []
    for title, rows in (("Kurs darslari", videos.opened(db)), ("Suhbat mavzulari", videos.opened_units(db))):
        if rows:
            groups.append({"title": title, "links": videos.playlists(address for one in rows for address, _name in one.videos), "rows": [_opened(one, watched) for one in rows]})
    return {"offline": videos.OFFLINE_NOTE, "groups": groups}


def _opened(one: videos.Opened, watched: set[str]) -> dict:
    names = [name for _address, name in one.videos]
    note = "Kursda bu mavzuga video yo‘q, dars ochiladi" if not names else names[0] if len(names) == 1 else f"{len(names)} ta video: {names[0]}"
    return {"name": one.name, "note": note, "level": one.level, "number": one.number, "url": videos.playlists(address for address, _name in one.videos)[0] if names else "",
            "seen": bool(names) and all(address in watched for address, _name in one.videos)}


# --- grammatika kursi ------------------------------------------------------------------
def _grammar() -> dict:
    db = State.db
    watched, following, scores, rows = db.watched_urls(), videos.next_grammar(db), videos.extra_scores(db), []
    for one in videos.grammar():
        extra, place = videos.extras().get(one.number), _places(one)
        note = f"{place}, savollar {scores[one.number]} %" if one.number in scores else f"{place}, {len(extra.items)} ta savol" if extra else place
        rows.append({"number": one.number, "title": one.title, "note": note, "seen": one.url in watched, "ready": True, "now": one is following})
    return {"rows": rows, "done": sum(row["seen"] for row in rows), "next": following.number if following else 0,
            "title": f"{following.number}. {following.title}" if following else "Grammatika kursi to‘liq ko‘rildi",
            "note": f"Navbatdagi video: {videos.TEACHERS['grammar']}, {_places(following)}" if following else f"O‘qituvchi {videos.TEACHERS['grammar']}."}


def _places(one: GrammarVideo) -> str:
    """“A1, 16-dars” yoki darsi bo‘lmasa, “A2, 14-darsdan keyin”"""
    if not one.places:
        place = videos.place(one)
        return f"{place.level}, {place.lesson}-darsdan keyin"
    return " va ".join(f"{place.level}, {place.lesson}-dars" for place in one.places)


@api
def grammar_video(number: int) -> dict:
    db, one, extra = State.db, videos.grammar()[number - 1], videos.extras().get(number)
    place, lessons = videos.place(one), []
    for spot in one.places:
        lesson, state = course.lesson(spot.level, spot.lesson), Progress(db, spot.level)
        note = "" if spot.exact else "Mavzusi yaqin, lekin aynan o‘zi emas. "
        is_open, finished = state.is_open(lesson), state.finished(lesson)
        lessons.append({"level": lesson.level, "number": lesson.number, "title": lesson.title, "open": is_open, "finished": finished, "note": note + (
            "O‘tilgan dars." if finished else "So‘zlari va mashqlari shu darsda." if is_open else "Bu darsga yetganda uning mashqlari ham ochiladi.")})
    return {
        **video(one, "Ibrat Farzandlari."), "number": number, "total": len(videos.grammar()), "teacher": videos.TEACHERS["grammar"], "lessons": lessons,
        "rule": [list(block) for block in extra.blocks] if extra else [], "questions": len(extra.items) if extra else 0,
        "answered": number in videos.extra_scores(db), "seen": one.url in db.watched_urls(), "notes": notes_of(one.url),
        "topic": course.lesson(place.level, place.lesson).topic, "level": place.level,
    }


@api
def grammar_watch(number: int, seen: bool) -> None:
    one = videos.grammar()[number - 1]
    place = videos.place(one)
    State.db.watch_video(one.url, one.title, course.lesson(place.level, place.lesson).topic, place.level, seen)


# --- suhbat kursi ------------------------------------------------------------------------
def _talk() -> dict:
    db, teacher = State.db, f"O‘qituvchi {videos.TEACHERS['talk']}."
    steps, following, rows = db.lesson_steps(videos.STEPS), videos.suggestion(db), []
    repeats = {one.lesson: one for one in repeat.schedule(db, repeat.TALK)}
    for one in videos.units():
        seen, ready = videos.step_done(steps, one), one is following or videos.is_ready(one, db)
        words = f"{len(one.words)} ta so‘z" if one.words else "takrorlash"
        if seen:
            due = repeats[one.number].due if one.number in repeats else None
            note = f"Lug‘at takrori: {dates.uz_due(due)}" if due else "O‘tildi"
        elif videos.VIDEO in steps.get(one.number, {}):
            note = f"Videosi ko‘rildi, endi {words}"
        else:
            note = f"{one.title_de}, {words}" if ready else f"{one.level}, {one.lesson}-darsdan keyin"
        rows.append({"number": one.number, "title": one.title, "note": note, "seen": seen, "ready": ready, "now": one is following})
    left = next((one for one in videos.units() if not videos.step_done(steps, one)), None)
    if following:
        words = f"video, {len(following.words)} ta so‘z va ustoz bilan suhbat" if following.words else "video va ustoz bilan suhbat"
        title, note = f"{following.number}. {following.title}", f"Navbatdagi mavzu: {words}. {teacher}"
    elif left:
        title = f"Keyingi mavzu: {left.title}"
        note = f"U {left.level}, {left.lesson}-darsdan keyin keladi: o‘shanda kerakli so‘zlarni bilasiz. {teacher}"
    else:
        title, note = "Suhbat kursi to‘liq o‘tildi", teacher
    return {"rows": rows, "done": sum(row["seen"] for row in rows), "next": following.number if following else 0, "title": title, "note": note}


def unit_of(number: int) -> Unit:
    found = videos.unit(number)
    if found is None:
        raise ValueError("Bu suhbat mavzusi topilmadi.")
    return found


def _unit_steps(one: Unit) -> dict:
    count = len(one.words) + len(own_words.mine(State.db, own_words.of_unit(one.number)))
    steps = [Step(videos.VIDEO, "Video", "square-play"),
             *([Step(videos.WORDS, f"Yangi so‘zlar: {count} ta", "layers")] if count else []), Step(videos.TALK, "Ustoz bilan suhbat", "mic")]
    done = set(State.db.lesson_steps(videos.STEPS).get(one.number, {}))
    return {"steps": views.steps(steps, done), "next": next((step.id for step in steps if step.id not in done), steps[0].id),
            "finished": all(step.id in done for step in steps)}


@api
def unit(number: int) -> dict:
    one, db = unit_of(number), State.db
    first = one.videos[0]
    notes = [f"Ibrat Farzandlari, intensiv kurs, {first.number}-video, o‘qituvchi {videos.TEACHERS['talk']}.",
             *(f"{item.number}-video, shu mavzuning davomi" for item in one.videos[1:])]
    return {
        "number": number, "title": one.title, "title_de": one.title_de, "level": one.level, "lesson": one.lesson, "topic": one.topic,
        "videos": [video(item, note) for item, note in zip(one.videos, notes)], "review": ", ".join(one.review), "notes": notes_of(first.url),
        "phrases": [{"de": german, "uz": uzbek} for german, uzbek in one.phrases],
        "days": views.repeat_days(db, repeat.TALK), "has_key": State.client.has_any_key(), **_unit_steps(one),
    }


@api
def unit_finish(number: int, step: str, score: int = 100) -> dict:
    State.db.finish_step(videos.STEPS, number, step, score)
    return _unit_steps(unit_of(number))


# --- foydalanuvchining o‘z videolari --------------------------------------------------------
@api
def video_add(url: str) -> None:
    address = video_info.normalize_url(url)
    State.db.add_video(address, video_info.fetch_title(address) or "Nomsiz video", "KH", level())


@api
def video_save(id: int, notes: str, watched: bool) -> None:
    row = State.db.video(id)
    if row:
        State.db.update_video(id, title=row["title"], topic=row["topic"], level=row["level"], notes=notes, watched=watched)


@api
def video_delete(id: int) -> None:
    State.db.delete_video(id)
