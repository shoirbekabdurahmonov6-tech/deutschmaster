"""Mening so‘zlarim: darsda qo‘shilgan so‘z mavzusi bilan birga turadi, u bilan so‘raladi va mashqlarini yangilaydi."""
import random

import pytest

from core import course, dates, exercises, handout, merge, own_words, repeat, videos
from core.ai_client import AIError
from core.ai_engine import AIEngine
from core.database import Database
from core.own_words import HERE, KNOWN, NEW

LESSON = course.lesson("A1", 5)  # Präsens
SPOT = own_words.of_lesson("A1", 5)
SOUP = {"pos": "n", "article": "die", "lemma": "Linsensuppe", "plural": "Linsensuppen", "forms": "", "uz": "yasmiq sho‘rva",
        "example_de": "Das Kind isst eine Linsensuppe.", "example_uz": "Bola yasmiq sho‘rva yeyapti."}
KNEAD = {"pos": "v", "article": "", "lemma": "kneten", "plural": "", "forms": "knetet, hat geknetet", "uz": "qormoq", "example_de": "", "example_uz": ""}


class FakeClient:
    """AI o‘rnida: javoblarni navbat bilan beradi, so‘rovlarni eslab qoladi. Javob tugasa, internet uzilgan bo‘ladi."""

    def __init__(self, *replies, key: bool = True) -> None:
        self.replies, self.asked, self.key = list(replies), [], key

    def has_any_key(self) -> bool:
        return self.key

    def ask_json(self, task, system, messages, schema, **_options) -> dict:
        self.asked.append((task, system, messages[-1]["text"]))
        if not self.replies:
            raise AIError("offline", "Internet bilan aloqa yo‘q.")
        return self.replies.pop(0)


def engine_with(*replies, key: bool = True) -> AIEngine:
    engine = AIEngine.__new__(AIEngine)
    engine.client = FakeClient(*replies, key=key)
    return engine


def draft(exercise: int, prompt: str, answer: str, sentence: str, word: str = "die Linsensuppe", wrong=()) -> dict:
    return {"exercise": exercise, "word": word, "prompt": prompt, "answer": answer, "wrong": list(wrong), "sentence": sentence, "note": "Izoh."}


FILL = draft(1, "Er ___ eine Linsensuppe. (essen)", "isst", "Er isst eine Linsensuppe.")
CHOICE = draft(3, "Das Kind ___ eine Linsensuppe.", "isst", "Das Kind isst eine Linsensuppe.", wrong=["esst", "essen"])


def solved(*answers, good: bool = True) -> dict:
    return {"items": [{"number": number, "answer": answer, "good": good} for number, answer in enumerate(answers, 1)]}


def make(db, *drafts) -> int:
    """AI taklif qilgan savollar, tekshiruvchi hammasini to‘g‘ri yechgan holat."""
    word = db.same_word(SOUP)
    engine = engine_with({"items": list(drafts)}, solved(*(one["answer"] for one in drafts)))
    return own_words.prepare(db, engine, LESSON, [word])


# --- joylar ---------------------------------------------------------------------------------
def test_word_of_a_grammar_video_belongs_to_its_lesson():
    for video in videos.grammar():
        spot = own_words.of_video(video.number)
        assert spot.source.title and spot.lesson == (spot.level, spot.number)


def test_every_talk_topic_has_a_lesson_for_its_exercises():
    for unit in videos.units():
        spot = own_words.of_unit(unit.number)
        assert spot.source is unit and course.lesson(*spot.lesson) and spot.name == f"{unit.number}-suhbat"


# --- qidirish -------------------------------------------------------------------------------
@pytest.mark.parametrize("typed, lemma, how", [
    ("stau", "Stau", own_words.EXACT), ("der Stau", "Stau", own_words.EXACT), (" Stau! ", "Stau", own_words.EXACT),
    ("Häuser", "Haus", own_words.FORM), ("gegangen", "gehen", own_words.FORM), ("tirbandlik", "Stau", own_words.UZBEK),
    ("Freuntschaft", "Freundschaft", own_words.CLOSE), ("kümmern", "sich kümmern", own_words.EXACT)])
