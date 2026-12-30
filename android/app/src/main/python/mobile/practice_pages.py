"""Mashqlar, eshitish o‘yinlari, gap tuzish, ustoz bilan suhbat va ovoz."""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from itertools import count

from core import config, content, course, discovery, exercises, flow, library, listening, own_words, progress, sentences, srs, tts_stt, tutor as replies, videos, weakness, writing_guide
from core.ai_client import AIError
from core.items import Item
from mobile import stage_pages, views
from mobile.course_pages import lesson_of, lesson_steps
from mobile.guide_pages import guide_of, guide_steps
from mobile.own_pages import spot_of
from mobile.state import State, api
from mobile.state import level as now_level
from mobile.video_pages import unit_of

REVIEW_LIMIT = 12
LESSON_ANSWERS = 3  # “suhbat” bosqichi shuncha javobdan keyin bajarilgan hisoblanadi
BATCH = 6  # suhbatda birdaniga mashq qilinadigan so‘zlar


@dataclass
class Session:
    items: list[Item]
    source: dict
    level: str
    first: dict[int, bool] = field(default_factory=dict)
    repeat: bool = True  # maslahat chiqadi va xato savol oxirida qayta so‘raladi


LESSON = {"recall": flow.recall_items, "mixed": flow.mixed_items, "sentences": flow.sentence_items,
          "see": lambda _db, one: list(discovery.of(one.level, one.number).questions)}  # dars bosqichi: savollari
_sessions: dict[int, Session] = {}
_numbers = count(1)


# --- mashq --------------------------------------------------------------------------------
@api
def exercise_start(type: str, lesson: int = 0, number: int = 0, game: str = "", book: str = "", level: str = "", kind: str = "") -> dict:
    """type: exercise (dars mashqi) | test (sinov) | LESSON kalitlari (darsning qolgan bosqichlari) | known (“Bilaman” tekshiruvi) | weak (kamchiliklar) | review (xatolar) | game (eshitish o‘yini) | book (kitobning number-bobi) | video (qo‘shimcha
    grammatika videosi) | guide (yozish darsi, kind: email yoki essay)
    | topic, questions, tasks (boshlangan mavzu takrori yoki oraliq imtihonning qismi, stage_pages.py)"""
    db, title, seed, level = State.db, "", random.randrange(10 ** 6), level or now_level()
    if type == "exercise":
        items = own_words.exercise_items(db, lesson_of(lesson, level), number)
    elif type == "test":
        items = own_words.test_items(db, lesson_of(lesson, level))
    elif type in LESSON:
        items = LESSON[type](db, lesson_of(lesson, level))
    elif type == "known":
        items = flow.known_items(lesson_of(lesson, level))
    elif type == "weak":
        items = weakness.practice(db, weakness.report(db, level))
    elif type in stage_pages.KINDS:
        items, level = stage_pages.run().items[type], stage_pages.run().level
    elif type == "video":
        items, level = list(videos.extras()[number].items), videos.extras()[number].place.level
    elif type == "review":
        items = progress.weak_items(db)[:REVIEW_LIMIT]
    elif type == "guide":
        items = guide_of(kind, level, number).items
    elif type == "book":
        items = list(library.book(book).chapter(number).questions)
    else:
        chosen = listening.game(game)
        if not listening.is_open(chosen, level, db.open_lesson()):
            raise ValueError(f"“{chosen.title}” o‘yini kursda {chosen.opens}-darsga yetganingizda ochiladi.")
        items, title = listening.play(chosen, level, db.open_lesson()), chosen.title
    items = [exercises.shuffled(one, seed) for one in items]
    session, again = next(_numbers), type not in ("test", "known", stage_pages.QUESTIONS, stage_pages.TASKS)
    _sessions[session] = Session(items, {"type": type, "lesson": lesson, "number": number, "game": game, "book": book, "kind": kind, "title": title}, level, repeat=again)
    for old in list(_sessions)[:-8]:
        del _sessions[old]
    return {"session": session, "title": title, "repeat": again, "speak": db.setting("speak_cards") == "1",
            "items": [views.item(one, seed) for one in items]}


