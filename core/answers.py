"""Yozilgan javobni namuna bilan solishtirish: mayda narsaga yumshoq, grammatikaga aniq.

Hisobga olinmaydi: tinish belgilari, katta-kichik harf, ä o‘rniga ae, defis va bo‘sh joy, raqam yoki so‘z bilan yozilgan son.
Qabul qilinadi, lekin aytib o‘tiladi: ä/ö/ü nuqtasi va so‘z tanib olinadigan imlo xatosi (Tish -> Tisch).
Xato hisoblanadi: boshqa so‘z, artikl, fe’l va kelishik shakli, tushib qolgan so‘z, noto‘g‘ri tartib.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from core import lexicon

# Bir xil ma’noli qo‘shimchalar bitta belgi bilan: arbeitst / arbeitest imlo farqi, lernst / lernt esa boshqa shaxs.
ENDINGS = {"": "", "e": "e", "n": "n", "en": "n", "t": "t", "et": "t", "st": "st", "est": "st", "er": "r", "r": "r", "em": "m", "m": "m",
           "es": "s", "s": "s", "te": "te", "ete": "te", "ten": "ten", "eten": "ten"}


@dataclass(frozen=True)
class Match:
    status: str  # "correct" | "minor" | "wrong"
    message: str = ""


def compare(given: str, right: str, *, strict: bool = False, reorder: bool = False) -> Match:
    """strict: javobning o‘zi so‘ralgan shakl (bo‘sh joyni to‘ldirish). reorder: boshqa to‘g‘ri so‘z tartibi ham o‘tadi."""
    first, second = lexicon.tokens(given), lexicon.tokens(right)
    if first == second or "".join(first) == "".join(second):
        return Match("correct", _spelling_note(given, right))
    if reorder and _same_words_other_order(first, second, right):
        return Match("correct", "Bu tartib ham to‘g‘ri.")
    if len(first) != len(second):
        return Match("wrong", _difference(first, second, given, right))
    changed = [(a, b) for a, b in zip(first, second) if a != b]
    if all(_slip(a, b, strict) for a, b in changed):
        shown = ", ".join(f"“{_as_written(right, b)}”" for _a, b in changed)
        if len(changed) <= max(1, len(second) // 2):
            return Match("minor", f"Yozilishiga qarang: {shown}.")
        return Match("wrong", f"Imlo xatosi ko‘p: {shown}.")
    return Match("wrong", _difference(first, second, given, right))


def closest(given: str, options: tuple[str, ...]) -> str:
    """Qabul qilinadigan javoblardan yozilganiga eng yaqini: izoh shu bilan solishtirib beriladi."""
    written = lexicon.tokens(given)

    def difference(option: str) -> tuple[int, int]:
        words = lexicon.tokens(option)
        return _distance(written, words), -len(set(written) & set(words))

    return min(options, key=difference)


def polish(given: str, right: str) -> str:
    """Namunadagi so‘zlar o‘sha yerdagidek (bosh harf, ä, ß) yoziladi, oxiriga tinish belgisi qo‘yiladi: AI mayda narsaga chalg‘imasin."""
    shapes = {}
    for word in re.findall(r"[^\W_]+(?:['’‘-][^\W_]+)*", right):
        shapes.setdefault("".join(lexicon.tokens(word)), word)
    text = re.sub(r"[^\W_]+(?:['’‘-][^\W_]+)*", lambda match: _shape(match.group(), shapes), given.strip())
    text = text[:1].upper() + text[1:]
    return text if re.search(r"[.!?]$", text) else text + (right.strip()[-1:] if right.strip()[-1:] in ".!?" else ".")


def _shape(word: str, shapes: dict[str, str]) -> str:
    return shapes.get("".join(lexicon.tokens(word)), word)


# --- imlo xatosimi yoki boshqa so‘z -------------------------------------------------------
def _slip(given: str, right: str, strict: bool) -> bool:
    """So‘z tanib olinadi va u boshqa nemischa shakl emas."""
    if given == right:
        return True
    real = given in lexicon.real_forms()
    if _bare(given) == _bare(right):  # schon / schön: nuqta qo‘yilmagan
        return not (strict and real)
    if real or right.isdigit() or given.isdigit():
        return False
    if given.replace("ss", "s") == right.replace("ss", "s"):  # gros / groß
        return True
    if {given, right} == {"ei", "ie"}:  # savol aynan shu ikki tovushni ajratish haqida
        return False
    if len(right) <= 3:
        return sorted(given) == sorted(right)
    start = next((i for i, (a, b) in enumerate(zip(given, right)) if a != b), min(len(given), len(right)))
    ends = ENDINGS.get(given[start:]), ENDINGS.get(right[start:])
    if right in lexicon.inflected() and None not in ends and ends[0] != ends[1]:
        return False
    if strict and right not in lexicon.real_forms():
        return False
    return _distance(given, right) <= (1 if len(right) < 6 else 2 if len(right) < 10 else 3)


def _bare(token: str) -> str:
    """fuer, für va fur bir xil ko‘rinadi."""
    return re.sub(r"([aou])e", r"\1", token)


def _distance(a, b) -> int:
    """Necha harf (yoki ro‘yxat bo‘lsa, so‘z) farq qiladi. Yonma-yon ikkitasining o‘rni almashgani bitta xato."""
    before, previous = [], list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            cost = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb))
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                cost = min(cost, before[j - 2] + 1)
            current.append(cost)
        before, previous = previous, current
    return previous[-1]


# --- so‘z tartibi ----------------------------------------------------------------------------
def _same_words_other_order(first: list[str], second: list[str], right: str) -> bool:
    """Darak gapda bir bo‘lak oldinga chiqadi va ega fe’ldan keyinga o‘tadi: Ich lerne heute Deutsch = Heute lerne ich Deutsch."""
    if sorted(first) != sorted(second) or right.strip().endswith(("?", "!")) or len(set(second)) != len(second):
        return False
    return _fronted(second, first) or _fronted(first, second)


def _fronted(plain: list[str], moved: list[str]) -> bool:
    """plain: ega + fe’l + qolgani. moved: bo‘lak + fe’l + ega + qolgani."""
    for place in range(1, min(4, len(plain))):
        subject, verb, rest = plain[:place], plain[place], plain[place + 1:]
        if verb not in lexicon.finite_forms() or verb not in moved:
            continue
        where = moved.index(verb)
        front, tail = moved[:where], moved[where + 1:]
        starts = [i for i in range(len(rest) - len(front) + 1) if rest[i:i + len(front)] == front] if front else []
        if any(tail == subject + rest[:i] + rest[i + len(front):] for i in starts):
            return True
    return False


# --- izohlar ------------------------------------------------------------------------------------
def _spelling_note(given: str, right: str) -> str:
    """To‘g‘ri javobga qisqa eslatma. Tinish belgisi haqida gapirilmaydi: namunada ko‘rinib turibdi."""
    written, words = re.findall(r"[^\W\d_]+", given), re.findall(r"[^\W\d_]+", right)
    lowered = {word.lower() for word in written}
    marked = [word for word in words if re.search("[äöüß]", word.lower()) and word.lower() not in lowered and lexicon.fold(word) in lowered]
    if marked:
        return f"Nemischa harf bilan: {marked[0]}."
    nouns = [word for word in words if word in lexicon.nouns() and word not in written and word.lower() in written]
    return f"Ot bosh harf bilan yoziladi: {nouns[0]}." if nouns else ""


def _as_written(text: str, token: str) -> str:
    """Solishtirishdagi “schluessel” o‘rniga matndagi “Schlüssel”."""
    for word in re.findall(r"[^\W_]+(?:['’‘-][^\W_]+)*", text):
        if token in lexicon.tokens(word):
            return word
    return token


def _difference(first: list[str], second: list[str], given: str, right: str) -> str:
    """Birinchi muhim farqni aytadi."""
    if len(second) < 2:
        return ""
    if sorted(first) == sorted(second):
        return "So‘zlar to‘g‘ri, tartibi boshqacha bo‘lishi kerak."
    for position, token in enumerate(second):
        written = first[position] if position < len(first) else ""
        if written == token or written and _slip(written, token, False):
            continue
        if token not in first and first[position:position + 1] == second[position + 1:position + 2]:
            return f"“{_as_written(right, token)}” tushib qolgan."
        if written and written not in second and first[position + 1:position + 2] == [token]:
            return f"“{_as_written(given, written)}” ortiqcha."
        if not written:
            return f"“{_as_written(right, token)}” tushib qolgan."
        return f"“{_as_written(given, written)}” o‘rnida “{_as_written(right, token)}” bo‘lishi kerak."
    return f"“{_as_written(given, first[-1])}” ortiqcha."
