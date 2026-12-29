"""Nemischa so‘z shakllari: yozilgan so‘z haqiqiy shaklmi, gapda lug‘atdagi qaysi so‘zlar bor, shu dargacha nimalar o‘rgatilgan.

Shakllar lug‘atdagi yozuvdan yasaladi (gehen -> gehe, gehst, geht, geh...), qolganlari kurs matnlaridan olinadi.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from core import content, course, german, importer, srs
from core.items import plain_text

IRREGULAR = {
    "sein": "bin bist ist sind seid sei seien war warst waren wart gewesen",
    "haben": "habe hast hat haben habt hab hatte hattest hatten hattet gehabt",
    "werden": "werde wirst wird werden werdet wurde wurden geworden",
    "wissen": "weiß weißt wissen wisst gewusst",
    "können": "kann kannst können könnt konnte konnten",
    "müssen": "muss musst müssen müsst musste mussten",
    "wollen": "will willst wollen wollt wollte wollten",
    "dürfen": "darf darfst dürfen dürft durfte durften",
    "sollen": "soll sollst sollen sollt sollte sollten",
    "mögen": "mag magst mögen mögt möchte möchtest möchten möchtet",
}
DETERMINERS = ("der die das den dem des ein eine einen einem einer eines kein keine keinen keinem keiner dieser diese dieses diesen diesem "
               "jeder jede jedes jeden jedem welcher welche welches welchen welchem "
               + " ".join(stem + ending for stem in ("mein", "dein", "sein", "ihr", "unser", "euer", "eur") for ending in ("", "e", "en", "em", "er", "es")))
SMALL_WORDS = ("ich du er sie es wir ihr mich dich ihn uns euch mir dir ihm ihnen sich man wer wen wem was wo wohin woher wann warum wie viel viele "
               "wieviel und oder aber denn sondern weil dass wenn ob als nicht nichts nie niemand jemand etwas alles alle ja nein doch sehr auch nur schon "
               "noch immer oft manchmal wieder heute morgen gestern jetzt hier da dort dann so zu in im ins an am auf aus bei beim mit nach von vom zum zur "
               "für ohne durch gegen um bis über unter vor hinter neben zwischen seit bitte danke gern gerne herr frau uhr euro")
ADJECTIVE_ENDINGS = ("e", "er", "es", "en", "em")
SHORT = {"gehts": "geht es", "gibts": "gibt es", "ists": "ist es", "wars": "war es"}  # og‘zaki qisqartmalar


def fold(text: str) -> str:
    """Solishtirish uchun bir xil ko‘rinish: kichik harf, ä -> ae, ß -> ss."""
    return srs.fold_umlauts(unicodedata.normalize("NFKC", text or "")).lower()


def tokens(text: str) -> list[str]:
    """Gapdagi so‘zlar, tinish belgilarisiz: “Wie geht’s, Anna?” -> [wie, geht, es, anna]. Raqam so‘zga aylanadi: 7 -> sieben."""
    text = re.sub(r"['’‘`´ʻʼ′]", "", fold(text))
    text = re.sub(r"(?<=\w)[-‐‑](?=\w)", "", text)
    found = []
    for token in re.findall(r"[^\W_]+", text):
        if token.isdigit() and len(token) < 5:
            token = fold(german.number(int(token)))
        found += SHORT.get(token, token).split()
    return found


# --- shakllar ------------------------------------------------------------------------
def present(infinitive: str, third: str = "") -> list[str]:
    """Hozirgi zamon va buyruq shakllari (prefikssiz fe’l uchun): fahren, fährt -> fahre, fährst, fährt, fahren, fahrt, fahr."""
    if infinitive in IRREGULAR:
        return IRREGULAR[infinitive].split()
    stem = infinitive[:-2] if infinitive.endswith("en") else infinitive[:-1]
    hard = stem.endswith(("t", "d"))
    third = third or stem + ("et" if hard else "t")
    strong = third if hard and not third.endswith("et") else third[:-1]  # hält -> hältst, spricht -> sprichst
    second = strong + ("t" if strong.endswith(("s", "ß", "z", "x")) else "st")
    return [stem + "e", second, third, infinitive, stem + ("et" if hard else "t"), stem, strong]


def patterns(word: dict, perfect: bool = True) -> list[tuple[str, ...]]:
    """So‘zning gapdagi ko‘rinishlari. Ajraladigan fe’lda ikki bo‘lak: aufstehen -> (steht, auf). perfect: sifatdosh ham kirsinmi (gegangen)."""
    lemma = word["lemma"]
    if word["pos"] == "n":
        plural = word["plural"] if word["plural"] != srs.NO_PLURAL else ""
        forms = [lemma, plural, f"{plural}n" if plural and not plural.endswith(("n", "s")) else ""]
        forms += [f"{lemma}s", f"{lemma}es"] if word["article"] != "die" else []
        return [tuple(tokens(form)) for form in forms if form]
    if word["pos"] == "v":
        return _verb_patterns(lemma, word.get("forms", ""), perfect)
    if word["pos"] == "a":
        return [(token,) for token in adjective(lemma)]
    return [tuple(tokens(lemma))]


def _verb_patterns(lemma: str, forms: str, perfect: bool) -> list[tuple[str, ...]]:
    verb = re.sub(r"^sich\s+|\s+.*$", "", lemma)
    third, _, past = (part.strip() for part in forms.partition(","))
    third = re.sub(r"\bsich\b", "", third).split()
    prefix = third[-1] if len(third) > 1 and verb.startswith(third[-1]) else ""
    base = verb[len(prefix):]
    found = [(fold(form), *([fold(prefix)] if prefix else [])) for form in present(base, third[0] if third else "")]
    found.append((fold(verb),))
    if past and perfect:
        found.append((fold(past.split()[-1]),))
    return found


def adjective(lemma: str) -> list[str]:
    """Sifatning ot oldidagi shakllari: dunkel -> dunkel, dunkle, dunkler..."""
    base = fold(lemma)
    short = base[:-2] + base[-1] if base.endswith(("el", "er")) and len(base) > 4 else base
    return [base, *((short if short != base else base) + ending for ending in ADJECTIVE_ENDINGS), *(base + ending for ending in ADJECTIVE_ENDINGS)]


@lru_cache(maxsize=None)
def all_words() -> tuple[dict, ...]:
    lessons = [word for level in content.LEVELS for lesson in course.lessons(level) for word in lesson.words]
    return (*lessons, *importer.seed_words())


@lru_cache(maxsize=None)
def inflected() -> frozenset[str]:
    """Oxiri o‘zgarib turadigan so‘zlar: ularda oxirgi harf farqi imlo emas, grammatika xatosi."""
    found = {fold(form) for verb in IRREGULAR.values() for form in verb.split()} | set(tokens(DETERMINERS))
    for word in all_words():
        if word["pos"] in ("v", "a"):
            found.update(token for pattern in patterns(word) for token in pattern[:1])
    return frozenset(found)


@lru_cache(maxsize=None)
def nouns() -> frozenset[str]:
    return frozenset(form for word in all_words() if word["pos"] == "n" for form in (word["lemma"], word["plural"]))


@lru_cache(maxsize=None)
def finite_forms() -> frozenset[str]:
    """Kesim bo‘la oladigan shakllar: gapda ikkinchi o‘rinda turadigan so‘zni topish uchun."""
    found = {fold(form) for verb in IRREGULAR.values() for form in verb.split()}
    for word in all_words():
        if word["pos"] == "v":
            found.update(pattern[0] for pattern in patterns(word, perfect=False))
    return frozenset(found - set(tokens(DETERMINERS)))


@lru_cache(maxsize=None)
def real_forms() -> frozenset[str]:
    """Ilovadagi matnlarda uchraydigan barcha haqiqiy nemischa shakllar."""
    found = set(inflected()) | set(tokens(SMALL_WORDS))
    for word in all_words():
        found.update(token for pattern in patterns(word) for token in pattern)
        found.update(tokens(word.get("example_de", "")))
    return frozenset(found)


# --- gapdagi so‘zlar --------------------------------------------------------------------
def words_in(sentence: str, words: list[dict]) -> list[dict]:
    """Gapda ishlatilgan lug‘at so‘zlari, gapdagi tartibda. Bir joyga ikki so‘z mos kelsa, uzunroq ibora ustun turadi."""
    line = tokens(sentence)
    raw = re.findall(r"[^\W\d_]+", sentence)
    found = []
    for word in words:
        for pattern in patterns(word):
            places = _places(pattern, line, whole=word["pos"] != "v")
            if places is None:
                continue
            if len(raw) == len(line) and places[0] > 0 and raw[places[0]][:1].isupper() != word["lemma"][:1].isupper():
                continue  # der Morgen va morgen
            found.append((places, word))
            break
    taken: set[int] = set()
    chosen = []
    for places, word in sorted(found, key=lambda pair: (-len(pair[0]), pair[1].get("lesson") or 99)):
        if not taken & set(places):
            taken.update(places)
            chosen.append((places[0], word))
    return [word for _place, word in sorted(chosen, key=lambda pair: pair[0])]


def _places(pattern: tuple[str, ...], line: list[str], whole: bool) -> tuple[int, ...] | None:
    """whole: ibora ketma-ket turishi kerak. Aks holda (ajraladigan fe’l) ikkinchi bo‘lak keyinroq kelsa ham bo‘ladi."""
    for start, token in enumerate(line):
        if token != pattern[0]:
            continue
        if len(pattern) == 1:
            return (start,)
        if whole:
            if tuple(line[start:start + len(pattern)]) == pattern:
                return tuple(range(start, start + len(pattern)))
        elif pattern[1] in line[start + 1:]:
            return start, line.index(pattern[1], start + 1)
    return None


# --- o‘rgatilgan so‘zlar --------------------------------------------------------------------
@lru_cache(maxsize=256)
def taught(level: str, lesson: int) -> frozenset[str]:
    """Shu dargacha kursda ko‘rsatilgan so‘z va shakllar: lug‘at, grammatika matni va misollar. Oldingi darajalar to‘liq kiradi."""
    found: set[str] = set()
    lessons = list(_until(level, lesson))
    perfect = any("Perfekt" in one.grammar for one in lessons)
    for one in lessons:
        for word in one.words:
            found.update(token for pattern in patterns(word, perfect) for token in pattern)
            found.update(tokens(word["example_de"]))
        for _kind, *parts in one.blocks:
            found.update(token for part in _texts(parts) for token in tokens(plain_text(part)))
    endings = [ending for ending in ("e", *ADJECTIVE_ENDINGS) if "mein" + ending in found]  # mein shakli o‘tilgan bo‘lsa, dein, sein... ham shunday
    found.update(stem + ending for stem in ("dein", "sein", "ihr", "unser") if stem in found for ending in endings)
    return frozenset(found)


def _until(level: str, lesson: int):
    for name in content.LEVELS:
        for one in course.lessons(name):
            if name != level or one.number <= lesson:
                yield one
        if name == level:
            return


def _texts(part) -> list[str]:
    return [part] if isinstance(part, str) else [text for item in part for text in _texts(item)]


def unknown(sentence: str, level: str, lesson: int) -> list[str]:
    """Gapdagi hali o‘rgatilmagan so‘z va shakllar."""
    known = taught(level, lesson)
    return [token for token in dict.fromkeys(tokens(sentence)) if token not in known]
