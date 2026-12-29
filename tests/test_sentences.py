import json
import random
import time

import pytest

from core import content, course, sentences
from core.ai_client import AIClient, AIError
from core.ai_engine import AIEngine
from core.lexicon import tokens
from tests.test_ai import gemini, make_client

LEVELS = [level for level in content.LEVELS if course.lessons(level)]


@pytest.mark.parametrize("level", LEVELS)
def test_every_sentence_uses_only_taught_words(level):
    """Bazaga yangi gap qo‘shilganda ham: birinchi javobdagi har bir so‘z shu dargacha o‘tilgan bo‘lishi shart."""
    strange = {f"{item.lesson}-dars: {item.answers[0]}": missing for item in sentences.bank(level)
               if item.kind == sentences.KIND and (missing := sentences.untaught("", item.answers[0], level, item.lesson))}
    assert strange == {}


def test_bank_grows_with_every_lesson():
    lessons = {item.lesson for item in sentences.bank("A1")}
    assert lessons == set(range(1, 31)) and len(sentences.bank("A1")) > 300
    assert all(item.answers[0][0].isupper() and item.answers[0][-1] in ".!?" and item.prompt[-1] in ".!?)" for item in sentences.bank("A1"))


def test_sentences_follow_the_course(db):
    assert sentences.reached(db, "A1") == 1
    assert {sentences.pick(db, "A1")["de"] for _ in range(30)} <= {item.answers[0] for item in sentences.bank("A1") if item.lesson == 1}
    for lesson in range(1, 5):
        db.finish_step("A1", lesson, "test", 80)
    assert sentences.reached(db, "A1") == 4  # 5-dars boshlangan, lekin so‘zlari hali ko‘rilmagan
    db.finish_step("A1", 5, "grammar")
    db.finish_step("A1", 5, "words")
    assert sentences.reached(db, "A1") == 5 and sentences.grammars(db, "A1")[0] == course.lesson("A1", 5).grammar
    one_topic = sentences.pick(db, "A1", grammar=course.lesson("A1", 3).grammar)
    assert set(tokens(one_topic["de"])) & {"habe", "hast", "hat", "haben", "habt"}


def test_solved_sentence_rests_and_mistake_returns(db):
    level, mixer = "A1", random.Random(1)
    total = len([item for item in sentences.bank(level) if item.lesson == 1])
    seen = []
    for number in range(total):
        task = sentences.pick(db, level, mixer=mixer)
        result = sentences.check(task, "Xato javob" if number == 0 else task["de"])
        sentences.save(db, level, task, "", result)
        seen.append(task["uz"])
    assert len(set(seen)) == total  # bitta ham takror yo‘q
    assert sentences.pick(db, level)["uz"] == seen[0]  # hammasi tugagach, eng eskisi: xato yozilgani


def test_check_is_kind_and_offline(db):
    task = sentences.as_task(db, next(item for item in sentences.bank("A1") if item.answers[0] == "Ich brauche einen Tisch."))
    assert task["words"] == ["brauchen", "der Tisch"]
    assert sentences.check(task, "ich brauche einen tisch")["status"] == "correct"
    assert sentences.check(task, "Ich brauche einen Tich")["status"] == "minor"
    wrong = sentences.check(task, "Ich brauche ein Tisch.")
    assert wrong["status"] == "wrong" and "einen" in wrong["message"] and wrong["wrong_words"] == []
    assert sentences.check(task, "Ich brauche einen Stuhl.")["wrong_words"] == ["der Tisch"]


def test_ai_is_asked_only_when_needed(db, keys):
    task = sentences.as_task(db, next(item for item in sentences.bank("A1") if item.answers[0] == "Ich brauche einen Tisch."))
    good = {"ok": True, "note": ""}
    opinion = {"status": "wrong", "artikel": good, "wortstellung": good, "verb": good, "kasus": good, "natural": "Ich brauche einen Tisch.",
               "natural_note": "", "wrong_words": []}
    client = make_client(gemini(opinion))
    engine = AIEngine(client)
    assert engine.check_sentence(task, "ich brauche einen tisch!", "A1")["status"] == "correct" and client._http.calls == []
    result = engine.check_sentence(task, "ich brauche einen großen tisch", "A1")
    assert result["status"] == "minor"  # grammatika va so‘zlar joyida bo‘lsa, “xato” deyilmaydi
    sent = client._http.calls[0][1]["json"]["contents"][0]["parts"][0]["text"]
    assert "Ich brauche einen großen Tisch." in sent  # AI bosh harf va nuqtaga chalg‘imaydi


