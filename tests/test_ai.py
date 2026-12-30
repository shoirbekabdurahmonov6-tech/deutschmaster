import json

import pytest
import requests

from core import ai_client, checkpoint, config, content, translation, tutor, videos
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


def test_picture_goes_to_gemini_first_and_groq_answers_without_a_schema(keys):
    """Suratni yuqori aniqlikda o‘qishni bilmaydigan model oddiy so‘rov bilan qayta so‘raladi. Groq suratda sxemani qabul qilmaydi, oddiy JSON so‘raladi."""
    client = make_client((400, {}, {}), gemini({"tasks": []}))
    assert client.read_image(b"surat", "JSON", {"type": "object"}) == {"tasks": []}
    first, second = (sent["json"] for _url, sent in client._http.calls)
    assert first["generationConfig"]["mediaResolution"] == "MEDIA_RESOLUTION_HIGH" and "mediaResolution" not in second["generationConfig"]
    assert second["contents"][0]["parts"][1]["inlineData"] == {"mimeType": "image/jpeg", "data": "c3VyYXQ="}
    client = make_client((401, {}, {}), groq({"tasks": [1]}))
    assert client.read_image(b"surat", "JSON", {"type": "object"}) == {"tasks": [1]}
    sent = client._http.calls[1][1]["json"]
    assert sent["response_format"] == {"type": "json_object"} and sent["messages"][0]["content"][1]["image_url"]["url"] == "data:image/jpeg;base64,c3VyYXQ="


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


def said(text, meaning=""):
    return {"text": text, "meaning": meaning}


BUS = said("Ich fahre mit dem Bus zur Arbeit.", "Men ishga avtobusda boraman.")


def tutor_reply(**changes):
    return gemini({"lines": [said("Gut!", "Yaxshi!")], "explain": "", "question": said("Wie fahren Sie zur Arbeit?", "Ishga nimada borasiz?"), "example": BUS, "asks_for": "",
                   "correction": {"has_error": False, "you_said": "", "correct": "", "why": ""}, "new_words": [], "learner_used": [], "learner_missed": [], **changes})


def tell(client, history, **options):
    if isinstance(history, str):
        history = [{"role": "user", "text": history}]
    return AIEngine(client).tutor_reply(history, **{"tutor_id": "teacher_f", "level": "A1", "target_lang": "de", "explain_lang": "uz", "practice": [], **options})


def rules(client, call=0):
    return client._http.calls[call][1]["json"]["systemInstruction"]["parts"][0]["text"]


@pytest.mark.parametrize("tutor_id", config.tutors()["order"])
def test_tutor_prompt_for_every_tutor(keys, db, tutor_id):
    client = make_client(tutor_reply())
    words = db.practice_words("A1", limit=3)
    result = tell(client, "Hallo", tutor_id=tutor_id, practice=words)
    assert [part["kind"] for part in result["parts"]] == ["line", "question"] and result["correction"] is None and result["example"] == BUS
    assert "$" not in rules(client) and words[0]["lemma"] in rules(client) and config.tutor(tutor_id)["name"] in rules(client)


def test_every_tutor_has_an_own_character():
    tutors = config.tutors()["tutors"].values()
    assert len({one["persona"] for one in tutors}) == len({one["title"] for one in tutors}) == 6
    assert {one["name"] for one in tutors if one["help"] == tutor.STEP} == {"Temur", "Zarina"}  # foydalanuvchi shunday so‘ragan


def test_talk_stays_in_two_languages(keys):
    """Uzun suhbatda ham har bir nemischa gapning ma’nosi bor, AI uni yozmay qo‘ysa ham."""
    result = tell(make_client(tutor_reply(explain="mit doim Dativ talab qiladi.")), "Hallo")
    assert [(one["lang"], one["text"]) for one in result["segments"]] == [
        ("de", "Gut!"), ("uz", "Yaxshi! mit doim Dativ talab qiladi."), ("de", "Wie fahren Sie zur Arbeit?"), ("uz", "Ishga nimada borasiz?")]
    history = [message for _turn in range(12) for message in ({"role": "assistant", "text": result["text"], "example": BUS}, {"role": "user", "text": "Ich fahre mit dem Bus."})]
    only_german = tutor_reply(lines=[said("Schön!", "Schön!")], question=said("Wann fahren Sie?"), example=said("Ich fahre um acht Uhr."))
    client = make_client(only_german, gemini({"items": ["1. Chiroyli!", "Qachon yurasiz?", "Soat sakkizda yuraman."]}))
    late = tell(client, history)
    assert [(part["text"], part["meaning"]) for part in late["parts"]] == [("Schön!", "Chiroyli!"), ("Wann fahren Sie?", "Qachon yurasiz?")]
    assert late["example"]["meaning"] == "Soat sakkizda yuraman." and "Two languages in every turn" in rules(client)
    assert "Wie fahren Sie zur Arbeit? (Ishga nimada borasiz?)" in json.dumps(client._http.calls[0][1]["json"], ensure_ascii=False)  # tarix ham ikki tilda
    swapped = tell(make_client(tutor_reply(question=said("Qachon yurasiz?", "Wann fahren Sie?"))), "Hallo")["parts"][-1]
    assert (swapped["text"], swapped["meaning"]) == ("Wann fahren Sie?", "Qachon yurasiz?")
    without = tell(make_client(only_german, requests.ConnectionError(), requests.ConnectionError()), "Hallo")
    assert without["parts"][-1]["text"] == "Wann fahren Sie?"  # tarjima olinmasa ham suhbat to‘xtamaydi


