"""Eshitish o‘yinlari: har o‘yin kursda ochilgan darslardan 8 ta savol tuzadi.

Yangi o‘yin qo‘shish: savollarni qaytaradigan funksiya yozing va GAMES ro‘yxatiga bitta Game qo‘shing.
Savolda say maydoni bo‘lsa, ui/exercise_view.py uni o‘zi ovozda o‘qiydi.
"""
from __future__ import annotations

import logging
import random
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

from core import config, content, course, german, srs
from core.course import Lesson
from core.exercises import tidy
from core.items import TRUE_FALSE, Item, plain_text, read_question, read_speech, spoken_line, with_options

log = logging.getLogger(__name__)
ROUNDS = 8
LESSONS = 30  # savollar oxirgi shuncha darsdan olinadi: keyingi darajada oldingisining oxiri ham takrorlanib turadi
VOICES = ("female", "male")
# Bitta tovush bilan farq qiladigan so‘zlar: (nemischa, o‘zbekcha) juftliklari.
PAIRS = (
    (("schon", "allaqachon"), ("schön", "chiroyli")), (("zahlen", "to‘lamoq"), ("zählen", "sanamoq")), (("Tür", "eshik"), ("Tier", "hayvon")),
    (("Bett", "karavot"), ("Beet", "ekin jo‘yagi")), (("Ofen", "pech"), ("offen", "ochiq")), (("Haus", "uy"), ("heiß", "issiq")),
    (("Kirche", "cherkov"), ("Kirsche", "gilos")), (("können", "qila olmoq"), ("kennen", "tanimoq")), (("Sohn", "o‘g‘il"), ("Sonne", "quyosh")),
    (("Stadt", "shahar"), ("Staat", "davlat")), (("Bär", "ayiq"), ("Bier", "pivo")), (("lesen", "o‘qimoq"), ("lösen", "yechmoq")),
    (("Wein", "vino"), ("fein", "nozik")), (("Buch", "kitob"), ("Bach", "soy")), (("liegen", "yotmoq"), ("lügen", "yolg‘on gapirmoq")),
    (("reisen", "sayohat qilmoq"), ("reißen", "yirtmoq")), (("fühlen", "his qilmoq"), ("füllen", "to‘ldirmoq")), (("Mutter", "ona"), ("Mütter", "onalar")),
)
NAMES = ("Anna", "Karim", "Otto", "Lena", "Sardor", "Jonas", "Zilola", "Weber", "Müller", "Jäger", "Yulduz", "Köhler", "Philipp", "Wolfgang",
         "Vera", "Größe", "Berlin", "Köln", "Zürich", "Schmidt")
EVENTS = ("Es ist {}.", "Der Kurs beginnt um {}.", "Der Bus kommt um {}.", "Wir treffen uns um {}.", "Der Film fängt um {} an.")
GOODS = ("Der Kaffee kostet {}.", "Das Brot kostet {}.", "Ein Kilo Äpfel kostet {}.", "Das macht zusammen {}.")


@dataclass(frozen=True)
class Material:
    """Ochilgan darslardan yig‘ilgan so‘z va gaplar."""
    lessons: tuple[Lesson, ...]
    words: tuple[dict, ...]
    sentences: tuple[tuple[str, str], ...]  # (nemischa, o‘zbekcha)

    def reached(self, pool: tuple[tuple[str, int, Item], ...]) -> list[Item]:
        """Fayldagi savollardan yetib kelinganlari, oxirgi darslarniki birinchi."""
        level, number = self.lessons[-1].level, self.lessons[-1].number
        before = content.levels_up_to(level)[:-1]
        return [item for name, lesson, item in reversed(pool) if name in before or (name == level and lesson <= number)]


@dataclass(frozen=True)
class Game:
    id: str
    title: str
    note: str
    icon: str
    opens: int  # kursdagi nechanchi dars ochilganda ochiladi
    build: Callable[[Material, random.Random], list[Item]] | None  # None: dialog, uni ui/dialog_view.py ko‘rsatadi


