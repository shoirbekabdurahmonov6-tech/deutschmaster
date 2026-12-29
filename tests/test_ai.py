import json

import pytest
import requests

from core import ai_client, checkpoint, config, content, translation, videos
from core.ai_client import AIClient, AIError, parse_json
from core.ai_engine import AIEngine, speakable, valid_word


class FakeHttp:
    """requests.Session o‘rnida: javoblarni navbat bilan beradi va so‘rovlarni eslab qoladi."""

    def __init__(self, replies):
        self.replies, self.calls, self.headers = list(replies), [], {}

    def post(self, url, timeout, **kwargs):
        self.calls.append((url, kwargs))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        status, body, headers = reply
        response = requests.Response()
        response.status_code = status
        response._content = json.dumps(body).encode()
        response.headers.update(headers)
        return response


def groq(data):
    return 200, {"choices": [{"message": {"content": json.dumps(data)}}]}, {}


def gemini(data):
    return 200, {"candidates": [{"content": {"parts": [{"text": "o‘ylov", "thought": True}, {"text": json.dumps(data)}]}}]}, {}


def make_client(*replies):
    client = AIClient()
    client._http = FakeHttp(replies)
    return client


def ask(client, task="tutor"):
    return client.ask_json(task, "system", [{"role": "user", "text": "salom"}], {"type": "object"})


def test_groq_request_shape(keys):
    client = make_client(groq({"ok": 1}))
    client._preference = lambda: "groq"
    assert ask(client) == {"ok": 1}
    url, sent = client._http.calls[0]
    assert url.endswith("/chat/completions") and sent["headers"]["Authorization"] == "Bearer groq-test"
    assert sent["json"]["model"] == config.models()["providers"]["groq"]["fast"][0]
    assert sent["json"]["response_format"]["json_schema"]["strict"] is True


def test_gemini_request_shape_and_thoughts_are_ignored(keys):
    client = make_client(gemini({"ok": 2}))
    assert ask(client, "evaluate") == {"ok": 2}
    url, sent = client._http.calls[0]
    assert url.endswith(":generateContent") and sent["headers"]["x-goog-api-key"] == "gemini-test"
    assert sent["json"]["generationConfig"]["responseFormat"]["text"]["mimeType"] == "APPLICATION_JSON"


def test_rate_limit_moves_to_next_model_and_remembers(keys):
    client = make_client((429, {}, {"retry-after": "60"}), gemini({"ok": 3}), gemini({"ok": 4}))
    assert ask(client) == {"ok": 3}
    assert ask(client) == {"ok": 4}
    used = [url for url, _ in client._http.calls]
    assert used[1] == used[2] != used[0]  # limiti tugagan model 60 soniya so‘ralmaydi


def test_bad_key_skips_whole_provider(keys):
    client = make_client((401, {}, {}), groq({"ok": 5}))
    assert ask(client) == {"ok": 5}


def test_all_failed_shows_most_useful_error(keys):
    count = sum(len(p["fast"]) for p in config.models()["providers"].values())
    client = make_client(*[(500, {}, {})] * (count - 1), (429, {}, {}))
    with pytest.raises(AIError) as error:
        ask(client)
    assert error.value.kind == "rate"


def test_no_internet(keys):
    client = make_client(requests.ConnectionError(), requests.ConnectionError())
    with pytest.raises(AIError) as error:
        ask(client)
    assert error.value.kind == "network"


def test_without_keys(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / "yoq.env")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(AIError) as error:
        ask(make_client())
    assert error.value.kind == "no_key"


def test_parse_json_accepts_fenced_text():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(AIError):
        parse_json("salom")


def test_total_score_is_computed_in_code():
    grade = {"scores": [{"id": c.id, "score": 999, "comment": ""} for c in content.EMAIL_CRITERIA],
             "corrections": [{"original": "a", "corrected": "a"}], "checks": [], "model_text": "", "summary": ""}
    clean = AIEngine._clean_grade(grade, content.EMAIL_CRITERIA)
    assert clean["total"] == 100 and clean["corrections"] == []
    assert sum(c.max_score for c in content.ESSAY_CRITERIA) == 100


