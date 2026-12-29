"""Mening so‘zlarim: foydalanuvchi dars yoki suhbat videosida eshitib, o‘sha yerning o‘zida qo‘shgan so‘zlar.

    of_lesson("A1", 5), of_unit(3), of_video(12)   joy (Spot): dars, suhbat mavzusi, grammatika kursi videosi (u o‘z darsiga ulanadi)
    look_up(db, engine, spot, "stau")               so‘zning artikli va ma’nosi: avval ilova lug‘atidan, u yerda bo‘lmasa AI dan (fon oqimida chaqiring)
    add(db, spot, word), remove(db, spot, word)     joyga qo‘shish va olib tashlash
    mine(db, spot), course(db, spot)                qo‘shilganlari va mavzuning o‘z lug‘ati: ekranda yonma-yon turadi

So‘z ertadan boshlab o‘z jadvali bilan ham, mavzusi takrorlanganda u bilan birga ham so‘raladi (Database.DUE). Mashqlarda:

    exercise_items(db, lesson, 2)   darsning tayyor mashqi, oxirida shu qoidaga o‘z so‘zlaringiz bilan tuzilgan savollar
    test_items(db, lesson)          dars sinovi, bir qismi o‘z so‘zlaringizdan
    questions(db, lesson, mixer)    mavzu takroriga qo‘shiladigan savollar
    talk_words(db, level, 6, …)     ustoz suhbatda so‘raydigan so‘zlar
    Maker(db, engine)               yangi savollarni fonda oldindan tayyorlaydi: AI tuzadi, ilova va ikkinchi so‘rov tekshiradi

Mashq hech qachon internetni kutmaydi: AI savoli tayyor bo‘lmasa, so‘zning o‘zi so‘raladi (artikli, tarjimasi, misoldagi o‘rni).
"""
from __future__ import annotations

import difflib
import json
import logging
import random
import re
import time
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from typing import TYPE_CHECKING, Iterable

from core import course as lessons
from core import dates, exercises, glossary, lexicon, srs, videos
from core.ai_client import AIError
from core.course import Exercise, Lesson
from core.items import GAP, Item
from core.progress import Progress
from core.videos import Unit

if TYPE_CHECKING:
    from core.ai_engine import AIEngine
    from core.database import Database

log = logging.getLogger(__name__)
SOURCE = "lesson"  # words.source: shu yerda qo‘shilgan so‘z
NEW, KNOWN, HERE = "new", "known", "here"  # add() natijasi: lug‘atga yozildi, lug‘atda bor edi va mavzuga ulandi, shu mavzuda allaqachon bor
EXACT, FORM, UZBEK, CLOSE, AI, NOTHING = "exact", "form", "uzbek", "close", "ai", ""
MAX_LETTERS, MAX_WORDS, MAX_FOUND = 60, 5, 4
MARK = "Sizning so‘zingiz bilan"

IN_EXERCISE, IN_TEST, IN_REPEAT, IN_TALK = 2, 3, 4, 3  # bittasiga ko‘pi bilan nechta o‘z so‘zingiz kiradi
KINDS = ("choice", "fill", "order", "translate", "fix")  # AI yangi savol tuza oladigan mashqlar
WORDS_AT_ONCE = 4  # bitta so‘rovda shuncha so‘z uchun, har biriga ikkitadan savol
REQUESTS_PER_DAY = 6
TRIED = "own_items_tried"  # sozlama: {"day", "count", "words"}, bitta so‘z bir darsda kuniga bir marta so‘raladi


# --- joy ----------------------------------------------------------------------------------
@dataclass(frozen=True)
class Spot:
    """So‘z qo‘shiladigan joy. level: kurs darajasi, suhbat mavzusida videos.STEPS."""
    level: str
    number: int

    @property
    def source(self) -> Lesson | Unit:
        return videos.unit(self.number) if self.level == videos.STEPS else lessons.lesson(self.level, self.number)

    @property
    def name(self) -> str:
        return f"{self.number}-suhbat" if self.level == videos.STEPS else f"{self.number}-dars"

    @property
    def lesson(self) -> tuple[str, int]:
        """Qaysi darsning mashqlarida so‘raladi: suhbat mavzusiniki undan oldingi darsga to‘g‘ri keladi."""
        return (self.source.level, self.source.lesson) if self.level == videos.STEPS else (self.level, self.number)


