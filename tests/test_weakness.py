"""“Kamchiliklarim”: qaysi mavzu va ko‘nikma orqada qolayotgani, har 10 darsdan keyingi xulosa."""
from core import course, plan, weakness
from core.progress import TEST


def finish(db, last: int, level: str = "A1") -> None:
    for number in range(1, last + 1):
        db.finish_step(level, number, TEST, 90)


def wrong(db, lesson: int, count: int, level: str = "A1") -> list[str]:
    keys = [item.key for item in course.lesson(level, lesson).items[:count]]
    for key in keys:
        db.answer_item(level, key, False)
    return keys


def test_nothing_is_weak_at_the_start(db):
    report = weakness.report(db, "A1")
    assert report.weak == [] and report.weakest_skill is None and weakness.practice(db, report) == []
    finish(db, 1)
    assert "jiddiy kamchilik yo‘q" in weakness.report(db, "A1").text


def test_topic_with_many_mistakes_is_named(db):
    finish(db, 6)
    wrong(db, 3, 6)
    wrong(db, 5, 1)  # bitta xato hali kamchilik emas
    report = weakness.report(db, "A1")
    assert [topic.lesson for topic in report.weak] == [3] and report.topics[0].lesson == 3 and report.topics[0].samples
    assert course.lesson("A1", 3).title in report.text


def test_corrected_topic_is_not_weak_any_more(db):
    finish(db, 6)
    keys = wrong(db, 3, 6)
    for key in keys * 2:
        db.answer_item("A1", key, True)
    assert weakness.report(db, "A1").weak == []


def test_practice_starts_with_the_weak_topic(db):
    finish(db, 6)
    keys = wrong(db, 3, 6)
    items = weakness.practice(db, weakness.report(db, "A1"), seed=1)
    assert 0 < len(items) <= weakness.PRACTICE and set(keys) & {item.key for item in items}


def test_weakest_skill_is_found(db):
    finish(db, 3)
    for score in (40, 50, 45):
        db.add_attempt("listening", "A1", "o‘yin", score, {})
    db.add_attempt("reading", "A1", "matn", 90, {})
    report = weakness.report(db, "A1")
    assert report.weakest_skill.id == "listening" and "orqada qolyapti" in report.text


def test_summary_comes_after_every_ten_lessons(clock, db):
    finish(db, 9)
    assert not weakness.due(db) and "weakness" not in [task.page for task in plan.today(db)]
    db.finish_step("A1", 10, TEST, 80)
    wrong(db, 4, 6)
    assert weakness.due(db) == 10 and "weakness" in [task.page for task in plan.today(db)]
    weakness.save(db, weakness.report(db, "A1"))
    assert not weakness.due(db) and len(weakness.summaries(db, "A1")) == 1
    db.finish_step("A1", 11, TEST, 80)
    assert not weakness.due(db)


def test_next_summary_tells_what_got_better(db):
    finish(db, 10)
    keys = wrong(db, 4, 6)
    weakness.save(db, weakness.report(db, "A1"))
    for key in keys * 2:
        db.answer_item("A1", key, True)
    finish(db, 20)
    assert weakness.save(db, weakness.report(db, "A1")) == {"closed": 1, "before": 1}
