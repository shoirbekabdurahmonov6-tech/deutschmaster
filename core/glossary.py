"""Kitobda bosilgan so‘zning ma’nosi: internetsiz va AI siz.

Izlash tartibi: kitobning o‘z ro‘yxati, kichik so‘zlar (artikl, olmosh, predlog), kurs lug‘ati, qo‘shimcha lug‘at va boshqa tayyor kitoblar
ro‘yxatlari, sonlar, qo‘shma so‘z bo‘laklari. Hech qayerda topilmasa, AIEngine.explain_word so‘raladi.
So‘zning gapdagi ko‘rinishlari lug‘atdagi yozuvidan yasaladi: gehen -> ging, aufstehen -> steht … auf, schön -> schönsten.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache
from typing import Iterable, Iterator

from core import config, content, german, importer, lexicon, srs
from core.lexicon import fold

log = logging.getLogger(__name__)
WORD = re.compile(r"[^\W_]+(?:[-‐‑'’‘ʼ][^\W_]+)*")
BREAK = re.compile(r"[^\w\s'’‘ʼ‐‑-]|\s[–—-]\s")  # gap bo‘laklarini ajratadigan belgi: vergul, tire, qo‘shtirnoq
SMALL_WORDS, MORE_WORDS = "library/kichik_sozlar.md", "library/qoshimcha_lugat.md"
MAX_MEANINGS = 3
OWN_FORM, OTHER_FORM = 1.5, 4  # so‘zning boshqa shakli lug‘atdagi yozuvidan keyin turadi: führen (olib bormoq), fahren dan “führen” emas

PLURAL, DATIVE, GENITIVE = "ko‘plik", "ko‘plik, Dativ", "Genitiv: …ning"
PAST, WISH, PERFECT = "o‘tgan zamon (Präteritum)", "istak yoki faraz (Konjunktiv II)", "sifatdosh (Partizip II)"
DOING, WITH_ZU = "…ayotgan (Partizip I)", "zu bilan: …ish, …moq"
MORE, MOST = "qiyosiy daraja: …roq", "orttirma daraja: eng …"
RELATED = "o‘zakdosh ot"  # kichik harfli so‘z lug‘atda yo‘q, lekin undan yasalgan ot bor: beweisen -> der Beweis

ENDINGS = ("", "e", "er", "es", "en", "em")
REFLEXIVE = {"mich": "ich", "mir": "ich", "dich": "du", "dir": "du", "uns": "wir", "euch": "ihr", "sich": ""}  # olmosh -> egasi
CLOSERS = frozenset("und oder aber sondern als wie bis zu".split())  # ajralgan prefiksdan keyin vergulsiz kelishi mumkin
INSEPARABLE = ("be", "ge", "er", "ver", "zer", "ent", "emp", "miss", "über", "unter", "um", "durch", "wider", "wieder", "hinter", "voll")
LINKS = ("", "s", "es", "n", "en", "er", "e")  # qo‘shma so‘z bo‘laklarini ulaydigan harflar: Geburtstag-s-kuchen
# Ma’nosi shundoq ko‘rinib turadigan prefikslar: weg + laufen
CLEAR_PREFIXES = ("hinunter", "herunter", "zusammen", "entgegen", "hinein", "herein", "hinaus", "heraus", "hinauf", "herauf", "hinüber", "herüber",
                  "zurück", "vorbei", "wieder", "weiter", "herum", "weg", "mit")

# Kuchli fe’llarning o‘tgan zamoni. Boshqalarida u hozirgi zamondan chiqadi: macht -> machte.
STRONG = dict(pair.split(":") for pair in (
    "gehen:ging stehen:stand kommen:kam nehmen:nahm geben:gab sehen:sah essen:aß fressen:fraß messen:maß vergessen:vergaß lesen:las liegen:lag "
    "sitzen:saß bitten:bat sprechen:sprach brechen:brach stechen:stach treffen:traf werfen:warf helfen:half sterben:starb werben:warb "
    "verderben:verdarb bergen:barg gelten:galt treten:trat befehlen:befahl empfehlen:empfahl stehlen:stahl erschrecken:erschrak geschehen:geschah "
    "genesen:genas finden:fand binden:band winden:wand schwinden:schwand singen:sang klingen:klang springen:sprang dringen:drang ringen:rang "
    "schwingen:schwang zwingen:zwang gelingen:gelang trinken:trank sinken:sank stinken:stank beginnen:begann gewinnen:gewann spinnen:spann "
    "sinnen:sann rinnen:rann schwimmen:schwamm schlafen:schlief laufen:lief halten:hielt fallen:fiel fangen:fing hängen:hing hangen:hing "
    "lassen:ließ raten:riet braten:briet blasen:blies rufen:rief heißen:hieß stoßen:stieß laden:lud graben:grub fahren:fuhr tragen:trug "
    "schlagen:schlug waschen:wusch wachsen:wuchs schaffen:schuf backen:backte bleiben:blieb schreiben:schrieb treiben:trieb reiben:rieb steigen:stieg "
    "schweigen:schwieg scheinen:schien leihen:lieh zeihen:zieh schreien:schrie meiden:mied scheiden:schied weisen:wies preisen:pries "
    "schneiden:schnitt leiden:litt streiten:stritt reiten:ritt schreiten:schritt gleiten:glitt greifen:griff pfeifen:pfiff beißen:biss "
    "reißen:riss schmeißen:schmiss streichen:strich gleichen:glich weichen:wich schleichen:schlich bieten:bot fliegen:flog biegen:bog wiegen:wog "
    "lügen:log trügen:trog ziehen:zog fliehen:floh fließen:floss gießen:goss schießen:schoss schließen:schloss genießen:genoss kriechen:kroch "
    "riechen:roch frieren:fror verlieren:verlor heben:hob schieben:schob schmelzen:schmolz schwören:schwor löschen:losch flechten:flocht "
    "kneifen:kniff tun:tat werden:wurde sein:war").split())
MIXED = dict(pair.split(":") for pair in (
    "haben:hatte wissen:wusste können:konnte müssen:musste dürfen:durfte mögen:mochte wollen:wollte sollen:sollte kennen:kannte nennen:nannte "
    "rennen:rannte brennen:brannte denken:dachte bringen:brachte senden:sandte wenden:wandte").split())
COMPARED = dict(pair.split(":") for pair in (
    "alt:älter jung:jünger groß:größer kurz:kürzer lang:länger warm:wärmer kalt:kälter stark:stärker schwach:schwächer arm:ärmer hart:härter "
    "scharf:schärfer klug:klüger dumm:dümmer krank:kränker gesund:gesünder nah:näher hoch:höher gut:besser viel:mehr gern:lieber oft:öfter "
    "schwarz:schwärzer schmal:schmäler").split())
SUPERLATIVES = {"groß": "größt", "nah": "nächst", "hoch": "höchst", "gut": "best", "viel": "meist", "gern": "liebst"}
EXTRA = {"sein": "wär wärst wärt", "werden": "worden"}
ORDINALS = {1: "erst", 3: "dritt", 7: "siebt", 8: "acht"}
DECLINED = re.compile(r"(lich|ig|isch|selten|bestimmt)$")  # sifat bo‘lib ham keladigan ravishlar: selten -> ein seltener Vogel


# --- natija ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Meaning:
    """word: lug‘atdagi yozuv (lemma, pos, article, plural, forms, uz). parts: qo‘shma so‘zning bo‘laklari, oxirgisi asosiysi."""
    word: dict
    note: str = ""
    parts: tuple[dict, ...] = ()

    @property
    def is_word(self) -> bool:
        """Kartochkaga qo‘shsa bo‘ladigan so‘zmi. Son va qo‘shma so‘z bo‘laklari emas."""
        return bool(self.word.get("pos")) and not self.parts


@dataclass(frozen=True)
class Form:
    """So‘zning gapdagi bitta ko‘rinishi.

    kind: solid — bo‘laklari yonma-yon, verb — ajraladigan fe’l (steht … auf), frame — ikki qismli bog‘lovchi (je … desto),
    phrase — fe’lli ibora (Rolle … spielt): undan bitta so‘z bosilsa ham topiladi.
    rank: 0 — lug‘atdagi yozuvi, 1 — oddiy shakli, 2 — o‘tgan zamon va daraja, 3 — kam uchraydigan.
    """
    word: dict
    tokens: tuple[str, ...]
    rank: int = 1
    note: str = ""
    kind: str = "solid"
    verbs: frozenset[str] = frozenset()  # phrase uchun: fe’lning hamma shakli


# --- matnni bo‘laklash --------------------------------------------------------------------
class Line:
    """Bitta gap: so‘zlari, har biri qaysi bo‘lakda (vergulgacha) turgani va qaysilari gap boshida ekani."""

    def __init__(self, text: str) -> None:
        self.raw, self.tokens, self.clause, self.first = [], [], [], set()
        end = clause = 0
        for match in WORD.finditer(text):
            between = text[end:match.start()]
            if BREAK.search(between):
                clause += 1
            if not self.raw or re.search(r"[.!?:…„»]\W*$", between):
                self.first.add(len(self.raw))
            self.raw.append(match.group())
            self.tokens.append(token(match.group()))
            self.clause.append(clause)
            end = match.end()

    def same_clause(self, place: int) -> range:
        """Shu so‘z turgan bo‘lakning o‘rinlari."""
        start = end = place
        while start and self.clause[start - 1] == self.clause[place]:
            start -= 1
        while end + 1 < len(self.tokens) and self.clause[end + 1] == self.clause[place]:
            end += 1
        return range(start, end + 1)

    def closes(self, place: int) -> bool:
        """So‘z bo‘lak oxirida turibdimi: ajralgan prefiks shu yerda keladi."""
        following = place + 1
        return following == len(self.tokens) or self.clause[following] != self.clause[place] or self.tokens[following] in CLOSERS


def token(word: str) -> str:
    """Solishtirish uchun ko‘rinish: “geht’s” -> geht, “E-Mail” -> email."""
    text = fold(re.sub(r"[-‐‑'’‘ʼ]", "", word))
    return lexicon.SHORT.get(text, text).split()[0] if text else ""


# --- so‘z shakllari ---------------------------------------------------------------------------
def forms_of(word: dict) -> Iterator[Form]:
    if word["pos"] == "n":
        yield from _noun_forms(word)
    elif word["pos"] == "v":
        yield from _verb_forms(word)
    elif word["pos"] == "x" and word.get("forms") and re.search(r"\b(hat|ist)\b", word["forms"]):
        yield from _phrase_forms(word)
    else:
        yield from _other_forms(word)


def _form(word: dict, text: str, rank: int = 1, note: str = "") -> Form:
    return Form(word, tuple(lexicon.tokens(text)), rank, note)


def _noun_forms(word: dict) -> Iterator[Form]:
    lemma, plural = word["lemma"], word["plural"] if word["plural"] != srs.NO_PLURAL else ""
    yield _form(word, lemma, 0)
    if word["article"] != "die":
        for ending in ("s", "es", *(("ns",) if lemma.endswith("e") else ())):
            yield _form(word, lemma + ending, 1, GENITIVE)
    if word["article"] == "der" and plural == f"{lemma}n":
        yield _form(word, f"{lemma}r")  # der Bekannte -> ein Bekannter
    if plural:
        yield _form(word, plural, 1, PLURAL)
    if (plural or lemma).endswith(("e", "er", "el")) and (plural or word["article"] == "die"):  # die Neunzigerjahre: faqat ko‘plikda
        yield _form(word, f"{plural or lemma}n", 1, DATIVE)


def _other_forms(word: dict) -> Iterator[Form]:
    """Sifat, ravish, predlog, bog‘lovchi va iboralar. “…” ikki qismli bog‘lovchini bildiradi: je … desto."""
    lemma, listed = word["lemma"], [part.strip() for part in word.get("forms", "").split(",") if part.strip()]
    if "…" in lemma:
        tokens = tuple(piece for index, part in enumerate(lemma.split("…")) for piece in (*([None] if index else []), *lexicon.tokens(part)))
        yield Form(word, tokens, 0, kind="frame")
        return
    yield _form(word, lemma, 0)
    if lemma[:1].isupper() and " " not in lemma and "small" not in word:
        yield _form(word, f"{lemma}s", 1, GENITIVE)  # Usbekistans
    for part in listed:
        yield _form(word, part, 0)
    if " " in lemma or word["pos"] == "x" and not listed:
        return
    if lemma.endswith("er") and lemma[:-1] in listed:  # letzter, letzte, letztes
        for ending in ENDINGS[1:]:
            yield _form(word, lemma[:-2] + ending)
    if word["pos"] == "a" or lemma in COMPARED or word["pos"] == "d" and DECLINED.search(lemma):
        yield from _adjective_forms(word, lemma)


def _adjective_forms(word: dict, lemma: str) -> Iterator[Form]:
    for shape in lexicon.adjective(lemma) if lemma != "hoch" else ["hoh" + ending for ending in ENDINGS[1:]]:
        yield Form(word, (shape,), 1)
    short = lemma[:-2] + lemma[-1] if lemma.endswith(("el", "er")) and len(lemma) > 4 else lemma
    higher = COMPARED.get(lemma, f"{short}er")
    highest = SUPERLATIVES.get(lemma) or (higher[:-2] if lemma in COMPARED else lemma) + (
        "est" if lemma.endswith(("t", "d", "s", "ß", "z", "x", "sch")) and not lemma.endswith("end") else "st")
    for stem, note in ((higher, MORE), (highest, MOST)):
        for ending in ENDINGS:
            yield _form(word, stem + ending, 2, note)


def _phrase_forms(word: dict) -> Iterator[Form]:
    """eine Rolle spielen (spielt, hat gespielt): ism qismi va fe’l gapning turli joyida turadi."""
    *names, verb = word["lemma"].split()
    verbs = frozenset(form.tokens[0] for form in _verb_forms({**word, "lemma": verb}) if len(form.tokens) == 1)
    core = [name for name in names if name.lower() not in ("ein", "eine", "einen", "sich")]
    yield Form(word, tuple(lexicon.tokens(" ".join(core))), 1, kind="phrase", verbs=verbs)


def _verb_forms(word: dict) -> Iterator[Form]:
    verb, prefix, base, parts = _split_verb(word)
    third = re.sub(r"\bsich\b", "", parts[0]).split()[0] if parts else ""
    perfect = parts[-1].split()[-1] if len(parts) > 1 else ""
    apart = " " in verb  # spazieren gehen: prefiks yozuvda ham alohida turadi
    lead = f"{prefix} " if apart else prefix
    yield _form(word, verb, 0)
    finite = [*((shape, 1, "") for shape in _present(base, third)), *_past(base, third, perfect, parts[1] if len(parts) > 2 else "")]
    for shape, rank, note in finite:
        yield _form(word, lead + shape, rank, note)
        if prefix:
            yield Form(word, (fold(shape), fold(prefix)), rank, note, "verb")
    for ending in ENDINGS:
        if perfect:
            yield _form(word, f"{lead if apart else ''}{perfect}{ending}", 3 if ending else 2, PERFECT)
        yield _form(word, f"{lead}{base[:-1] + 'end' if base == 'tun' else base + 'd'}{ending}", 3, DOING)
    if prefix:
        yield _form(word, f"{lead}zu {base}" if apart else f"{prefix}zu{base}", 1, WITH_ZU)


def _split_verb(word: dict) -> tuple[str, str, str, list[str]]:
    """aufstehen (steht auf, ist aufgestanden) -> (aufstehen, auf, stehen, [steht auf, ist aufgestanden])"""
    parts = [part.strip() for part in word.get("forms", "").split(",") if part.strip()]
    words = re.sub(r"^sich\s+", "", word["lemma"]).split()
    if len(words) > 1 and words[1].endswith("en"):  # spazieren gehen. sich kümmern um da esa ikkinchi so‘z predlog
        return " ".join(words[:2]), words[0], words[1], parts
    verb = words[0]
    third = re.sub(r"\bsich\b", "", parts[0]).split() if parts else []
    prefix = third[-1] if len(third) > 1 and verb.startswith(third[-1]) else ""
    return verb, prefix, verb[len(prefix):], parts


def _present(base: str, third: str) -> set[str]:
    shapes = set(lexicon.present(base, third)) - {""}
    if base.endswith(("eln", "ern")):
        shapes.update((f"{base[:-3]}{base[-2]}e", f"{base[:-1]}e"))  # sammeln -> sammle, ändern -> ändere
    if base in lexicon.IRREGULAR:
        shapes.update((base[:-1], *EXTRA.get(base, "").split()))  # könne, müsse, wisse: birovning gapini aytganda
    return shapes


def _past(base: str, third: str, perfect: str, given: str) -> Iterator[tuple[str, int, str]]:
    """O‘tgan zamon va undan yasaladigan Konjunktiv II: ging, gingst…, ginge. given: ro‘yxatda yozilgani (stritt sich)."""
    stem = re.sub(r"\bsich\b", "", given).split()[0] if given else _past_stem(base, perfect)
    if third and (not stem or base.endswith(("senden", "wenden"))):
        yield from ((shape, 2, PAST) for shape in _personal(f"{third}e"))
    if stem:
        yield from ((shape, 2, PAST) for shape in _personal(stem))
        if not given or not stem.endswith("te"):
            wishes = [_umlaut(stem), *([stem[:-3] + "ünd"] if stem.endswith("stand") else [])]
            yield from ((shape, 3, WISH) for wish in wishes for shape in _personal(wish if wish.endswith("e") else f"{wish}e"))


def _personal(stem: str) -> list[str]:
    endings = ("", "st", "n", "t") if stem.endswith("e") else ("", "st", "est", "en", "t", "et")
    return [stem + ending for ending in endings]


def _past_stem(base: str, perfect: str) -> str:
    """Kuchli fe’lning Partizip II si “-en” bilan tugaydi (gegangen), aralash fe’lniki “-t” bilan (gebracht). Qolganida bo‘sh matn."""
    tables = [STRONG, MIXED] if not perfect else [STRONG] if perfect.endswith("n") else [MIXED]
    lead, rest = "", base
    while rest:
        for table in tables:
            if rest in table:
                return lead + table[rest]
        prefix = next((prefix for prefix in INSEPARABLE if rest.startswith(prefix)), "")
        if not prefix:
            break
        lead, rest = lead + prefix, rest[len(prefix):]
    return ""


def _umlaut(stem: str) -> str:
    """kam -> käm, konnte -> könnte, ging -> ging"""
    place = max(stem.rfind(vowel) for vowel in "aou")
    return stem if place < 0 else stem[:place] + {"a": "ä", "o": "ö", "u": "ü"}[stem[place]] + stem[place + 1:]


# --- qidiruv jadvali -----------------------------------------------------------------------------
class Glossary:
    """Bitta ro‘yxatdagi so‘zlarning hamma shakli bo‘yicha qidiradi."""

    def __init__(self, words: Iterable[dict], shapes: Iterable[Form] = ()) -> None:
        """shapes: ro‘yxatda shaklning o‘zi berilgan qatorlar (reiste = reisen (Präteritum): …)."""
        self._index: dict[str, list[tuple[Form, int]]] = {}
        self._pairs: set[tuple[str, str]] = set()
        for word in words:
            for form in forms_of(word):
                self._add(form)
        for form in shapes:
            self._add(form)

    def _add(self, form: Form) -> None:
        if form.kind == "verb":
            self._pairs.add(form.tokens)
        places = [(form, offset) for offset, piece in enumerate(form.tokens) if piece]
        for form_place in places:
            self._index.setdefault(form.tokens[form_place[1]], []).append(form_place)
        for verb in form.verbs:
            self._index.setdefault(verb, []).append((form, -1))

    def matches(self, line: Line, place: int) -> list[tuple[tuple, Form]]:
        """Mos shakllar, har biri (moslik, tartib) kaliti bilan: kichigi yaxshisi."""
        found = []
        for form, offset in self._index.get(line.tokens[place], ()):
            size = self._size(form, offset, line, place)
            if size:
                found.append((_order(form, size, line, place), form))
        return found

    def _size(self, form: Form, offset: int, line: Line, place: int) -> int:
        """Shaklning nechta bo‘lagi gapda topildi. 0 — bu yerda u emas."""
        if form.kind == "solid":
            start = place - offset
            return len(form.tokens) if start >= 0 and tuple(line.tokens[start:start + len(form.tokens)]) == form.tokens else 0
        if form.kind == "phrase":
            around = [line.tokens[index] for index in line.same_clause(place)]
            whole = all(piece in around for piece in form.tokens) and any(piece in form.verbs for piece in around)
            return len(form.tokens) + 1 if whole else 0 if offset < 0 or len(line.raw[place]) < 4 else -1
        if form.kind == "frame":
            return self._frame(form.tokens, line, place)
        return 2 if self._separated(form.tokens, offset, line, place) else 0

    @staticmethod
    def _frame(tokens: tuple, line: Line, place: int) -> int:
        """je … desto: qismlar shu tartibda keladi va bosilgan so‘z ulardan birida turadi."""
        start, used = 0, set()
        for part in _split(tokens):
            spot = next((index for index in range(start, len(line.tokens) - len(part) + 1) if line.tokens[index:index + len(part)] == part), None)
            if spot is None:
                return 0
            used.update(range(spot, spot + len(part)))
            start = spot + len(part)
        return len(used) if place in used else 0

    def _separated(self, tokens: tuple[str, ...], offset: int, line: Line, place: int) -> bool:
        """steht … auf: prefiks bo‘lak oxirida, orada shu prefiksli boshqa fe’l yo‘q."""
        verb, prefix = tokens
        clause = line.same_clause(place)
        ends = [index for index in clause if line.tokens[index] == prefix and line.closes(index)]
        end = place if offset == 1 and place in ends else next((index for index in ends if index > place), None) if offset == 0 else None
        if end is None:
            return False
        nearest = next((index for index in range(end - 1, clause.start - 1, -1) if (line.tokens[index], prefix) in self._pairs), None)
        return nearest is not None and line.tokens[nearest] == verb and (offset == 1 or nearest == place)

    @cached_property
    def nouns(self) -> dict[str, dict]:
        """Qo‘shma so‘zning oxirgi bo‘lagi bo‘la oladigan otlar."""
        return {form.tokens[0]: form.word for places in self._index.values() for form, _offset in places
                if form.word["pos"] == "n" and form.kind == "solid" and len(form.tokens) == 1}

    @cached_property
    def heads(self) -> dict[str, dict]:
        """Qo‘shma so‘zning oldingi bo‘lagi: ot, sifat yoki fe’l o‘zagi (Schlafzimmer)."""
        found: dict[str, dict] = {}
        for places in self._index.values():
            for form, _offset in places:
                word = form.word
                if word["pos"] == "v":
                    found.setdefault(re.sub(r"e?n$", "", fold(_split_verb(word)[0])), word)
                elif word["pos"] in ("n", "a") and form.kind == "solid" and len(form.tokens) == 1 and form.rank == 0:
                    found[form.tokens[0]] = word
                    if word["pos"] == "n" and word["lemma"].endswith("e"):
                        found.setdefault(form.tokens[0][:-1], word)  # Schule -> Schulstraße
        return found


def _split(tokens: tuple) -> list[list[str]]:
    parts: list[list[str]] = [[]]
    for piece in tokens:
        if piece is None:
            parts.append([])
        else:
            parts[-1].append(piece)
    return parts


def _order(form: Form, size: int, line: Line, place: int) -> tuple:
    """(moslik, tartib). Moslik: nechta bo‘lagi topildi, bosh harfi, o‘zlik olmoshi va predlogi to‘g‘ri keladimi."""
    word, raw = form.word, line.raw[place]
    capital = word["lemma"][:1].isupper()
    case = 0 if raw[:1].isupper() and place in line.first else int(capital != raw[:1].isupper())
    clause = [line.tokens[index] for index in line.same_clause(place)]
    rank = form.rank
    if rank == 2 and form.note == PERFECT and any(piece in _HELPERS for piece in clause):
        rank = 0  # hat … gehört: hören, gehören emas
    level = content.LEVELS.index(word["level"]) if word.get("level") in content.LEVELS else 0
    fit = (-size, case, _wrong_pronoun(word, clause), _wrong_preposition(word, clause))
    return fit, (rank, capital and place in line.first, level, word.get("lesson") or 99)


_HELPERS = frozenset(fold(shape) for verb in ("haben", "sein", "werden") for shape in lexicon.IRREGULAR[verb].split()) - {"sein"}


def _wrong_pronoun(word: dict, clause: list[str]) -> bool:
    """sich treffen faqat gapda o‘zlik olmoshi bo‘lsa, treffen esa bo‘lmasa mos keladi."""
    if word["pos"] != "v":
        return False
    reflexive = any(pronoun in clause and (not owner or owner in clause) for pronoun, owner in REFLEXIVE.items())
    return word["lemma"].startswith("sich ") != reflexive


def _wrong_preposition(word: dict, clause: list[str]) -> int:
    """bestehen aus: predlogi gapda bo‘lsa oldinga, bo‘lmasa orqaga suriladi."""
    *_rest, last = word["lemma"].split()
    if word["pos"] != "v" or not _rest or _rest == ["sich"] or last.endswith("en"):
        return 0
    return -1 if fold(last) in clause else 1


# --- ro‘yxat qatorlari ---------------------------------------------------------------------------------
POINTER = re.compile(r"((?:sich )?[a-zäöüß]+)(?: \(([^)]+)\))?: (.+)")


def read_words(lines: Iterable[str], level: str = "") -> tuple[list[dict], list[Form]]:
    """Kitob oxiridagi ro‘yxat. Qaytaradi: (so‘zlar, faqat bitta shakli berilganlar).

    der Topf, die Töpfe = qozon              ot (ko‘pligi bo‘lmasa: der Spaß = zavq)
    krähen (kräht, hat gekräht) = qichqirmoq  fe’l
    dieser, diese, dieses = bu                bir ma’noli shakllar
    reiste = reisen (Präteritum): sayohat qilmoq   shakl va uning so‘zi
    """
    words, shapes = [], []
    for line in lines:
        text, _, uz = (part.strip() for part in line.partition(" = "))
        if not text or not uz:
            raise ValueError(f"so‘z “nemischa = o‘zbekcha” ko‘rinishida bo‘lsin: {line}")
        pointer = POINTER.fullmatch(uz) if " " not in text and "," not in text else None
        if pointer and fold(pointer.group(1).split()[-1])[:1] == fold(text)[:1] or pointer and pointer.group(2):
            lemma = pointer.group(1)
            word = _known(lemma) or _entry(lemma, "v" if importer.guess_pos(lemma) == "v" else "a", pointer.group(3), level)
            shapes.append(Form({**word, "uz": pointer.group(3)}, (token(text),), 0, _NOTES.get(pointer.group(2) or "", "")))
        else:
            words.append(_read_word(text, uz, level))
    return words, shapes


_NOTES = {"Präteritum": PAST, "Konjunktiv II": WISH, "Partizip II": PERFECT}


def _read_word(text: str, uz: str, level: str) -> dict:
    noun = importer.NOUN.fullmatch(text)
    if noun:
        lemma, _, plural = noun.group(2).partition(", ")
        return _entry(lemma, "n", uz, level, article=noun.group(1), plural=plural.removeprefix("die ") or srs.NO_PLURAL)
    head, _, inside = text.partition(" (")
    if re.search(r"\b(hat|ist)\b", inside):
        return _entry(head, "x" if " " in head and not head.startswith("sich ") and not head.split()[0].endswith("en") else "v", uz, level,
                      forms=inside.rstrip(")"))
    lemma, _, forms = head.partition(", ")
    known = _known(lemma)
    pos = known["pos"] if known and known["pos"] in "adx" else "x" if " " in lemma or fold(lemma) in small_words()._index else "a"
    return _entry(lemma, pos, uz, level, forms=forms)


def _entry(lemma: str, pos: str, uz: str, level: str, **rest: str) -> dict:
    return {"level": level, "topic": "", "pos": pos, "article": "", "lemma": lemma, "plural": "", "forms": "", "uz": uz, "example_de": "",
            "example_uz": "", **rest}


@lru_cache(maxsize=None)
def _by_lemma() -> dict[str, dict]:
    return {word["lemma"]: word for word in reversed(lexicon.all_words())}


def _known(lemma: str) -> dict | None:
    return _by_lemma().get(lemma)


# --- qidirish ----------------------------------------------------------------------------------------------
def _seed_lines(name: str) -> list[str]:
    lines = (config.SEED_DIR / name).read_text(encoding="utf-8-sig").splitlines()
    return [line for line in lines if line.strip() and not line.startswith("#")]


@lru_cache(maxsize=None)
def small_words() -> Glossary:
    lines = (line.split(" = ", 1) for line in _seed_lines(SMALL_WORDS))
    return Glossary(_entry(forms.split(", ")[0], "x", uz, "", forms=", ".join(forms.split(", ")[1:]), small="1") for forms, uz in lines)


@lru_cache(maxsize=None)
def more_words() -> Glossary:
    """Qo‘shimcha lug‘at va hamma tayyor kitoblarning ro‘yxatlari."""
    from core import library  # library shu modulga tayanadi, shuning uchun yuqorida emas

    lists = [read_words(_seed_lines(MORE_WORDS)), *(read_words(book.word_lines, level) for level in content.LEVELS for book in library.books(level))]
    return Glossary([word for words, _shapes in lists for word in words], [replace(shape, rank=2) for _words, shapes in lists for shape in shapes])


@lru_cache(maxsize=None)
def course_words() -> Glossary:
    return Glossary(lexicon.all_words())


def warm_up() -> None:
    """Jadvallar birinchi marta yarim soniyacha tuziladi. Kutubxona ochilganda fon oqimida chaqiriladi, shunda so‘z darhol topiladi."""
    small_words(), course_words(), more_words()


def find(sentence: str, start: int, own: Glossary | None = None) -> list[Meaning]:
    """Gapning start belgisidan boshlanadigan so‘zi nimani bildiradi. Eng mosi birinchi, qolganlari teng kuchli boshqa ma’nolar."""
    line = Line(sentence)
    place = next((index for index, match in enumerate(WORD.finditer(sentence)) if match.start() == start), None)
    if place is None:
        return []
    found = []
    for source, glossary in enumerate((own, small_words(), course_words(), more_words())):
        for (fit, order), form in glossary.matches(line, place) if glossary else ():
            found.append((fit, source + (0 if order[0] == 0 else OTHER_FORM if source else OWN_FORM), order, form))
    found.sort(key=lambda row: row[:3])
    meanings: list[Meaning] = []
    for fit, source, order, form in found:
        fits_case = line.raw[place][:1].isupper() or form.word["pos"] != "n"
        best_fit, best_source, best_order, _form = found[0]
        rival = fit == best_fit and source == best_source and source > OWN_FORM and order[0] <= best_order[0]
        if not meanings or rival and all(form.word["uz"] != one.word["uz"] and form.word["lemma"] != one.word["lemma"] for one in meanings):
            meanings.append(Meaning(form.word, form.note if fits_case else RELATED))
    return meanings[:MAX_MEANINGS] or _number(line, place) or _built(line.raw[place], own)


# --- sonlar ------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def _numbers() -> dict[str, str]:
    spoken = {value: fold(german.number(value)) for value in range(10_000)}
    found = {text: f"{value}" for value, text in spoken.items()}
    found |= {spoken[value].removeprefix("ein"): f"{value}" for start in (100, 1000) for value in range(start, start * 2)}  # hundertfünf
    found |= {fold(german.year(value)): f"{value}" for value in range(1100, 2000)}
    found |= {f"{spoken[value]}tausend": f"{value} ming" for value in range(10, 1000)}
    found |= {f"{spoken[value]}er{ending}": f"{value}-yillar" for value in range(20, 100, 10) for ending in ("", "n", "jahre", "jahren")}
    found["einmal"] = "bir marta; bir kuni"
    for value in range(1, 101):
        found.setdefault(f"{spoken[value]}mal", f"{value} marta")
        stem = fold(ORDINALS.get(value) or german.number(value) + ("t" if value < 20 else "st"))
        for ending in ENDINGS[1:]:
            found[stem + ending] = f"{value}-chi (tartib raqami)"
            found[f"{spoken[value]}jaehrig{ending}"] = f"{value} yoshli; {value} yillik"
    return found


def _number(line: Line, place: int) -> list[Meaning]:
    raw, text = line.raw[place], line.tokens[place]
    if raw.isdigit() and len(raw) < 5:
        value = int(raw)
        return [Meaning(_entry(raw, "", german.year(value) if 1100 <= value < 2000 else german.number(value), ""), "nemischa o‘qilishi")]
    return [Meaning(_entry(raw.lower(), "", _numbers()[text], ""), "son")] if text in _numbers() else []


# --- yasama va qo‘shma so‘zlar ---------------------------------------------------------------------------------------
def _built(raw: str, own: Glossary | None) -> list[Meaning]:
    """Lug‘atda yo‘q, lekin bo‘laklari tanish so‘z: Schlafzimmer, Leiterin, weggelaufen, unklug."""
    text, tables = token(raw), [table for table in (own, small_words(), course_words(), more_words()) if table]
    if raw[:1].isupper():
        return _female(raw, text, tables) or _compound(raw, text, tables)
    if text.startswith("un"):
        for word in _entries(text[2:], tables, "a"):
            return [Meaning(word, "“un-” teskari ma’no beradi: …emas, …siz")]
    prefix = next((prefix for prefix in map(fold, CLEAR_PREFIXES) if text.startswith(prefix)), "")
    heads = _entries(prefix, tables, "axd") if prefix else []
    verbs = _entries(text[len(prefix):], tables, "v") or _entries(text[len(prefix):].removeprefix("zu"), tables, "v") if heads else []
    return [Meaning(_entry(raw, "", verbs[0]["uz"], ""), "prefiks va fe’l", (heads[0], verbs[0]))] if verbs else []


def _entries(text: str, tables: list[Glossary], kinds: str) -> list[dict]:
    """Shu shakldagi so‘zlar, berilgan turkumlardan."""
    return [form.word for table in tables for form, _offset in table._index.get(text, ()) if form.word["pos"] in kinds and form.kind == "solid"
            and len(form.tokens) == 1]


def _female(raw: str, text: str, tables: list[Glossary]) -> list[Meaning]:
    """Leiterin, Kundinnen: der Leiter so‘zining ayol shakli."""
    ending = next((ending for ending in ("innen", "in") if text.endswith(ending)), "")
    stem = text.removesuffix(ending)
    for base in (stem, stem.replace("ae", "a", 1), stem + "e") if ending else ():
        for word in _entries(base, tables, "n"):
            if word["article"] == "der" and fold(word["lemma"]) == base:
                lemma = raw.removesuffix("nen") if ending == "innen" else raw
                return [Meaning(_entry(lemma, "n", f"{word['uz']} (ayol)", word["level"], article="die", plural=f"{lemma}nen"))]
    return []


def _compound(raw: str, text: str, tables: list[Glossary]) -> list[Meaning]:
    for cut in range(3, len(text) - 2):
        tail = next((table.nouns[text[cut:]] for table in tables if text[cut:] in table.nouns), None)
        head = _head(text[:cut], tables) if tail else None
        if head:
            return [Meaning(_entry(raw, "", tail["uz"], ""), "qo‘shma so‘z", (head, tail))]
    return []


def _head(text: str, tables: list[Glossary]) -> dict | None:
    for link in LINKS:
        stem = text.removesuffix(link) if link else text
        if stem != text or not link:
            for table in tables:
                if len(stem) > 2 and stem in table.heads:
                    return table.heads[stem]
    return None
