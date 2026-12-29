"""Sinov imtihoni: variant fayllari, ballash, AI bahosi va bugungi vazifa."""
import re

import pytest

from core import checkpoint, config, course, exam, exercises, plan
from core.ai_client import AIError
from core.ai_engine import AIEngine
from core.exam import FULL, Attempt
from tests.test_ai import gemini, make_client

LEVEL = "A1"
VARIANTS = exam.variants(LEVEL)
FORMAT = exam.FORMATS[LEVEL]
ALL_VARIANTS = [variant for level in exam.FORMATS for variant in exam.variants(level)]
QUESTIONS = {  # rasmiy imtihonda har Teil dagi savollar soni
    "A1": {"hoeren-1": 6, "hoeren-2": 4, "hoeren-3": 5, "lesen-1": 5, "lesen-2": 5, "lesen-3": 5, "schreiben-1": 5},
    "A2": {"lesen-1": 5, "lesen-2": 5, "lesen-3": 5, "lesen-4": 5, "hoeren-1": 5, "hoeren-2": 5, "hoeren-3": 5, "hoeren-4": 5},
    "B1": {"lesen-1": 6, "lesen-2": 6, "lesen-3": 7, "lesen-4": 7, "lesen-5": 4, "hoeren-1": 10, "hoeren-2": 5, "hoeren-3": 7, "hoeren-4": 8},
    "B2": {"lesen-1": 9, "lesen-2": 6, "lesen-3": 6, "lesen-4": 6, "lesen-5": 3, "hoeren-1": 10, "hoeren-2": 6, "hoeren-3": 6, "hoeren-4": 8},
}
POINTS = {"A1": (15, 15, 15, 15), "A2": (20, 20, 20, 24), "B1": (30, 30, 100, 84), "B2": (30, 30, 100, 100)}  # bo‘limlarning eng ko‘p xom bali


def fill(attempt, wrong=()):
    """Hamma topshiriqqa to‘g‘ri javob yozadi, wrong dagi kalitlarga esa xato."""
    for part in attempt.parts:
        if attempt.is_letter(part):
            attempt.answers[part.key] = part.model
            continue
        for unit in part.units:
            right = unit.item.answers[0] if unit.item else unit.task.model
            attempt.answers[unit.key] = "???" if unit.key in wrong else right
    return attempt


def heard_or_read(part):
    """O‘quvchi ko‘radigan va eshitadigan hamma matn."""
    rows = [part.text, *(text for card in part.cards for text in card)]
    for passage in part.passages:
        rows += [passage.text, *(line["text"] for line in passage.say)]
        rows += [text for unit in passage.units for text in (unit.title, *unit.item.options)]
    return " ".join(" ".join(rows).split())


@pytest.mark.parametrize("variant", ALL_VARIANTS, ids=lambda variant: f"{variant.level}-{variant.number}")
def test_variant_follows_the_official_structure(variant):
    attempt = Attempt(variant)
    assert {part.key: len(part.units) for part in variant.parts if any(unit.item for unit in part.units)} == QUESTIONS[variant.level]
    assert tuple(attempt.points(section.id)[1] for section in attempt.sections) == POINTS[variant.level]
    keys = [unit.key for part in variant.parts for unit in part.units]
    assert len(set(keys)) == len(keys)
    for part in variant.parts:
        teil = attempt.teil(part)
        for unit in part.units:
            if unit.item:
                assert exercises.check(unit.item, unit.item.answers[0]).status == "correct"
                assert bool(unit.item.say) == (part.section == "hoeren")
        if teil.view == "ads":
            assert all(" | " in option for unit in part.units for option in unit.item.options)
        if teil.view == "match":  # bitta kartochka ikki savolga mos kelmaydi, faqat B2 Lesen 1 da odamlar takrorlanadi
            answers = [unit.item.answers[0] for unit in part.units]
            assert len(set(answers)) == len(answers) or (variant.level, part.key) == ("B2", "lesen-1")
        if teil.view == "letter":
            assert teil.words * 0.8 <= len(part.model.split()) <= teil.words * 1.5, part.key


