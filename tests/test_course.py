import random
import re

import pytest

from core import content, course, exercises, importer, lexicon, questions, srs
from core.course import CourseError
from core.items import GAP, TRUE_FALSE, Item
from core.progress import TEST, Progress, grammar_known

LESSONS = course.lessons("A1")
EVERY = [lesson for level in content.ACTIVE_LEVELS for lesson in course.lessons(level)]
SIZES = {"A1": 30, "A2": 24, "B1": 24, "B2": 24}
SAMPLE = """# 1 | Alifbo | Das Alphabet
video: oGY1i_fWQMY
stage: A1.1
topic: KH
grammar: Alphabet
goal: Harflarni aytasiz.

## Grammatika
Oddiy matn **qalin**.
| Harf | Nomi |
| A | a |
= Ich heiße Ali. = Mening ismim Ali.

## So‘zlar
n|der|Name|Namen|ism|Mein Name ist Ali.|Ismim Ali.

## Mashq: choice | Tanlang
Ich ___ Ali. = *heiße / heißt / heißen # ich → -e
B = *be / bi
C = *tse / ke
D = *de / di

## Mashq: truefalse | To‘g‘rimi?
21 = einundzwanzig = +
22 = zwanzigzwei = -
A = a = +
B = c = -

## Mashq: sort | Artikl | der / die / das
Name = der
Frau = die
Kind = das
Mann = der

## Mashq: match | Juftlang
A = a
B = be
C = tse
D = de

## Mashq: order | Tuzing
Mening ismim Ali. = Ich heiße Ali. / Mein Name ist Ali.
Sen kimsan? = Wer bist du?
U kim? = Wer ist er?
Bu kim? = Wer ist das?

## Eshitish | Tanishuv | Ikki kishi tanishyapti.
Anna (f): Hallo!
Ali (m): Hallo!
Anna (f): Wie heißt du?
Ali (m): Ich heiße Ali.
? Wer spricht? = *Ali / Paul
? Wie heißt er? = *Ali / Paul
? Wie heißt sie? = *Anna / Lena

## Suhbat
O‘zingizni tanishtiring.
"""


