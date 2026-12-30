"""Mashq javobini tekshirish va sinov savollarini tuzish. Kurs, takrorlash, eshitish va imtihon shu qoidalardan foydalanadi."""
from __future__ import annotations

import random
import re
import unicodedata
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Sequence

from core import answers, lexicon, srs
from core.course import Exercise, Lesson
from core.items import GAP, Item

if TYPE_CHECKING:
    from core.database import Database

PASS_SCORE = 70
TEST_SIZE = 10
TEST_WORDS = 4
OPTION_KINDS = ("choice", "reply", "truefalse", "sort")
TEXT_KINDS = ("fill", "translate", "fix", "dictation")
REORDER_KINDS = ("order", "translate", "fix")  # to‘g‘ri bo‘lgan boshqa so‘z tartibi ham qabul qilinadi
OPEN_KINDS = ("fill", "order", "translate", "fix")  # ro‘yxatda yo‘q javob ham to‘g‘ri bo‘lishi mumkin: “Javobim ham to‘g‘ri” tugmasi chiqadi
CLOSED = re.compile(r"\s*\([^)]*\)")  # “(lernen)” kabi ishora ovozda o‘qilmaydi


@dataclass(frozen=True)
class Verdict:
    status: str  # "correct" | "minor" | "wrong"
    answer: str  # ko‘rsatiladigan to‘g‘ri javob
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status != "wrong"


def stars(score: int) -> int:
    return 3 if score >= 95 else 2 if score >= 85 else 1 if score >= PASS_SCORE else 0