@pytest.mark.parametrize("variant", ALL_VARIANTS, ids=lambda variant: f"{variant.level}-{variant.number}")
def test_explanations_quote_the_text(variant):
    """Izohdagi “…” ichidagi nemischa parcha o‘qilgan yoki eshitilgan matnda aynan shunday bo‘lsin."""
    for part in (part for part in variant.parts if part.passages):
        source = heard_or_read(part)
        for unit in part.units:
            for quote in re.findall("“(.+?)”", unit.item.note):
                missing = [piece for piece in quote.split("…") if piece.strip(" .,!?") not in source]
                assert not missing, f"{part.key}: {unit.title}: {missing}"


@pytest.mark.parametrize("level, count", (("A1", 8), ("A2", 8), ("B1", 3), ("B2", 3)))
def test_variants_do_not_repeat_tasks(level, count):
    found = exam.variants(level)
    titles = [unit.title for variant in found for part in variant.parts for unit in part.units if unit.item and part.section != "schreiben"
              and (level, part.key) != ("A2", "hoeren-2")]  # unda savollar doim hafta kunlari
    assert len(found) == count and len(set(titles)) >= len(titles) * 0.9
    letters = [part.text for variant in found for part in variant.parts if part.model]
    assert len(set(letters)) == len(letters)


def test_short_letter_gets_nothing_and_a2_grades_follow_the_official_scale():
    """A2: yarmidan qisqa matn 0 ball, A dan E gacha bahosi 5; 3,5; 2; 0,5; 0 ball."""
    attempt = fill(Attempt(exam.variants("A2")[0], "schreiben"))
    first, second = attempt.parts
    attempt.answers[first.key] = "Hallo Anna, ich komme heute."
    attempt.check()
    assert all(attempt.marks[unit.key].points == 0 for unit in first.units) and list(attempt.waiting()) == [second.key]
    assert [attempt.share(second, grade) * 5 for grade in exam.GRADES] == [5, 3.5, 2, 0.5, 0]
    other = Attempt(exam.variants("B1")[0], "schreiben")
    assert other.share(other.parts[0], "B") == 0.75 and other.share(None, "half") == 0.5


def test_certificate_points():
    """A2: har bo‘lim 25 ball. Yozma qism 45 dan, og‘zaki qism 15 dan kam bo‘lsa, umumiy ball yetsa ham o‘tilmaydi."""
    attempt = Attempt(exam.variants("A2")[0])
    for part in attempt.parts:
        for unit in part.units:
            attempt.mark(unit, 0.5 if part.section == "sprechen" else 0.8)
    written, spoken = attempt.format.groups
    assert attempt.certificate(written) == (60, 75) and attempt.certificate(spoken) == (12.5, 25)
    assert attempt.score() == 73 and not attempt.passed
    assert exam.passed({(1, FULL): 73, (2, FULL): 59, (3, "lesen"): 90}, "A2") == 1


def test_full_exam_score_and_grades():
    attempt = fill(Attempt(VARIANTS[0]), wrong={"hoeren-1-1", "lesen-3-5", "schreiben-1-2"})
    attempt.check()
    assert attempt.points("hoeren") == (14, 15) and list(attempt.waiting()) == ["schreiben-2", "sprechen"]
    assert [attempt.group_name(group) for group in attempt.waiting()] == ["Schreiben, Teil 2", "Sprechen"]
    for units in attempt.waiting().values():
        for unit in units:
            attempt.mark(unit, 1)
    assert not attempt.waiting() and attempt.score() == 95 and attempt.passed
    assert [FORMAT.grade(score)[0] for score in (100, 90, 85, 70, 60, 59)] == ["sehr gut", "sehr gut", "gut", "befriedigend", "ausreichend",
                                                                            "nicht bestanden"]


@pytest.mark.parametrize("level, weak, score", [("B1", "hoeren", 88), ("A2", "sprechen", 88), ("A2", "lesen", 88), ("A1", "lesen", 88)])
def test_pass_rule_of_each_level(level, weak, score):
    """Bitta bo‘lim yarim ball: B1 da har modul alohida, A2 da faqat gapirish alohida, A1 da umumiy ball hisoblanadi."""
    attempt = Attempt(exam.variants(level)[0])
    for section in attempt.sections:
        for part in attempt.variant.of(section.id):
            for unit in part.units:
                attempt.mark(unit, 0.5 if section.id == weak else 1)
    assert attempt.score() == score
    assert attempt.passed == ((level, weak) in (("A2", "lesen"), ("A1", "lesen")))