def of_lesson(level: str, number: int) -> Spot:
    return Spot(level, number)


def of_unit(number: int) -> Spot:
    return Spot(videos.STEPS, number)


def of_video(number: int) -> Spot:
    """Grammatika kursining videosi: so‘z shu mavzudagi darsga qo‘shiladi."""
    place = videos.place(videos.grammar()[number - 1])
    return Spot(place.level, place.lesson)


def mine(db: Database, spot: Spot) -> list[dict]:
    return db.own_words(spot.level, spot.number)


def course(db: Database, spot: Spot) -> list[dict]:
    """Mavzuning o‘z lug‘ati."""
    return db.unit_words(spot.number) if spot.level == videos.STEPS else db.lesson_words(spot.level, spot.number)


def place_name(db: Database, word: dict) -> str:
    """Kartochka tepasidagi yozuv: “5-dars”, “3-suhbat”, o‘zingiz qo‘shgan so‘zda “5-dars, mening so‘zim”. Joyi yo‘q bo‘lsa bo‘sh."""
    places = db.own_places().get((word["pos"], word["article"], word["lemma"]))
    if places:
        return f"{(Spot(*places[0]) if isinstance(places[0], tuple) else of_unit(places[0])).name}, mening so‘zim"
    return f"{word['lesson']}-dars" if word["lesson"] else f"{word['unit']}-suhbat" if word["unit"] else ""


def add(db: Database, spot: Spot, word: dict) -> str:
    """Lug‘atda bor so‘zning nusxasi ochilmaydi, u mavzuga ulanadi. Artikl yoki ko‘pligi yo‘q otga ValueError."""
    known = db.same_word(word)
    if known and known["id"] in {one["id"] for one in course(db, spot)}:
        return HERE
    if not known:
        source = spot.source
        db.add_word(level=source.level, topic=source.topic, source=SOURCE, days=1,
                    **{key: word.get(key, "") for key in ("pos", "lemma", "uz", "article", "plural", "forms", "example_de", "example_uz")})
        known = db.same_word({"lemma": word["lemma"].strip(), "article": word.get("article", "").strip() if word["pos"] == "n" else ""})
        db.link_word(spot.level, spot.number, known)
        return NEW
    if not db.link_word(spot.level, spot.number, known):
        return HERE
    db.collect_word(known, known["level"], days=1)
    return KNOWN


def remove(db: Database, spot: Spot, word: dict) -> bool:
    """Mavzudan olib tashlaydi. True: so‘z lug‘atdan ham o‘chdi (shu yerda qo‘shilgan va hali biror marta so‘ralmagan edi)."""
    db.unlink_word(spot.level, spot.number, word)
    row = db.word(word["id"])
    if row is None or row["last_review"] or (row["pos"], row["article"], row["lemma"]) in db.own_places():
        return False
    if row["source"] in (SOURCE, "seed"):  # kursdagi so‘z o‘chmaydi, o‘z darsini kutadi
        db.drop_word(row)
    return row["source"] == SOURCE


# --- qidirish --------------------------------------------------------------------------------
@dataclass(frozen=True)
class Found:
    """words: topilgan so‘zlar, eng mosi birinchi. draft: hech narsa topilmasa, qo‘lda to‘ldirish uchun boshlang‘ich qiymatlar."""
    words: tuple[dict, ...] = ()
    how: str = NOTHING
    draft: dict | None = None
    problem: str = ""  # AI javob bera olmagan bo‘lsa, sababi


def look_up(db: Database, engine: AIEngine, spot: Spot, text: str) -> Found:
    found = find(db, text)
    if found.words and found.how != CLOSE or not engine.client.has_any_key():
        return found
    try:
        word = engine.find_word(tidy(text), spot.source.level, spot.source.title_de)
    except AIError as error:
        return replace(found, problem=str(error))
    return Found((db.same_word(word) or word,), AI) if word else found