def _session(number: int) -> Session:
    if number not in _sessions:
        raise ValueError("Mashq eskirgan. Uni qaytadan oching.")
    return _sessions[number]


def _remember(session: Session, index: int, ok: bool, answer: str) -> None:
    """Faqat birinchi urinish natijaga va takrorlash jadvaliga ta’sir qiladi."""
    if index not in session.first:
        session.first[index] = ok
        exercises.record(State.db, session.level, session.items[index], ok, answer)


@api
def exercise_answer(session: int, index: int, answer: str, give_up: bool = False) -> dict:
    current = _session(session)
    item = current.items[index]
    verdict = exercises.Verdict("wrong", item.answers[0]) if give_up else exercises.judge(State.db, item, answer)
    hint = "" if verdict.ok or give_up or not current.repeat or index in current.first else exercises.hint(item, answer)
    _remember(current, index, verdict.ok, answer)
    if hint:  # birinchi xato: javob aytilmaydi, o‘quvchi o‘zi tuzatib ko‘radi
        return {"hint": hint, "ok": False, "appeal": item.kind in exercises.OPEN_KINDS}
    fixed = "Xatoni o‘zingiz tuzatdingiz." if verdict.ok and not current.first[index] else ""
    shown = verdict.answer if verdict.status != "correct" or verdict.message else ""
    notes = (fixed, verdict.message, item.note, item.hint if item.kind == "dictation" else "")
    return {"status": verdict.status, "ok": verdict.ok, "right": list(item.answers), "answer": shown, "note": " ".join(filter(None, notes)),
            "appeal": not verdict.ok and not give_up and item.kind in exercises.OPEN_KINDS, "spoken": "" if item.say else exercises.spoken(item)}


@api
def exercise_appeal(session: int, index: int, answer: str) -> dict:
    """“Javobim ham to‘g‘ri”: AI javobni qayta ko‘radi. AI bo‘lmasa, o‘quvchining so‘ziga ishonamiz: namuna oldida turibdi."""
    current = _session(session)
    item = current.items[index]
    try:
        opinion = State.engine.second_opinion(item, answer, item.level or current.level)
    except AIError:
        opinion = {"ok": True, "note": "AI bilan tekshirib bo‘lmadi, shuning uchun sizga ishondik. Namuna bilan solishtirib ko‘ring."}
    if opinion["ok"]:
        exercises.accept(State.db, current.level, item, answer)
        current.first[index] = True
    return {**opinion, "answer": item.answers[0]}


@api
def exercise_match(session: int, index: int, ok: bool) -> None:
    _remember(_session(session), index, ok, "")


@api
def exercise_finish(session: int) -> dict:
    current = _session(session)
    db, source, level = State.db, current.source, current.level
    results = [(current.items[index], ok) for index, ok in sorted(current.first.items())]
    answer = views.result(results)
    score, kind = answer["score"], source["type"]
    if kind in ("exercise", "test", "known", *LESSON):
        one = lesson_of(source["lesson"], level)
        answer["was_finished"] = lesson_steps(one)["finished"]
        if kind == "sentences":
            flow.save_sentences(db, one, results)
        if kind != "known" or answer["passed"]:  # “Bilaman” tekshiruvidan o‘tolmasa, so‘zlar kartochkada yodlanadi
            db.finish_step(level, one.number, {"exercise": f"ex{source['number']}", "known": progress.WORDS}.get(kind, kind), score)
        answer["lesson"] = lesson_steps(one)
    elif kind in stage_pages.KINDS:
        stage_pages.run().results += results
    elif kind == "video":
        db.add_attempt(videos.KIND, level, videos.grammar()[source["number"] - 1].title, score, {"video": source["number"]})
    elif kind == "weak":
        db.add_attempt("review", level, "Xatolar ustida ishlash", score, {"items": [item.key for item, _ok in results]})
    elif kind == "review":
        db.add_attempt("review", level, "Xatolarni takrorlash", score, {"items": [item.key for item, _ok in results]})
        answer["left"] = len(progress.weak_items(db))
    elif kind == "guide":
        one = guide_of(source["kind"], level, source["number"])
        writing_guide.save(db, one, writing_guide.PRACTICE, score)
        answer["guide"] = guide_steps(one)
    elif kind == "book":
        book = library.book(source["book"])
        library.finish_chapter(db, book, book.chapter(source["number"]), score)
        answer["stars"] = round(score * 3 / 100)  # savollar atigi 3–4 ta: bitta xato yulduzlarning hammasini olib qo‘ymasin
    else:
        db.save_game(source["game"], score)
        db.add_attempt("listening", level, source["title"], score, {"game": source["game"]})
        following = listening.suggestion(db.game_scores(), level, db.open_lesson())
        answer["following"] = {"id": following.id, "title": following.title, "icon": following.icon}
    del _sessions[session]
    return answer


