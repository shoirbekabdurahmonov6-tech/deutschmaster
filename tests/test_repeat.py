"""Takrorlash jadvali: har dars lug‘ati 1, 3, 7, 14, 30, 70-kuni, mavzusi 1, 2, 7-kuni qaytadi. Vaqt clock orqali suriladi."""
import sqlite3
from datetime import timedelta

import pytest

from core import course, dates, plan, progress, repeat, videos
from core.database import MIGRATIONS, Database

FIRST = course.lesson("A1", 1)


def answer(db, words=None, quality: int = 5) -> list[int]:
    """Bugungi hamma so‘zga javob beradi. Qaytaradi: ular qaysi darslardan edi."""
    words = db.card_session() if words is None else words
    for word in words:
        db.review_word(word["id"], quality, "cards")
    return sorted({word["lesson"] for word in words})


def one(db, kind: str, lesson: int = 1) -> repeat.Repeat:
    return next(row for row in repeat.schedule(db, kind) if row.lesson == lesson)


# --- lug‘at -------------------------------------------------------------------------------
def test_lesson_words_come_back_on_their_days_and_then_never(clock, db):
    db.finish_step("A1", 1, "words")
    days = []
    for day in range(200):
        clock.day(day)
        if words := db.card_session():
            assert len(words) == 12
            days.append(day)
            answer(db)
            assert db.count_words(only="due") == 0
    assert days == [1, 3, 7, 14, 30, 70]
    assert one(db, repeat.WORDS).due is None and one(db, repeat.WORDS).done == 6


def test_every_lesson_due_on_the_same_day_is_asked(clock, db):
    db.finish_step("A1", 1, "words")
    clock.day(1)
    answer(db)
    clock.day(2)
    for lesson in (2, 3, 4):
        db.finish_step("A1", lesson, "words")
    clock.day(3)  # 1-darsning 3-kuni, qolgan uchtasining 1-kuni
    assert len(db.card_session()) == 48 and db.count_words(only="due") == 48
    task = next(task for task in plan.today(db) if task.id == "words")
    assert task.goal == 48 and "1-dars (3-kun)" in task.note and "2-dars (1-kun)" in task.note
    assert answer(db) == [1, 2, 3, 4]
    assert [one(db, repeat.WORDS, lesson).done for lesson in (1, 2)] == [2, 1]
    assert one(db, repeat.WORDS, 1).due == dates.today() + timedelta(days=4) and one(db, repeat.WORDS, 2).due == dates.today() + timedelta(days=2)


def test_ten_lessons_keep_their_own_schedules(clock, db):
    """Har kuni bitta dars: hech bir dars o‘z kunidan oldin yoki keyin so‘ralmaydi."""
    asked = {lesson: [] for lesson in range(1, 11)}
    for day in range(100):
        clock.day(day)
        for lesson in answer(db):
            asked[lesson].append(day - (lesson - 1))
        if day < 10:
            db.finish_step("A1", day + 1, "words")
    assert set(map(tuple, asked.values())) == {(1, 3, 7, 14, 30, 70)}


def test_late_repetition_moves_the_rest(clock, db):
    db.finish_step("A1", 1, "words")
    clock.day(5)  # birinchi takror to‘rt kun kechikdi
    answer(db)
    assert one(db, repeat.WORDS).due == dates.today() + timedelta(days=2)


def test_unfinished_session_continues(clock, db):
    db.finish_step("A1", 1, "words")
    clock.day(1)
    answer(db, db.card_session()[:7])
    assert db.count_words(only="due") == 5 and one(db, repeat.WORDS).done == 0
    clock.day(2)
    assert db.count_words(only="due") == 5
    answer(db)
    assert one(db, repeat.WORDS).done == 1 and one(db, repeat.WORDS).due == dates.today() + timedelta(days=2)


def test_wrong_word_returns_daily_but_its_lesson_keeps_the_schedule(clock, db):
    db.finish_step("A1", 1, "words")
    clock.day(1)
    wrong, *right = db.card_session()
    answer(db, [wrong], quality=1)
    answer(db, right)
    assert one(db, repeat.WORDS).due == dates.today() + timedelta(days=2)
    clock.day(2)
    assert [word["id"] for word in db.card_session()] == [wrong["id"]]
    answer(db)
    clock.day(3)
    assert len(db.card_session()) == 12  # xato so‘z darsi bilan birga, bir marta
    answer(db)
    clock.day(4)
    assert [word["id"] for word in db.card_session()] == [wrong["id"]]  # uchinchi to‘g‘ri javob
    answer(db)
    clock.day(5)
    assert db.card_session() == [] and not db.word(wrong["id"])["in_mistakes"]


def test_conversation_words_have_the_same_schedule(clock, db):
    unit = next(one for one in videos.units() if one.words)
    db.finish_step(videos.STEPS, unit.number, videos.WORDS)
    days = []
    for day in range(80):
        clock.day(day)
        if words := db.card_session():
            assert {word["unit"] for word in words} == {unit.number}
            days.append(day)
            answer(db)
    assert days == [1, 3, 7, 14, 30, 70]


def test_own_words_follow_the_same_days(clock, db):
    word_id = db.add_word(level="A1", topic="KH", pos="a", lemma="supertoll", uz="zo‘r")
    days = []
    for day in range(80):
        clock.day(day)
        if db.card_session():
            days.append(day)
            answer(db)
    assert days == [0, 1, 3, 7, 14, 30, 70] and db.word(word_id)["due_date"] is None


