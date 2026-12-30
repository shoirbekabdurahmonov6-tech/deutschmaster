"""Savol (Item) va matnli o‘quv fayllarining umumiy qatorlari.

Kurs darslari, eshitish e’lonlari va imtihon variantlari bir xil yoziladi:
    Anna (f): Hallo!                                  so‘zlovchi, ovoz jinsi (f yoki m) va gap
    ? Wer spricht? = *Anna / Paul / Lena  # izoh      test savoli, yulduzcha to‘g‘ri javobda
    ? Anna ist krank. = +  # izoh                     to‘g‘ri (+) yoki noto‘g‘ri (-)
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

GAP = "___"
# Mashq turi -> ro‘yxatdagi nomi. Tekshirish qoidalari exercises.py da, ko‘rinishi ui/exercise_view.py da.
KINDS = {
    "choice": "Test",
    "fill": "Bo‘sh joyni to‘ldirish",
    "order": "Gapni yig‘ish",
    "match": "Juftini topish",
    "translate": "Tarjima",
    "fix": "Xatoni tuzatish",
    "truefalse": "To‘g‘ri yoki noto‘g‘ri",
    "dictation": "Diktant",
    "sort": "Guruhlash",
    "reply": "Suhbatni davom ettirish",
}
TRUE_FALSE = ("To‘g‘ri", "Noto‘g‘ri")


@dataclass(frozen=True)
class Item:
    """Bitta savol. answers: qabul qilinadigan javoblar (birinchisi asosiysi). options: tugmalar uchun variantlar."""
    kind: str
    prompt: str
    answers: tuple[str, ...]
    options: tuple[str, ...] = ()
    note: str = ""
    hint: str = ""
    level: str = ""
    lesson: int = 0
    title: str = ""  # mashq ko‘rsatmasi
    say: tuple[dict, ...] = ()  # savol bilan birga eshittiriladigan gaplar: {"speaker", "gender", "text"}
    word: str = ""  # savol bitta so‘z haqida bo‘lsa, uning lug‘atdagi yozuvi (xato bo‘lsa, Xatolar bankiga tushadi)
    exact: bool = False  # har bir harf muhim (harflab aytilgan ism)
    text: str = ""  # savoldan oldin o‘qiladigan matn, **qalin** joyi bo‘lishi mumkin

    @property
    def key(self) -> str:
        """Fayldagi o‘rni yoki mashq turi o‘zgarsa ham saqlanadigan belgi (xatolarni takrorlash uchun)."""
        return hashlib.sha1(f"{self.prompt}|{self.answers[0]}".encode("utf-8")).hexdigest()[:16]

    @property
    def sound(self) -> tuple[dict, ...]:
        """Savol ko‘rinishi bilan eshittiriladigan gaplar. Diktantda javobning o‘zi, suhbatda esa berilgan savol."""
        if self.say or self.kind not in ("dictation", "reply"):
            return self.say
        return (spoken_line(self.answers[0] if self.kind == "dictation" else self.prompt),)


@dataclass(frozen=True)
class Step:
    """Bosqichli darsning bitta bosqichi (ui/steps_view.py). group: chapdagi ro‘yxatda ustida turadigan nom. need: keyingisi ochilishi uchun ball."""
    id: str
    title: str
    icon: str
    group: str = ""
    need: int = 0

    @property
    def name(self) -> str:
        """Qisqa nomi: “Grammatika: Präsens” -> “Grammatika”."""
        return self.title.partition(":")[0]


def radio(item: Item) -> dict:
    """Hammasi birdaniga ko‘rinadigan testlar uchun (ui/question_list.py): variantlar fayldagi tartibda."""
    return {"question": item.prompt, "options": list(item.options), "correct": item.options.index(item.answers[0]), "why": item.note}


def spoken_line(text: str, gender: str = "female", speaker: str = "") -> dict:
    return {"speaker": speaker, "gender": gender, "text": text}


# --- matn belgilari -----------------------------------------------------------------
MARKS = re.compile(r"(\*\*.+?\*\*|__.+?__)")


def segments(text: str) -> list[tuple[str, str]]:
    """“zwan**zig**” -> [("zwan", ""), ("zig", "bold")]. Uslublar: bold (**), accent (__)."""
    parts = []
    for piece in filter(None, MARKS.split(text)):
        if piece.startswith("**") and piece.endswith("**") and len(piece) > 4:
            parts.append((piece[2:-2], "bold"))
        elif piece.startswith("__") and piece.endswith("__") and len(piece) > 4:
            parts.append((piece[2:-2], "accent"))
        else:
            parts.append((piece, ""))
    return parts


def plain_text(text: str) -> str:
    return "".join(piece for piece, _style in segments(text))


# --- qatorlarni o‘qish ----------------------------------------------------------------
SPEECH = re.compile(r"([^():]+) \(([fm])\): (.+)")


def read_speech(line: str) -> dict:
    match = SPEECH.fullmatch(line)
    if not match:
        raise ValueError("dialog qatori “Anna (f): gap” ko‘rinishida bo‘lsin")
    return spoken_line(match.group(3), "female" if match.group(2) == "f" else "male", match.group(1))


def read_question(line: str, **base) -> Item:
    """“? savol = javob # izoh”. Javobda “ / ” bo‘lsa test, “+” yoki “-” bo‘lsa to‘g‘ri/noto‘g‘ri savoli."""
    body, _, note = line.removeprefix("? ").partition(" # ")
    prompt, _, answer = (part.strip() for part in body.rpartition(" = "))
    if not prompt or not answer:
        raise ValueError("savol “? savol = javob” ko‘rinishida bo‘lsin")
    base = {"note": note.strip(), **base}
    if answer in ("+", "-"):
        return Item("truefalse", prompt, (TRUE_FALSE[answer == "-"],), TRUE_FALSE, **base)
    return with_options("choice", prompt, answer, **base)


def with_options(kind: str, prompt: str, answer: str, **base) -> Item:
    parts = [part.strip() for part in answer.split(" / ")]
    right = [part[1:].strip() for part in parts if part.startswith("*")]
    options = tuple(part.lstrip("*").strip() for part in parts)
    if len(right) != 1 or len(options) < 2 or len(set(options)) != len(options):
        raise ValueError("bitta to‘g‘ri javob (*) va kamida bitta boshqa variant bo‘lsin")
    return Item(kind, prompt, (right[0],), options, **base)
