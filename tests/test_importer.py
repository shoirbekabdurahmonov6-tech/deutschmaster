import pytest

from core import course, importer, videos
from core.database import Database


def one(line):
    parsed = importer.parse_word_list(line, "A2", "KH")
    assert not parsed.bad_lines, parsed.first_error
    return parsed.words[0]


@pytest.mark.parametrize("line", [
    "der Tisch, die Tische = stol", "der Tisch, Tische | stol", "Der Tisch, die Tische - stol", "der Tisch\tdie Tische\tstol"])
def test_noun_line_formats(line):
    word = one(line)
    assert (word["pos"], word["article"], word["lemma"], word["plural"], word["uz"]) == ("n", "der", "Tisch", "Tische", "stol")


def test_other_words_and_examples():
    verb = one("gehen (geht, ist gegangen) = bormoq, yurmoq = Ich gehe nach Hause. = Men uyga ketyapman.")
    assert (verb["pos"], verb["lemma"], verb["forms"], verb["uz"]) == ("v", "gehen", "geht, ist gegangen", "bormoq, yurmoq")
    assert verb["example_de"] == "Ich gehe nach Hause." and verb["example_uz"] == "Men uyga ketyapman."
    assert one("sich freuen auf = intiqib kutmoq")["pos"] == "v"
    assert one("schnell = tez")["pos"] == "a"
    assert one("zum Beispiel = masalan")["pos"] == "x"
    assert one("das Wasser, - = suv")["plural"] == "—"


@pytest.mark.parametrize("line", ["Tisch = stol", "der Tisch = stol", "der Tisch, die Tische", "= stol"])
def test_incomplete_lines_are_returned_for_fixing(line):
    parsed = importer.parse_word_list(f"schnell = tez\n\n{line}", "A2", "KH")
    assert len(parsed.words) == 1 and parsed.bad_lines == [line] and parsed.first_error


def test_bulk_add_skips_known_words(db):
    parsed = importer.parse_word_list("der Tisch, die Tische = parta\ndie Drohne, die Drohnen = dron", "A2", "KH")
    assert db.add_words(parsed.words) == 1
    assert db.find_word("Tisch")["uz"] == "stol" and db.find_word("Drohne")["source"] == "user"


def test_broken_seed_line_does_not_stop_the_app():
    good = "A1|KH|n|der|Tisch|Tische|stol|Der Tisch.|Stol."
    assert len(importer.seed_words([good, "A1|KH|n||Lampe|Lampen|chiroq||", "A1|YO‘Q|n|der|Hut|Hüte|shlyapa||", "buzuq qator"])) == 1
    assert importer.seed_videos(["A2|KH|https://youtu.be/abcdefghijk|Perfekt", "A2|KH|https://example.com|X"]) == [
        {"level": "A2", "topic": "KH", "url": "https://www.youtube.com/watch?v=abcdefghijk", "title": "Perfekt"}]


def test_new_seed_replaces_old_but_keeps_the_learner(tmp_path, monkeypatch):
    monkeypatch.setattr(course, "seed_words", lambda: [])
    monkeypatch.setattr(videos, "seed_words", lambda: [])
    path = tmp_path / "db.sqlite"
    old = Database(path)
    old.review_word(old.find_word("Tisch")["id"], 5, "cards")
    old.add_word(level="A1", topic="KH", pos="a", lemma="supertoll", uz="zo‘r")
    old.delete_word(old.find_word("Stuhl")["id"])
    old.close()
    lines = ["A1|KH|n|der|Stuhl|Stühle|stul||", "A1|KH|n|die|Drohne|Drohnen|dron||"]
    links = ["A2|KH|https://youtu.be/abcdefghijk|Perfekt"]
    monkeypatch.setattr(importer, "_seed_lines", lambda pattern: lines if "vocab" in pattern else links)
    new = Database(path)
    assert {word["lemma"] for word in new.words()} == {"Tisch", "supertoll", "Drohne"}
    assert [video["title"] for video in new.videos()] == ["Perfekt"]
    new.delete_video(new.videos()[0]["id"])
    lines.append("A1|KH|n|der|Schrank|Schränke|shkaf||")
    new.close()
    again = Database(path)
    assert again.find_word("Schrank") and again.videos() == []
    again.close()
