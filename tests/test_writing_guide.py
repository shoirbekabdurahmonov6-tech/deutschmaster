"""“Qanday yoziladi” darslari: fayllari, bosqichlari, natijalari va kunlik rejadagi o‘rni."""
import re

import pytest

from core import config, content, course, exercises, merge, plan, questions, writing_guide
from core.course import CourseError
from core.progress import TEST, weak_items
from core.writing_guide import FRAME, GAP, KINDS, PHRASES, PRACTICE, RULES, SAMPLE, WRITE

GUIDES = [one for level in content.LEVELS for kind in KINDS for one in writing_guide.guides(level, kind)]
FIRST = writing_guide.guide("A1", "email", 1)
BLOCKS = {"text", "head", "example", "tip", "warning", "point", "table"}  # dars matni ko‘rsata oladigan bo‘laklar


def test_every_level_teaches_both_kinds():
    files = list((config.SEED_DIR / "writing").rglob("*.md"))
    assert len(GUIDES) == len(files) and all(writing_guide.guides(level, kind) for level in content.LEVELS for kind in KINDS)
    for level in content.LEVELS:
        for kind in KINDS:
            assert [one.number for one in writing_guide.guides(level, kind)] == list(range(1, len(writing_guide.guides(level, kind)) + 1))


@pytest.mark.parametrize("one", GUIDES, ids=lambda one: f"{one.level}-{one.kind}-{one.number}")
def test_guide_is_complete(one):
    for step in (RULES, FRAME, PHRASES, SAMPLE):
        assert {kind for kind, *_rest in one.blocks(step)} <= BLOCKS and one.blocks(step)
    assert one.goals and GAP in one.outline and GAP not in " ".join(line.de for line in one.sample)
    order = list(dict.fromkeys(line.part for line in one.frame))
    assert [part for part in order if part in {line.part for line in one.sample}] == list(dict.fromkeys(line.part for line in one.sample))
    assert one.words * 0.8 <= len(" ".join(line.de for line in one.sample).split()) <= one.words * 1.5
    assert 3 <= len(one.points) <= 4 and any(kind == "example" for kind, *_rest in one.phrases)
    assert 3 <= len(one.exercises) <= 5 and len({exercise.kind for exercise in one.exercises}) == len(one.exercises)


@pytest.mark.parametrize("one", GUIDES, ids=lambda one: f"{one.level}-{one.kind}-{one.number}")
def test_guide_questions_can_be_answered(one):
    for item in one.items:
        assert exercises.check(item, item.answers[0]).status == "correct", item.prompt
        assert questions.by_key(one.level, item.key), item.prompt  # xato qilinsa, takrorlashda topiladi
        if item.kind == "fix":
            assert not exercises.check(item, item.prompt).ok, item.prompt


def test_ready_task_and_outline_fit_the_guide(db):
    for one in GUIDES:
        task = writing_guide.writing_task(db, one)
        assert task["level"] == one.level and task["guide"] == one.number and task["words"] == one.words
        assert writing_guide.for_task(task, one.kind) is one
    informal = writing_guide.for_task({"level": "A1", "register": "informell"}, "email")
    assert informal.register == "informell" and writing_guide.for_task({"level": "A1", "register": "formell"}, "email").register == "formell"


def test_steps_are_kept_and_lead_on(db):
    assert writing_guide.next_step(db, FIRST) == RULES and writing_guide.suggestion(db, "A1", "email") is FIRST
    for step in (RULES, FRAME, PHRASES, SAMPLE):
        writing_guide.save(db, FIRST, step)
    writing_guide.save(db, FIRST, PRACTICE, 40)
    assert writing_guide.next_step(db, FIRST) == PRACTICE and not writing_guide.finished(db, FIRST)
    writing_guide.save(db, FIRST, PRACTICE, 85)
    assert writing_guide.next_step(db, FIRST) == WRITE and writing_guide.suggestion(db, "A1", "email") is not FIRST
    counts = db.today_counts()
    assert counts["course"] == 0 and counts["guide"] == 1 and db.lesson_steps("A1") == {}  # kurs darslari bilan aralashmaydi
    db.answer_item("A1", FIRST.items[0].key, False)
    assert [item.prompt for item in weak_items(db, due_only=False)] == [FIRST.items[0].prompt]


def test_guide_results_travel_between_devices(db):
    writing_guide.save(db, FIRST, PRACTICE, 85)
    assert "lesson_steps" in merge.TABLES and db.lesson_steps("EMAIL A1") == {1: {PRACTICE: 85}}


def test_writing_joins_the_plan_in_the_second_half_of_the_level(clock, db, keys):
    def writing(start: int = 1) -> list:
        return [task for day in range(start, start + len(plan.PRACTICE)) if clock.day(day) is None for task in plan.today(db) if task.id == "writing"]

    half = len(course.lessons("A1")) // 2
    for number in range(1, half):
        db.finish_step("A1", number, TEST, 90)
    assert not writing()
    db.finish_step("A1", half, TEST, 90)
    task = writing()[0]
    assert task.page == "email" and task.context == {"guide": 1, "level": "A1"} and FIRST.title in task.title
    for kind in KINDS:
        for one in writing_guide.guides("A1", kind):
            writing_guide.save(db, one, PRACTICE, 90)
    assert {task.context.get("tab") for task in writing(20)} == {"write"}  # hammasi o‘zlashtirilgach, yozish mashqi


def test_broken_guide_is_named_with_its_line():
    text = (config.SEED_DIR / "writing/a1/email_1.md").read_text(encoding="utf-8")
    for change in (("register: formell", "register: rasmiy"), ("words: 30", "words: ko‘p"), ("## Qolip", "## Shablon"),
                   ("Name | … | Ism va familiyangiz", "Name | …"), ("> Sie möchten im August", "Sie möchten im August")):
        assert change[0] in text
        with pytest.raises(CourseError, match="email_1.md"):
            writing_guide.parse(text.replace(*change), "email", "A1", "email_1.md")
    assert re.fullmatch(r"EMAIL A1", writing_guide.place(FIRST)[0])
