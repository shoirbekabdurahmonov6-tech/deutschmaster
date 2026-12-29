"""Eshitish o‘yinlari va nemischa son, narx, vaqt matnlari."""
import pytest

from core import config, content, course, exercises, german, listening, plan

LEVEL = "A1"
GENERATED = [game for game in listening.GAMES if game.build]


@pytest.mark.parametrize("value, text", [
    (0, "null"), (1, "eins"), (12, "zwölf"), (16, "sechzehn"), (21, "einundzwanzig"), (30, "dreißig"), (70, "siebzig"), (100, "einhundert"),
    (345, "dreihundertfünfundvierzig"), (1001, "eintausendeins"), (2026, "zweitausendsechsundzwanzig"),
])
def test_numbers(value, text):
    assert german.number(value) == text


@pytest.mark.parametrize("hour, minute, text", [
    (8, 30, "halb neun"), (12, 30, "halb eins"), (12, 45, "Viertel vor eins"), (1, 0, "ein Uhr"), (7, 10, "zehn nach sieben"), (13, 20, "zwanzig nach eins"),
])
def test_clock(hour, minute, text):
    assert german.clock(hour, minute) == text


def test_formal_clock_price_and_spelling():
    assert german.clock(13, 20, formal=True) == "dreizehn Uhr zwanzig" and german.clock(9, 7) == "neun Uhr sieben"
    assert german.price(350) == "drei Euro fünfzig" and german.price(100) == "ein Euro" and german.price(80) == "achtzig Cent"
    assert german.spelled("Größe") == "G, R, Ö, Eszett, E." and german.digits("0 64") == "null, sechs, vier"


@pytest.mark.parametrize("game", GENERATED, ids=lambda game: game.id)
def test_every_game_makes_valid_questions(game):
    for opened in (game.opens, len(course.lessons(LEVEL))):
        for seed in range(6):
            items = listening.play(game, LEVEL, opened, seed)
            assert 5 <= len(items) <= listening.ROUNDS
            for item in items:
                assert item.sound and all(line["text"] and line["gender"] in listening.VOICES for line in item.sound)
                assert exercises.check(item, item.answers[0]).status == "correct"
                if item.kind in exercises.OPTION_KINDS:
                    assert item.answers[0] in item.options and len(set(item.options)) == len(item.options) >= 2
    assert listening.play(game, LEVEL, 30, 1) == listening.play(game, LEVEL, 30, 1)


def test_games_use_only_opened_lessons():
    early, late = listening.material(LEVEL, 3), listening.material(LEVEL, 30)
    assert [lesson.number for lesson in early.lessons] == [1, 2, 3] and len(early.words) == 36 and len(late.words) == 360
    assert set(early.sentences) < set(late.sentences)
    second = listening.material("A2", 2)
    assert [(lesson.level, lesson.number) for lesson in second.lessons[-3:]] == [("A1", 30), ("A2", 1), ("A2", 2)]
    assert len(second.lessons) == listening.LESSONS


def test_file_questions_wait_for_their_lesson():
    def places(level: str, opened: int) -> set[tuple[str, int]]:
        reached = listening.material(level, opened).reached(listening.announcements())
        return {(name, number) for name, number, item in listening.announcements() if item in reached}

    assert max(places("A1", 10)) == ("A1", 10)
    assert places("A1", 30) == {(name, number) for name, number, _item in listening.announcements() if name == "A1"} <= places("A2", 1)
    assert all(name == "A1" or number <= 1 for name, number in places("A2", 1))


def test_files_are_read_completely():
    for pool, name in ((listening.announcements(), "elonlar"), (listening.questions(), "savollar")):
        for level in content.ACTIVE_LEVELS:
            numbers = [number for found, number, _item in pool if found == level]
            assert not (config.SEED_DIR / f"listening/{level.lower()}_{name}.md").exists() or len(numbers) >= 19, (level, name)
            assert all(course.lesson(level, number) for number in numbers)
        assert any(found == "A1" for found, _number, _item in pool)


def test_suggestion_takes_the_least_played_open_game(db):
    assert listening.suggestion({}, LEVEL, 1).id == "words"
    db.save_game("words", 90)
    assert listening.suggestion(db.game_scores(), LEVEL, 1).id == "pairs"
    assert [game.id for game in listening.GAMES if not listening.is_open(game, "A2", 1)] == []
    task = next(task for task in plan.today(db) if task.id == "listening")
    assert task.context == {"game": "pairs"} and not task.finished
    db.add_attempt("listening", LEVEL, "So‘zni top", 90, {"game": "words"})
    assert next(task for task in plan.today(db) if task.id == "listening").finished
    assert {game.id for game in listening.GAMES} >= {"dialog", "clock"} and listening.game("clock").opens == 24