def find(db: Database, text: str) -> Found:
    """Internetsiz qidiruv: lug‘at, so‘zning boshqa shakllari (Staus, ging), o‘zbekcha ma’nosi, oxirida yozilishi yaqin so‘zlar."""
    text = tidy(text)
    article, noun = _split(text)
    rows = db.all_words()
    names: dict[str, list[dict]] = {}
    for row in rows:
        for name in {_plain(row["lemma"]), _plain(_base(row["lemma"]))}:
            names.setdefault(name, []).append(row)
    exact = names.get(_plain(noun), [])
    exact = [row for row in exact if row["article"] == article] or exact if article else exact
    if exact:
        exact.sort(key=lambda row: (row["lemma"] != noun, _plain(row["lemma"]) != _plain(noun)))
        return Found(tuple(exact[:MAX_FOUND]), EXACT)
    meanings = glossary.find(noun, len(noun) - len(noun.lstrip())) if " " not in noun else []
    if meanings and meanings[0].is_word:
        words = [db.same_word(one.word) or one.word for one in meanings if one.is_word]
        return Found(tuple(words), EXACT if _plain(words[0]["lemma"]) == _plain(noun) else FORM)
    uzbek = [row for row in rows if _uzbek(text) in map(_uzbek, srs.meanings(row["uz"]))]
    if uzbek:
        return Found(tuple(uzbek[:MAX_FOUND]), UZBEK)
    close = [row for name in difflib.get_close_matches(_plain(noun), names, n=3, cutoff=0.82) for row in names[name]]
    return Found(tuple(close[:MAX_FOUND]), CLOSE if close else NOTHING, _draft(article, noun, meanings))


def tidy(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" .,;:!?\"“”„«»…")
    if not text:
        raise ValueError("Avval so‘zni yozing.")
    if len(text) > MAX_LETTERS or len(text.split()) > MAX_WORDS:
        raise ValueError("Bitta so‘z yoki qisqa ibora yozing, butun gap emas.")
    return text


def _split(text: str) -> tuple[str, str]:
    """der stau -> (der, stau)"""
    head, _, rest = text.partition(" ")
    return (head.lower(), rest) if head.lower() in srs.ARTICLES and rest else ("", text)


@lru_cache(maxsize=20_000)
def _plain(text: str) -> str:
    return "".join(lexicon.tokens(text))


def _base(lemma: str) -> str:
    """sich kümmern um -> kümmern"""
    return re.sub(r"^sich | (an|auf|für|mit|um|zu|über|von|vor|bei|in|aus|nach)$", "", lemma) if " " in lemma else lemma


def _uzbek(text: str) -> str:
    return re.sub(r"\s*\([^)]*\)", "", re.sub(r"['’‘`´ʻʼ]", "", text)).strip().lower()


def _draft(article: str, noun: str, meanings: list[glossary.Meaning]) -> dict:
    """Qo‘lda kiritish uchun: qo‘shma otning artikli va ko‘pligi oxirgi bo‘lagidan olinadi (Geburtstagskuchen: der Kuchen)."""
    if " " in noun:
        pos = "v" if noun.endswith("en") and noun.split()[-1].islower() else "x"
    else:
        pos = "n" if article or noun[:1].isupper() else "v" if noun.endswith("en") else "a"
    draft = {"pos": pos, "article": article, "lemma": noun, "plural": "", "uz": ""}
    parts = meanings[0].parts if meanings else ()
    if parts and parts[-1]["pos"] == "n":
        tail = parts[-1]
        start = noun[:len(noun) - len(tail["lemma"])]
        plural = tail["plural"] if tail["plural"] in ("", srs.NO_PLURAL) else start + tail["plural"].lower()
        draft |= {"article": article or tail["article"], "plural": plural}
    return draft


# --- mashqlar -----------------------------------------------------------------------------------
def words_for(db: Database, lesson: Lesson) -> list[dict]:
    """Shu dars mashqlarida so‘raladigan o‘z so‘zlaringiz: darsniki, undan keyingi suhbat mavzusiniki."""
    place = (lesson.level, lesson.number)
    found = {word["id"]: word for level, number in db.own_lessons() if (spot := Spot(level, number)).source and spot.lesson == place
             for word in mine(db, spot)}
    return list(found.values())


def _ready(db: Database, lesson: Lesson) -> list[tuple[int, Item]]:
    """Tekshirilgan AI savollari: (nechanchi mashqqa tegishli, savol), kam so‘ralgani birinchi. Mashq fayli o‘zgargan bo‘lsa, eskisi chiqmaydi."""
    return [(row["exercise"], _load(row["item"])) for row in db.own_items(lesson.level, lesson.number)
            if row["exercise"] <= len(lesson.exercises) and lesson.exercises[row["exercise"] - 1].kind == row["item"]["kind"]]


