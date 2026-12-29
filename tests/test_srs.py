from datetime import date, timedelta

import pytest

from core import srs

TISCH = {"pos": "n", "article": "der", "lemma": "Tisch", "plural": "Tische", "forms": "", "uz": "stol"}
WASSER = {"pos": "n", "article": "das", "lemma": "Wasser", "plural": "—", "forms": "", "uz": "suv"}
TUER = {"pos": "n", "article": "die", "lemma": "Tür", "plural": "Türen", "forms": "", "uz": "eshik"}
CARE = {"pos": "v", "article": "", "lemma": "sich kümmern um", "plural": "", "forms": "kümmert sich", "uz": "g‘amxo‘rlik qilmoq"}
DAY = date(2026, 1, 10)


GAPS = (1, 2, 4)  # 1, 3, 7-kun


def test_own_word_walks_through_the_days_and_stops():
    state, day, days = srs.CardState(due=DAY), DAY, []
    while state.due:
        day = state.due
        days.append((day - DAY).days)
        state = srs.review(state, True, GAPS, day)
    assert days == [0, 1, 3, 7] and state.done == 4


def test_answer_before_the_day_does_not_move_it():
    state = srs.CardState(done=1, due=DAY + timedelta(days=2))
    assert srs.review(state, True, GAPS, DAY) == state


def test_wrong_word_returns_every_day_until_three_right_answers():
    state = srs.review(srs.CardState(done=2, due=DAY), False, GAPS, DAY)
    assert state == srs.CardState(2, DAY + timedelta(days=1), True, 0)
    state = srs.review(srs.review(state, True, GAPS, DAY), True, GAPS, DAY)
    assert state.in_mistakes and state.streak == 2 and state.due == DAY + timedelta(days=1)
    assert srs.review(state, False, GAPS, DAY).streak == 0  # yana xato: sanoq boshidan
    assert srs.review(state, True, GAPS, DAY) == srs.CardState(2, DAY + timedelta(days=2))  # bankdan chiqdi, to‘xtagan oralig‘idan davom etadi


def test_course_word_has_no_own_date_outside_the_mistake_list():
    assert srs.review(srs.CardState(), True, GAPS, DAY, own=False) == srs.CardState(1)
    state = srs.review(srs.CardState(1), False, GAPS, DAY, own=False)
    assert state.in_mistakes and state.due == DAY + timedelta(days=1)
    for _ in range(srs.MISTAKE_EXIT_STREAK):
        state = srs.review(state, True, GAPS, DAY, own=False)
    assert not state.in_mistakes and state.due is None


@pytest.mark.parametrize("answer, status, error", [
    ("der Tisch", "correct", ""),
    ("  Der Tisch. ", "correct", ""),
    ("der Tisch, die Tische", "correct", ""),
    ("Tisch", "wrong", "artikl"),
    ("die Tisch", "wrong", "artikl"),
    ("der tisch", "correct", ""),
    ("„der Tisch“!", "correct", ""),
    ("der Tish", "minor", "imlo"),
    ("der Fisch", "wrong", "so‘z"),
    ("der Tisch, die Tischen", "minor", "ko‘plik"),
    ("der Tisch, die tische", "correct", ""),
    ("der Stuhl", "wrong", "so‘z"),
    ("", "wrong", "so‘z"),
    ("?", "wrong", "so‘z"),
])
def test_noun_answers(answer, status, error):
    check = srs.check_answer(answer, TISCH)
    assert (check.status, check.error_type) == (status, error)


def test_small_spelling_mistake_does_not_send_the_word_to_the_mistake_list():
    check = srs.check_answer("der Tish", TISCH)
    assert check.is_correct and check.quality == 3 and "der Tisch" in check.message
    assert not srs.check_answer("der Tisch, die Tischen", TISCH).is_correct
    assert not srs.check_answer("Tisch", TISCH).is_correct


@pytest.mark.parametrize("lemma, answer", [("Guten Tag", "guten tag!"), ("die U-Bahn", "die U Bahn"), ("nach Hause", "nach hause.")])
def test_punctuation_never_matters_on_cards(lemma, answer):
    article, _, rest = lemma.partition(" ")
    noun = article in srs.ARTICLES
    word = {"pos": "n" if noun else "x", "article": article if noun else "", "lemma": rest if noun else lemma, "plural": "U-Bahnen", "forms": "", "uz": "x"}
    assert srs.check_answer(answer, word).is_correct


def test_plural_can_be_required():
    assert srs.check_answer("der Tisch", TISCH, need_plural=True).error_type == "ko‘plik"
    assert srs.check_answer("das Wasser", WASSER, need_plural=True).is_correct


def test_umlaut_without_german_keyboard():
    check = srs.check_answer("die Tuer", TUER)
    assert check.is_correct and check.quality == 4


def test_hint_lowers_quality():
    assert srs.check_answer("der Tisch", TISCH, hint_used=True).quality == 3


@pytest.mark.parametrize("answer, status", [
    ("sich kümmern um", "correct"), ("sich kuemmern", "correct"), ("kümmern", "minor"), ("arbeiten", "wrong"),
])
def test_reflexive_verbs(answer, status):
    assert srs.check_answer(answer, CARE).status == status


@pytest.mark.parametrize("uz, expected", [
    ("eshitmoq, tinglamoq", ["eshitmoq", "tinglamoq"]),
    ("o‘qimoq (kitob, matn)", ["o‘qimoq (kitob, matn)"]),
    ("olmoq (sovg‘a, xat), qabul qilmoq", ["olmoq (sovg‘a, xat)", "qabul qilmoq"]),
])
def test_comma_inside_brackets_does_not_split_a_meaning(uz, expected):
    assert srs.meanings(uz) == expected
