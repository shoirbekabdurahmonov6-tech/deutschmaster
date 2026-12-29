"""Tashqaridan keladigan kontent: data_seed/ fayllari va foydalanuvchi joylagan so‘z ro‘yxati.

data_seed/vocab_*.tsv   level|topic|pos|article|lemma|ko‘plik yoki shakllar|uz|misol_de|misol_uz
data_seed/videos.tsv    level|topic|url|nomi
“#” bilan boshlangan qatorlar izoh. Xato qator ilovani to‘xtatmaydi, data/xatolar.log ga yoziladi.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from core import config, content, srs, video_info

log = logging.getLogger(__name__)
NOUN = re.compile(r"(der|die|das)\s+(.+)", re.IGNORECASE)
SEPARATORS = (r"\t", r"\|", r"=", r"\s[–—-]\s")  # Excel’dan nusxa, “|”, “=”, “ - ”


@dataclass
class WordList:
    words: list[dict] = field(default_factory=list)
    bad_lines: list[str] = field(default_factory=list)
    first_error: str = ""


# --- data_seed/ ------------------------------------------------------------------
def _seed_lines(pattern: str) -> list[str]:
    lines: list[str] = []
    for path in sorted(config.SEED_DIR.glob(pattern)):
        lines.extend(line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def _place(level: str, topic: str) -> None:
    if level not in content.LEVELS or topic not in content.TOPICS:
        raise ValueError(f"daraja yoki mavzu noma’lum: {level}|{topic}")


def seed_words(lines: list[str] | None = None) -> list[dict]:
    words = []
    for line in _seed_lines("vocab_*.tsv") if lines is None else lines:
        try:
            level, topic, pos, article, lemma, extra, uz, example_de, example_uz = (part.strip() for part in line.split("|"))
            _place(level, topic)
            plural, forms = (extra, "") if pos == "n" else ("", extra)
            word = {"level": level, "topic": topic, "pos": pos, "article": article, "lemma": lemma, "plural": plural, "forms": forms,
                    "uz": uz, "example_de": example_de, "example_uz": example_uz}
            words.append({**check_word(word), "lesson": 0})
        except ValueError as error:
            log.warning("Lug‘at faylida xato qator (%s): %s", error, line)
    return words


def seed_videos(lines: list[str] | None = None) -> list[dict]:
    videos = []
    for line in _seed_lines("videos.tsv") if lines is None else lines:
        try:
            level, topic, url, title = (part.strip() for part in line.split("|", 3))
            _place(level, topic)
            videos.append({"level": level, "topic": topic, "url": video_info.normalize_url(url), "title": title or "Nomsiz video"})
        except ValueError as error:
            log.warning("Video faylida xato qator (%s): %s", error, line)
    return videos


# --- so‘z qoidalari ----------------------------------------------------------------
def check_word(word: dict) -> dict:
    """Otga artikl va ko‘plik shart. Kamchilik bo‘lsa ValueError, matni foydalanuvchiga ko‘rsatiladi."""
    word = {key: value.strip() for key, value in word.items()}
    if not word["lemma"] or not word["uz"]:
        raise ValueError("Nemischa so‘z va o‘zbekcha tarjima kerak.")
    if word["pos"] not in content.POS:
        raise ValueError(f"So‘z turkumi noma’lum: {word['pos']}")
    if word["pos"] != "n":
        return {**word, "article": "", "plural": ""}
    article, plural = word["article"].lower(), word["plural"]
    if article not in srs.ARTICLES:
        raise ValueError("Ot uchun artikl shart: der, die yoki das.")
    if not plural:
        raise ValueError("Ot uchun ko‘plik shakli shart. Ko‘pligi bo‘lmasa “—” belgisini yozing.")
    return {**word, "article": article, "plural": srs.NO_PLURAL if plural in ("-", "–") else plural}


# --- joylangan ro‘yxat ----------------------------------------------------------------
def parse_word_list(text: str, level: str, topic: str) -> WordList:
    """Har qatorda bitta so‘z: “der Tisch, die Tische = stol”. Misol gap uchinchi ustunda bo‘lishi mumkin."""
    result = WordList()
    for line in filter(None, (raw.strip() for raw in text.splitlines())):
        try:
            result.words.append(_parse_line(line, level, topic))
        except ValueError as error:
            result.bad_lines.append(line)
            result.first_error = result.first_error or str(error)
    return result


def _parse_line(line: str, level: str, topic: str) -> dict:
    parts = next((split for split in (re.split(pattern, line) for pattern in SEPARATORS) if len(split) > 1), [line])
    parts = [part.strip() for part in parts]
    german, rest = parts[0], parts[1:]
    word = {"level": level, "topic": topic, "pos": "x", "article": "", "lemma": german, "plural": "", "forms": "",
            "uz": "", "example_de": "", "example_uz": ""}
    noun = NOUN.fullmatch(german)
    if noun:
        lemma, _, plural = noun.group(2).partition(",")
        if not plural.strip() and len(rest) > 1:  # jadvalda ko‘plik alohida ustunda turadi
            plural, rest = rest[0], rest[1:]
        plural = re.sub(r"^die\s+", "", plural.strip(), flags=re.IGNORECASE)
        word.update(pos="n", article=noun.group(1), lemma=lemma, plural=plural)
    else:
        if german[:1].isupper() and " " not in german:
            raise ValueError(f"“{german}” ot bo‘lsa, artikl va ko‘plik bilan yozing: der Tisch, die Tische = stol")
        lemma, _, forms = german.partition(",") if "(" not in german else german.rstrip(")").partition("(")
        word.update(lemma=lemma, forms=forms, pos=guess_pos(lemma.strip()))
    word["uz"] = rest[0] if rest else ""
    word["example_de"] = rest[1] if len(rest) > 1 else ""
    word["example_uz"] = rest[2] if len(rest) > 2 else ""
    return check_word(word)


def guess_pos(lemma: str) -> str:
    """Yozilishiga qarab: fe’l (v), sifat (a) yoki ibora (x)."""
    words = lemma.split() or [""]
    if len(words) == 1 or words[0] == "sich":
        return "v" if words[-1].endswith(("en", "eln", "ern", "tun", "sein")) or words[0] == "sich" else "a"
    return "x"