def _load(data: dict) -> Item:
    return Item(**{**data, "answers": tuple(data["answers"]), "options": tuple(data["options"])})


def exercise_items(db: Database, lesson: Lesson, number: int) -> list[Item]:
    """Darsning number-mashqi: tayyor savollarning hammasi va oxirida o‘z so‘zlaringiz bilan IN_EXERCISE tagacha savol."""
    exercise = lesson.exercises[number - 1]
    own = _one_per_word(item for place, item in _ready(db, lesson) if place == number)
    if exercise.kind == "sort" and set(exercise.items[0].options) == set(srs.ARTICLES):
        own = [_article(word, exercise) for word in _least_known(words_for(db, lesson)) if word["pos"] == "n"]
    asked = {item.prompt for item in exercise.items}
    return [*exercise.items, *[item for item in own if item.prompt not in asked][:IN_EXERCISE]]


def questions(db: Database, lesson: Lesson, mixer: random.Random, count: int = IN_REPEAT) -> list[Item]:
    """Mavzu takroriga: avval AI savollari, savoli yo‘q so‘zlarning esa o‘zi so‘raladi. Darsning o‘z so‘zi bo‘lmasa, boshqa qo‘shganlaringizdan ikkitasi."""
    words = words_for(db, lesson)
    items = _one_per_word(item for _place, item in _ready(db, lesson))[:count]
    asked = {item.word for item in items}
    left = [word for word in _least_known(words) if word["lemma"] not in asked]
    if not words:
        left = db.own_talk_words(2)
    pool = [*words, *lesson.words]
    return items + [_word_question(word, pool, mixer) for word in left[:count - len(items)]]


def test_items(db: Database, lesson: Lesson, seed: int | None = None) -> list[Item]:
    """Dars sinovi: savollar soni o‘zgarmaydi, IN_TEST tagachasi o‘z so‘zlaringizdan."""
    return exercises.test_items(lesson, seed, questions(db, lesson, random.Random(seed), IN_TEST) if words_for(db, lesson) else [])


def _one_per_word(items: Iterable[Item]) -> list[Item]:
    found: dict[str, Item] = {}
    for item in items:
        found.setdefault(item.word, item)
    return list(found.values())


def _least_known(words: list[dict]) -> list[dict]:
    """Xato qilingani va kam so‘ralgani birinchi, tenglari har safar boshqa tartibda."""
    return sorted(words, key=lambda word: (not word["in_mistakes"], word["correct_count"], random.random()))


def _article(word: dict, exercise: Exercise) -> Item:
    return Item("sort", word["lemma"], (word["article"],), exercise.items[0].options, note=f"{srs.full_form(word)} — {word['uz']}",
                title=f"{exercise.title}. {MARK}", word=word["lemma"])


def _word_question(word: dict, pool: list[dict], mixer: random.Random) -> Item:
    """AI siz savol: misol gapdagi bo‘sh joy, artikl yoki tarjima."""
    gap = _gap(word)
    if gap and mixer.random() < 0.5:
        return gap
    item = exercises.word_items([word], 1, mixer, [word, *(other for other in pool if other["lemma"] != word["lemma"])])[0]
    return replace(item, title=f"{item.title}. {MARK}")


def _gap(word: dict) -> Item | None:
    """“Ich stehe im ___. (tirbandlik)” = Stau"""
    sentence = word.get("example_de", "")
    if word["pos"] == "v" or " " in word["lemma"] or not lexicon.words_in(sentence, [word]):
        return None
    shapes = {pattern[0] for pattern in lexicon.patterns(word) if len(pattern) == 1}
    match = next((match for match in re.finditer(r"[^\W\d_]+(?:-[^\W\d_]+)*", sentence) if "".join(lexicon.tokens(match.group())) in shapes), None)
    if match is None:
        return None
    prompt = f"{sentence[:match.start()]}{GAP}{sentence[match.end():]} ({srs.meanings(word['uz'])[0]})"
    return Item("fill", prompt, (match.group(),), note=word["example_uz"], title=f"Bo‘sh joyga mos so‘zni yozing. {MARK}", word=word["lemma"])


