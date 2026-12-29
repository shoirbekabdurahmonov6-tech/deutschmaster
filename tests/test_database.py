import sqlite3

import pytest

from core import content, srs
from core.database import MIGRATIONS, Database


def test_every_seed_noun_has_article_and_plural(db):
    words = [word for level in content.LEVELS for word in db.words(level, limit=5000)]
    assert len(words) > 450
    for word in words:
        assert word["level"] in content.LEVELS and word["topic"] in content.TOPICS and word["uz"]
        if word["pos"] == "n":
            assert word["article"] in srs.ARTICLES and word["plural"]


def test_noun_without_article_or_plural_is_rejected(db):
    with pytest.raises(ValueError):
        db.add_word(level="A1", topic="KH", pos="n", lemma="Lampe", uz="chiroq", plural="Lampen")
    with pytest.raises(ValueError):
        db.add_word(level="A1", topic="KH", pos="n", lemma="Lampe", uz="chiroq", article="die")
    with pytest.raises(sqlite3.IntegrityError):  # baza darajasida ham taqiqlangan
        db._run("INSERT INTO words (level, topic, pos, lemma, uz, created_at) VALUES ('A1', 'KH', 'n', 'Lampe', 'chiroq', '')")


def test_closed_levels_stay_hidden_until_learned(db):
    assert {word["level"] for word in db.words(limit=5000)} == {"A1"}
    word = db.words("B1")[0]
    db.review_word(word["id"], 1, "cards")
    assert word["id"] in {row["id"] for row in db.words(limit=5000)}  # oldin o‘rganilgan so‘z takrorda qoladi
    db.set_setting("level", "B1")
    assert {row["level"] for row in db.words(limit=5000)} == {"A1", "A2", "B1"}


def test_settings_of_version_one_become_a_tutor(tmp_path):
    path = tmp_path / "v1.db"
    old = sqlite3.connect(path)
    old.executescript(f"{MIGRATIONS[0]} PRAGMA user_version = 1;")
    old.executemany("INSERT INTO settings VALUES (?, ?)", [("mode", "coach"), ("voice_gender", "female"), ("level", "B1"), ("speak_cards", "0")])
    old.commit()
    old.close()
    new = Database(path)
    assert (new.setting("tutor"), new.setting("level"), new.setting("speak_cards")) == ("coach_f", "A1", "0")
    new.close()


def test_wrong_answer_fills_mistake_bank(db):
    word = db.find_word("Tisch")
    db.review_word(word["id"], 1, "cards", "die Tisch", "artikl")
    bank = db.recent_mistakes()
    assert [(row["lemma"], row["last_answer"], row["last_type"], row["times"]) for row in bank] == [("Tisch", "die Tisch", "artikl", 1)]
    assert db.card_session(only="mistakes")[0]["id"] == word["id"]
    for _ in range(3):
        db.review_word(word["id"], 5, "cards")
    assert db.recent_mistakes() == []


def test_seed_reimport_keeps_progress(tmp_path):
    path = tmp_path / "progress.db"
    first = Database(path)
    word = first.find_word("Tisch")
    first.review_word(word["id"], 5, "cards")
    first.set_setting("seed_digest", "eski")  # lug‘at fayli yangilangandek
    first.close()
    second = Database(path)
    again = second.find_word("Tisch")
    assert again["id"] == word["id"] and again["reps"] == 1
    second.close()


def test_filters_and_synonyms(db):
    dental = db.words(level="B2", topic="TI")
    assert dental and all(row["level"] == "B2" and row["topic"] == "TI" for row in dental)
    names = {row["lemma"] for row in db.synonyms(db.find_word("Einladung"))}
    assert "Angebot" in names


def test_arena_prefers_learned_words(db):
    learned = [word["id"] for word in db.words(level="A2", topic="TI")[:3]]
    for word_id in learned:
        db.review_word(word_id, 5, "cards")
    assert {word["id"] for word in db.arena_words("A2", 0, "TI", 3)} == set(learned)


def test_video_lifecycle(db):
    video_id = db.add_video("https://www.youtube.com/watch?v=abcdefghijk", "Dativ", "TA", "A2")
    with pytest.raises(ValueError):
        db.add_video("https://www.youtube.com/watch?v=abcdefghijk", "Dativ", "TA", "A2")
    db.update_video(video_id, title="Dativ", topic="TA", level="A2", notes="mit, nach, bei", watched=True)
    assert db.videos(watched=1)[0]["notes"] == "mit, nach, bei"
    db.delete_video(video_id)
    assert db.video(video_id) is None


def test_streak_counts_today(db):
    assert db.streak() == 0
    db.add_attempt("listening", "A2", "Vokzalda", 75, {"task_id": "x"})
    assert db.streak() == 1 and db.today_counts()["listening"] == 1 and db.seen_task_ids("listening") == {"x"}