def test_only_one_question_is_asked(keys):
    two = said("Was essen Sie? Und was trinken Sie?", "Nima yeysiz? Nima ichasiz?")
    assert tell(make_client(tutor_reply(question=two)), "Hallo")["parts"][-1]["text"] == "Was essen Sie?"
    longer = said("Sie sind im Café. Was trinken Sie?", "Siz kafedasiz. Nima ichasiz?")
    assert tell(make_client(tutor_reply(question=longer)), "Hallo")["parts"][-1]["text"] == longer["text"]


@pytest.mark.parametrize("text, asked", [
    ("bilmayman", True), ("Bilmayapmanda, namuna tuzib bering", True), ("yordam bering", True), ("Ich weiß nicht.", True), ("?", True), ("не знаю", True),
    ("Misol keltiring", True), ("o‘zingiz ayting", True), ("Kannst du mir helfen?", True),
    ("Ich weiß nicht, wo er wohnt.", False), ("Mein Bruder hilft mir im Garten.", False), ("kema nima deyiladi", False), ("Ja.", False), ("7", False)])
def test_request_for_help_is_recognised(text, asked):
    assert tutor.asks_for_help(text) is asked


def test_help_is_never_refused(keys, db):
    """AI namuna bermagan bo‘lsa ham javobda u bor. Temur va Zarina avval faqat ishora beradi, yana so‘ralsa, to‘liq namuna."""
    first = [{"role": "user", "text": "Hallo"}, {"role": "assistant", "text": "Wie fahren Sie?", "example": BUS}, {"role": "user", "text": "bilmayman"}]
    again = [*first, {"role": "assistant", "text": "Ich fahre …", "example": BUS}, {"role": "user", "text": "namuna tuzib bering"}]
    refusal = {"lines": [said("Nein!", "Yo‘q!")], "learner_missed": ["das Brot"]}
    bread = db.find_word("Brot")
    for tutor_id in config.tutors()["order"]:
        client = make_client(tutor_reply(**refusal), tutor_reply(**refusal))
        early, late = (tell(client, history, tutor_id=tutor_id, practice=[bread]) for history in (first, again))
        steps = tutor_id in ("coach_m", "coach_f")
        assert early["parts"][0]["text"] == ("Ich fahre mit …" if steps else BUS["text"]) and early["parts"][0]["meaning"] == BUS["meaning"]
        assert late["parts"][0]["text"] == BUS["text"] and (early["helped"], late["helped"]) == ("step" if steps else "full", "full")
        assert early["missed"] == [] and BUS["text"] in rules(client)  # yordam so‘rash xato emas
    whole = tell(make_client(tutor_reply(lines=[BUS])), first, tutor_id="coach_m")
    assert whole["parts"][0]["text"] == "Ich fahre mit …"


def talk(db, message: str, **reply):
    """Ustoz uchta so‘zni so‘rayotgan suhbat. Qaytaradi: (javob, tizim ko‘rsatmasi, so‘zlar)."""
    words = [db.find_word(lemma) for lemma in ("Brot", "Tee", "lernen")]
    client = make_client(tutor_reply(**reply))
    return tell(client, message, practice=words), rules(client), words


def test_tutor_asks_for_the_next_word(keys, db):
    assert "Next word: das Brot (non)" in talk(db, "Hallo!")[1]
    assert "Next word: der Tee (choy)" in talk(db, "Ich esse Brot.")[1]  # hozir aytilgan so‘z qayta so‘ralmaydi
    assert "all of them have been said" in talk(db, "Ich lerne, esse Brot und trinke Tee.")[1]
    reply, _rules, (_bread, tea, _learn) = talk(db, "Hallo!", asks_for="der Tee (choy)")  # ustoz gapga mosroq so‘zni tanladi
    assert reply["asked"] == tea["id"] and talk(db, "Hallo!")[0]["asked"] == 0


def test_spoken_words_are_counted_even_if_the_ai_does_not_see_them(keys, db):
    result, _system, (bread, tea, learn) = talk(db, "Ich lerne und trinke Tee.")
    assert result["used"] == [tea["id"], learn["id"]] and result["missed"] == []
    result = talk(db, "Men non yeyman.", learner_missed=["das Brot (non)"])[0]
    assert result["missed"] == [bread["id"]] and result["used"] == []
    result = talk(db, "Ich trinke Tee.", learner_used=["das Brot"], learner_missed=["der Tee"])[0]
    assert result["used"] == [bread["id"]] and result["missed"] == [tea["id"]]


def test_conversation_topic_reaches_the_tutor(keys, db):
    unit = next(one for one in videos.units() if one.phrases)
    client = make_client(tutor_reply())
    tell(client, "Hallo!", practice=db.unit_words(unit.number)[:6], known_grammar=["Präsens"], unit=unit)
    assert unit.title_de in rules(client) and unit.phrases[0][0] in rules(client) and "$" not in rules(client)


def test_talk_in_uzbek_has_no_translation(keys):
    client = make_client(tutor_reply(lines=[], question=said("Bugun nima qildingiz?"), example=said("Kitob o‘qidim.")))
    reply = tell(client, "Salom", target_lang="uz")
    assert reply["segments"] == [{"lang": "uz", "text": "Bugun nima qildingiz?"}] and len(client._http.calls) == 1 and "$" not in rules(client)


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