def test_word_is_found_without_internet(db, typed, lemma, how):
    found = own_words.find(db, typed)
    assert found.how == how and lemma in [word["lemma"] for word in found.words]


def test_unknown_compound_gets_the_gender_of_its_last_part(db):
    draft = own_words.find(db, "Regenjacke").draft
    assert (draft["article"], draft["plural"], draft["pos"]) == ("die", "Regenjacken", "n")
    assert own_words.find(db, "Brot backen").draft["pos"] == "v"


@pytest.mark.parametrize("typed", ["", " . ", "Das ist ein ganzer Satz mit vielen Wörtern", "x" * 61])
def test_only_words_are_looked_up(db, typed):
    with pytest.raises(ValueError):
        own_words.find(db, typed)


def test_ai_is_asked_only_when_the_dictionary_does_not_know(db):
    engine = engine_with({"found": True, **SOUP})
    assert own_words.look_up(db, engine, SPOT, "stau").words[0]["lemma"] == "Stau" and not engine.client.asked
    found = own_words.look_up(db, engine, SPOT, "linsensupe")
    assert found.how == own_words.AI and found.words[0]["article"] == "die" and found.words[0]["example_de"] == SOUP["example_de"]
    assert LESSON.title_de in engine.client.asked[0][1] and engine.client.asked[0][2] == "linsensupe"


def test_without_key_or_internet_the_word_is_typed_by_hand(db):
    offline = own_words.look_up(db, engine_with(), SPOT, "Linsensuppe")
    assert not offline.words and offline.draft["lemma"] == "Linsensuppe" and "Internet" in offline.problem
    assert own_words.look_up(db, engine_with(key=False), SPOT, "Linsensuppe").problem == ""


def test_ai_that_knows_no_such_word_leaves_the_draft(db):
    nothing = {"found": False, **{key: "" for key in SOUP}, "pos": "x"}
    found = own_words.look_up(db, engine_with(nothing), SPOT, "Qwrtz")
    assert not found.words and found.draft["lemma"] == "Qwrtz"


# --- qo‘shish va olib tashlash -----------------------------------------------------------------
def test_new_word_stands_beside_the_words_of_the_lesson(clock, db):
    assert own_words.add(db, SPOT, SOUP) == NEW and own_words.add(db, SPOT, SOUP) == HERE
    assert [word["lemma"] for word in own_words.mine(db, SPOT)] == ["Linsensuppe"]
    assert "Linsensuppe" not in [word["lemma"] for word in own_words.course(db, SPOT)] and len(own_words.course(db, SPOT)) == 12
    word = db.same_word(SOUP)
    assert (word["level"], word["topic"], word["due_date"]) == ("A1", "KH", "2027-01-05")


def test_word_of_the_dictionary_is_linked_not_copied(clock, db):
    before = len(db.all_words())
    stau = own_words.find(db, "Stau").words[0]
    assert own_words.add(db, own_words.of_unit(2), stau) == KNOWN and len(db.all_words()) == before
    assert own_words.mine(db, own_words.of_unit(2))[0]["id"] == stau["id"]
    tea = own_words.find(db, "Tee").words[0]
    assert own_words.add(db, SPOT, tea) == HERE  # bu so‘z shu darsning o‘zida bor
    assert not own_words.mine(db, SPOT)


def test_noun_needs_its_article_and_plural(db):
    with pytest.raises(ValueError):
        own_words.add(db, SPOT, {**SOUP, "plural": ""})
    assert not own_words.mine(db, SPOT)


