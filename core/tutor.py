"""Ustoz javobining tuzilishi: har bir gap ikki tilda, bitta aniq savol va so‘ralganda yordam. AI so‘rovi ai_engine.py da.

AI javobi juftliklardan iborat: {"text": nemischa gap, "meaning": o‘zbekcha ma’nosi}. Ular shu yerda tekshirilib, ko‘rsatiladigan bo‘laklarga
(parts) va ovozga (segments) aylanadi. Shuning uchun suhbat qancha cho‘zilsa ham bitta tilga o‘tib ketmaydi.

    parts     [{"kind": LINE | EXPLAIN | QUESTION, "text", "meaning"}]   ekrandagi xabar
    example   {"text", "meaning"} yoki None                              savolning namuna javobi, yordam so‘ralganda ko‘rsatiladi
"""
from __future__ import annotations

import re

from core import config, lexicon

LINE, EXPLAIN, QUESTION = "line", "explain", "question"
FULL, STEP = "full", "step"  # tutors.json dagi “help”: darhol to‘liq namuna yoki avval ishora, yana so‘ralsa to‘liq namuna
SENTENCE = re.compile(r"(?<=[.!?…])\s+")
# O‘quvchi javob bermayapti, yordam so‘rayapti. Kiritilgan matn apostrofsiz va kichik harfda solishtiriladi.
HELP = re.compile(
    r"bilmay|bilmadi|bilmiman|bilolma|tushunma|eslolma|esimda yoq|esimdan chiq|yordam|namuna|qiynal|aytolma|tuzolma|"
    r"misol (kel|ber|ayt|tuz)|qanday (ayt|javob|dey|tuz)|nima dey(man|ish|ay)|(ayt|tuz|yoz|korsat|orgat)i?b (ber|yubor|tur)|javobini (ayt|ber)|"
    r"^(ozingiz|ozing) (ayt|tuz)|не знаю|не понима|помоги|подскажи|пример|"
    r"^\W*(ich )?(wei(ss|ß)|verstehe) (es |das |ich )?nicht\W*$|keine ahnung|^\W*hilfe\W*$|(helfen sie|hilf|kannst du|können sie) mir\W*(bitte|helfen)?\W*$|"
    r"(ein )?beispiel,? bitte|i don ?t know|help me|^[\W_]+$")


def asks_for_help(text: str) -> bool:
    """“Bilmayman”, “namuna tuzib bering”, “ich weiß nicht” yoki faqat “?”."""
    return bool(HELP.search(re.sub(r"['’‘`´ʻʼ]", "", text.lower()).strip()))


def help_wanted(history: list[dict], tutor_id: str) -> str:
    """Oxirgi xabarda yordam so‘ralgan bo‘lsa, hozir qanchasi beriladi: STEP yoki FULL. So‘ralmagan bo‘lsa, bo‘sh."""
    asked = [asks_for_help(message["text"]) and not message.get("starter") for message in history if message["role"] == "user"]
    if not asked or not asked[-1]:
        return ""
    return STEP if config.tutor(tutor_id)["help"] == STEP and asked[-2:-1] != [True] else FULL


def hint(example: dict) -> dict:
    """Namunaning boshi va ma’nosi: “Ich fahre mit …” / “Ishga avtobusda boraman.”"""
    words = example["text"].split()
    shown = words[:min(3, max(2 if len(words) > 2 else 1, len(words) // 2))]
    return {"text": f"{' '.join(shown).rstrip('.,!?')} …", "meaning": example["meaning"]}


def last_example(history: list[dict]) -> dict | None:
    """Ustozning oxirgi savoliga namuna javob."""
    replies = [message for message in history if message["role"] == "assistant"]
    return replies[-1].get("example") if replies else None


# --- AI javobini tartibga solish ---------------------------------------------------------
def pair(raw: dict | None, clean, target_lang: str) -> dict:
    """{"text", "meaning"}: ikkalasi ham bir tilda kelgan bo‘lsa, ma’no bo‘sh qoladi. O‘rni almashib qolgan bo‘lsa, joyiga qo‘yiladi."""
    text, meaning = (clean(str((raw or {}).get(key) or "")) for key in ("text", "meaning"))
    if target_lang == "de" and meaning and _german(meaning) > _german(text):
        text, meaning = meaning, text
    return {"text": text or meaning, "meaning": meaning if text and meaning.lower() != text.lower() else ""}


def _german(text: str) -> float:
    """So‘zlarning qancha qismi nemischa ekani."""
    tokens = lexicon.tokens(text)
    return sum(token in lexicon.real_forms() for token in tokens) / len(tokens) if tokens else 0


def one_question(found: dict) -> dict:
    """Ketma-ket ikki savoldan birinchisi qoladi: o‘quvchi qaysi biriga javob berishni o‘ylab o‘tirmasin."""
    text, meaning = SENTENCE.split(found["text"]), SENTENCE.split(found["meaning"])
    asked = [place for place, sentence in enumerate(text) if sentence.endswith("?")]
    if len(asked) < 2 or len(text) != len(meaning):
        return found
    return {"text": " ".join(text[:asked[0] + 1]), "meaning": " ".join(meaning[:asked[0] + 1])}


def helped_lines(lines: list[dict], example: dict | None, wanted: str) -> list[dict]:
    """Yordam so‘ralgan javobda doim foydali narsa bo‘ladi: AI bermagan bo‘lsa, savolning tayyor namunasi (yoki uning boshi) qo‘yiladi."""
    if not wanted or not example:
        return lines
    whole = lexicon.tokens(example["text"])
    if wanted == STEP:
        rest = [line for line in lines if lexicon.tokens(line["text"]) != whole]
        return rest if len(rest) == len(lines) and any("…" in line["text"] for line in rest) else [hint(example), *rest]
    return lines if any(len(lexicon.tokens(line["text"])) > 2 and "…" not in line["text"] for line in lines) else [example, *lines]


def segments(parts: list[dict], target_lang: str, meaning_lang: str, explain_lang: str) -> list[dict]:
    """Ovoz uchun bo‘laklar: har gap avval nemischa, keyin ma’nosi. Yonma-yon turgan bir tildagilari birlashadi."""
    found: list[dict] = []
    for part in parts:
        spoken = [(explain_lang, part["text"])] if part["kind"] == EXPLAIN else [(target_lang, part["text"]), (meaning_lang, part["meaning"])]
        for lang, text in spoken:
            if text and found and found[-1]["lang"] == lang:
                found[-1]["text"] += f" {text}"
            elif text:
                found.append({"lang": lang, "text": text})
    return found


def as_text(parts: list[dict]) -> str:
    """Suhbat tarixidagi ko‘rinishi: AI o‘zining oldingi javoblarini ham ikki tilda ko‘radi."""
    return "\n".join(f"{part['text']} ({part['meaning']})" if part["meaning"] else part["text"] for part in parts)
