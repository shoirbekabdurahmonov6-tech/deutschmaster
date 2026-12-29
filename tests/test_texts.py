"""Matnni to‘ldirish, oraliq imtihon va tarjima arenasi: matnlarning o‘zi va daraja oshishiga ta’siri."""
import re

import pytest

from core import checkpoint, cloze, content, course, dates, exercises, glossary, plan, questions, repeat, translation
from core.items import GAP
from core.progress import CLOZE, TEST, Progress, steps

LEVELS = content.ACTIVE_LEVELS
TEXTS = [text for level in LEVELS for text in cloze.texts(level).values()]
EXAMS = [one for level in LEVELS for one in checkpoint.of_level(level)]
STORIES = [text for level in LEVELS for text in translation.texts(level)]
NAMES = set("Afandi Ali Aziza Bella Dilnoza Lola Malika Max Nigora Nodira Otabek Rex Rustam Timur Zarina Basel Berlin Bonn Bremen Dresden Hamburg "
            "Kassel Kiel Köln Leipzig London Passau Taschkent Tirol Ulm Wien".split())


def name(one) -> str:
    return f"{one.level}-{getattr(one, 'lesson', None) or one.number}"


def learn(db, level: str, *numbers: int) -> None:
    for number in numbers:
        db.finish_step(level, number, TEST, 90)


# --- matnni to‘ldirish ----------------------------------------------------------------------
def test_every_lesson_has_its_text():
    assert {(text.level, text.lesson) for text in TEXTS} == {(lesson.level, lesson.number) for level in LEVELS for lesson in course.lessons(level)}


@pytest.mark.parametrize("text", TEXTS, ids=name)
def test_gaps_are_answerable(text):
    assert cloze.GAPS[0] <= len(text.gaps) <= cloze.GAPS[1] and 30 <= len(text.text.split()) <= 90
    assert not re.search(r"\s[,.!?]|_|\[|\]", text.text)
    answers = [gap.answers[0] for gap in text.gaps]
    assert all(ok for _gap, ok in text.check(answers)) and not any(ok for _gap, ok in text.check(["?"] * len(answers)))
    assert sorted(text.bank()) == sorted([*answers, *text.extra]) and 1 <= len(text.extra)
    for gap in text.gaps:
        assert gap.prompt.count(GAP) == 1 and not set(text.extra) & set(gap.answers)
        assert questions.by_key(text.level, gap.key) is not None  # xato qilingani keyin takrorlashga qaytadi


@pytest.mark.parametrize("change, message", [
    (("[heiße]", "heiße"), "bo‘sh joy"), (("+ ist", "+ heiße"), "bitta so‘z"), (("= ", "- "), "tarjima"),
])
def test_broken_text_is_explained(change, message):
    good = ["1 | Ali", "> Ich [heiße] Ali. Ich [bin] 20. Ich [wohne] hier. Ich [lerne] gern.", "+ ist, sind", "= Men Aliman."]
    assert len(cloze.read(good, "A1").gaps) == 4
    with pytest.raises(ValueError, match=message):
        cloze.read([line.replace(*change) for line in good], "A1")


def test_question_is_the_sentence_around_the_gap():
    text = cloze.read(["1 | Ali", "> Ich [heiße] Ali. Woher [kommst] du? Ich komme aus Taschkent, und du [wohnst] hier. Ich [lerne] gern.", "+ ist", "= …"], "A1")
    assert text.gaps[2].prompt == f"Ich komme aus Taschkent, und du {GAP} hier."
    assert GAP in text.gaps[0].prompt and "Woher" in text.gaps[0].prompt  # juda qisqa gapga yonidagisi qo‘shiladi