def test_speech_text_and_new_words():
    assert speakable("**Super!** 😀 `gut`") == "Super! gut"
    assert valid_word({"lemma": "die Lampe", "pos": "x", "plural": "die Lampen", "uz": "chiroq"}) == {
        "lemma": "Lampe", "pos": "n", "article": "die", "plural": "Lampen", "uz": "chiroq"}
    assert valid_word({"lemma": "Lampe", "pos": "n", "article": "", "plural": "", "uz": "chiroq"}) is None


@pytest.mark.parametrize("tutor_id", config.tutors()["order"])
def test_tutor_prompt_for_every_tutor(keys, db, tutor_id):
    reply = {"segments": [{"lang": "de", "text": "Hallo!"}, {"lang": "de", "text": "Wie geht es dir?"}, {"lang": "uz", "text": "Yaxshimi?"}],
             "correction": {"has_error": False, "you_said": "", "correct": "", "why": ""}, "new_words": [], "learner_used": [], "learner_missed": []}
    client = make_client(gemini(reply))
    words = db.practice_words("A1", limit=3)
    result = AIEngine(client).tutor_reply([{"role": "user", "text": "Hallo"}], tutor_id=tutor_id, level="A1", target_lang="de",
                                          explain_lang="uz", practice=words)
    assert [segment["lang"] for segment in result["segments"]] == ["de", "uz"] and result["correction"] is None
    system = client._http.calls[0][1]["json"]["systemInstruction"]["parts"][0]["text"]
    assert "$" not in system and words[0]["lemma"] in system and config.tutor(tutor_id)["name"] in system


def talk(db, message: str, **reply):
    """Ustoz uchta so‘zni so‘rayotgan suhbat. Qaytaradi: (javob, tizim ko‘rsatmasi, so‘zlar)."""
    words = [db.find_word(lemma) for lemma in ("Brot", "Tee", "lernen")]
    client = make_client(gemini({"segments": [{"lang": "de", "text": "Gut!"}], "correction": {}, "new_words": [], "learner_used": [], "learner_missed": [], **reply}))
    result = AIEngine(client).tutor_reply([{"role": "user", "text": message}], tutor_id="teacher_f", level="A1", target_lang="de", explain_lang="uz",
                                          practice=words)
    return result, client._http.calls[0][1]["json"]["systemInstruction"]["parts"][0]["text"], words


def test_tutor_asks_for_the_next_word(keys, db):
    assert "The aim of this turn is the word das Brot (non)" in talk(db, "Hallo!")[1]
    assert "The aim of this turn is the word der Tee (choy)" in talk(db, "Ich esse Brot.")[1]  # hozir aytilgan so‘z qayta so‘ralmaydi
    assert "two of the practice words together" in talk(db, "Ich lerne, esse Brot und trinke Tee.")[1]


def test_spoken_words_are_counted_even_if_the_ai_does_not_see_them(keys, db):
    result, _system, (bread, tea, learn) = talk(db, "Ich lerne und trinke Tee.")
    assert result["used"] == [tea["id"], learn["id"]] and result["missed"] == []
    result = talk(db, "Men non yeyman.", learner_missed=["das Brot (non)"])[0]
    assert result["missed"] == [bread["id"]] and result["used"] == []
    result = talk(db, "Ich trinke Tee.", learner_used=["das Brot"], learner_missed=["der Tee"])[0]
    assert result["used"] == [bread["id"]] and result["missed"] == [tea["id"]]