# --- eshitish --------------------------------------------------------------------------------
@api
def games() -> dict:
    opened, scores = State.db.open_lesson(), State.db.game_scores()
    best = listening.suggestion(scores, now_level(), opened)
    return {"best": best.id, "topics": {code: content.TOPICS[code] for code in content.LISTENING_SCENES}, "games": [
        {"id": game.id, "title": game.title, "note": game.note, "icon": game.icon, "opens": game.opens, "open": listening.is_open(game, now_level(), opened),
         "dialog": game.build is None, "best": scores.get(game.id, {}).get("best")} for game in listening.GAMES]}


@api
def dialog_ready(last: str = "") -> dict:
    """Avval hali tinglanmagan tayyor dialog: ochilgan darslardan va umumiy to‘plamdan."""
    opened = State.db.open_lesson()
    tasks = [one.dialogue for one in course.lessons(now_level()) if one.number <= opened] + content.ready_tasks("listening", now_level())
    seen = State.db.seen_task_ids("listening") | {last}
    fresh = [task for task in tasks if task["id"] not in seen]
    return random.choice(fresh or [task for task in tasks if task["id"] != last] or tasks)


@api
def dialog_ai(topic: str = "") -> dict:
    topic = topic or random.choice(list(content.LISTENING_SCENES))
    avoid = [row["title"] for row in State.db.attempts("listening", 8)]
    return State.engine.make_listening(now_level(), topic, random.choice(content.LISTENING_SCENES[topic]), avoid)


@api
def dialog_done(task: dict, score: int, answers: list[int], lesson: int = 0, level: str = "") -> dict:
    level = level or now_level()
    payload = {"task_id": task["id"], "task": task, "answers": answers}
    if not lesson:
        State.db.save_game("dialog", score)
        payload["game"] = "dialog"
    State.db.add_attempt("listening", level, task["title"], score, payload)
    if lesson:
        State.db.finish_step(level, lesson, "listening", score)
        return lesson_steps(lesson_of(lesson, level))
    return {}


# --- gap tuzish ----------------------------------------------------------------------------------
@api
def sentence_topics() -> dict:
    return {"grammar": sentences.grammars(State.db, now_level()), "topics": content.TOPICS}


def _sentence(task: dict) -> dict:
    return {"task": {key: value for key, value in task.items() if key != "vocab"}, "words": [views.word(word) for word in task["vocab"]]}


def _ai_words(topic: str) -> list[dict]:
    return State.db.arena_words(now_level(), sentences.reached(State.db, now_level()), topic)


@api
def sentence_make(grammar: str = "", topic: str = "") -> dict:
    """Tayyor bazadan darhol. prepare: baza tugagan, keyingi gapni sentence_ai() oldindan tuzib tursin."""
    task = sentences.pick(State.db, now_level(), topic, grammar)
    can_ask = State.client.has_any_key() and len(_ai_words(topic)) > 1
    if task:
        return {**_sentence(task), "prepare": can_ask and not task["left"]}
    if not can_ask:
        raise ValueError("Bu tanlovda hali o‘tilgan gap yo‘q. Boshqa mavzuni tanlang.")
    return {**sentence_ai(grammar, topic), "prepare": True}


