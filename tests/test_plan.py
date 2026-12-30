"""Bugungi reja: ilova nima qilishni o‘zi aytadi va tartib saqlanadi."""
from core import checkpoint, content, course, plan, progress, videos
from core.database import Database
from core.progress import TEST


def learn(db, level: str, last: int) -> None:
    for number in range(1, last + 1):
        db.finish_step(level, number, TEST, 90)


def ids(db) -> list[str]:
    return [task.id for task in plan.today(db)]


def test_first_day_starts_with_the_first_lesson(db):
    tasks = plan.today(db)
    assert plan.now(db, tasks).context == {"lesson": 1} and plan.progress(tasks)[0] == 0
    assert not [task for task in tasks if task.group == plan.REPEAT]


def test_repetition_comes_before_the_new_lesson(clock, db):
    learn(db, "A1", 2)
    db.answer_item("A1", course.lesson("A1", 1).items[0].key, False)
    clock.day(1)
    tasks = plan.today(db)
    groups = [task.group for task in tasks]
    assert groups == sorted(groups, key=list(plan.GROUPS).index)
    assert [task.id for task in tasks if task.group == plan.REPEAT] == ["words", "topic-A1-1", "topic-A1-2", "review"]
    assert plan.now(db, tasks).id == "words" and plan.now(db, tasks).goal == 24
    for word in db.card_session():
        db.review_word(word["id"], 5, "cards")
    tasks = plan.today(db)
    assert tasks[0].finished and tasks[0].title == "Bugungi lug‘at takrorlandi" and plan.now(db, tasks).id == "topic-A1-1"


def test_day_ends_when_everything_is_done(clock, db):
    for _ in range(plan.SENTENCES_PER_DAY):
        db.add_attempt("sentence", "A1", "gap", 100, {})
    for step in progress.steps(course.lesson("A1", 1))[:plan.STEPS_PER_DAY]:
        db.finish_step("A1", 1, step.id, 100)
    for task in plan.today(db):
        if task.id == "listening":
            db.add_attempt("listening", "A1", "o‘yin", 100, {})
    tasks = plan.today(db)
    assert all(task.finished for task in tasks) and plan.now(db, tasks) is None and plan.progress(tasks) == (len(tasks), len(tasks))


def test_practice_can_wait_until_the_end(clock, db):
    for step in progress.steps(course.lesson("A1", 1))[:plan.STEPS_PER_DAY]:
        db.finish_step("A1", 1, step.id, 100)
    first, second = [task for task in plan.today(db) if not task.finished]
    assert plan.now(db, plan.today(db)).id == first.id
    plan.postpone(db, first)
    assert plan.now(db, plan.today(db)).id == second.id
    plan.postpone(db, second)
    assert plan.now(db, plan.today(db)).id == first.id  # hammasi surilgan bo‘lsa, navbat yana boshidan
    clock.day(1)
    assert plan._later(db) == []  # ertaga hech narsa surilmagan


def test_every_practice_gets_its_day(clock, db):
    learn(db, "A1", 5)
    db.finish_step(videos.STEPS, 1, videos.VIDEO)
    kinds = set()
    for day in range(1, 9):
        clock.day(day)
        practice = [task.id for task in plan.today(db) if task.group == plan.PRACTICE_GROUP]
        assert len(practice) == plan.PRACTICE_PER_DAY and len(set(practice)) == len(practice)
        kinds |= set(practice)
    assert {"sentence", "listening", "unit", "translate"} <= kinds


def test_finished_practice_stays_on_the_list(clock, db):
    learn(db, "A1", 5)
    day = 0
    while "listening" in ids(db):
        day += 1
        clock.day(day)
    db.add_attempt("listening", "A1", "o‘yin", 100, {})  # rejada yo‘q edi, lekin o‘quvchi o‘zi bajardi
    assert next(task for task in plan.today(db) if task.id == "listening").finished


def test_every_task_opens_a_real_page(clock, db, keys):
    from ui.registry import PAGES
    learn(db, "A1", 6)
    seen = set()
    for day in range(8):
        clock.day(day)
        seen |= {(task.id.partition("-")[0], task.page) for task in plan.today(db)}
    assert {page for _task, page in seen} <= {page.id for page in PAGES} and ("speaking", "speaking") in seen and ("checkpoint", "course") in seen


def test_whole_course_can_be_finished_step_by_step(clock, tmp_path):
    """Reja aytganini bajargan o‘quvchi A1 dan B2 ga yetadi: hech bir joyda to‘xtab qolmaydi."""
    db, day = Database(tmp_path / "kurs.db"), 0
    for level in content.ACTIVE_LEVELS:
        db.set_setting("level", level)
        for _ in range(len(course.lessons(level)) + len(checkpoint.of_level(level))):
            day += 1
            clock.day(day)
            state = progress.Progress(db, level)
            if state.checkpoint:
                assert f"checkpoint-{state.checkpoint.number}" in ids(db)
                db.finish_step(level, state.checkpoint.number, checkpoint.STEP, 80)
            else:
                assert state.is_open(state.current)
                db.finish_step(level, state.current.number, TEST, 80)
        assert progress.Progress(db, level).complete
    db.close()