def test_questions_can_share_a_recording():
    first, *others = exam.variants("B1")[0].of("hoeren")
    assert [len(passage.units) for passage in first.passages] == [2] * 5 and len({passage.key for passage in first.passages}) == 5
    assert all(len(part.passages) == 1 and part.text for part in others)
    assert first.units[0].item.kind == "truefalse" and first.units[1].item.kind == "choice"


def test_match_answers_are_letters():
    part = next(part for part in exam.variants("B1")[0].parts if part.key == "lesen-3")
    unit = part.units[0]
    assert unit.item.options == (*"abcdefghij", "0") and any(one.item.answers == ("0",) for one in part.units)
    assert exercises.check(unit.item, "d").ok and not exercises.check(unit.item, "e").ok and not exercises.check(unit.item, "").ok
    assert part.named("d") == "d   Theater am Tor" and part.named("0") == "0" and part.named("") == ""


def test_text_is_graded_by_criteria(keys):
    attempt = fill(Attempt(exam.variants("B1")[0], "schreiben"))
    attempt.check()
    assert list(attempt.waiting()) == ["schreiben-1", "schreiben-2", "schreiben-3"]

    def reply(*grades):
        return gemini({"criteria": [{"number": number, "result": grade, "comment": ""} for number, grade in enumerate(grades, 1)], "corrected": "", "summary": ""})

    client = make_client(reply(*"ABCD"))
    AIEngine(client).grade_exam(attempt, "schreiben-1")
    assert [attempt.marks[f"schreiben-1-{number}"].points for number in (1, 2, 3, 4)] == [10, 7.5, 5, 2.5]
    sent = str(client._http.calls[0][1]["json"])
    assert "3. Wortschatz" in sent and "about 80 words" in sent and "Was hat Ihnen am besten gefallen" in sent
    AIEngine(make_client(reply(*"EAAA"))).grade_exam(attempt, "schreiben-2")  # topshiriq bajarilmagan: matnning hammasi 0 ball
    assert sum(attempt.marks[f"schreiben-2-{number}"].points for number in (1, 2, 3, 4)) == 0 and list(attempt.waiting()) == ["schreiben-3"]


def test_talk_is_graded_with_the_situation(keys):
    attempt = fill(Attempt(exam.variants("B2")[0], "sprechen"))
    attempt.check()
    reply = gemini({"answers": [{"number": number, "result": "B", "comment": "", "better": ""} for number in range(1, 8)], "summary": ""})
    client = make_client(reply)
    AIEngine(client).grade_exam(attempt, "sprechen")
    assert attempt.score() == 75 and "Sollen Universitätsvorlesungen nur noch online stattfinden?" in str(client._http.calls[0][1]["json"])


def test_empty_answers_get_zero_without_ai():
    attempt = Attempt(VARIANTS[0])
    attempt.check()
    assert attempt.score() == 0 and not attempt.waiting() and not attempt.passed
    assert attempt.weakest().id == "hoeren"


def test_one_section_is_scored_in_percent():
    attempt = fill(Attempt(VARIANTS[1], "lesen"), wrong={"lesen-1-1", "lesen-1-2", "lesen-2-1"})
    attempt.check()
    assert [section.id for section in attempt.sections] == ["lesen"] and attempt.score() == 80
    assert attempt.payload()["mode"] == "lesen" and attempt.payload()["sections"] == {"lesen": [12, 15]}


