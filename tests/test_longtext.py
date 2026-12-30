"""Lesen va Hören: uzun matnlar, savollari, ko‘k lavhadagi 16 so‘z va 8 bo‘sh joy."""
import pytest

from core import content, course, german, glossary, longtext, plan
from core.progress import TEST

LEVELS = content.ACTIVE_LEVELS
SECTIONS = (longtext.LESEN, longtext.HOEREN)
EVERY = [one for section in SECTIONS for level in LEVELS for one in longtext.texts(section, level)]


def test_first_texts_are_there():
    assert longtext.texts(longtext.LESEN, "A1") and longtext.texts(longtext.HOEREN, "A1")


@pytest.mark.parametrize("one", EVERY, ids=lambda one: one.id)
def test_long_text_is_long_and_understandable(one):
    assert one.size >= longtext.LEAST[one.level] and course.lesson(one.level, one.lesson)
    gaps, board = one.gaps.gaps, one.gaps.bank()
    assert len(gaps) == (8 if one.level in ("A1", "A2") else 10) and len(set(board)) == 2 * len(gaps) and {gap.answers[0] for gap in gaps} <= set(board)
    assert sum(len(part.questions) for part in one.sections) >= 8 and all(part.uz for part in one.sections)
    for part in one.sections:
        for item in part.questions:
            assert len(set(item.options)) == len(item.options) >= 3 and item.answers[0] in item.options, item.prompt


@pytest.mark.parametrize("one", EVERY, ids=lambda one: one.id)
def test_every_word_is_explained_without_internet(one):
    """Topilmaydigani faqat ismlar, joy nomlari va harflar. Boshqasini data_seed/library/qoshimcha_lugat.md ga yozing."""
    unknown = set()
    for line in (line["text"] for part in one.sections for line in part.lines):
        for start, end in german.spans(line):
            sentence = line[start:end]
            unknown |= {match.group() for match in glossary.WORD.finditer(sentence) if not glossary.find(sentence, match.start(), one.words)}
    assert {word for word in unknown if word.islower()} <= {"34-jährige"} and len(unknown) < 12, unknown


def test_parts_are_done_in_order_and_kept(db):
    one = longtext.texts(longtext.LESEN, "A1")[0]
    for part in one.parts:
        done = longtext.scores(db, longtext.LESEN, "A1").get(one.number, {})
        assert longtext.next_part(one, done) == part and longtext.total(one, done) is None
        longtext.save(db, one, part, 80)
    done = longtext.scores(db, longtext.LESEN, "A1")[one.number]
    assert longtext.next_part(one, done) is None and longtext.total(one, done) == 80
    assert longtext.scores(db, longtext.HOEREN, "A1") == {} and len(db.attempts("reading")) == len(one.parts)


def test_text_is_offered_after_its_lessons(clock, db):
    one = longtext.texts(longtext.LESEN, "A1")[0]
    assert longtext.suggestion(db, longtext.LESEN) is None and not longtext.is_ready(one, db)
    for number in range(1, one.lesson + 1):
        db.finish_step("A1", number, TEST, 90)
    assert longtext.suggestion(db, longtext.LESEN) == (one, one.parts[0])
    pages = set()
    for day in range(1, 10):
        clock.day(day)
        pages |= {task.page for task in plan.today(db)}
    assert {"lesen", "listening"} <= pages


@pytest.mark.parametrize("text", ["", "# Sarlavha yo‘q", "# A | B | c\n\n## Bir\n> Kurz."])
def test_broken_file_is_reported(text):
    with pytest.raises(ValueError):
        longtext.parse(text, longtext.LESEN, "A1", 6)