def test_conversation_topic_reaches_the_tutor(keys, db):
    unit = next(one for one in videos.units() if one.phrases)
    client = make_client(gemini({"segments": [{"lang": "de", "text": "Gut!"}], "correction": {}, "new_words": [], "learner_used": [], "learner_missed": []}))
    AIEngine(client).tutor_reply([{"role": "user", "text": "Hallo!"}], tutor_id="teacher_f", level="A1", target_lang="de", explain_lang="uz",
                                 practice=db.unit_words(unit.number)[:6], known_grammar=["Präsens"], unit=unit)
    system = client._http.calls[0][1]["json"]["systemInstruction"]["parts"][0]["text"]
    assert unit.title_de in system and unit.phrases[0][0] in system and "$" not in system


# --- tarjima arenasi va oraliq imtihon ------------------------------------------------------
def test_translation_is_checked_in_one_request(keys):
    text = next(text for text in translation.texts("A1") if text.title == "Jeden Tag Tee")
    lines = [{"number": number, "result": "full", "comment": "", "better": "", "missed": ["Tee"]} for number in range(1, len(text.lines) + 1)]
    lines[1] = {"number": 2, "result": "half", "comment": "“jeden Tag”: har kuni.", "better": "U har kuni nemis tilini o‘rganadi.", "missed": ["jeden", "yo‘q so‘z"]}
    client = make_client(gemini({"lines": lines, "summary": "Yaxshi."}), gemini({"lines": lines[:3], "summary": ""}))
    grade = AIEngine(client).check_translation(text, [line.uz[0] for line in text.lines[:-1]] + [" "])
    assert [line["result"] for line in grade["lines"]] == ["full", "half", "full", "full", "full", "full"] and grade["summary"] == "Yaxshi."
    assert grade["lines"][0]["missed"] == [] and grade["lines"][1]["missed"] == ["jeden"]  # gapda yo‘q so‘z tashlab ketiladi
    system = client._http.calls[0][1]["json"]["systemInstruction"]["parts"][0]["text"]
    assert "Learner: (empty)" in system and text.lines[0].de in system and "$" not in system
    with pytest.raises(AIError):  # gaplarning yarmi baholanmagan
        AIEngine(client).check_translation(text, [""] * len(text.lines))


def test_letter_of_the_checkpoint_is_graded(keys):
    letter = checkpoint.of_number("A1", 6).letter
    count = len(letter.points)
    reply = {"points": [{"number": number, "result": "full", "comment": "bor"} for number in range(1, count + 1)], "form": "none", "form_comment": "Salomlashuv yo‘q.",
             "corrected": "Hallo!", "summary": "Yaxshi."}
    grade = AIEngine(make_client(gemini(reply))).grade_letter(letter, "Hallo", "A1")
    assert 0.5 < grade["share"] < 1 and [result for _title, result, _comment in grade["marks"]] == ["full"] * count + ["none"]
    assert grade["corrected"] == "Hallo!" and grade["marks"][-1][2] == "Salomlashuv yo‘q."


# --- kutubxona ------------------------------------------------------------------------
def word_reply(**changes):
    return {"lemma": "aufstehen", "pos": "v", "article": "", "plural": "", "forms": "steht auf, ist aufgestanden", "uz": "o‘rnidan turmoq", "note": "", **changes}


def test_word_is_explained_by_its_sentence(keys):
    client = make_client(gemini(word_reply(note="Old qo‘shimcha gap oxirida turibdi.")))
    found = AIEngine(client).explain_word("steht", "Lena steht um acht Uhr auf.", "A1")
    assert (found["lemma"], found["forms"], found["note"]) == ("aufstehen", "steht auf, ist aufgestanden", "Old qo‘shimcha gap oxirida turibdi.")
    sent = client._http.calls[0][1]["json"]
    assert "Word: steht\nSentence: Lena steht um acht Uhr auf." in json.dumps(sent, ensure_ascii=False).replace("\\n", "\n")
    assert "$" not in sent["systemInstruction"]["parts"][0]["text"]