def test_letter_is_graded_by_the_official_scale(keys):
    attempt = fill(Attempt(VARIANTS[0], "schreiben"))
    attempt.check()
    reply = {"points": [{"number": number, "result": result, "comment": "izoh"} for number, result in ((1, "full"), (2, "half"), (3, "none"))],
             "form": "half", "form_comment": "Xayrlashuv yo‘q.", "corrected": "Sehr geehrte …", "summary": "Yaxshi."}
    client = make_client(gemini(reply))
    notes = AIEngine(client).grade_exam(attempt, "schreiben-2")
    assert notes == {"summary": "Yaxshi.", "corrected": "Sehr geehrte …"}
    assert [attempt.marks[f"schreiben-2-{number}"].points for number in (1, 2, 3, 4)] == [3, 1.5, 0, 0.5]
    assert attempt.points("schreiben") == (10, 15) and not attempt.waiting()
    assert "Zimmer in München?" in str(client._http.calls[0][1]["json"])


def test_speaking_is_graded_in_one_request(keys):
    attempt = fill(Attempt(VARIANTS[0], "sprechen"))
    attempt.answers["sprechen-2-1"] = ""
    attempt.check()
    units = attempt.waiting()["sprechen"]
    reply = {"answers": [{"number": number, "result": "full", "comment": "", "better": "Ja."} for number in range(1, len(units) + 1)], "summary": "Zo‘r."}
    client = make_client(gemini(reply))
    AIEngine(client).grade_exam(attempt, "sprechen")
    assert len(units) == 10 and len(client._http.calls) == 1 and attempt.points("sprechen") == (13, 15)


def test_incomplete_ai_grade_is_refused(keys):
    attempt = fill(Attempt(VARIANTS[0], "sprechen"))
    attempt.check()
    short = gemini({"answers": [{"number": 1, "result": "full", "comment": "", "better": ""}], "summary": ""})
    with pytest.raises(AIError):
        AIEngine(make_client(short, short, short, short)).grade_exam(attempt, "sprechen")
    assert len(attempt.waiting()["sprechen"]) == 11


def test_best_scores_and_next_practice(db):
    level_sections = [section.id for section in FORMAT.sections]
    assert exam.suggestion(LEVEL, {}) == (VARIANTS[0], "hoeren")
    for section in level_sections:
        attempt = fill(Attempt(VARIANTS[0], section))
        attempt.check()
        for units in attempt.waiting().values():
            for unit in units:
                attempt.mark(unit, 1)
        db.add_attempt("exam", LEVEL, attempt.variant.title, attempt.score(), attempt.payload())
    best = exam.best_scores(db.attempts("exam", 50), LEVEL)
    assert best == {(1, section): 100 for section in level_sections} and exam.best_scores(db.attempts("exam", 50), "A2") == {}
    assert exam.suggestion(LEVEL, best) == (VARIANTS[0], FULL)
    assert exam.suggestion(LEVEL, {**best, (1, FULL): 75}) == (VARIANTS[1], "hoeren")


def test_exam_becomes_a_daily_task_after_the_course(clock, db):
    assert "exam" not in [task.id for task in plan.today(db)]
    for lesson in course.lessons(LEVEL):
        db.finish_step(LEVEL, lesson.number, "test", 90)
    for one in checkpoint.of_level(LEVEL):
        assert "exam" not in [task.id for task in plan.today(db)]
        db.finish_step(LEVEL, one.number, checkpoint.STEP, 90)
    clock.day(1)
    tasks = {task.id: task for task in plan.today(db)}
    assert tasks["course"].context == {"level": "A2"} and tasks["exam"].context == {"variant": 1, "section": "hoeren"}


@pytest.mark.parametrize("level, change, message", [
    ("A1", ("## lesen 2", "## lesen 9"), "tartibi"),
    ("A1", ("ask 2 | Essen", "sing 2 | Essen"), "sprechen 2"),
    ("A1", ("Beruf: = Krankenschwester", "Beruf Krankenschwester"), "schreiben 1"),
    ("A1", ("*20 Euro", "20 Euro"), "hoeren 1"),
    ("A2", ("? Montag = c", "? Montag = k"), "hoeren 2: javob shu harflardan"),
    ("B1", ("c | Wanderfreunde", "k | Wanderfreunde"), "lesen 3: kartochkalar"),
])
def test_mistakes_in_a_file_are_named(level, change, message):
    text = (config.SEED_DIR / f"exam/{level.lower()}/1.md").read_text(encoding="utf-8")
    assert change[0] in text
    with pytest.raises(ValueError, match=message):
        exam.parse(text.replace(*change), level)