def test_test_stays_closed_until_the_text_is_filled(db):
    lesson = course.lesson("A1", 1)
    assert [step.id for step in steps(lesson)] == ["video", "grammar", "words", "ex1", "ex2", "ex3", "ex4", "ex5", "cloze", "listening", "talk", "test"]
    assert not Progress(db, "A1").test_open(lesson)
    db.finish_step("A1", 1, CLOZE, exercises.PASS_SCORE - 1)
    state = Progress(db, "A1")
    assert not state.test_open(lesson) and not state.step_done(lesson, CLOZE)
    db.finish_step("A1", 1, CLOZE, exercises.PASS_SCORE)
    assert Progress(db, "A1").test_open(lesson)


def test_lesson_finished_in_the_old_version_stays_finished(db):
    learn(db, "A1", 1)
    state = Progress(db, "A1")
    assert state.finished(course.lesson("A1", 1)) and state.test_open(course.lesson("A1", 1)) and state.current.number == 2


# --- oraliq imtihon -----------------------------------------------------------------------------
@pytest.mark.parametrize("level", LEVELS)
def test_exams_cover_every_lesson_once(level):
    covered = [lesson.number for one in checkpoint.of_level(level) for lesson in one.lessons]
    assert covered == [lesson.number for lesson in course.lessons(level)] and checkpoint.of_level(level)[0].number == 6


@pytest.mark.parametrize("one", EXAMS, ids=name)
def test_exam_asks_about_each_topic(one):
    assert {item.lesson for item in one.grammar} == {lesson.number for lesson in one.lessons}
    assert len(one.reading) >= 2 and len(one.listening) >= 2 and len(one.letter.points) >= 2 and one.letter.text
    for seed in range(3):
        paper = checkpoint.paper(one, seed)
        assert len(paper.questions) == len(one.lessons) + len(one.grammar) and paper.text.lesson in {lesson.number for lesson in one.lessons}
        for item in (*paper.questions, *paper.text.gaps, *paper.tasks):
            assert item.answers[0] in item.options and len(set(item.options)) == len(item.options), item


def test_next_lesson_waits_for_the_exam(db):
    learn(db, "A1", *range(1, 7))
    state, seventh = Progress(db, "A1"), course.lesson("A1", 7)
    assert state.checkpoint.title == "Oraliq imtihon: 1–6-darslar" and not state.is_open(seventh) and not state.complete
    task = next(task for task in plan.today(db) if task.id.startswith("checkpoint"))
    assert task.context == {"checkpoint": 6, "level": "A1"} and "6 ta mavzuni o‘tdingiz" in task.note and "Keyingi dars" in task.note
    one = checkpoint.of_number("A1", 6)
    checkpoint.finish(db, one, 50, [])
    assert not Progress(db, "A1").is_open(seventh)
    assert "50 %" in next(task for task in plan.today(db) if task.id == "checkpoint-6").note
    checkpoint.finish(db, one, 80, [])
    state = Progress(db, "A1")
    assert state.is_open(seventh) and state.checkpoint is None and state.current is seventh
    assert next(task for task in plan.today(db) if task.id == "checkpoint-6").finished


def test_started_lesson_stays_open_after_the_update(db):
    """2.5 da oraliq imtihon yo‘q edi: 7-darsni boshlagan o‘quvchi uni davom ettira oladi."""
    learn(db, "A1", *range(1, 7))
    db.finish_step("A1", 7, "grammar")
    state = Progress(db, "A1")
    assert state.is_open(course.lesson("A1", 7)) and state.promise(state.checkpoint) == ""
    assert "Keyingi dars" not in next(task for task in plan.today(db) if task.id == "checkpoint-6").note


def test_last_exam_ends_the_course(db):
    learn(db, "A1", *(lesson.number for lesson in course.lessons("A1")))
    last = checkpoint.of_level("A1")[-1]
    for one in checkpoint.of_level("A1")[:-1]:
        checkpoint.finish(db, one, 80, [])
    state = Progress(db, "A1")
    assert state.checkpoint is last and not state.complete and "A1 kursi tugaydi" in state.promise(last)
    checkpoint.finish(db, last, 80, [])
    assert Progress(db, "A1").complete


