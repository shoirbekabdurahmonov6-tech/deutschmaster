"""Bitta so‘zning takrorlanishi va kartochka javobini tekshirish (bazaga ham, UI ga ham bog‘liq emas).

Kurs so‘zlari darsi bilan birga qaytadi, jadvali core/repeat.py da. Bu yerdagi review() so‘zning o‘z holatini hisoblaydi: Xatolar banki va
kursdan tashqari so‘zlarning (kitobdan, suhbatdan olingan yoki foydalanuvchi qo‘shgan) sanasi.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

ARTICLES = ("der", "die", "das")
NO_PLURAL = "—"
# Xatolar bankidan chiqish uchun ketma-ket to‘g‘ri javoblar soni. Bankdagi so‘z har kuni so‘raladi.
MISTAKE_EXIT_STREAK = 3


def meanings(uz: str) -> list[str]:
    """Vergul bilan yozilgan ma’nolar. Qavs ichidagi vergul bo‘lmaydi: “o‘qimoq (kitob, matn)” bitta ma’no."""
    return [part.strip() for part in re.split(r",(?![^()]*\))", uz) if part.strip()]


@dataclass(frozen=True)
class CardState:
    """done: to‘g‘ri javoblar bilan o‘tilgan takrorlar. due: so‘zning o‘z sanasi, None bo‘lsa alohida so‘ralmaydi."""
    done: int = 0
    due: date | None = None
    in_mistakes: bool = False
    streak: int = 0


def review(state: CardState, ok: bool, gaps: tuple[int, ...], today: date, own: bool = True) -> CardState:
    """Javobdan keyingi holat.

    Xato so‘z Xatolar bankiga tushadi va MISTAKE_EXIT_STREAK marta ketma-ket to‘g‘ri yozilguncha har kuni qaytadi.
    own: sanasi so‘zning o‘zida (gaps bo‘yicha). own=False: so‘z darsi bilan birga so‘raladi, bankdan chiqqach alohida sanasi qolmaydi.
    """
    tomorrow = today + timedelta(days=1)
    if not ok:
        return CardState(state.done, tomorrow, True, 0)
    if state.in_mistakes and state.streak + 1 < MISTAKE_EXIT_STREAK:
        return CardState(state.done, tomorrow, True, state.streak + 1)
    if not own:
        return CardState(state.done + 1)
    if state.in_mistakes:  # bankdan chiqdi: to‘xtagan oralig‘i qaytadan boshlanadi
        done = max(1, state.done)
        return CardState(done, today + timedelta(days=gaps[min(done, len(gaps)) - 1]))
    if state.due and state.due > today:  # muddatidan oldingi mashq jadvalni surmaydi
        return state
    due = today + timedelta(days=gaps[state.done]) if state.done < len(gaps) else None
    return CardState(state.done + 1, due)


@dataclass(frozen=True)
class AnswerCheck:
    status: str  # "correct" | "minor" | "wrong"
    quality: int
    error_type: str  # "" | "artikl" | "imlo" | "ko‘plik" | "so‘z"
    message: str

    @property
    def is_correct(self) -> bool:
        """Mayda imlo xatosi (“minor”, 3 ball) ham o‘tadi: so‘z esda qolgan, faqat yozilishi eslatiladi."""
        return self.quality >= 3


def clean(text: str) -> str:
    """Tinish belgilari hisobga olinmaydi. Vergul qoladi: u birlik va ko‘plikni ajratadi (der Tisch, die Tische)."""
    text = re.sub(r"['’‘`´]", "", unicodedata.normalize("NFC", text or ""))
    return re.sub(r"\s+", " ", re.sub(r"[.!?;:„“”\"…]", " ", text)).strip(" ,")


def fold_umlauts(text: str) -> str:
    """ä→ae kabi: nemischa klaviaturasi yo‘q foydalanuvchi yozganini tanish uchun."""
    for source, target in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss"), ("é", "e")):
        text = text.replace(source, target)
    return text


def distance(a: str, b: str) -> int:
    """Levenshtein masofasi: necha harf farq qiladi."""
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def _is_typo(user: str, expected: str) -> bool:
    """Harf xatosi, lekin boshqa so‘z emas: Tish — ha, Fisch — yo‘q."""
    from core import lexicon  # lexicon shu modulga tayanadi, shuning uchun yuqorida emas

    limit = 1 if len(expected) < 8 else 2
    return len(expected) >= 4 and lexicon.fold(user) not in lexicon.real_forms() and distance(user.lower(), expected.lower()) <= limit


def _compare(user: str, expected: str, is_noun: bool) -> str:
    """"exact" | "umlaut" | "case" | "typo" | "wrong"."""
    user, expected = (re.sub(r"[-,\s]+", " ", text).strip() for text in (user, expected))
    if user == expected or user.replace(" ", "") == expected.replace(" ", ""):
        return "exact"
    if not is_noun and user.lower() == expected.lower():
        return "exact"
    if fold_umlauts(user) == fold_umlauts(expected):
        return "umlaut"
    if user.lower() == expected.lower() or fold_umlauts(user).lower() == fold_umlauts(expected).lower():
        return "case"
    return "typo" if _is_typo(user, expected) else "wrong"


def check_answer(answer: str, word: dict, hint_used: bool = False, need_plural: bool = False) -> AnswerCheck:
    text = clean(answer)
    if not text:
        return AnswerCheck("wrong", 0, "so‘z", "Javob yozilmadi.")
    good = 3 if hint_used else 5
    if word["pos"] == "n":
        return _check_noun(text, word, good, need_plural)
    return _check_other(text, word, good)


def _check_noun(text: str, word: dict, good: int, need_plural: bool) -> AnswerCheck:
    singular, _, plural_part = (part.strip() for part in text.partition(","))
    first, _, rest = singular.partition(" ")
    if first.lower() in ARTICLES and rest:
        article, noun = first.lower(), rest.strip()
    else:
        article, noun = "", singular

    kind = _compare(noun, word["lemma"], is_noun=True)
    if kind == "wrong":
        return AnswerCheck("wrong", 1, "so‘z", "Bu boshqa so‘z.")
    if not article:
        return AnswerCheck("wrong", 2, "artikl", f"Artikl yozilmadi. To‘g‘risi: {word['article']} {word['lemma']}.")
    if article != word["article"]:
        return AnswerCheck("wrong", 1, "artikl", f"Artikl xato: “{article}” emas, “{word['article']}”.")
    if kind == "typo":
        return AnswerCheck("minor", 3, "imlo", f"Qabul qilindi. Yozilishiga qarang: {word['article']} {word['lemma']}.")

    plural_issue = _check_plural(plural_part, word, need_plural)
    if plural_issue:
        return plural_issue
    return _praise(kind, good)


def _check_plural(user_plural: str, word: dict, required: bool) -> AnswerCheck | None:
    expected = word["plural"]
    if not user_plural.strip():
        if required and expected != NO_PLURAL:
            return AnswerCheck("minor", 2, "ko‘plik", f"Ko‘plik shakli yozilmadi: die {expected}.")
        return None
    plural = re.sub(r"^die\s+", "", user_plural, flags=re.IGNORECASE)
    if expected == NO_PLURAL:
        if plural in ("-", "–", NO_PLURAL):
            return None
        return AnswerCheck("minor", 2, "ko‘plik", "Bu so‘z odatda ko‘plikda ishlatilmaydi.")
    if _compare(plural, expected, is_noun=True) in ("exact", "umlaut", "case", "typo"):
        return None
    return AnswerCheck("minor", 2, "ko‘plik", f"Birlik to‘g‘ri, ko‘plik xato. To‘g‘risi: die {expected}.")


def _check_other(text: str, word: dict, good: int) -> AnswerCheck:
    lemma = word["lemma"]
    # "sich kümmern um" uchun predlogsiz javob ham to‘g‘ri, faqat eslatma beriladi.
    base = re.sub(r"\s+(an|auf|für|mit|um|zu|über|von|vor)$", "", lemma)
    kind = _compare(text, lemma, is_noun=False)
    if kind in ("exact", "umlaut", "case"):
        return _praise("umlaut" if kind != "exact" else kind, good)
    if base != lemma and _compare(text, base, is_noun=False) in ("exact", "umlaut", "case"):
        return AnswerCheck("correct", min(good, 4), "", f"To‘g‘ri. Predlogi bilan yodlang: {lemma}.")
    if base.startswith("sich ") and _compare(text, base[5:], is_noun=False) in ("exact", "umlaut", "case"):
        return AnswerCheck("minor", 2, "so‘z", f"“sich” tushib qoldi: {lemma}.")
    if kind == "typo" or (base != lemma and _is_typo(text, base)):
        return AnswerCheck("minor", 3, "imlo", f"Qabul qilindi. Yozilishiga qarang: {lemma}.")
    return AnswerCheck("wrong", 1, "so‘z", "Bu boshqa so‘z.")


def _praise(kind: str, good: int) -> AnswerCheck:
    if kind == "umlaut":
        return AnswerCheck("correct", min(good, 4), "", "To‘g‘ri. Yozilishiga e’tibor bering: ä, ö, ü, ß.")
    if kind == "case":
        return AnswerCheck("correct", min(good, 4), "", "To‘g‘ri. Nemis tilida ot bosh harf bilan yoziladi.")
    return AnswerCheck("correct", good, "", "To‘g‘ri!")


def full_form(word: dict) -> str:
    """der Tisch, die Tische | gehen (geht, ist gegangen) | schnell"""
    if word["pos"] == "n":
        single = f"{word['article']} {word['lemma']}"
        return single if word["plural"] == NO_PLURAL else f"{single}, die {word['plural']}"
    return f"{word['lemma']} ({word['forms']})" if word.get("forms") else word["lemma"]


def headword(word: dict) -> str:
    return f"{word['article']} {word['lemma']}" if word["pos"] == "n" else word["lemma"]
