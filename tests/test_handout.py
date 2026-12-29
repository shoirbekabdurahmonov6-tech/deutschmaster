"""Ochilgan darslar videosi (core/videos.py) va lug‘at PDF’i (core/handout.py)."""
import io

import pytest
from pypdf import PdfReader

from core import checkpoint, content, course, handout, progress, videos


def learn(db, level, number):
    for step in progress.steps(course.lesson(level, number)):
        db.finish_step(level, number, step.id, 90)


def text_of(data):
    return " ".join(" ".join(page.extract_text().split()) for page in PdfReader(io.BytesIO(data)).pages)


def links_of(data):
    return [note.get_object()["/A"]["/URI"] for page in PdfReader(io.BytesIO(data)).pages for note in page.get("/Annots", [])]


# --- ochilgan darslar ------------------------------------------------------------------
def test_only_opened_lessons_are_listed(db):
    assert [one.name for one in videos.opened(db)] == ["A1, 1-dars. Alifbo va talaffuz"] and videos.opened_units(db) == []
    learn(db, "A1", 1)
    learn(db, "A1", 2)
    assert [one.number for one in videos.opened(db)] == [1, 2, 3]
    assert {one.unit for one in videos.opened_units(db)} == {one.number for one in videos.units() if one.level == "A1" and one.lesson <= 2}


def test_next_level_is_listed_when_it_is_reached_or_started(db):
    assert {one.level for one in videos.opened(db)} == {"A1"}
    db.finish_step("B1", 4, "words", 100)
    assert [(one.level, one.number) for one in videos.opened(db)] == [("A1", 1), ("B1", 4)]
    db.set_setting("level", "A2")
    assert [(one.level, one.number) for one in videos.opened(db)] == [("A1", 1), ("A2", 1), ("B1", 4)]


def test_watching_ahead_does_not_open_a_lesson(db):
    later = videos.of_lesson("A1", 9)[0]
    db.watch_video(later.url, later.title, "KH", "A1")
    db.finish_step("A1", 9, "video", 100)
    assert [one.number for one in videos.opened(db)] == [1]


def test_lesson_without_a_course_video_shows_the_attached_one(db):
    db.set_setting("level", "A2")
    for number in range(1, 9):
        learn(db, "A2", number)
    db.finish_step("A2", 6, checkpoint.STEP, 90)
    find = lambda: next(one for one in videos.opened(db) if (one.level, one.number) == ("A2", 9))
    assert find().videos == ()
    address = "https://www.youtube.com/watch?v=abcdefghijk"
    db.add_video(address, "O‘zim topgan video", "KH", "A2")
    db.attach_video("A2", 9, address)
    assert find().videos == ((address, "O‘zim topgan video"),)


def test_playlists_are_cut_at_the_youtube_limit():
    addresses = [f"https://www.youtube.com/watch?v={number:011d}" for number in range(101)]
    links = videos.playlists([*addresses, addresses[0], "https://www.youtube.com/playlist?list=PL12345678901"])
    assert [link.count(",") + 1 for link in links] == [50, 50, 1]
    assert links[0].startswith("https://www.youtube.com/watch_videos?video_ids=00000000000,00000000001,") and links[2] == addresses[100]
    assert videos.playlists([]) == []


# --- PDF ------------------------------------------------------------------------------------
def test_opened_lessons_with_words_and_video_links(db):
    learn(db, "A1", 1)
    data = handout.make(db, handout.OPENED)
    text, links = text_of(data), links_of(data)
    for one in (*videos.opened(db), *videos.opened_units(db)):
        assert one.title in text and all(address in links for address, _title in one.videos)
        assert all(word["lemma"] in text for word in one.words)
    assert "der Buchstabe, die Buchstaben" in text and "3-dars" not in text
    assert videos.playlists(address for one in videos.opened(db) for address, _title in one.videos)[0] in links


@pytest.mark.parametrize("level", content.LEVELS)
def test_level_has_every_lesson_in_order(db, level):
    text = text_of(handout.make(db, handout.LEVEL, level))
    places = [text.find(f"{level}, {one.number}-dars. {one.title}") for one in course.lessons(level)]
    assert places == sorted(places) and places[0] > 0 and text.startswith(f"{level} lug‘ati")


def test_all_words_are_counted_once(db):
    counts = {one.scope: one.count for one in handout.choices(db, "A1")}
    assert counts[handout.ALL] == len(db._all("SELECT id FROM words")) == sum(handout.choices(db, level)[1].count for level in content.LEVELS)
    assert counts[handout.MISTAKES] == counts[handout.OWN] == 0
    assert f"{counts[handout.ALL]} ta so‘z" in text_of(handout.make(db, handout.ALL))


def test_mistakes_and_own_words(db):
    with pytest.raises(ValueError, match="so‘z yo‘q"):
        handout.make(db, handout.OWN)
    db.add_word(level="A1", topic="KI", pos="n", article="die", lemma="Weihnachtsgurke", plural="Weihnachtsgurken", uz="archa bezagi")
    assert "die Weihnachtsgurke, die Weihnachtsgurken" in text_of(handout.make(db, handout.OWN)) and "Kitoblardan olingan" in text_of(handout.make(db, handout.OWN))
    db._run("UPDATE words SET in_mistakes = 1 WHERE lemma = 'Wort'")
    text = text_of(handout.make(db, handout.MISTAKES))
    assert "das Wort, die Wörter" in text and "Weihnachtsgurke" not in text


def test_file_names_say_what_is_inside(clock, db):
    assert handout.file_name(handout.LEVEL, "B1") == "DeutschMaster_B1_lugat_2027-01-04.pdf"
    names = [handout.file_name(scope, "A1") for scope in handout.TITLES]
    assert len(set(names)) == len(names) and all(name.isascii() for name in names)