@lru_cache(maxsize=4)
def material(level: str, open_lesson: int) -> Material:
    opened = [lesson for name in content.levels_up_to(level) for lesson in course.lessons(name) if name != level or lesson.number <= open_lesson]
    lessons = tuple(opened[-LESSONS:])
    sentences: dict[str, str] = {}
    for lesson in lessons:
        for kind, *parts in lesson.blocks:
            if kind == "example":
                sentences.setdefault(plain_text(parts[0]), plain_text(parts[1]))
        for word in lesson.words:
            sentences.setdefault(word["example_de"], word["example_uz"])
        for item in lesson.items:
            if item.kind == "dictation":
                sentences.setdefault(item.prompt, item.hint)
    single = [(german_text, uzbek) for german_text, uzbek in sentences.items() if uzbek and len(re.findall(r"[.!?](?:\s|$)", german_text)) <= 1]
    return Material(lessons, tuple(word for lesson in lessons for word in lesson.words), tuple(single))


def play(game: Game, level: str, open_lesson: int, seed: int | None = None) -> list[Item]:
    mixer = random.Random(seed)
    items = game.build(material(level, open_lesson), mixer)
    mixer.shuffle(items)
    return items[:ROUNDS]


def _voice(text: str, mixer: random.Random) -> tuple[dict, ...]:
    return (spoken_line(text, mixer.choice(VOICES)),)


def _options(right: str, others: list[str], mixer: random.Random, count: int = 4) -> tuple[str, ...]:
    """To‘g‘ri javob va takrorlanmaydigan boshqa variantlar, aralash tartibda."""
    wrong = [other for other in dict.fromkeys(others) if other != right]
    options = [right, *mixer.sample(wrong, min(count - 1, len(wrong)))]
    mixer.shuffle(options)
    return tuple(options)


# --- o‘yinlar ----------------------------------------------------------------------------
def _words(data: Material, mixer: random.Random) -> list[Item]:
    items = []
    for number, word in enumerate(mixer.sample(data.words, min(ROUNDS, len(data.words)))):
        same = [other for other in data.words if other["pos"] == word["pos"]] or list(data.words)
        pool = same if len(same) > 3 else list(data.words)
        head, base = srs.headword(word), {"note": f"{srs.full_form(word)} — {word['uz']}", "say": _voice(srs.headword(word), mixer), "word": word["lemma"]}
        if number % 2:
            items.append(Item("choice", "", (head,), _options(head, [srs.headword(other) for other in pool], mixer), title="Qaysi so‘zni eshitdingiz?", **base))
        else:
            items.append(Item("choice", "", (word["uz"],), _options(word["uz"], [other["uz"] for other in pool], mixer),
                              title="Eshitgan so‘zingiz nimani bildiradi?", **base))
    return items


def _articles(data: Material, mixer: random.Random) -> list[Item]:
    nouns = [word for word in data.words if word["pos"] == "n"]
    return [Item("sort", word["lemma"], (word["article"],), srs.ARTICLES, note=f"{srs.full_form(word)} — {word['uz']}",
                 title="Artiklini eshitib toping", say=_voice(srs.headword(word), mixer), word=word["lemma"])
            for word in mixer.sample(nouns, min(ROUNDS, len(nouns)))]