def test_weak_topics_return_the_same_day(clock, db):
    learn(db, "A1", *range(1, 7))
    one = checkpoint.of_number("A1", 6)
    results = [(item, item.lesson != 3) for item in one.grammar]
    points = checkpoint.score(results)
    assert checkpoint.finish(db, one, points, results) == [3]
    assert [row.lesson for row in repeat.due(db, repeat.TOPIC)] == [3]
    task = next(task for task in plan.today(db) if task.id.startswith("topic"))
    assert task.context["topic"] == 3 and "Oraliq imtihonda" in task.note
    repeat.finish(db, course.lesson("A1", 3), 90)
    assert repeat.find(db, repeat.TOPIC, "A1", 3).due > dates.today()


def test_exam_score_without_ai_leaves_the_letter_out():
    items = [(item, index % 2 == 0) for index, item in enumerate(checkpoint.of_number("A1", 6).grammar[:10])]
    assert checkpoint.score(items) == 50 and checkpoint.score(items, 1.0) == 67 and checkpoint.score(items, 0.0) == 33 and checkpoint.score([]) == 0


# --- tarjima ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("level", LEVELS)
def test_every_level_has_tales_stories_and_news(level):
    texts = translation.texts(level)
    assert {text.kind for text in texts} == set(translation.KINDS) and len(texts) >= 9 and len({text.id for text in texts}) == len(texts)


@pytest.mark.parametrize("text", STORIES, ids=lambda text: text.id)
def test_every_word_of_a_text_can_be_looked_up(text):
    assert len(text.lines) >= 5 and course.lesson(text.level, text.lesson)
    for line in text.lines:
        for match in glossary.WORD.finditer(line.de):
            assert match.group() in NAMES or glossary.find(line.de, match.start(), text.words), (line.de, match.group())


def test_texts_open_with_the_lessons(db):
    first = translation.texts("A1")[0]
    assert translation.suggestion(db) is None and not translation.is_ready(first, db)
    learn(db, "A1", *range(1, first.lesson + 1))
    assert translation.suggestion(db) is first
    assert translation.finish(db, first, ["full", "half", "none", "full"]) == 63
    ready = [text for text in translation.texts("A1") if translation.is_ready(text, db)]
    assert translation.scores(db) == {first.id: 63} and translation.suggestion(db) is (ready[1] if len(ready) > 1 else first)
    task = next(task for task in plan.today(db) if task.id == "translate")
    assert task.finished and db.today_counts()["translate"] == 1


@pytest.mark.parametrize("answer, result", [
    ("Aziza Toshkentda yashaydi va u talaba.", "full"), ("aziza toshkentda turadi, talaba", "full"), ("Aziza Toshkentda o‘qiydi", "half"), ("It uyda.", "none"), ("  ", "none"),
])
def test_first_guess_without_ai(answer, result):
    assert translation.guess(answer, ("Aziza Toshkentda yashaydi va talaba.",)) == result


def test_missed_words_become_cards(clock, db):
    text = next(text for text in translation.texts("A1") if text.title == "Jeden Tag Tee")
    db.finish_step("A1", 1, "words")
    found = translation.remember(db, text, [[], ["lernt", "Deutsch"], ["Abend"], [], ["Brot", "yo‘q"], ["zusammen", "zusammen"]])
    assert {"lernen", "Abend", "Brot", "zusammen"} <= {word["lemma"] for word in found}
    tomorrow = {word["lemma"] for word in db.words(limit=5000) if word["due_date"] == (dates.today()).isoformat()}
    assert not tomorrow
    clock.day(1)
    assert {"Abend", "Brot", "zusammen"} <= {word["lemma"] for word in db.card_session()}
    db.review_word(db.find_word("Brot")["id"], 5, "cards")
    translation.remember(db, text, [[], [], [], [], ["Brot"], []])  # endi o‘rganilayotgan so‘z: xatolar bankiga tushadi
    assert db.find_word("Brot")["in_mistakes"] == 1