# --- tekshirish --------------------------------------------------------------------
def tidy(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").replace("’", "'").replace("‘", "'").replace("`", "'")
    text = re.sub(r"[.!?;:,„“”\"…]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def check(item: Item, answer: str) -> Verdict:
    """Javobni tekshiradi. Yozma javobda tinish belgisi va bosh harf hisobga olinmaydi, qolgan qoidalar core/answers.py da."""
    best = item.answers[0]
    if item.kind in OPTION_KINDS or item.kind == "match":
        return Verdict("correct" if answer in item.answers else "wrong", best)
    if not lexicon.tokens(answer):
        return Verdict("wrong", best, "Javob yozilmadi.")
    if item.exact:
        return Verdict("correct" if lexicon.fold(tidy(answer)) == lexicon.fold(tidy(best)) else "wrong", best)
    if item.kind == "fix" and lexicon.tokens(answer) == lexicon.tokens(item.prompt):
        return Verdict("wrong", best, "Xato hali joyida turibdi.")
    found = {option: answers.compare(answer, option, strict=item.kind == "fill", reorder=item.kind in REORDER_KINDS) for option in item.answers}
    option = min(found, key=lambda one: ("correct", "minor", "wrong").index(found[one].status))
    if found[option].status == "wrong":
        option = answers.closest(answer, item.answers)
    return Verdict(found[option].status, option, found[option].message)


def hint(item: Item, answer: str) -> str:
    """Birinchi xatodan keyingi ishora: javobning o‘zi aytilmaydi, o‘quvchi xatosini o‘zi topadi. Ishora bo‘lmaydigan savolda bo‘sh.

    “ein” kabi qisqa javobda nechta harf ekani ham yetadi, uzunroq gapda esa qaysi so‘z noto‘g‘ri yoki yetishmayotgani aytiladi.
    """
    if item.kind not in (*TEXT_KINDS, "order") or item.exact or not lexicon.tokens(answer):
        return ""
    right = answers.closest(answer, item.answers)
    given, wanted = lexicon.tokens(answer), lexicon.tokens(right)
    if len(wanted) == 1:
        return f"Javob “{right.strip()[0]}” bilan boshlanadi, {len(right.strip())} ta harf."
    if item.kind == "fix" and given == lexicon.tokens(item.prompt):
        return "Xato hali joyida turibdi. Har bir so‘zning shaklini tekshiring."
    if sorted(given) == sorted(wanted):
        return "So‘zlar to‘g‘ri, tartibini o‘zgartiring. Fe’lning o‘rniga qarang."
    strange = [word for word in re.findall(r"[^\W_]+(?:['’‘-][^\W_]+)*", answer) if not set(lexicon.tokens(word)) & set(wanted)]
    if strange:
        return f"Shu so‘zga qarang: {', '.join(f'“{word}”' for word in strange[:2])}."
    left = len(wanted) - len(given)
    return f"{left} ta so‘z yetishmayapti." if left > 0 else "Bitta so‘z ortiqcha." if left < 0 else "Bitta so‘z o‘z joyida emas."


def judge(db: Database, item: Item, answer: str) -> Verdict:
    """check() va foydalanuvchining oldin qabul qilingan o‘z variantlari."""
    verdict = check(item, answer)
    if not verdict.ok and db.is_accepted(item.key, _plain(answer)):
        return Verdict("correct", verdict.answer, "Bu variantingiz ham qabul qilingan.")
    return verdict


def accept(db: Database, level: str, item: Item, answer: str) -> None:
    """“Javobim ham to‘g‘ri” tasdiqlandi."""
    db.accept_answer(item.level or level, item.key, _plain(answer))


def _plain(answer: str) -> str:
    return " ".join(lexicon.tokens(answer))


def record(db: Database, level: str, item: Item, ok: bool, answer: str = "") -> None:
    """Natijani o‘rganish tizimiga yozadi: dars savoli takrorlash ro‘yxatiga, so‘z esa Xatolar bankiga."""
    if item.word:
        made_by_ai, word = db.use_own_item(item.key), None if ok else db.find_word(item.word)
        if word and not (made_by_ai and lexicon.words_in(answer, [word])):  # so‘zning o‘zi to‘g‘ri yozilgan bo‘lsa, xato qoidada
            db.review_word(word["id"], 2, "test", answer, "so‘z")
    elif item.lesson:
        db.answer_item(item.level or level, item.key, ok)


def spoken(item: Item) -> str:
    """Javobdan keyin eshittiriladigan nemischa matn. Aniq bo‘lmasa bo‘sh."""
    answer = item.answers[0]
    if GAP in item.prompt:
        return CLOSED.sub("", item.prompt.replace(GAP, answer))
    if item.kind in ("order", "translate", "fix", "dictation", "reply"):
        return answer
    if item.kind == "sort" and answer in srs.ARTICLES:
        return f"{answer} {item.prompt}"
    return ""


def chips(item: Item, seed: int = 0) -> list[str]:
    """Gap yig‘ish uchun aralashtirilgan so‘zlar. Tartib to‘g‘ri tushib qolsa, qayta aralashtiriladi."""
    words = tidy(item.answers[0]).split()
    mixer = random.Random(f"{seed}|{item.key}")
    mixed = list(words)
    for _attempt in range(20):
        mixer.shuffle(mixed)
        if mixed != words or len(set(words)) < 2:
            break
    return mixed


def shuffled(item: Item, seed: int = 0) -> Item:
    """Variantlar o‘rnini almashtiradi. “To‘g‘ri / Noto‘g‘ri” va toifalar (der, die, das) tartibi saqlanadi."""
    if item.kind not in ("choice", "reply"):
        return item
    options = list(item.options)
    random.Random(f"{seed}|{item.key}").shuffle(options)
    return replace(item, options=tuple(options))


# --- so‘zlardan savol -----------------------------------------------------------------
def word_items(words: list[dict], count: int, mixer: random.Random, pool: list[dict] | None = None) -> list[Item]:
    """Lug‘atdan avtomatik savollar: ot artikli va tarjimani tanlash. pool: noto‘g‘ri variantlar olinadigan so‘zlar."""
    items, pool = [], pool or words
    for word in mixer.sample(words, min(count, len(words))):
        if word["pos"] == "n" and mixer.random() < 0.5:
            items.append(Item("sort", word["lemma"], (word["article"],), srs.ARTICLES, note=f"{srs.full_form(word)} — {word['uz']}",
                              title="Artiklini toping", word=word["lemma"]))
            continue
        others = [srs.headword(other) for other in pool if other["uz"] != word["uz"] and other["pos"] == word["pos"]]
        if len(others) < 2:
            others = [srs.headword(other) for other in pool if other["uz"] != word["uz"]]
        options = [srs.headword(word), *mixer.sample(others, min(2, len(others)))]
        mixer.shuffle(options)
        items.append(Item("choice", word["uz"], (srs.headword(word),), tuple(options), note=word.get("example_de", ""),
                          title="Nemischasini toping", word=word["lemma"]))
    return items


def as_question(exercise: Exercise, item: Item, mixer: random.Random) -> Item:
    """Mashqdagi savolning yakka holda beriladigan ko‘rinishi: “Juftini topish” dagi juftlik test savoliga aylanadi."""
    if exercise.kind != "match":
        return item
    options = [other.answers[0] for other in exercise.items]
    mixer.shuffle(options)
    return replace(item, kind="choice", options=tuple(options), title="Mosini toping")


def test_items(lesson: Lesson, seed: int | None = None, own: Sequence[Item] = ()) -> list[Item]:
    """Dars yakunidagi sinov: 6 ta grammatika va 4 ta so‘z savoli. Har urinishda boshqacha tuziladi.

    own: foydalanuvchining o‘z so‘zlaridan savollar (core/own_words.py), ular shuncha tayyor savol o‘rniga kiradi.
    """
    mixer = random.Random(seed)
    pool = [as_question(exercise, item, mixer) for exercise in lesson.exercises if exercise.kind != "dictation"  # sinov internetsiz ham o‘tsin
            for item in exercise.items]
    rules = sum(item.level != "" for item in own)  # AI qoida bo‘yicha tuzgan savol, qolganlari so‘zning o‘zi haqida
    grammar = mixer.sample(pool, min(TEST_SIZE - TEST_WORDS - rules, len(pool)))
    questions = [*own, *grammar, *word_items(list(lesson.words), TEST_WORDS - (len(own) - rules), mixer)]
    mixer.shuffle(questions)
    return [replace(item, lesson=lesson.number) for item in questions]