# --- ustoz bilan suhbat ------------------------------------------------------------------------------
def talk_words(db: Database, level: str, limit: int, skip: Iterable[int] = (), spot: Spot | None = None, first: list[dict] = ()) -> list[dict]:
    """Ustoz so‘raydigan keyingi so‘zlar. Yarmi o‘zingiz qo‘shganlardan, qolgani mavzuniki yoki takrorlash vaqti kelganlari.

    skip: shu suhbatda bo‘lgan so‘zlar. first: kartochkalardan kelgan so‘zlar, ular boshqasidan oldin turadi.
    """
    used, chosen = set(skip), []

    def take(words: Iterable[dict], count: int) -> None:
        for word in words:
            if count > 0 and len(chosen) < limit and word["id"] not in used:
                used.add(word["id"])
                chosen.append(word)
                count -= 1

    take(first, limit)
    if spot:
        own = _least_known(mine(db, spot))
        take(own, IN_TALK)
        take(course(db, spot), limit)
        take(own, limit)
    elif not first:
        take(db.own_talk_words(IN_TALK, used), IN_TALK)
    if len(chosen) < limit:  # bitta mavzudagi so‘zlar yonma-yon: ustozning savollari bir-biriga ulanib boradi
        others = db.practice_words(level, limit=limit * 3, skip=used)
        topic = (chosen or others or [{"topic": ""}])[0]["topic"]
        take(sorted(others, key=lambda word: word["topic"] != topic), limit)
    return chosen


# --- AI savollarini oldindan tayyorlash ------------------------------------------------------------------
class Maker:
    """Fon ishi: ilova bo‘sh turganda navbatdagi dars uchun yangi savollar tayyorlaydi (core/sync.py kabi due() va run())."""
    EVERY, AFTER_ERROR = 45, 900  # soniya

    def __init__(self, db: Database, engine: AIEngine) -> None:
        self._db, self._engine = db, engine
        self._seen, self._next, self._busy = -1, 0.0, False

    def due(self) -> bool:
        return not self._busy and time.monotonic() >= self._next and self._db.changes != self._seen and self._engine.client.has_any_key()

    def run(self) -> int:
        """Fon oqimida chaqiring. Nechta yangi savol tayyor bo‘ldi. Xato foydalanuvchini bezovta qilmaydi: keyinroq yana uriniladi."""
        self._busy, self._next = True, time.monotonic() + self.AFTER_ERROR
        try:
            changes, found, made = self._db.changes, target(self._db), 0
            if found:
                made = prepare(self._db, self._engine, *found)
            else:
                self._seen = changes  # yangi so‘z yoki natija yozilmaguncha qilinadigan ish yo‘q
            self._next = time.monotonic() + self.EVERY
            return made
        except AIError as error:
            log.info("O‘z so‘zlaringiz bilan mashq tuzilmadi: %s", error)
            return 0
        finally:
            self._busy = False


def target(db: Database) -> tuple[Lesson, list[dict]] | None:
    """Yangi savol kerak bo‘lgan birinchi dars va so‘zlari: joriy dars, bugun yoki ertaga takrorlanadigan mavzular, keyin so‘z qo‘shilgan darslar.

    So‘zning hali so‘ralmagan savoli bo‘lsa, unga yangisi tuzilmaydi. Joriy darsga oldin qo‘shilgan so‘zlar ham kiradi.
    """
    from core import repeat  # repeat shu modulga tayanadi, shuning uchun yuqorida emas

    tried = _tried(db)
    if tried["count"] >= REQUESTS_PER_DAY:
        return None
    current = Progress(db, db.level).current
    soon = [(one.level, one.lesson) for one in repeat.schedule(db, repeat.TOPIC) if one.due and (one.due - dates.today()).days <= 1]
    added = [spot.lesson for level, number in db.own_lessons() if (spot := Spot(level, number)).source]
    for place in dict.fromkeys([*([(current.level, current.number)] if current else []), *soon, *added]):
        lesson = lessons.lesson(*place)
        if lesson is None or not usable(lesson):
            continue
        words = words_for(db, lesson)
        fresh = {(row["pos"], row["article"], row["lemma"]) for row in db.own_items(lesson.level, lesson.number) if not row["used"]}
        if lesson is current and len(fresh) < WORDS_AT_ONCE:
            words += [word for word in db.own_talk_words(WORDS_AT_ONCE - len(fresh)) if word["id"] not in {one["id"] for one in words}]
        left = [word for word in words if (word["pos"], word["article"], word["lemma"]) not in fresh and _try_key(lesson, word) not in tried["words"]]
        if left:
            return lesson, left[:WORDS_AT_ONCE]
    return None