def test_ai_failure_still_gives_an_answer(db, keys):
    task = sentences.as_task(db, sentences.bank("A1")[0])
    engine = AIEngine(make_client(*[(500, {}, {})] * 9))
    result = engine.check_sentence(task, "Das ist falsch", "A1")
    assert result["status"] == "wrong" and "AI tahlili olinmadi" in result["message"]


def test_ai_sentence_with_untaught_words_is_refused(db, keys):
    words = [db.find_word("Tisch"), db.find_word("Lampe")]
    good, early = {"uz": "Stol yangi.", "de": "Der Tisch ist neu.", "hint": ""}, {"uz": "Men ularni ko‘ryapman.", "de": "Ich sehe sie.", "hint": ""}
    engine = AIEngine(make_client(gemini(good), gemini(early), gemini({**good, "de": "Der Tisch wurde gestern geliefert."})))
    task = sentences.with_words(db, engine.make_sentence("A1", 9, words))
    assert task["answers"] == ["Der Tisch ist neu."] and "der Tisch" in task["words"]
    for reason in ("ularni", "geliefert"):
        with pytest.raises(AIError) as error:
            engine.make_sentence("A1", 9, words)
        assert reason in str(error.value)
    assert sentences.untaught("Men ularni ko‘ryapman.", "Ich sehe sie.", "A1", 26) == []


def test_known_words_stop_at_the_lesson():
    assert "der Tisch" in sentences.known_words("A1", 9) and "der Tisch" not in sentences.known_words("A1", 8)


# --- kechikkan model ---------------------------------------------------------------------------
class SlowFirst:
    """Birinchi so‘ralgan model kechikadi, qolganlari darhol javob beradi."""

    def __init__(self, delay):
        self.delay, self.urls, self.headers = delay, [], {}

    def post(self, url, timeout, **kwargs):
        self.urls.append(url)
        slow = len(self.urls) == 1
        if slow:
            time.sleep(self.delay)
        return make_client(gemini({"ok": "slow" if slow else "fast"}))._http.post(url, timeout, **kwargs)


def test_slow_model_is_overtaken(keys, monkeypatch):
    from core import config
    models = json.loads(json.dumps(config.models()))
    models["routes"]["sentence"].update(patience=0.05, limit=2)
    models["routes"]["tutor"].update(patience=0.05, limit=0.1)
    monkeypatch.setattr(config, "models", lambda: models)
    client = AIClient()
    client._http = SlowFirst(0.4)
    started = time.monotonic()
    ask = lambda task: client.ask_json(task, "s", [{"role": "user", "text": "u"}], {"type": "object"})  # noqa: E731
    assert ask("sentence") == {"ok": "fast"} and time.monotonic() - started < 0.35
    first, second = client._http.urls
    assert ask("sentence") == {"ok": "fast"} and client._http.urls[2] == second != first  # sekin model endi navbat oxirida


def test_time_limit_is_kept(keys, monkeypatch):
    from core import config
    models = json.loads(json.dumps(config.models()))
    models["routes"]["sentence"].update(patience=0.02, limit=0.15)
    monkeypatch.setattr(config, "models", lambda: models)
    client = AIClient()
    client._first = client._http
    client._http = type("Silent", (), {"headers": {}, "post": lambda *args, **kwargs: time.sleep(1)})()
    started = time.monotonic()
    with pytest.raises(AIError) as error:
        client.ask_json("sentence", "s", [{"role": "user", "text": "u"}], {"type": "object"})
    assert error.value.kind == "slow" and time.monotonic() - started < 0.6


def test_routes_answer_within_the_promised_time():
    from core import config
    route = config.models()["routes"]["sentence"]
    assert route["limit"] <= 15 and route["patience"] < route["limit"] / 2