def test_next_day_of_a_word(clock, db):
    db.finish_step("A1", 1, "words")
    clock.day(1)
    first, *rest = db.card_session()
    other = db.lesson_words("A1", 5)[0]
    assert other["id"] not in repeat.next_days(db, [first, other])  # hali o‘rganilmagan
    answer(db, [first])
    assert repeat.next_days(db, [db.word(first["id"])]) == {first["id"]: dates.today() + timedelta(days=2)}
    answer(db, rest)
    assert set(repeat.next_days(db, db.lesson_words("A1", 1)).values()) == {dates.today() + timedelta(days=2)}
    for day in (3, 7, 14, 30, 70):
        clock.day(day)
        answer(db)
    assert set(repeat.next_days(db, db.lesson_words("A1", 1)).values()) == {None}


# --- mavzu -------------------------------------------------------------------------------------
def test_topic_comes_back_three_times(clock, db):
    db.finish_step("A1", 1, "test", 90)
    days = []
    for day in range(60):
        clock.day(day)
        if repeat.due(db, repeat.TOPIC):
            days.append(day)
            repeat.finish(db, FIRST, 80)
    assert days == [1, 2, 7] and one(db, repeat.TOPIC).due is None


def test_failed_topic_comes_back_tomorrow(clock, db):
    db.finish_step("A1", 1, "test", 90)
    clock.day(1)
    assert repeat.finish(db, FIRST, 40).due == dates.today() + timedelta(days=1)
    clock.day(2)
    assert repeat.finish(db, FIRST, 90).done == 1
    assert repeat.finish(db, FIRST, 90).done == 1  # shu kunning o‘zida yana ishlash jadvalni surmaydi


def test_failed_test_does_not_start_the_schedule(clock, db):
    db.finish_step("A1", 1, "test", 60)
    assert db.repeats() == []


def test_home_page_says_how_old_the_topic_is(clock, db):
    db.finish_step("A1", 1, "test", 90)
    for day in (1, 2):
        clock.day(day)
        repeat.finish(db, FIRST, 100)
    clock.day(7)
    task = next(task for task in plan.today(db) if task.id.startswith("topic"))
    assert task.context == {"topic": 1, "level": "A1"} and "7 kun bo‘ldi" in task.note and "3-takror" in task.note


def test_repeat_questions_change_and_contain_old_mistakes(db):
    weak = next(item for exercise in FIRST.exercises for item in exercise.items if exercise.kind != "dictation")
    db.answer_item("A1", weak.key, False)
    first, second = ({item.key for item in repeat.questions(db, FIRST, done, seed=1)} for done in (0, 1))
    assert len(first) == len(second) == repeat.QUESTIONS and first != second and weak.key in first & second


# --- kunlarni almashtirish -------------------------------------------------------------------------
@pytest.mark.parametrize("text, days", [("1, 3, 7", (1, 3, 7)), ("2 5 9", (2, 5, 9)), ("1-3-7-14", (1, 3, 7, 14)), ("4", (4,))])
def test_days_are_read(text, days):
    assert repeat.read_days(text) == days


@pytest.mark.parametrize("text", ["", "3, 1", "1, 1", "0, 2", "bir, ikki", "1, 5000", ", ".join(map(str, range(1, 20)))])
def test_bad_days_are_explained(text):
    with pytest.raises(ValueError, match="1, 3, 7"):
        repeat.read_days(text)


def test_new_days_move_the_waiting_repetitions(clock, db):
    db.finish_step("A1", 1, "words")
    clock.day(1)
    answer(db)
    db.set_repeat_days("repeat_words", "1, 10")
    assert one(db, repeat.WORDS).due == dates.today() + timedelta(days=9)
    db.set_repeat_days("repeat_words", "1")
    assert one(db, repeat.WORDS).due is None
    assert db.repeat_days(repeat.TOPIC) == (1, 2, 7)


# --- eski versiyadan o‘tish -----------------------------------------------------------------------------
def test_lessons_of_the_old_version_enter_the_schedule_step_by_step(clock, tmp_path):
    path = tmp_path / "eski.db"
    old = sqlite3.connect(path)
    for number, script in enumerate(MIGRATIONS[:6], 1):
        old.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")
    old.executemany("INSERT INTO lesson_steps (level, lesson, step, score, done_at) VALUES ('A1', ?, ?, ?, '2026-12-01T10:00:00')",
                    [(lesson, step, 90) for lesson in range(1, 6) for step in ("words", "test")])
    old.commit()
    old.close()
    db = Database(path)
    start = [[(row.due - dates.today()).days for row in sorted(repeat.schedule(db, kind), key=lambda row: row.lesson)] for kind in (repeat.WORDS, repeat.TOPIC)]
    assert start == [[0, 0, 1, 1, 2], [0, 1, 2, 3, 4]]  # hammasi birdan emas: kuniga ikkita dars lug‘ati va bitta mavzu
    assert len(db.card_session()) == 24 and progress.Progress(db, "A1").finished_count == 5
    db.close()


def test_easy_words_leave_the_hard_ones_more_room(clock, db):
    """14-kuni darsning hech adashilmagan so‘zlari so‘ralmaydi, qiyinlari esa so‘raladi. 30-kuni yana hammasi qaytadi."""
    db.finish_step("A1", 1, "words")
    hard = db.lesson_words("A1", 1)[0]["id"]
    asked = {}
    for day in range(1, 31):
        clock.day(day)
        words = db.card_session()
        if words:
            asked[day] = {word["id"] for word in words}
        for word in words:
            db.review_word(word["id"], 2 if word["id"] == hard and day == 3 else 5, "cards")
    lesson_days = [day for day in (1, 3, 7, 14, 30) if day in asked]
    assert lesson_days == [1, 3, 7, 14, 30] and len(asked[7]) == len(asked[30]) == 12 and asked[14] == {hard}
