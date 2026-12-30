"""AI javobining qat’iy shakllari (JSON Schema). Groq “strict” rejimi va Gemini ikkalasi ham shularni qabul qiladi."""
from __future__ import annotations

TEXT = {"type": "string"}
FLAG = {"type": "boolean"}
NUMBER = {"type": "integer"}


def one_of(*values: str) -> dict:
    return {"type": "string", "enum": list(values)}


def many(item: dict) -> dict:
    return {"type": "array", "items": item}


def shape(**fields: dict) -> dict:
    """Barcha maydonlar majburiy, ortiqchasi taqiqlangan obyekt."""
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


PAIR = shape(de=TEXT, uz=TEXT)
NOTE = shape(ok=FLAG, note=TEXT)

TRANSCRIPT = shape(text=TEXT)

SAID = shape(text=TEXT, meaning=TEXT)  # ustoz gapi va uning ma’nosi
TUTOR = shape(
    lines=many(SAID),
    explain=TEXT,
    question=SAID,
    example=SAID,
    asks_for=TEXT,
    correction=shape(has_error=FLAG, you_said=TEXT, correct=TEXT, why=TEXT),
    new_words=many(shape(lemma=TEXT, pos=one_of("n", "v", "a", "d", "x"), article=one_of("der", "die", "das", ""), plural=TEXT, uz=TEXT)),
    learner_used=many(TEXT),
    learner_missed=many(TEXT),
)

MEANINGS = shape(items=many(TEXT))

WORD_NOTE = shape(lemma=TEXT, pos=one_of("n", "v", "a", "d", "x"), article=one_of("der", "die", "das", ""), plural=TEXT, forms=TEXT, uz=TEXT, note=TEXT)

OWN_WORD = shape(found=FLAG, lemma=TEXT, pos=one_of("n", "v", "a", "d", "x"), article=one_of("der", "die", "das", ""), plural=TEXT, forms=TEXT, uz=TEXT,
                 example_de=TEXT, example_uz=TEXT)

OWN_ITEMS = shape(items=many(shape(exercise=NUMBER, word=TEXT, prompt=TEXT, answer=TEXT, wrong=many(TEXT), sentence=TEXT, note=TEXT)))
OWN_ITEMS_SOLVED = shape(items=many(shape(number=NUMBER, answer=TEXT, good=FLAG)))

TRANSLATION = shape(uz=TEXT, note=TEXT)

SENTENCE_TASK = shape(uz=TEXT, de=TEXT, hint=TEXT)

SENTENCE_AREAS = ("artikel", "wortstellung", "verb", "kasus")
SENTENCE_CHECK = shape(
    status=one_of("correct", "minor", "wrong"),
    **dict.fromkeys(SENTENCE_AREAS, NOTE),
    natural=TEXT,
    natural_note=TEXT,
    wrong_words=many(TEXT),
)

WRITING_TASK = shape(
    title=TEXT,
    situation_de=TEXT,
    situation_uz=TEXT,
    register=one_of("formell", "informell", "neutral"),
    points=many(PAIR),
    phrases=many(PAIR),
)

WRITING_GRADE = shape(
    scores=many(shape(id=TEXT, score=NUMBER, comment=TEXT)),
    checks=many(shape(label=TEXT, ok=FLAG, comment=TEXT)),
    corrections=many(shape(
        original=TEXT, corrected=TEXT,
        type=one_of("Artikl", "Kelishik", "Fe’l", "So‘z tartibi", "Imlo", "So‘z tanlash", "Uslub", "Tinish belgisi"),
        why=TEXT,
    )),
    model_text=TEXT,
    summary=TEXT,
)

RESULT = one_of("full", "half", "none")
GRADE = one_of(*"ABCDE")

EXAM_LETTER = shape(
    points=many(shape(number=NUMBER, result=RESULT, comment=TEXT)),
    form=RESULT,
    form_comment=TEXT,
    corrected=TEXT,
    summary=TEXT,
)

TRANSLATION_CHECK = shape(
    lines=many(shape(number=NUMBER, result=RESULT, comment=TEXT, better=TEXT, missed=many(TEXT))),
    summary=TEXT,
)

OWN_TEXT = shape(
    corrected=TEXT,
    mistakes=many(shape(original=TEXT, corrected=TEXT, why=TEXT)),
    praise=TEXT,
)

PAGE_ANSWERS = shape(tasks=many(shape(code=TEXT, answers=many(shape(number=NUMBER, text=TEXT, sure=FLAG)))))

EXAM_SPEAKING = shape(
    answers=many(shape(number=NUMBER, result=RESULT, comment=TEXT, better=TEXT)),
    summary=TEXT,
)

EXAM_TEXT = shape(
    criteria=many(shape(number=NUMBER, result=GRADE, comment=TEXT)),
    corrected=TEXT,
    summary=TEXT,
)

EXAM_TALK = shape(
    answers=many(shape(number=NUMBER, result=GRADE, comment=TEXT, better=TEXT)),
    summary=TEXT,
)

LISTENING = shape(
    title=TEXT,
    intro=TEXT,
    lines=many(shape(speaker=TEXT, gender=one_of("female", "male"), text=TEXT)),
    questions=many(shape(question=TEXT, options=many(TEXT), correct=NUMBER, why=TEXT)),
)