def test_removed_word_leaves_the_dictionary_only_if_it_was_never_asked(clock, db):
    stau = own_words.find(db, "Stau").words[0]
    for word in (SOUP, KNEAD, stau):
        own_words.add(db, SPOT, word)
    db.review_word(db.same_word(KNEAD)["id"], 5, "cards")
    assert [own_words.remove(db, SPOT, db.same_word(word)) for word in (SOUP, KNEAD, stau)] == [True, False, False]
    assert db.same_word(SOUP) is None and db.same_word(KNEAD) and db.same_word(stau)["due_date"] is None
    assert not own_words.mine(db, SPOT)


def test_word_added_in_two_places_stays_in_the_other(db):
    unit = own_words.of_unit(1)
    assert [own_words.add(db, SPOT, SOUP), own_words.add(db, unit, SOUP)] == [NEW, KNOWN]
    assert own_words.remove(db, SPOT, db.same_word(SOUP)) is False
    assert [word["lemma"] for word in own_words.mine(db, unit)] == ["Linsensuppe"]


# --- takrorlash --------------------------------------------------------------------------------
def test_own_word_is_asked_tomorrow_and_again_with_its_topic(clock, db):
    db.finish_step("A1", 5, "words")
    own_words.add(db, SPOT, SOUP)
    days = []
    for day in range(1, 80):
        clock.day(day)
        words = db.card_session()
        if "Linsensuppe" in [word["lemma"] for word in words]:
            days.append(day)
        for word in words:
            db.review_word(word["id"], 5, "cards")
    assert days == [1, 3, 7, 14, 30, 70]


def test_word_added_after_the_lesson_has_its_own_days_too(clock, db):
    db.finish_step("A1", 5, "words")
    days = []
    for day in range(1, 100):
        clock.day(day)
        if day == 20:
            own_words.add(db, SPOT, SOUP)
        for word in db.card_session():
            days += [day] if word["lemma"] == "Linsensuppe" else []
            db.review_word(word["id"], 5, "cards")
    assert days == [21, 23, 27, 30, 34, 50, 70, 90]


def test_lesson_round_waits_for_the_own_word(clock, db):
    db.finish_step("A1", 5, "words")
    own_words.add(db, SPOT, SOUP)
    clock.day(1)
    for word in own_words.course(db, SPOT):
        db.review_word(word["id"], 5, "cards")
    row = repeat.find(db, repeat.WORDS, "A1", 5)
    assert row.done == 0 and [word["lemma"] for word in db.card_session()] == ["Linsensuppe"]
    db.review_word(db.same_word(SOUP)["id"], 5, "cards")
    assert repeat.find(db, repeat.WORDS, "A1", 5).done == 1


def test_words_page_shows_the_next_day_of_the_topic(clock, db):
    db.finish_step("A1", 5, "words")
    own_words.add(db, SPOT, SOUP)
    word = db.same_word(SOUP)
    assert repeat.next_days(db, [word])[word["id"]] == dates.today() + dates.timedelta(days=1)


def test_topic_repetition_asks_own_words(db):
    own_words.add(db, SPOT, SOUP)
    ready = {item.prompt for exercise in LESSON.exercises for item in exercise.items}
    asked = repeat.questions(db, LESSON, seed=1)
    assert [item.word for item in asked if own_words.MARK in item.title] == ["Linsensuppe"]
    assert len([item for item in asked if item.prompt in ready]) >= repeat.QUESTIONS - 2


def test_topic_without_own_words_borrows_from_the_others(db):
    own_words.add(db, SPOT, SOUP)
    assert [item.word for item in own_words.questions(db, course.lesson("A1", 6), random.Random(1))] == ["Linsensuppe"]
    assert own_words.questions(db, LESSON, random.Random(1), count=0) == []


# --- mashqlar ----------------------------------------------------------------------------------
def test_ready_exercises_never_disappear(db):
    assert own_words.exercise_items(db, LESSON, 1) == list(LESSON.exercises[0].items)
    own_words.add(db, SPOT, SOUP)
    assert make(db, FILL, CHOICE) == 2
    items = own_words.exercise_items(db, LESSON, 1)
    assert items[:-1] == list(LESSON.exercises[0].items) and items[-1].answers == ("isst",) and own_words.MARK in items[-1].title
    assert own_words.exercise_items(db, LESSON, 3)[-1].options == ("isst", "esst", "essen")


