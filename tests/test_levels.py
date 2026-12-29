"""Darajalar: tanlangan daraja butun ilovani boshqaradi, oldingilari to‘liq o‘tilgan hisoblanadi."""
import pytest

from core import checkpoint, content, course, exam, exercises, listening, merge, plan, progress, sentences, video_info
from core.database import Database
from core.progress import TEST, steps


def pass_all(db, level: str) -> None:
    for lesson in course.lessons(level):
        db.finish_step(level, lesson.number, TEST, 90)
    for one in checkpoint.of_level(level):
        db.finish_step(level, one.number, checkpoint.STEP, 90)


def test_level_order():
    assert content.levels_up_to("B1") == ("A1", "A2", "B1")
    assert [content.next_level(level) for level in content.ACTIVE_LEVELS] == ["A2", "B1", "B2", ""]


def test_unknown_level_falls_back_to_the_first(db):
    db.set_setting("level", "C2")
    assert db.level == "A1"


def test_words_follow_the_chosen_level(clock, db):
    pass_all(db, "A1")
    assert db.open_lesson() == 31
    db.set_setting("level", "A2")
    assert db.open_lesson() == 1
    db.finish_step("A2", 1, TEST, 90)
    clock.day(1)
    assert {word["level"] for word in db.card_session()} == {"A1", "A2"}  # daraja almashsa ham oldingisining takrori qolib ketmaydi
    assert all(word["level"] == "A1" or word["lesson"] <= 2 for word in db.practice_words("", limit=500))


def test_mistakes_of_lower_levels_come_back_too(db):
    old, new = course.lesson("A1", 1).items[0], course.lesson("A2", 1).items[0]
    db.set_setting("level", "A2")
    exercises.record(db, "A2", old, False)  # takrorlashda ikki darajaning savollari aralash keladi
    exercises.record(db, "A2", new, False)
    assert db.weak_items("A1", due_only=False) == [old.key] and db.weak_items("A2", due_only=False) == [new.key]
    assert progress.weak_items(db, due_only=False) == [old, new]
    db.set_setting("level", "A1")
    assert progress.weak_items(db, due_only=False) == [old]


def test_tutor_and_sentences_know_the_lower_levels(db):
    db.set_setting("level", "B1")
    first = course.lesson("B1", 1)
    assert progress.grammar_known(db, "B1") == ["everything from A1", "everything from A2", first.grammar]
    assert sentences.reached(db, "A2") == 24 and sentences.reached(db, "B1") == 1


def test_finished_level_leads_to_the_next(clock, db):
    tasks = {task.id: task for task in plan.today(db)}
    assert tasks["course"].title.startswith("A1, 1-dars.") and tasks["course"].context == {"lesson": 1}
    pass_all(db, "A1")
    done = {task.id: task for task in plan.today(db)}["course"]
    assert done.finished and "A1 kursi tugadi" in done.note  # bugunga yetarli, keyingi daraja ertaga boshlanadi
    clock.day(1)
    assert {task.id: task for task in plan.today(db)}["course"].context == {"level": "A2"}
    db.set_setting("level", "A2")
    assert {task.id: task for task in plan.today(db)}["course"].context == {"lesson": 1}
    db.set_setting("level", "B2")
    pass_all(db, "B2")
    assert "course" not in {task.id for task in plan.today(db)}


@pytest.mark.parametrize("level", content.ACTIVE_LEVELS)
def test_every_level_has_games_and_an_exam(db, level):
    db.set_setting("level", level)
    assert exam.variants(exam.level_for(level)) and exam.level_for(level) in content.levels_up_to(level)
    for game in listening.GAMES:
        if game.build and listening.is_open(game, level, 1):
            assert len(listening.play(game, level, 1, seed=1)) >= 5, game.id


# --- videosi yo‘q darslar -------------------------------------------------------------------
def test_lesson_without_a_video_starts_with_its_goals(db):
    with_video, without = course.lesson("A1", 1), next(lesson for lesson in course.lessons("B2") if not lesson.video)
    assert (steps(with_video)[0].id, steps(with_video)[0].title) == ("video", "Video dars")
    assert (steps(without)[0].id, steps(without)[0].title, without.video_url) == ("video", "Kirish", "")
    assert not [video for video in db.videos(level="B2") if "KUTILMOQDA" in video["url"]]


def test_learner_video_belongs_to_one_lesson(db):
    first, second = (f"https://www.youtube.com/watch?v={name}" for name in ("aaaaaaaaaaa", "bbbbbbbbbbb"))
    for url in (first, second):
        db.add_video(url, url[-3:], "KH", "A2")
    assert db.lesson_video("A2", 3) is None
    db.attach_video("A2", 3, first)
    db.attach_video("A2", 3, second)
    assert db.lesson_video("A2", 3)["title"] == "bbb" and db.lesson_video("A2", 4) is None and db.lesson_video("B1", 3) is None
    db.delete_video(db.video_by_url(second)["id"])
    assert db.lesson_video("A2", 3) is None and db.video_by_url(first)


def test_level_and_videos_travel_with_the_cloud_copy(db, tmp_path):
    url = "https://www.youtube.com/watch?v=aaaaaaaaaaa"
    db.set_setting("level", "A2")
    db.add_video(url, "Dativ", "KH", "A2")
    db.attach_video("A2", 2, url)
    other = Database(tmp_path / "other.db")
    merge.merge(other, merge.dump(db))
    assert other.level == "A2" and other.lesson_video("A2", 2)["title"] == "Dativ"
    other.close()


@pytest.mark.parametrize("url, video", [
    ("https://www.youtube.com/watch?v=oGY1i_fWQMY", "oGY1i_fWQMY"), ("https://www.youtube.com/playlist?list=PLkREkayoYCyJWJqU", ""), ("", ""),
])
def test_video_id(url, video):
    assert video_info.video_id(url) == video