@pytest.mark.parametrize("level", content.ACTIVE_LEVELS)
def test_all_lessons_are_readable_and_complete(level):
    lessons, size = course.lessons(level), SIZES[level]
    assert [lesson.number for lesson in lessons] == list(range(1, size + 1))
    assert [lesson.stage for lesson in lessons] == [f"{level}.{part}" for part in (1, 2, 3) for _lesson in range(size // 3)]
    videos = [lesson.video for lesson in lessons if lesson.video]
    assert level != "A1" or len(set(videos)) == len(videos) == 30
    for lesson in lessons:
        assert len(lesson.exercises) == 5 and len(lesson.items) == 20 and len(lesson.words) == 12, lesson.number
        assert lesson.goals and lesson.talk and len(lesson.listening.questions) >= 3, lesson.number


@pytest.mark.parametrize("lesson", EVERY, ids=lambda lesson: f"{lesson.level}-{lesson.number:02}")
def test_own_answers_are_accepted_and_shown_well(lesson):
    keys = [item.key for item in lesson.items]
    assert len(set(keys)) == len(keys)
    for exercise in lesson.exercises:
        if exercise.kind == "match":
            assert len({item.answers[0] for item in exercise.items}) == 4, exercise.title
        for item in exercise.items:
            assert "|" not in item.prompt and "**" not in item.prompt, item.prompt
            for answer in item.answers:
                assert exercises.check(item, answer).status == "correct", (item.prompt, answer)
            if item.kind == "order":
                assert exercises.check(item, " ".join(exercises.chips(item))).answer
            if item.kind == "fill":
                assert item.prompt.count(GAP) == 1, item.prompt
    for kind, *_rest in lesson.blocks:
        assert kind in ("text", "head", "example", "tip", "warning", "point", "table")


PEOPLE = {"anna", "paul"}


@pytest.mark.parametrize("lesson", EVERY, ids=lambda lesson: f"{lesson.level}-{lesson.number:02}")
def test_written_answers_need_only_taught_words(lesson):
    """O‘quvchi o‘zi yozadigan gapda hali o‘tilmagan so‘z bo‘lmasin."""
    written = [item for item in lesson.items if item.kind in ("translate", "order", "fix", "dictation")]
    strange = {item.answers[0]: words for item in written
               if (words := set(lexicon.unknown(item.answers[0], lesson.level, lesson.number)) - PEOPLE)}
    assert strange == {}


def test_uncorrected_sentence_is_never_accepted():
    for item in (item for lesson in EVERY for item in lesson.items if item.kind == "fix"):
        verdict = exercises.check(item, item.prompt)
        assert verdict.status == "wrong", f"{item.prompt}: xato gapning o‘zi qabul qilindi"


def test_learner_variant_is_remembered_after_approval(db):
    item = next(item for lesson in LESSONS for item in lesson.items if item.answers[0] == "Das ist mein Freund.")
    exercises.record(db, "A1", item, False)
    assert exercises.judge(db, item, "Das ist mein guter Freund.").status == "wrong"
    exercises.accept(db, "A1", item, "Das ist mein guter Freund.")
    assert exercises.judge(db, item, "das ist mein guter freund").status == "correct"
    assert exercises.judge(db, item, "Das ist mein Bruder.").status == "wrong"
    assert db.weak_items("A1", due_only=False) == []  # xato deb yozilgan savol ro‘yxatdan chiqadi


def test_every_gender_note_in_the_course_matches_the_vocabulary():
    """“der Schlüssel → den Schlüssel” kabi izohdagi va saralash mashqidagi artikl lug‘atdagi bilan bir xil bo‘lsin."""
    known = {word["lemma"]: word["article"] for word in [*importer.seed_words(), *course.seed_words()] if word["pos"] == "n"}
    for lesson in EVERY:
        for item in lesson.items:
            if item.kind == "sort" and set(item.options) <= set(srs.ARTICLES) and item.prompt in known:
                assert item.answers[0] == known[item.prompt], (lesson.level, lesson.number, item.prompt)


def test_parser_reads_every_part():
    lesson = course.parse(SAMPLE, "A1")
    assert lesson.video_url.endswith("oGY1i_fWQMY") and lesson.words[0]["lesson"] == 1
    assert [kind for kind, *_rest in lesson.blocks] == ["text", "table", "example"]
    choice, truth, sort, match, order = lesson.exercises
    assert choice.items[0].options == ("heiße", "heißt", "heißen") and choice.items[0].note == "ich → -e"
    assert truth.items[0].prompt == "21 = einundzwanzig" and truth.items[1].answers == (TRUE_FALSE[1],)
    assert sort.items[0].options == srs.ARTICLES and match.items[2].answers == ("tse",)
    assert order.items[0].answers == ("Ich heiße Ali.", "Mein Name ist Ali.")
    assert lesson.listening.lines[1] == {"speaker": "Ali", "gender": "male", "text": "Hallo!"}


@pytest.mark.parametrize("old, new, message", [
    ("video: oGY1i_fWQMY", "video: qisqa", "video id"),
    ("topic: KH", "topic: YO", "mavzu"),
    ("*be / bi", "be / bi", "to‘g‘ri javob"),
    ("22 = zwanzigzwei = -", "22 = zwanzigzwei = yo‘q", "“+” yoki “-”"),
    ("Mann = der\n", "", "4 ta topshiriq"),
    ("## Mashq: match | Juftlang", "## Mashq: sort | Juftlang | a / be / tse / de", "turli mashq"),
    ("Anna (f): Hallo!", "Anna: Hallo!", "dialog qatori"),
    ("| A | a |", "| A | a | b |", "ustunlar"),
])
def test_parser_names_the_broken_line(old, new, message):
    with pytest.raises(CourseError, match=re.escape(message)):
        course.parse(SAMPLE.replace(old, new, 1), "A1", "01.md")


# --- javobni tekshirish ------------------------------------------------------------------
@pytest.mark.parametrize("kind, right, given, status", [
    # hisobga olinmaydi: tinish belgisi, bosh harf, ae, defis, raqam
    ("translate", "Guten Tag, Herr Karimov! Wie geht es Ihnen?", "guten tag herr karimov wie gehts ihnen", "correct"),
    ("dictation", "Wie geht’s?", "wie gehts", "correct"),
    ("translate", "Der Schlüssel ist hier.", "der Schluessel ist hier", "correct"),
    ("translate", "Ich fahre mit der U-Bahn.", "Ich fahre mit der U Bahn", "correct"),
    ("translate", "Ich bin zwanzig Jahre alt.", "Ich bin 20 Jahre alt", "correct"),
    ("fill", "Mach", "mach!", "correct"),
    # qabul qilinadi, lekin yozilishi aytiladi
    ("translate", "Das Kind schläft.", "das kind schlaft", "minor"),
    ("dictation", "Mein Koffer ist schwer.", "Mein Kofer ist schwer", "minor"),
    ("translate", "Der Tisch ist groß.", "Der Tish ist gros", "minor"),
    ("translate", "Das ist nicht teuer.", "Das ist nich teuer", "minor"),
    ("fill", "müssen", "mussen", "minor"),
    # xato: shakl, artikl, tartib, tushib qolgan so‘z, boshqa so‘z
    ("translate", "Er lernt Deutsch.", "Er lernst Deutsch.", "wrong"),
    ("translate", "Ich habe einen Bruder.", "Ich habe ein Bruder", "wrong"),
    ("translate", "Das Kind isst Brot.", "Das Kind ist Brot", "wrong"),
    ("translate", "Wir gehen nach Hause.", "Wir gehen Hause", "wrong"),
    ("fill", "den", "dem", "wrong"),
    ("fill", "fährt", "fahrt", "wrong"),
    ("fix", "Du fährst nach Taschkent.", "Du fahrst nach Taschkent.", "wrong"),
    ("fix", "Heute regnet es.", "Heute es regnet.", "wrong"),
    ("translate", "Ich komme.", "", "wrong"),
    ("translate", "Ich komme.", "?!", "wrong"),
    # darak gapda oldinga boshqa bo‘lak chiqishi mumkin, lekin fe’l ikkinchi o‘rinda qoladi
    ("order", "Ich lerne heute Deutsch.", "Heute lerne ich Deutsch", "correct"),
    ("translate", "Ich stehe um sieben Uhr auf.", "Um sieben Uhr stehe ich auf.", "correct"),
    ("translate", "Heute kocht meine Mutter.", "Meine Mutter kocht heute.", "correct"),
    ("order", "Ich lerne heute Deutsch.", "heute Ich lerne Deutsch", "wrong"),
    ("order", "Lernst du heute Deutsch?", "du Lernst heute Deutsch", "wrong"),
])
def test_answer_checking(kind, right, given, status):
    assert exercises.check(Item(kind, "Du fahrst nach Taschkent.", (right,)), given).status == status


def test_spelled_names_need_every_letter():
    item = Item("dictation", "Karimov", ("Karimov",), exact=True)
    assert exercises.check(item, "karimov").status == "correct" and exercises.check(item, "Karimow").status == "wrong"


def test_wrong_answers_explain_the_difference():
    item = Item("translate", "Bugun Berlinga boraman.", ("Heute fahre ich nach Berlin.",))
    assert "tartibi" in exercises.check(item, "Heute ich fahre nach Berlin").message
    assert "“in” o‘rnida “nach”" in exercises.check(item, "Heute fahre ich in Berlin").message
    assert "“nach” tushib qolgan" in exercises.check(item, "Heute fahre ich Berlin").message
    assert "“gern” ortiqcha" in exercises.check(item, "Heute fahre ich gern nach Berlin").message


def test_wrong_answer_is_compared_with_the_closest_variant():
    item = Item("translate", "Kurs soat to‘qqizda boshlanadi.", ("Der Kurs beginnt um neun Uhr.", "Der Kurs fängt um neun Uhr an."))
    assert exercises.check(item, "Der Kurs fängt um neun Uhr").answer == "Der Kurs fängt um neun Uhr an."


def test_spoken_answer_has_no_hints_or_gaps():
    assert exercises.spoken(Item("fill", "Ich ___ Deutsch. (lernen)", ("lerne",))) == "Ich lerne Deutsch."
    assert exercises.spoken(Item("sort", "Tisch", ("der",), srs.ARTICLES)) == "der Tisch"
    assert exercises.spoken(Item("choice", "“Kema” nemischada?", ("das Schiff",), ("das Schiff", "der Zug"))) == ""


def test_final_test_is_mixed_and_answerable_offline():
    for lesson in EVERY:
        for seed in range(3):
            items = exercises.test_items(lesson, seed)
            assert len(items) == exercises.TEST_SIZE and {item.lesson for item in items} == {lesson.number}
            for item in items:
                assert item.kind != "dictation"
                assert item.kind not in exercises.OPTION_KINDS or item.answers[0] in item.options
                assert len(set(item.options)) == len(item.options), item


def test_word_questions_have_one_right_answer():
    words = list(LESSONS[0].words)
    for item in exercises.word_items(words, 12, random.Random(3)):
        assert item.options.count(item.answers[0]) == 1


# --- ketma-ketlik ---------------------------------------------------------------------------
def test_lessons_open_one_after_another(db):
    progress = Progress(db, "A1")
    first, second, third = progress.lessons[:3]
    assert progress.current is first and progress.is_open(first) and not progress.is_open(second)
    db.finish_step("A1", 1, "video")
    db.finish_step("A1", 1, TEST, 60)
    progress = Progress(db, "A1")
    assert progress.next_step(first).id == "grammar" and progress.current is first and not progress.is_open(second)
    db.finish_step("A1", 1, TEST, 90)
    db.finish_step("A1", 1, TEST, 40)  # keyingi yomon natija ochilgan darsni yopmaydi
    progress = Progress(db, "A1")
    assert progress.current is second and progress.is_open(second) and not progress.is_open(third)
    assert progress.stars(first) == 2 and progress.share(first) == 1 and progress.finished_count == 1
    assert db.open_lesson() == 2 and grammar_known(db, "A1") == [first.grammar, second.grammar]


def test_only_learned_words_are_repeated(clock, db):
    assert db.card_session() == []  # hali hech narsa o‘tilmagan
    db.finish_step("A1", 1, TEST, 100)
    clock.day(1)
    assert {word["lesson"] for word in db.card_session()} == {1} and len(db.lesson_words("A1", 2)) == 12
    practice = db.practice_words("A1", limit=50)
    assert {word["lesson"] for word in practice[:12]} == {1} and all(word["lesson"] in (1, 2) for word in practice)  # avval takror vaqti kelgani
    assert db.practice_words("A1", limit=5, skip=[word["id"] for word in practice[:12]])[0]["lesson"] == 2


def test_weak_items_come_back_until_learned(db, monkeypatch):
    item = LESSONS[0].items[0]
    db.answer_item("A1", item.key, True)
    assert db.weak_items("A1", due_only=False) == []
    db.answer_item("A1", item.key, False)
    assert db.weak_items("A1") == [] and db.weak_items("A1", due_only=False) == [item.key]
    assert questions.by_key("A1", item.key) == item
    db.answer_item("A1", item.key, True)
    assert db.weak_items("A1", due_only=False) == [item.key]
    db.answer_item("A1", item.key, True)
    assert db.weak_items("A1", due_only=False) == []


def test_best_game_score_is_kept(db):
    db.save_game("artikel", 60)
    db.save_game("artikel", 40)
    assert db.game_scores()["artikel"]["best"] == 60 and db.game_scores()["artikel"]["plays"] == 2


def test_topics_of_the_course_exist():
    assert {lesson.topic for lesson in EVERY} <= set(content.TOPICS)