def test_own_nouns_join_the_article_exercise(db):
    lesson, number = next((lesson, number) for lesson in course.lessons("A1") for number, exercise in enumerate(lesson.exercises, 1)
                          if exercise.kind == "sort" and set(exercise.items[0].options) == {"der", "die", "das"})
    own_words.add(db, own_words.of_lesson("A1", lesson.number), SOUP)
    last = own_words.exercise_items(db, lesson, number)[-1]
    assert (last.prompt, last.answers) == ("Linsensuppe", ("die",)) and exercises.check(last, "die").ok


def test_lesson_test_keeps_its_size(db):
    for word in (SOUP, KNEAD):
        own_words.add(db, SPOT, word)
    make(db, FILL)
    for seed in range(20):
        items = own_words.test_items(db, LESSON, seed)
        assert len(items) == exercises.TEST_SIZE and {"Linsensuppe", "kneten"} <= {item.word for item in items}


@pytest.mark.parametrize("bad", [
    draft(1, "Er ___ eine Linsensuppe.", "essen", "Er isst eine Linsensuppe."),  # javob qo‘yilsa, boshqa gap chiqadi
    draft(1, "Er ___ ein Brot. (essen)", "isst", "Er isst ein Brot."),  # so‘zning o‘zi yo‘q
    draft(1, "Er ___ eine Linsensuppe im Krankenhaus. (essen)", "isst", "Er isst eine Linsensuppe im Krankenhaus."),  # hali o‘tilmagan so‘z
    draft(2, "Linsensuppe", "o‘zgaradi", "Linsensuppe"),  # guruhlash mashqini AI tuzmaydi
    draft(3, "Das Kind ___ eine Linsensuppe.", "isst", "Das Kind isst eine Linsensuppe.", wrong=["isst", "essen"]),  # ikkita bir xil variant
    draft(4, "Er isst eine Linsensuppe.", "Er isst eine Linsensuppe.", "Er isst eine Linsensuppe."),  # tuzatiladigan xato yo‘q
    draft(5, "Er isst eine Linsensuppe.", "Er isst eine Linsensuppe.", "Er isst eine Linsensuppe."),  # o‘zbekcha gap o‘rniga nemischasi
    draft(9, "Er ___ eine Linsensuppe.", "isst", "Er isst eine Linsensuppe."), {}])
def test_unfit_items_never_reach_the_learner(db, bad):
    own_words.add(db, SPOT, SOUP)
    engine = engine_with({"items": [bad]})
    assert own_words.prepare(db, engine, LESSON, [db.same_word(SOUP)]) == 0
    assert len(engine.client.asked) == 1 and not db.own_items("A1", 5)


def test_second_look_removes_doubtful_items(db):
    own_words.add(db, SPOT, SOUP)
    word = db.same_word(SOUP)
    fix = draft(4, "Er esst eine Linsensuppe.", "Er isst eine Linsensuppe.", "Er isst eine Linsensuppe.")
    translate = draft(5, "U yasmiq sho‘rva yeyapti.", "Er isst eine Linsensuppe.", "Er isst eine Linsensuppe.")
    engine = engine_with({"items": [FILL, CHOICE, fix, translate]}, solved("isst", "essen", "Er isst eine Linsensuppe.", "Er isst eine Linsensuppe."))
    assert own_words.prepare(db, engine, LESSON, [word]) == 3  # test savolida tekshiruvchi boshqa javob topdi
    assert sorted(row["exercise"] for row in db.own_items("A1", 5)) == [1, 4, 5]
    task, _system, lines = engine.client.asked[1]
    assert task == "evaluate" and "options: essen / esst / isst" in lines and "= isst" not in lines
    engine = engine_with({"items": [CHOICE]}, solved("isst", good=False))
    assert own_words.prepare(db, engine, LESSON, [word]) == 0


