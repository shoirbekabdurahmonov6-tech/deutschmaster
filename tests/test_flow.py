"""Darsning yagona tartibi: eslash, ko‘rish, qoida, mashq, o‘zim, sinov. Har bosqichning eng kam talabi bajarilmasa, keyingisi ochilmaydi."""
import pytest

from core import content, course, discovery, exercises, flow, lexicon, sentence_bank
from core.items import Item
from core.progress import GROUPS, TEST, Progress, steps

LEVELS = content.ACTIVE_LEVELS
EVERY = [lesson for level in LEVELS for lesson in course.lessons(level)]


# --- tartib ---------------------------------------------------------------------------------
@pytest.mark.parametrize("level", LEVELS)
def test_every_lesson_follows_the_same_order(level):
    for lesson in course.lessons(level):
        plan = steps(lesson)
        groups = [GROUPS.index(step.group) for step in plan]
        assert groups == sorted(groups) and plan[-1].id == TEST and plan[-1].need == exercises.PASS_SCORE, lesson.number
        assert {"words", "video", "grammar", "cloze", "sentences", "talk"} <= {step.id for step in plan}, lesson.number
        assert ("recall" in {step.id for step in plan}) == bool(flow.earlier(lesson))


def test_steps_open_one_after_another(db):
    lesson = course.lesson("A1", 9)
    order = [step.id for step in steps(lesson)]
    assert Progress(db, "A1").closed(lesson) == set(order[1:])
    for place, step in enumerate(steps(lesson)[:-1]):
        state = Progress(db, "A1")
        assert state.step_open(lesson, step.id) and not state.step_open(lesson, order[place + 1]) and state.next_step(lesson).id == step.id
        if step.need:
            db.finish_step("A1", 9, step.id, step.need - 1)
            state = Progress(db, "A1")
            assert not state.step_done(lesson, step.id) and str(step.need) in state.why_closed(lesson, order[place + 1])
        db.finish_step("A1", 9, step.id, step.need or 100)
    assert Progress(db, "A1").test_open(lesson)


def test_finished_lesson_is_never_locked_again(db):
    lesson = course.lesson("A1", 1)
    db.finish_step("A1", 1, TEST, 90)
    state = Progress(db, "A1")
    assert state.closed(lesson) == set() and all(state.step_open(lesson, step.id) for step in steps(lesson)) and state.is_open(course.lesson("A1", 2))


# --- savollar ---------------------------------------------------------------------------------
@pytest.mark.parametrize("lesson", [course.lesson("A1", 1), course.lesson("A1", 2), course.lesson("A1", 12), course.lesson("B2", 1)], ids=str)
def test_recall_asks_only_the_past(db, lesson):
    items = flow.recall_items(db, lesson, 1)
    if not flow.earlier(lesson):
        assert items == []
        return
    past = {(one.level, one.number) for one in flow.earlier(lesson)}
    assert len(items) == 5 and len({item.key for item in items}) == 5 and all((item.level, item.lesson) in past for item in items)
    assert not [item for item in items if item.kind == "dictation"]  # internetsiz ham o‘tadi


def test_mistakes_are_recalled_first(db):
    lesson, wrong = course.lesson("A1", 5), course.lesson("A1", 4).exercises[1].items[2]
    db.answer_item("A1", wrong.key, False)
    assert wrong.key in {item.key for item in flow.recall_items(db, lesson, 3)} and wrong.key in {item.key for item in flow.mixed_items(db, lesson, 3)}


def test_mixed_exercise_never_asks_one_lesson_twice_in_a_row(db):
    for number in (4, 9, 20):
        items = flow.mixed_items(db, course.lesson("A1", number), 2)
        new = [place for place, item in enumerate(items) if item.lesson == number]
        assert len(items) == flow.MIXED_NEW + flow.MIXED_OLD and len(new) == flow.MIXED_NEW and all(b - a > 1 for a, b in zip(new, new[1:]))


def test_every_lesson_has_sentences_to_build(db):
    for lesson in EVERY:
        items = flow.sentence_items(db, lesson, 1)
        assert len(items) >= 3 and all(item.lesson == lesson.number for item in items), (lesson.level, lesson.number)


def test_built_sentences_reach_the_arena(db):
    lesson = course.lesson("A1", 3)
    items = flow.sentence_items(db, lesson, 1)
    flow.save_sentences(db, lesson, [(items[0], True), (items[1], False)])
    assert db.last_scores(sentence_bank.KIND) == {items[0].prompt: 100, items[1].prompt: 30}
    assert items[0].prompt not in {item.prompt for item in flow.sentence_items(db, lesson, 1)[:3]}


# --- matnda ko‘rish ------------------------------------------------------------------------------
@pytest.mark.parametrize("level", LEVELS)
def test_input_texts_use_known_words(level):
    without = []
    for number, one in discovery.texts(level).items():
        lesson = course.lesson(level, number)
        assert lesson and one.asks and one.sample and one.result and len(one.questions) >= 2, number
        assert "**" in one.text and "**" not in one.plain
        if not lexicon.words_in(one.plain, list(lesson.words)):
            without.append(number)
    assert len(without) <= 1, f"dars so‘zi yo‘q: {without}"


@pytest.mark.parametrize("level", LEVELS)
def test_every_rule_has_a_text_before_it(level):
    assert set(discovery.texts(level)) == {lesson.number for lesson in course.lessons(level)}


# --- o‘zi haqida ----------------------------------------------------------------------------------
def test_own_text_is_checked_without_ai(db):
    lesson = course.lesson("A1", 2)
    good = "Ich heiße Karim. Ich bin aus Usbekistan. Ich bin Student und ich bin heute zu Hause. Meine Mutter ist krank."
    assert all(check.ok for check in flow.check_own(lesson, good))
    assert not any(check.ok for check in flow.check_own(lesson, ""))
    assert not flow.check_own(lesson, flow.own_sample(lesson))[-1].ok  # namunani ko‘chirish o‘tmaydi
    assert all(flow.own_prompts(one) for one in EVERY)
    flow.save_own(db, lesson, good)
    assert db.attempts(flow.OWN)[0]["payload"]["text"] == good


# --- ishora ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind, answer, given, part", [
    ("fill", "bin", "bist", "“b” bilan boshlanadi, 3 ta harf"),
    ("order", "Heute lerne ich Deutsch.", "Heute ich lerne Deutsch.", "tartibini o‘zgartiring"),
    ("translate", "Ich habe einen Bruder.", "Ich habe ein Bruder.", "“ein”"),
    ("translate", "Ich habe einen Bruder.", "Ich habe Bruder.", "1 ta so‘z yetishmayapti"),
    ("fix", "Er ist müde.", "Er bist müde.", "Xato hali joyida"),
])
def test_first_mistake_gets_a_hint_not_the_answer(kind, answer, given, part):
    hint = exercises.hint(Item(kind, "Er bist müde.", (answer,)), given)
    assert part in hint and answer not in hint


def test_choices_have_no_hint():
    assert exercises.hint(Item("choice", "Ich ___ müde.", ("bin",), ("bin", "bist")), "bist") == ""
