"""Ikkita video kurs: grammatika videolari darslarga, suhbat mavzulari lug‘ati bilan takrorlash jadvaliga bog‘langan."""
import pytest

from core import content, course, plan, repeat, videos
from core.progress import TEST, VIDEO, Progress

LESSONS = [lesson for level in content.ACTIVE_LEVELS for lesson in course.lessons(level)]


def learn(db, level: str, last: int) -> None:
    for number in range(1, last + 1):
        db.finish_step(level, number, TEST, 90)


# --- grammatika kursi -----------------------------------------------------------------------
def test_grammar_course_is_complete_and_in_order():
    course_videos = videos.grammar()
    assert [one.number for one in course_videos] == list(range(1, 101)) and len({one.id for one in course_videos}) == 100
    for one in course_videos:
        assert one.places or one.number in videos.extras(), one.title  # har videoning darsi yoki o‘z topshirig‘i bor
        assert course.lesson(videos.place(one).level, videos.place(one).lesson)


def test_lessons_and_the_course_name_the_same_videos():
    known = {one.id: one for one in videos.grammar()}
    for lesson in LESSONS:
        found = videos.of_lesson(lesson.level, lesson.number)
        assert lesson.video == (found[0].id if found else ""), (lesson.level, lesson.number)
        for one in found:
            assert (known[one.id].number, known[one.id].title) == (one.number, one.title)
            assert (lesson.level, lesson.number) in {(place.level, place.lesson) for place in known[one.id].places}
    assert all(lesson.video for lesson in LESSONS if lesson.level == "A1")


@pytest.mark.parametrize("extra", videos.extras().values(), ids=lambda extra: str(extra.number))
def test_extra_videos_have_a_rule_and_questions(extra):
    assert not videos.grammar()[extra.number - 1].places and len(extra.items) >= 6
    assert {kind for kind, *_rest in extra.blocks} == {"point", "example"}
    for item in extra.items:
        assert item.answers[0] in item.options and len(set(item.options)) == len(item.options) >= 3


def test_video_seen_in_the_catalogue_counts_in_its_lesson(db):
    lesson, one = course.lesson("A1", 9), videos.grammar()[8]
    assert one.id == lesson.video and not Progress(db, "A1").step_done(lesson, VIDEO)
    db.watch_video(one.url, one.title, lesson.topic, "A1")
    state = Progress(db, "A1")
    assert state.step_done(lesson, VIDEO) and not state.is_open(lesson)  # videoni oldinroq ko‘rish darsni ochmaydi
    assert db.watched_urls() == {one.url} and videos.own(db) == []
    db.watch_video(one.url, one.title, lesson.topic, "A1", False)
    assert db.watched_urls() == set() and not Progress(db, "A1").step_done(lesson, VIDEO)


def test_next_grammar_video_follows_the_course(db):
    assert videos.next_grammar(db).number == 1
    learn(db, "A1", 4)
    assert videos.next_grammar(db).id == course.lesson("A1", 5).video
    one = videos.next_grammar(db)
    db.watch_video(one.url, one.title, "KH", "A1")
    assert videos.next_grammar(db).number == 1  # joriy darsniki ko‘rildi: endi tartib bo‘yicha ko‘rilmagani
    db.set_setting("level", "B1")
    assert videos.next_grammar(db).id == course.lesson("B1", 1).video or videos.place(videos.next_grammar(db)).level == "B1"


def test_video_without_a_lesson_is_offered_after_its_lesson(db):
    assert videos.next_extra(db) is None
    db.set_setting("level", "A2")
    first = videos.next_extra(db)  # A1 darslaridan keyin turadigani
    assert first.number in videos.extras() and videos.extras()[first.number].place.level == "A1"
    learn(db, "A2", 24)
    numbers = []
    while one := videos.next_extra(db):
        numbers.append(one.number)
        db.add_attempt(videos.KIND, "A2", one.title, 80, {"video": one.number})
    assert numbers == sorted(numbers) and videos.extra_scores(db) == dict.fromkeys(numbers, 80)
    assert {videos.extras()[number].place.level for number in numbers} == {"A1", "A2"}


# --- konspekt va o‘z videolari --------------------------------------------------------------------
def test_notes_are_kept_before_the_video_is_marked(db):
    one = videos.grammar()[0]
    db.save_video_notes(one.url, "a, be, tse", one.title, "KH", "A1")
    assert db.video_by_url(one.url)["notes"] == "a, be, tse" and db.watched_urls() == set()
    db.watch_video(one.url, one.title, "KH", "A1")
    assert db.video_by_url(one.url)["notes"] == "a, be, tse" and db.watched_urls() == {one.url}


def test_own_videos_are_listed_apart(db):
    one = videos.grammar()[0]
    db.watch_video(one.url, one.title, "KH", "A1")
    db.add_video("https://www.youtube.com/watch?v=aaaaaaaaaaa", "Mening videom", "KH", "A1")
    db._run("INSERT INTO videos (url, title, topic, level, lesson, created_at) VALUES ('https://www.youtube.com/watch?v=bbbbbbbbbbb', 'Eski', 'KH', 'A1', 3, '')")
    assert [row["title"] for row in videos.own(db)] == ["Mening videom"]  # eski versiya darsga qo‘ygan video ro‘yxatga chiqmaydi
    db.save_video_notes("https://www.youtube.com/watch?v=bbbbbbbbbbb", "konspekt", "Eski", "KH", "A1")
    assert len(videos.own(db)) == 2 and videos.own(db, "A2") == [] and videos.own(db, watched=1) == []


# --- suhbat kursi -------------------------------------------------------------------------------------
def test_conversation_course_is_complete():
    units = videos.units()
    assert [one.number for one in units] == list(range(1, 48))
    for one in units:
        assert one.videos and course.lesson(one.level, one.lesson) and (one.words or one.review), one.title
        for word in one.words:
            assert word["uz"] and word["example_de"] and word["example_uz"], word["lemma"]
    ids = [video.id for one in units for video in one.videos]
    assert len(ids) == len(set(ids)) and not set(ids) & {one.id for one in videos.grammar()}


def test_word_of_both_courses_is_one_card(db):
    for one in videos.units():
        assert {(word["article"], word["lemma"]) for word in db.unit_words(one.number)} <= {(word["article"], word["lemma"]) for word in one.words}
    names = [(row["pos"], row["article"], row["lemma"]) for level in content.LEVELS for row in db.words(level, limit=5000)]
    assert len(names) == len(set(names))


def test_unit_opens_after_its_lesson_and_ends_with_its_words(db):
    first, second = videos.units()[:2]
    assert videos.suggestion(db) is None
    learn(db, "A1", first.lesson)
    assert videos.suggestion(db) is first
    task = next(task for make in [plan._unit] if (task := make(db, db.today_counts())))
    assert task.context == {"unit": 1} and task.goal == 2 and not task.finished
    db.finish_step(videos.STEPS, 1, videos.VIDEO)
    assert not videos.step_done(db.lesson_steps(videos.STEPS), first) and repeat.schedule(db, repeat.TALK) == []
    db.finish_step(videos.STEPS, 1, videos.WORDS, 90)
    assert videos.step_done(db.lesson_steps(videos.STEPS), first) and [row.lesson for row in repeat.schedule(db, repeat.TALK)] == [1]
    assert db.today_counts()["unit"] == 2 and db.today_counts()["course"] == first.lesson and plan._unit(db, db.today_counts()).finished
    learn(db, "A1", second.lesson)
    assert videos.suggestion(db) is second