@pytest.mark.parametrize("reply, pos, article", [
    (word_reply(lemma="Ilsebill", pos="n", forms="", uz="ayol ismi"), "x", ""),
    (word_reply(lemma="der Hof", pos="n", forms="", plural="die Höfe", uz="hovli"), "n", "der"),
])
def test_names_have_no_article_but_nouns_do(keys, reply, pos, article):
    found = AIEngine(make_client(gemini(reply))).explain_word("Hof", "Der Hof ist leer.", "B1")
    assert (found["pos"], found["article"], found["forms"]) == (pos, article, "")


def test_empty_explanations_are_errors(keys):
    with pytest.raises(AIError):
        AIEngine(make_client(gemini(word_reply(uz=" ")))).explain_word("Hof", "Der Hof ist leer.", "B1")
    with pytest.raises(AIError):
        AIEngine(make_client(gemini({"uz": "", "note": ""}))).translate("Der Hof ist leer.", "B1")


def test_sentence_translation(keys):
    client = make_client(gemini({"uz": " Hovli bo‘sh. ", "note": ""}))
    assert AIEngine(client).translate("Der Hof ist leer.", "B1") == {"uz": "Hovli bo‘sh.", "note": ""}


# --- nutqni tanish -------------------------------------------------------------------
def heard(text):
    return 200, {"candidates": [{"content": {"parts": [{"text": text}]}}]}, {}


def test_uzbek_speech_goes_to_the_model_that_knows_uzbek(keys):
    client = make_client(heard(" Kema nemischada nima deyiladi? "))
    client._preference = lambda: "groq"  # suhbat uchun tanlov nutqni tanishga ta’sir qilmaydi
    assert AIEngine(client).transcribe(b"wav", "de", hint_words=["das Schiff"]) == "Kema nemischada nima deyiladi?"
    url, sent = client._http.calls[0]
    options = sent["json"]["generationConfig"]["audioTranscriptionConfig"]
    assert "transcribe" in url and options["languageCodes"] == ["uz-UZ", "de-DE"]
    assert "customVocabulary" not in options  # aralash nutqda nemischa so‘zlar bilan turtki berilmaydi


def test_known_language_gets_hint_words(keys):
    client = make_client(heard("Das Schiff ist groß."))
    AIEngine(client).transcribe(b"wav", "de", "de", ["das Schiff"])
    options = client._http.calls[0][1]["json"]["generationConfig"]["audioTranscriptionConfig"]
    assert options["languageCodes"] == ["de-DE"] and options["customVocabulary"] == ["das Schiff"]


def test_speech_options_can_be_refused(keys):
    client = make_client((400, {"error": {"message": "Unknown name languageCodes"}}, {}), heard("Salom"))
    assert AIEngine(client).transcribe(b"wav", "de") == "Salom"
    assert "generationConfig" not in client._http.calls[1][1]["json"]


def test_silence_is_empty_text(keys):
    client = make_client((200, {"candidates": [{"finishReason": "STOP"}]}, {}))
    assert AIEngine(client).transcribe(b"wav", "de") == ""


def test_whisper_listens_twice_and_the_sensible_version_wins(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text("GROQ_API_KEY=groq-test\n", encoding="utf-8")
    monkeypatch.setattr(config, "ENV_PATH", env)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = make_client((200, {"text": "Kema nima deyiladi"}, {}), (200, {"text": "Keimer nehmer die Lade"}, {}),
                         groq({"text": "Kema nima deyiladi?"}))
    assert AIEngine(client).transcribe(b"wav", "de") == "Kema nima deyiladi?"
    first, second, choice = (sent for _, sent in client._http.calls)
    assert {first["data"]["language"], second["data"]["language"]} == {"uz", "de"} and "prompt" not in first["data"]
    assert "Kema nima deyiladi" in choice["json"]["messages"][-1]["content"]


def test_priority_covers_every_error_kind():
    assert set(ai_client.PRIORITY) == set(ai_client.MESSAGES)