def _numbers(_data: Material, mixer: random.Random) -> list[Item]:
    items = []
    for value in [*mixer.sample(range(3, 21), 2), *mixer.sample([n for n in range(21, 99) if n % 11 and n % 10], 3)]:
        twin = int(str(value)[::-1]) if value > 20 else value * 10 if value < 10 else value + 10
        near = [twin, value + 10 if value < 90 else value - 10, value + 1]
        items.append(Item("choice", "", (str(value),), _options(str(value), [str(other) for other in near], mixer), note=german.number(value),
                          title="Qaysi sonni eshitdingiz?", say=_voice(german.number(value), mixer)))
    for _round in range(2):
        cents = mixer.randrange(1, 20) * 100 + mixer.choice((20, 50, 80, 90))
        shown = {amount: f"{amount // 100},{amount % 100:02d} €" for amount in (cents, cents + 1000, cents + 100, (cents // 100) * 100 + 5)}
        items.append(Item("choice", "", (shown[cents],), _options(shown[cents], list(shown.values()), mixer), note=german.price(cents),
                          title="Narxini eshiting", say=_voice(mixer.choice(GOODS).format(german.price(cents)), mixer)))
    phone = "0" + "".join(str(mixer.randrange(10)) for _digit in range(5))
    items.append(Item("fill", "___", (phone,), note=german.digits(phone), title="Telefon raqamini raqamlar bilan yozing",
                      say=_voice(german.digits(phone), mixer)))
    return items


def _clock(_data: Material, mixer: random.Random) -> list[Item]:
    items = []
    minutes = [30, 30, 15, 45, 10, 50, 0, 20]
    for index, hour in enumerate(mixer.sample(range(1, 13), ROUNDS)):
        minute = minutes[index]
        said = german.clock(hour, minute, formal=index == ROUNDS - 1)
        after, before = hour % 12 + 1, (hour - 2) % 12 + 1
        wrong = {30: [(after, 30), (hour, 0), (before, 30)], 0: [(after, 0), (hour, 30), (before, 0)]}.get(
            minute, [(hour, 60 - minute), (after, minute), (before, 60 - minute)])
        right = f"{hour}:{minute:02d}"
        items.append(Item("choice", "", (right,), _options(right, [f"{h}:{m:02d}" for h, m in wrong], mixer), note=f"{right} — {said}",
                          title="Soat nechada?", say=_voice(mixer.choice(EVENTS).format(said), mixer)))
    return items


def _order(data: Material, mixer: random.Random) -> list[Item]:
    pool = [pair for pair in data.sentences if 3 <= len(tidy(pair[0]).split()) <= 7]
    return [Item("order", "", (text,), note=uzbek, title="Eshitgan gapingizni so‘zlardan yig‘ing", say=_voice(text, mixer))
            for text, uzbek in mixer.sample(pool, min(ROUNDS, len(pool)))]


def _dictation(data: Material, mixer: random.Random) -> list[Item]:
    short = [pair for pair in data.sentences if 2 <= len(tidy(pair[0]).split()) <= 5]
    words = [(srs.headword(word), word["uz"]) for word in data.words]
    chosen = mixer.sample(words, ROUNDS // 2) + mixer.sample(short, min(ROUNDS // 2, len(short)))
    return [Item("dictation", text, (text,), hint=uzbek, title="Eshitganingizni yozing", say=_voice(text, mixer)) for text, uzbek in chosen]


def _truth(data: Material, mixer: random.Random) -> list[Item]:
    items = []
    for number, (text, uzbek) in enumerate(mixer.sample(data.sentences, min(ROUNDS, len(data.sentences)))):
        right = number % 2 == 0
        near = sorted((other for _text, other in data.sentences if other != uzbek), key=lambda other: abs(len(other) - len(uzbek)))[:6]
        items.append(Item("truefalse", uzbek if right else mixer.choice(near), (TRUE_FALSE[not right],), TRUE_FALSE, note=f"{text} — {uzbek}",
                          title="Eshitgan gapingiz shuni bildiradimi?", say=_voice(text, mixer)))
    return items


def _pairs(_data: Material, mixer: random.Random) -> list[Item]:
    items = []
    for pair in mixer.sample(PAIRS, ROUNDS):
        word = mixer.choice(pair)[0]
        note = ", ".join(f"{text} — {uzbek}" for text, uzbek in pair)
        items.append(Item("choice", "", (word,), tuple(text for text, _uzbek in pair), note=note, title="Qaysi so‘zni eshitdingiz?", say=_voice(word, mixer)))
    return items


def _spelling(_data: Material, mixer: random.Random) -> list[Item]:
    return [Item("dictation", name, (name,), title="Harflab aytilgan nomni yozing", say=_voice(german.spelled(name), mixer), exact=True)
            for name in mixer.sample(NAMES, ROUNDS)]


def _replies(data: Material, mixer: random.Random) -> list[Item]:
    pool = [item for lesson in data.lessons for item in lesson.items if item.kind == "reply"] + data.reached(questions())[:3 * ROUNDS]
    return [Item("choice", "", item.answers, item.options, note=f"{item.prompt} {item.note}", title="Savolga mos javobni tanlang",
                 say=_voice(item.prompt, mixer)) for item in mixer.sample(pool, min(ROUNDS, len(pool)))]


def _places(data: Material, mixer: random.Random) -> list[Item]:
    pool = data.reached(announcements())[:3 * ROUNDS]
    return mixer.sample(pool, min(ROUNDS, len(pool)))


GAMES = (
    Game("words", "So‘zni top", "So‘zni eshiting, ma’nosini tanlang", "ear", 1, _words),
    Game("pairs", "O‘xshash tovushlar", "schon yoki schön? Farqini iling", "volume-2", 1, _pairs),
    Game("spelling", "Harflab aytish", "Ism harflab aytiladi, siz yozasiz", "spell-check", 1, _spelling),
    Game("truth", "Rost yoki yolg‘on", "Gap tarjimasiga mosmi?", "circle-help", 1, _truth),
    Game("dialog", "Dialog", "Suhbatni tinglang va savollarga javob bering", "message-circle", 1, None),
    Game("articles", "Artiklni ilg‘a", "der, die yoki das? Quloq bilan toping", "target", 2, _articles),
    Game("replies", "Savolga javob", "Savolni eshitib, mos javobni tanlang", "repeat-2", 3, _replies),
    Game("order", "Gapni yig‘", "Eshitgan gapni so‘zlardan tuzing", "puzzle", 4, _order),
    Game("dictation", "Diktant", "So‘z va qisqa gaplarni yozing", "pencil-line", 5, _dictation),
    Game("numbers", "Raqam ovi", "24 yoki 42? Son, narx va telefon", "hash", 8, _numbers),
    Game("places", "E’lonlar", "Vokzal, do‘kon va ovozli xabarlar", "megaphone", 12, _places),
    Game("clock", "Soat nechada?", "halb neun qachon bo‘ladi?", "clock", 24, _clock),
)


def game(game_id: str) -> Game:
    return next(one for one in GAMES if one.id == game_id)


def is_open(one: Game, level: str, open_lesson: int) -> bool:
    """O‘yinlar A1 darslari bilan birma-bir ochiladi, keyingi darajalarda hammasi ochiq."""
    return level != content.LEVELS[0] or one.opens <= open_lesson


def suggestion(scores: dict[str, dict], level: str, open_lesson: int) -> Game:
    """Bugungi o‘yin: ochiqlari orasida eng kam o‘ynalgani."""
    return min((one for one in GAMES if is_open(one, level, open_lesson)), key=lambda one: scores.get(one.id, {}).get("plays", 0))


# --- fayldagi savollar: data_seed/listening/<daraja>_elonlar.md va <daraja>_savollar.md ----------
@lru_cache(maxsize=None)
def announcements() -> tuple[tuple[str, int, Item], ...]:
    """(daraja, dars raqami, savol): e’lon matni say maydonida."""
    found = []
    for level in content.LEVELS:
        number, title, lines = 0, "", []
        for place, line in _lines(f"{level.lower()}_elonlar.md"):
            try:
                if line.startswith("## "):
                    head, _, title = line[3:].partition(" | ")
                    number, lines = int(head), []
                elif line.startswith("? "):
                    found.append((level, number, read_question(line, title=f"{title}: tinglang va javob bering", say=tuple(lines))))
                else:
                    lines.append(read_speech(line))
            except ValueError as error:
                log.error("%s: %s", place, error)
    return tuple(found)


@lru_cache(maxsize=None)
def questions() -> tuple[tuple[str, int, Item], ...]:
    found = []
    for level in content.LEVELS:
        for place, line in _lines(f"{level.lower()}_savollar.md"):
            try:
                number, _, rest = line.partition(" | ")
                body, _, note = rest.partition(" # ")
                prompt, _, answer = body.partition(" = ")
                found.append((level, int(number), with_options("reply", prompt.strip(), answer, note=note.strip())))
            except ValueError as error:
                log.error("%s: %s", place, error)
    return tuple(found)


def _lines(name: str) -> list[tuple[str, str]]:
    """[(xato xabari uchun fayl va qator raqami, qator)]"""
    path = config.SEED_DIR / "listening" / name
    if not path.exists():
        return []
    rows = enumerate((line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines()), 1)
    return [(f"{name}, {number}-qator", line) for number, line in rows if line and not line.startswith("# ")]