def test_asked_item_steps_back_and_the_right_word_is_not_blamed(db):
    own_words.add(db, SPOT, SOUP)
    second = draft(1, "Ali ___ eine Linsensuppe. (essen)", "isst", "Ali isst eine Linsensuppe.")
    fix = draft(4, "Er esst eine Linsensuppe.", "Er isst eine Linsensuppe.", "Er isst eine Linsensuppe.")
    assert make(db, FILL, second, fix) == 3
    first = own_words.exercise_items(db, LESSON, 1)[-1]
    exercises.record(db, "A1", first, True)
    assert own_words.exercise_items(db, LESSON, 1)[-1].prompt != first.prompt
    item = own_words.exercise_items(db, LESSON, 4)[-1]
    exercises.record(db, "A1", item, False, "Er essen eine Linsensuppe.")
    assert not db.same_word(SOUP)["in_mistakes"]
    exercises.record(db, "A1", item, False, "Er isst eine Suppe.")
    assert db.same_word(SOUP)["in_mistakes"]


# --- fonda tayyorlash ------------------------------------------------------------------------------
def finish_until(db, lesson: int) -> None:
    for number in range(1, lesson):
        db.finish_step("A1", number, "test", 100)


def test_maker_works_for_the_current_lesson_once_a_day(clock, db):
    finish_until(db, 5)
    own_words.add(db, SPOT, SOUP)
    engine = engine_with({"items": [FILL]}, solved("essen"), {"items": [FILL]}, solved("isst"))
    maker = own_words.Maker(db, engine)
    assert maker.due() and maker.run() == 0 and len(engine.client.asked) == 2
    assert own_words.target(db) is None  # tekshiruvdan o‘tmadi: bugun qayta so‘ralmaydi
    clock.day(1)
    lesson, words = own_words.target(db)
    assert lesson is LESSON and [word["lemma"] for word in words] == ["Linsensuppe"]
    assert own_words.Maker(db, engine).run() == 1 and own_words.target(db) is None  # tayyor savoli bor so‘zga yangisi kerak emas


def test_words_of_other_lessons_renew_the_current_lesson(db):
    finish_until(db, 5)
    own_words.add(db, own_words.of_lesson("A1", 3), SOUP)
    lesson, words = own_words.target(db)
    assert lesson is LESSON and [word["lemma"] for word in words] == ["Linsensuppe"]


def test_maker_is_quiet_without_key_words_or_internet(db):
    assert not own_words.Maker(db, engine_with(key=False)).due()
    maker = own_words.Maker(db, engine_with())
    assert maker.run() == 0 and not maker.due()  # o‘z so‘zi yo‘q, so‘rov ham yuborilmadi
    own_words.add(db, SPOT, SOUP)
    maker = own_words.Maker(db, engine_with())
    assert maker.due() and maker.run() == 0 and not maker.due()  # internet uzildi: keyinroq yana uriniladi
    assert own_words.target(db)


def test_requests_per_day_are_limited(db):
    own_words.add(db, SPOT, SOUP)
    word = db.same_word(SOUP)
    for _ in range(own_words.REQUESTS_PER_DAY):
        own_words.prepare(db, engine_with({"items": []}), LESSON, [word])
    own_words.add(db, SPOT, KNEAD)
    assert own_words.target(db) is None


def test_ai_sees_the_exercises_and_the_words(db):
    own_words.add(db, SPOT, SOUP)
    engine = engine_with({"items": []})
    own_words.prepare(db, engine, LESSON, [db.same_word(SOUP)])
    system = engine.client.asked[0][1]
    assert "die Linsensuppe" in system and "yasmiq sho‘rva" in system and LESSON.exercises[0].items[0].prompt in system and "$" not in system
    assert LESSON.exercises[1].title not in system  # guruhlash mashqi berilmaydi