@api
def sentence_ai(grammar: str = "", topic: str = "") -> dict:
    task = State.engine.make_sentence(now_level(), sentences.reached(State.db, now_level()), _ai_words(topic), grammar)
    return _sentence(sentences.with_words(State.db, task))


@api
def sentence_check(task: dict, answer: str, from_mic: bool = False, give_up: bool = False) -> dict:
    task = sentences.with_words(State.db, task)
    result = ({"status": "wrong", "message": "Namunani o‘qib chiqing. Bu gap keyinroq yana chiqadi.", "natural": task["de"], "wrong_words": []}
              if give_up else State.engine.check_sentence(task, answer, now_level(), from_mic))
    sentences.save(State.db, now_level(), task, answer, result)
    return {**result, "analyse": State.client.has_any_key() and not give_up and "artikel" not in result}


@api
def sentence_analyse(task: dict, answer: str, from_mic: bool = False) -> dict:
    """Qabul qilingan javobga ham AI izohi."""
    return State.engine.analyse_sentence(sentences.with_words(State.db, task), answer, now_level(), from_mic)


# --- ustoz ------------------------------------------------------------------------------------------
@api
def tutor_page(lesson: int = 0, level: str = "", unit: int = 0) -> dict:
    """lesson yoki unit: suhbat shu dars yoki suhbat mavzusi bo‘yicha."""
    db, data, topic = State.db, config.tutors(), None
    if lesson:
        one = lesson_of(lesson, level)
        topic = {"title": f"{lesson}-dars", "text": one.talk, "done": "talk" in db.lesson_steps(one.level).get(lesson, {})}
    elif unit:
        one = unit_of(unit)
        topic = {"title": f"{unit}-suhbat: {one.title}", "text": "  ·  ".join(german for german, _uzbek in one.phrases[:3]),
                 "done": videos.TALK in db.lesson_steps(videos.STEPS).get(unit, {})}
    return {
        "tutors": [{"id": one, **{key: data["tutors"][one][key] for key in ("name", "title", "tagline", "color")}} for one in data["order"]],
        "tutor": db.setting("tutor"), "keys": State.client.available(), "speech_lang": db.setting("speech_lang"), "target_lang": db.setting("target_lang"),
        "languages": content.LANGUAGES, "speak": db.setting("speak_replies") == "1", "topic": topic, "need": LESSON_ANSWERS,
    }


@api
def tutor_words(seen: list[int], pool: list[int] = (), lesson: int = 0, level: str = "", unit: int = 0) -> list[dict]:
    """Suhbatdagi keyingi so‘zlar, orasida o‘quvchining o‘zi qo‘shganlari ham bor. pool: kartochkalardan kelganlari. Boshqa tillarda bo‘sh."""
    db = State.db
    if not (lesson or unit or pool) and db.setting("target_lang") != "de":
        return []
    first = sorted(_words(pool), key=lambda word: not word["in_mistakes"])
    return [views.word(word) for word in own_words.talk_words(db, now_level(), BATCH, seen, spot_of(lesson, level, unit), first)]


