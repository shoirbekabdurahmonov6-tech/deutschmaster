"""Nemischa sonlar, narxlar, vaqt va harflab aytish: ovoz chiqarish va izoh uchun matn. Matnni gaplarga bo‘lish ham shu yerda."""
from __future__ import annotations

import re

SMALL = ("null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf", "dreizehn", "vierzehn",
         "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn")
TENS = ("", "", "zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig")


def number(value: int) -> str:
    """24 -> vierundzwanzig. 0 dan 9999 gacha."""
    if value < 20:
        return SMALL[value]
    if value < 100:
        ones, tens = value % 10, TENS[value // 10]
        return tens if ones == 0 else f"{_one(ones)}und{tens}"
    if value < 1000:
        return f"{_one(value // 100)}hundert{number(value % 100) if value % 100 else ''}"
    return f"{_one(value // 1000)}tausend{number(value % 1000) if value % 1000 else ''}"


def year(value: int) -> str:
    """1880 -> achtzehnhundertachtzig. 1100 dan 1999 gacha yillar shunday aytiladi, 2025 esa oddiy son kabi."""
    return f"{number(value // 100)}hundert{number(value % 100) if value % 100 else ''}"


def _one(value: int) -> str:
    return "ein" if value == 1 else SMALL[value]


def digits(text: str) -> str:
    """“064” -> null, sechs, vier"""
    return ", ".join(SMALL[int(char)] for char in text if char.isdigit())


def price(cents: int) -> str:
    """350 -> drei Euro fünfzig"""
    euros, rest = divmod(cents, 100)
    if not euros:
        return f"{number(rest)} Cent"
    whole = f"{'ein' if euros == 1 else number(euros)} Euro"
    return f"{whole} {number(rest)}" if rest else whole


def clock(hour: int, minute: int, formal: bool = False) -> str:
    """8:30 -> halb neun, rasmiy usulda: acht Uhr dreißig"""
    if formal or minute % 5:
        return f"{'ein' if hour == 1 else number(hour)} Uhr{f' {number(minute)}' if minute else ''}"
    now, following = number((hour - 1) % 12 + 1), number(hour % 12 + 1)
    return {
        0: f"{'ein' if now == 'eins' else now} Uhr", 5: f"fünf nach {now}", 10: f"zehn nach {now}", 15: f"Viertel nach {now}",
        20: f"zwanzig nach {now}", 25: f"fünf vor halb {following}", 30: f"halb {following}", 35: f"fünf nach halb {following}",
        40: f"zwanzig vor {following}", 45: f"Viertel vor {following}", 50: f"zehn vor {following}", 55: f"fünf vor {following}",
    }[minute]


def spelled(word: str) -> str:
    """Anna -> A, N, N, A."""
    return ", ".join("Eszett" if char == "ß" else char.upper() for char in word if char.isalpha()) + "."


# --- matnni gaplarga bo‘lish --------------------------------------------------------------
SENTENCE_END = re.compile(r"[.!?…]+[“”\"»«’)\]]*\s+(?=[„“\"»«‚(\[–—-]*\s*[A-ZÄÖÜ0-9])")
SHORTENED = re.compile(r"(?:\b(?:Dr|Prof|Nr|St|Str|Hr|Fr|Mio|Mrd|Tel|Abb|S|bzw|usw|ca|vgl|evtl|inkl|max|min|z|B|d|h|u|a|o|Ä|v|Chr)|\b\d{1,2})\.\s+$")


def spans(text: str) -> list[tuple[int, int]]:
    """Matndagi gaplarning boshi va oxiri. “Dr. Klein” va “3. Mai” da bo‘linmaydi."""
    found, start = [], 0
    for match in SENTENCE_END.finditer(text):
        if not SHORTENED.search(text[start:match.end()]):
            found.append((start, start + len(text[start:match.end()].rstrip())))
            start = match.end()
    return [*found, (start, len(text.rstrip()))] if text[start:].strip() else found