def prepare(db: Database, engine: AIEngine, lesson: Lesson, words: list[dict]) -> int:
    """AI savol tuzadi, ilova tuzilishini tekshiradi, keyin AI savolni javobini ko‘rmasdan yechadi. Javobi mos kelgani saqlanadi."""
    drafts = engine.make_own_items(lesson, words)
    checked = [found for raw in drafts if (found := _checked(raw, lesson, words))]
    good = engine.solve_own_items(lesson, [item for _place, item, _word in checked]) if checked else []
    made = [one for one, passed in zip(checked, good) if passed]
    for place, item, word in made:
        db.add_own_item(lesson.level, lesson.number, place, word, item.key, asdict(item))
    tried = _tried(db)
    db.set_setting(TRIED, json.dumps({**tried, "count": tried["count"] + 1, "words": [*tried["words"], *(_try_key(lesson, word) for word in words)]},
                                     ensure_ascii=False))
    log.info("%s, %d-dars: %d ta savol tuzildi, %d tasi tekshiruvdan o‘tdi", lesson.level, lesson.number, len(drafts), len(made))
    return len(made)


def _tried(db: Database) -> dict:
    today = dates.today().isoformat()
    saved = json.loads(db.setting(TRIED) or "{}")
    return saved if saved.get("day") == today else {"day": today, "count": 0, "words": []}


def _try_key(lesson: Lesson, word: dict) -> str:
    return f"{lesson.level}-{lesson.number} {srs.headword(word)}"


def usable(lesson: Lesson) -> list[tuple[int, Exercise]]:
    """AI o‘xshatib savol tuza oladigan mashqlar. Testning hamma savolida bo‘sh joy bo‘lsin: aks holda to‘g‘ri javobni tekshirib bo‘lmaydi."""
    return [(number, exercise) for number, exercise in enumerate(lesson.exercises, 1)
            if exercise.kind in KINDS and (exercise.kind != "choice" or all(GAP in item.prompt for item in exercise.items))]


def _checked(raw: dict, lesson: Lesson, words: list[dict]) -> tuple[int, Item, dict] | None:
    """AI tuzgan bitta savol mashq qoidasiga mosmi: so‘z ishlatilgan, o‘tilmagan so‘z yo‘q, bo‘sh joyga javob qo‘yilsa, to‘liq gap chiqadi."""
    from core import sentences  # sentences exercises orqali shu modul bilan aylanma bog‘lanmasin

    exercise = dict(usable(lesson)).get(raw.get("exercise"))
    prompt, answer, sentence, note = (re.sub(r"_{2,}", GAP, str(raw.get(key) or "").strip()) for key in ("prompt", "answer", "sentence", "note"))
    word = next((one for one in words if srs.headword(one) == str(raw.get("word", "")).partition(" (")[0].strip()), None)
    if not (exercise and word and prompt and answer and sentence) or len(prompt) > 160 or not lexicon.words_in(sentence, [word]):
        return None
    whole, kind = lexicon.tokens(sentence), exercise.kind
    if sentences.untaught("", sentence, lesson.level, lesson.number, words):
        return None
    options: tuple[str, ...] = ()
    if kind in ("choice", "fill"):
        if prompt.count(GAP) != 1 or len(answer.split()) > 3 or lexicon.tokens(exercises.CLOSED.sub("", prompt).replace(GAP, answer)) != whole:
            return None
        if kind == "choice":
            options = (answer, *(str(one).strip() for one in raw.get("wrong", [])[:2]))
            if len(options) != 3 or len({one.lower() for one in options}) != 3 or not all(options):
                return None
    elif lexicon.tokens(answer) != whole:
        return None
    elif kind == "fix":
        if lexicon.tokens(prompt) == whole or len(set(lexicon.tokens(prompt)) ^ set(whole)) > 4:
            return None
    elif len(set(lexicon.tokens(prompt)) & set(whole)) * 2 > len(set(lexicon.tokens(prompt))):
        return None  # o‘zbekcha gap o‘rniga nemischasi kelgan
    if prompt in {item.prompt for item in exercise.items}:
        return None
    return raw["exercise"], Item(kind, prompt, (answer,), options, note=note, level=lesson.level, lesson=lesson.number,
                                 title=f"{exercise.title.rstrip('.')}. {MARK}", word=word["lemma"]), word