# --- ustoz -------------------------------------------------------------------------------------------
def test_tutor_mixes_own_words_with_the_words_of_the_topic(db):
    finish_until(db, 6)
    db.finish_step("A1", 5, "words")
    for word in (SOUP, KNEAD):
        own_words.add(db, SPOT, word)
    words = own_words.talk_words(db, "A1", 6, spot=SPOT)
    assert {word["lemma"] for word in words[:2]} == {"Linsensuppe", "kneten"}
    assert len(words) == 6 and {word["lesson"] for word in words[2:]} == {5}
    free = own_words.talk_words(db, "A1", 6)
    assert {"Linsensuppe", "kneten"} <= {word["lemma"] for word in free} and len({word["id"] for word in free}) == 6
    again = own_words.talk_words(db, "A1", 6, skip=[word["id"] for word in free])
    assert not {word["id"] for word in free} & {word["id"] for word in again}


def test_cards_that_lead_to_a_talk_come_first(db):
    finish_until(db, 6)
    own_words.add(db, SPOT, SOUP)
    first = db.lesson_words("A1", 2)[:3]
    words = own_words.talk_words(db, "A1", 6, first=first)
    assert words[:3] == first and len(words) == 6


# --- bulut ------------------------------------------------------------------------------------------------
def test_own_words_and_exercises_travel_between_devices(clock, db, tmp_path):
    stau = own_words.find(db, "Stau").words[0]
    for word in (SOUP, stau):
        own_words.add(db, SPOT, word)
    make(db, FILL)
    other = Database(tmp_path / "other.db")
    merge.merge(other, merge.dump(db))
    assert [word["lemma"] for word in own_words.mine(other, SPOT)] in (["Linsensuppe", "Stau"], ["Stau", "Linsensuppe"])
    assert other.same_word(stau)["due_date"] == "2027-01-05" and own_words.exercise_items(other, LESSON, 1)[-1].word == "Linsensuppe"
    clock.day(1)
    own_words.remove(other, SPOT, other.same_word(SOUP))
    merge.merge(db, merge.dump(other))
    assert [word["lemma"] for word in own_words.mine(db, SPOT)] == ["Stau"] and db.same_word(SOUP) is None and not db.own_items("A1", 5)
    clock.day(2)
    own_words.add(db, SPOT, SOUP)  # keyin yana qo‘shilsa, qoladi
    merge.merge(other, merge.dump(db))
    assert len(own_words.mine(other, SPOT)) == 2
    other.close()


def test_older_app_reads_the_copy_without_the_new_tables(db, tmp_path):
    own_words.add(db, SPOT, SOUP)
    copy = merge.dump(db)
    old = {**copy, "tables": {name: table for name, table in copy["tables"].items() if name not in ("own_words", "own_items")}}
    other = Database(tmp_path / "other.db")
    merge.merge(other, old)
    assert other.same_word(SOUP) and not own_words.mine(other, SPOT)
    merge.merge(db, merge.dump(other))
    assert len(own_words.mine(db, SPOT)) == 1  # eski ilova yozgan nusxa bu yerdagi bog‘lanishni o‘chirmaydi
    other.close()


# --- PDF va kartochka ---------------------------------------------------------------------------------------
def test_own_words_stand_after_their_lesson_in_the_pdf(db):
    own_words.add(db, own_words.of_lesson("A1", 1), SOUP)
    own_words.add(db, own_words.of_lesson("A1", 1), own_words.find(db, "Stau").words[0])
    titles = [section.title for section in handout._sections(db, handout.OPENED, "A1")]
    assert titles[1] == "Mening so‘zlarim" and handout.make(db, handout.OPENED).startswith(b"%PDF")
    counts = {choice.scope: choice.count for choice in handout.choices(db, "A1")}
    assert counts[handout.OWN] == 2


def test_card_tells_where_the_word_was_added(db):
    own_words.add(db, SPOT, SOUP)
    assert own_words.place_name(db, db.same_word(SOUP)) == "5-dars, mening so‘zim"
    assert own_words.place_name(db, db.lesson_words("A1", 2)[0]) == "2-dars"