@api
def tutor_send(history: list[dict], tutor: str, practice: list[int] = (), said: list[int] = (), lesson: int = 0, level: str = "", unit: int = 0,
               answers: int = 0, starter: bool = False) -> dict:
    """practice: hali aytilmagan so‘zlar, ustoz avval birinchisini so‘raydi. starter: tayyor boshlang‘ich gap, o‘quvchining javobi hisoblanmaydi.

    answered: javob berildi. Yordam so‘ralganda (“bilmayman”) False: u bosqichga ham, kunlik hisobga ham kirmaydi. hint: qattiqqo‘l ustozda
    namunadan oldin ko‘rsatiladigan boshi, qolganlarida None.
    """
    db, level = State.db, level or now_level()
    lang = "de" if lesson or unit else db.setting("target_lang")
    german = lang == "de"
    reply = State.engine.tutor_reply(
        history, tutor_id=tutor, level=now_level(), target_lang=lang, explain_lang=db.setting("explain_lang"), practice=_words(practice), said=_words(said),
        learned=db.learned_words() if german else [], known_grammar=progress.grammar_known(db, now_level()) if german else [],
        lesson=lesson_of(lesson, level) if lesson else None, unit=unit_of(unit) if unit else None)
    if starter:
        reply["used"] = reply["missed"] = []
    else:
        for word_id in reply["used"]:
            db.review_word(word_id, 4, "speaking")
        for word_id in reply["missed"]:
            db.review_word(word_id, 1, "speaking", error_type="so‘z")
    answered = not starter and not reply["helped"]
    if answered:
        db.add_message("user", lang, tutor, history[-1]["text"])
        if (lesson or unit) and answers + 1 == LESSON_ANSWERS:
            db.finish_step(*((level, lesson) if lesson else (videos.STEPS, unit)), "talk")
    db.add_message("assistant", lang, tutor, reply["text"], reply)
    in_steps = reply["example"] and config.tutor(tutor)["help"] == replies.STEP
    return {**reply, "answered": answered, "hint": replies.hint(reply["example"]) if in_steps else None, "new_words": [found for word in reply["new_words"] if (found := _collect({**word, "forms": ""}))]}


def _words(ids: list[int]) -> list[dict]:
    return [word for word in map(State.db.word, ids) if word]


def _collect(word: dict) -> dict | None:
    """Ustoz aytgan yangi so‘z lug‘atga o‘zi yoziladi va ertaga so‘raladi."""
    try:
        if State.db.collect_word(word, now_level(), source="speaking", topic="SU", days=1) == "known":
            return None
    except ValueError:  # masalan, artikl yoki ko‘pligi noto‘g‘ri kelgan so‘z
        return None
    return {**word, "full": srs.full_form(word)}


@api
def tutor_drop_word(word: dict) -> None:
    """“Kerak emas”: yozilgan so‘z lug‘atdan qaytarib olinadi."""
    State.db.drop_word(word)


# --- ovoz --------------------------------------------------------------------------------------------
def _sounds(phrases: list[tts_stt.Phrase]) -> list[dict]:
    """MP3 tayyorlanadi, sahifa uni /audio/ manzilidan oladi. rate: ustoz tembri (ovoz balandligi bilan birga o‘zgaradi)."""
    tts_stt.synthesize_parts(phrases)
    return [{"url": f"/audio/{phrase.cache_path().name}", "rate": phrase.timbre} for phrase in phrases]


@api
def say(text: str, speed: float = 1.0) -> list[dict]:
    return _sounds([tts_stt.german_phrase(text, speed)])


@api
def say_lines(lines: list[dict], speed: float = 1.0) -> list[dict]:
    return _sounds(tts_stt.dialogue_phrases(lines, speed))


@api
def say_tutor(segments: list[dict], tutor: str) -> list[dict]:
    return _sounds(tts_stt.tutor_phrases(segments, tutor))


@api
def say_later(lines: list[dict]) -> None:
    tts_stt.prefetch(tts_stt.dialogue_phrases(lines, 1.0))


@api
def hear(target: str = "de", speech: str = "auto", hints: list[str] = ()) -> str:
    """Telefon yozib olgan nutq.wav faylini matnga aylantiradi."""
    path = config.DATA_DIR / "nutq.wav"
    if not path.exists():
        raise ValueError("Yozuv topilmadi. Qayta gapirib ko‘ring.")
    wav = path.read_bytes()
    path.unlink()
    text = State.engine.transcribe(wav, target, target if speech == "target" else speech, list(hints))
    if not text:
        raise ValueError("Gap eshitilmadi. Telefonga yaqinroq turib, qayta ayting.")
    return text
