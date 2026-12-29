"""Ikkita video kurs. Ular darslar bilan yonma-yon, o‘z tartibida boradi.

Grammatika kursi (Feruza O‘ralova): data_seed/video/grammatika.tsv   raqam|YouTube id|nomi|darslar (A1-16, A2-15~)
Dars videosi:                       data_seed/video/darslar.tsv      daraja|dars|dars nomi|YouTube id|aniq yoki yaqin|video nomi
Darsi yo‘q videoning topshirig‘i:   data_seed/video/qoshimcha/<video raqami>.md: “after: A2-14”, “## Qoida” va “## Mashq” (Extra)
Suhbat kursi (Dilfuza Latipova):    data_seed/video/suhbat.tsv       raqam|YouTube id|nomi|mavzu fayli
                                    data_seed/video/suhbat/<raqam>.md, bitta mavzu:

    # 5 | Kasblar | Berufe
    level: A1      lesson: 6                 shu darsdan keyin tavsiya qilinadi
    video: 7 Ep79YbRCvDQ                     kursdagi raqami va YouTube id si, bir nechta bo‘lishi mumkin
    review: arbeiten, der Arzt               kursda o‘tilgan, shu mavzuda kerak bo‘ladigan so‘zlar
    ## So‘zlar                               dars faylidagi kabi (core/course.py), o‘z takrorlash jadvali bilan kartochkaga aylanadi
    ## Iboralar
    = Was sind Sie von Beruf? = Kasbingiz nima?
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import TYPE_CHECKING, Iterable

from core import config, content, course, srs
from core.course import Lesson
from core.items import GAP, Item, read_question
from core.progress import Progress
from core.video_info import video_id

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
KIND = "video"  # attempts jadvalida: darsi yo‘q videoning topshirig‘i
STEPS = "SUHBAT"  # lesson_steps jadvalida suhbat mavzulari shu “daraja” ostida saqlanadi: SUHBAT, 5, words
VIDEO, WORDS, TALK = "video", "words", "talk"
TEACHERS = {"grammar": "Feruza O‘ralova", "talk": "Dilfuza Latipova"}
PLAYLIST = "https://www.youtube.com/watch_videos?video_ids="  # shu manzil videolarni bitta vaqtinchalik pleylist qilib ochadi
PLAYLIST_SIZE = 50  # YouTube bitta manzilda bundan ko‘pini qabul qilmaydi
OFFLINE_NOTE = ("Videolar YouTube’da turadi va internet bilan ko‘riladi. YouTube qoidasi ularni boshqa ilovaga yuklab olishga ruxsat bermaydi: internetsiz "
                "ko‘rish faqat YouTube’ning o‘zidagi “Download” tugmasi (YouTube Premium) bilan bo‘ladi.")


@dataclass(frozen=True)
class Video:
    number: int
    id: str
    title: str

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.id}"


@dataclass(frozen=True)
class Place:
    """Video qaysi darsga to‘g‘ri keladi. exact=False: mavzusi yaqin, lekin aynan o‘zi emas."""
    level: str
    lesson: int
    exact: bool


@dataclass(frozen=True)
class GrammarVideo(Video):
    places: tuple[Place, ...] = ()


@dataclass(frozen=True)
class LessonVideo(Video):
    exact: bool = True


@dataclass(frozen=True)
class Extra:
    """Kursda darsi yo‘q grammatika videosiga qisqa qoida va savollar. Daraja oshishiga ta’sir qilmaydi."""
    number: int
    place: Place  # shu darsdan keyin tavsiya qilinadi
    blocks: tuple[tuple, ...]
    items: tuple[Item, ...]


@dataclass(frozen=True)
class Unit:
    """Suhbat kursining bitta mavzusi."""
    number: int
    title: str
    title_de: str
    level: str
    lesson: int
    topic: str
    videos: tuple[Video, ...]
    review: tuple[str, ...]
    words: tuple[dict, ...]
    phrases: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Opened:
    """Ochilgan kurs darsi (number: dars raqami) yoki suhbat mavzusi (unit: mavzu raqami)."""
    level: str
    number: int
    unit: int
    title: str
    title_de: str
    videos: tuple[tuple[str, str], ...]  # (manzil, nomi), birinchisi asosiy
    words: tuple[dict, ...]

    @property
    def name(self) -> str:
        return f"Suhbat, {self.unit}-mavzu. {self.title}" if self.unit else f"{self.level}, {self.number}-dars. {self.title}"


def _rows(name: str, columns: int) -> list[list[str]]:
    path = config.SEED_DIR / "video" / name
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    rows = [[part.strip() for part in line.split("|")] for line in lines if line.strip() and not line.startswith("#")]
    for row in rows:
        if len(row) != columns:
            log.error("%s: qatorda %d ta ustun bo‘lsin: %s", name, columns, "|".join(row))
    return [row for row in rows if len(row) == columns]


@lru_cache(maxsize=None)
def grammar() -> tuple[GrammarVideo, ...]:
    """Grammatika kursining hamma videolari, kursdagi tartibda."""
    return tuple(GrammarVideo(int(number), video, title, tuple(map(_place, filter(None, map(str.strip, places.split(","))))))
                 for number, video, title, places in _rows("grammatika.tsv", 4))


def _place(text: str) -> Place:
    level, _, lesson = text.rstrip("~").partition("-")
    if not lesson.isdigit():
        raise ValueError(f"dars “A2-14” ko‘rinishida yozilsin: {text}")
    return Place(level, int(lesson), not text.endswith("~"))


@lru_cache(maxsize=None)
def _of_lessons() -> dict[tuple[str, int], tuple[LessonVideo, ...]]:
    found: dict[tuple[str, int], tuple[LessonVideo, ...]] = {}
    for level, lesson, _title, video, match, name in _rows("darslar.tsv", 6):
        if video:
            number, _, title = name.partition(". ")
            found[(level, int(lesson))] = (*found.get((level, int(lesson)), ()), LessonVideo(int(number), video, title, match == "aniq"))
    return found


def of_lesson(level: str, lesson: int) -> tuple[LessonVideo, ...]:
    """Darsning videolari, birinchisi asosiy. Kursda bu mavzuga video bo‘lmasa, bo‘sh."""
    return _of_lessons().get((level, lesson), ())


@lru_cache(maxsize=None)
def extras() -> dict[int, Extra]:
    """{video raqami: topshirig‘i}. Xato fayl tashlab ketiladi va logga tushadi."""
    found = {}
    for path in sorted((config.SEED_DIR / "video" / "qoshimcha").glob("*.md")):
        try:
            found[int(path.stem)] = read_extra(path.read_text(encoding="utf-8-sig"), int(path.stem))
        except ValueError as error:
            log.error("Video topshirig‘i o‘qilmadi: %s: %s", path.name, error)
    return found


def read_extra(text: str, number: int) -> Extra:
    _head, fields, sections = _split(text)
    place = _place(fields.get("after", ["-"])[0])
    blocks = []
    for line in sections.get("Qoida", ()):
        blocks.append(("example", *_phrase(line)) if line.startswith("= ") else ("point", line.removeprefix("- ")))
    items = tuple(replace(item, prompt=item.prompt.replace("…", GAP)) for item in
                  (read_question(line, level=place.level, title="Mos javobni tanlang") for line in sections.get("Mashq", ())))
    if course.lesson(place.level, place.lesson) is None or not blocks or not items:
        raise ValueError("“after:” qatori, “## Qoida” va “## Mashq” bo‘limlari kerak")
    return Extra(number, place, tuple(blocks), items)


def _split(text: str) -> tuple[str, dict[str, list[str]], dict[str, list[str]]]:
    """Video fayli: (birinchi qator, “nomi: qiymat” maydonlari, “## ” bo‘limlari)."""
    head, *lines = (line.strip() for line in text.splitlines() if line.strip())
    fields: dict[str, list[str]] = {}
    sections: dict[str, list[str]] = {}
    rows: list[str] | None = None
    for line in lines:
        if line.startswith("## "):
            rows = sections.setdefault(line[3:], [])
        elif rows is None:
            key, _, value = line.partition(":")
            fields.setdefault(key.strip(), []).append(value.strip())
        else:
            rows.append(line)
    return head, fields, sections


# --- suhbat kursi -----------------------------------------------------------------------
@lru_cache(maxsize=None)
def units() -> tuple[Unit, ...]:
    """Suhbat mavzulari, kursdagi tartibda. Xato fayl tashlab ketiladi va logga tushadi."""
    titles = {video: title for _number, video, title, _unit in _rows("suhbat.tsv", 4)}
    found = []
    for path in sorted((config.SEED_DIR / "video" / "suhbat").glob("*.md")):
        try:
            found.append(read_unit(path.read_text(encoding="utf-8-sig"), titles))
        except ValueError as error:
            log.error("Suhbat mavzusi o‘qilmadi: %s: %s", path.name, error)
    return tuple(sorted(found, key=lambda one: one.number))


def unit(number: int) -> Unit | None:
    return next((one for one in units() if one.number == number), None)


def read_unit(text: str, titles: dict[str, str]) -> Unit:
    head, fields, sections = _split(text)
    match = re.fullmatch(r"# (\d+) \| (.+?) \| (.+)", head)
    if not match:
        raise ValueError("birinchi qator “# raqam | nomi | nemischa nomi” bo‘lsin")
    level, number = fields.get("level", [""])[0], fields.get("lesson", [""])[0]
    lesson = course.lesson(level, int(number)) if level in content.LEVELS and number.isdigit() else None
    if lesson is None or not fields.get("video"):
        raise ValueError("“level:”, “lesson:” va kamida bitta “video:” kerak")
    videos = []
    for value in fields["video"]:
        place, _, video = value.partition(" ")
        videos.append(Video(int(place), video, titles.get(video, match.group(2))))
    words = tuple({**_word(line, level, lesson.topic), "lesson": 0, "unit": int(match.group(1))} for line in sections.get("So‘zlar", ()))
    phrases = tuple(_phrase(line) for line in sections.get("Iboralar", ()))
    review = tuple(part.strip() for part in ", ".join(fields.get("review", ())).split(",") if part.strip())
    return Unit(int(match.group(1)), match.group(2), match.group(3), level, lesson.number, lesson.topic, tuple(videos), review, words, phrases)


def _word(line: str, level: str, topic: str) -> dict:
    """Dars faylidagi so‘z qatori. Ko‘pligi yo‘q otda (die Schweiz) shu ustun bo‘sh turadi."""
    parts = [part.strip() for part in line.split("|")]
    if parts[0] == "n" and len(parts) > 3:
        parts[3] = parts[3] or srs.NO_PLURAL
    return course.read_word("|".join(parts), level, topic)


def _phrase(line: str) -> tuple[str, str]:
    german, _, uzbek = (part.strip() for part in line.removeprefix("= ").partition(" = "))
    if not german or not uzbek:
        raise ValueError(f"ibora “= nemischa = o‘zbekcha” ko‘rinishida bo‘lsin: {line}")
    return german, uzbek


def is_ready(one: Unit | Place, db: Database) -> bool:
    """Suhbat mavzusining so‘z va grammatikasi kursda o‘tilganmi. Darsi yo‘q video ham shu darsdan keyin tavsiya qilinadi."""
    if one.level != db.level:
        return one.level in content.levels_up_to(db.level)
    progress = Progress(db, one.level)
    return all(progress.finished(lesson) for lesson in progress.lessons if lesson.number <= one.lesson)


def step_done(steps: dict[int, dict[str, int]], one: Unit) -> bool:
    """Mavzu o‘tilganmi: videosi ko‘rilgan, so‘zlari yodlangan. steps: db.lesson_steps(STEPS). Ustoz bilan suhbat ixtiyoriy."""
    done = steps.get(one.number, {})
    return VIDEO in done and (WORDS in done or not one.words)


def suggestion(db: Database) -> Unit | None:
    """Navbatdagi suhbat mavzusi: tartib bo‘yicha birinchi o‘tilmagani, kurs unga yetib kelgan bo‘lsa."""
    steps = db.lesson_steps(STEPS)
    return next((one for one in units() if not step_done(steps, one) and is_ready(one, db)), None)


def place(one: GrammarVideo) -> Place:
    """Video kursning qayeriga to‘g‘ri keladi. Darsi bo‘lmasa, topshirig‘i qaysi darsdan keyin turadi."""
    return one.places[0] if one.places else extras()[one.number].place


def next_grammar(db: Database) -> GrammarVideo | None:
    """Navbatdagi grammatika videosi: avval joriy darsniki, keyin shu darajadagilar, keyin qolganlari, kursdagi tartibda."""
    watched, lesson = db.watched_urls(), Progress(db, db.level).current
    left = [one for one in grammar() if one.url not in watched]
    main = of_lesson(lesson.level, lesson.number)[:1] if lesson else ()
    return (next((one for one in left if one.id in {video.id for video in main}), None)
            or next((one for one in left if place(one).level == db.level), None) or next(iter(left), None))


def extra_scores(db: Database) -> dict[int, int]:
    """{video raqami: topshirig‘ining eng yaxshi natijasi}"""
    best: dict[int, int] = {}
    for row in db.attempts(KIND, limit=2000):
        best[row["payload"]["video"]] = max(row["score"], best.get(row["payload"]["video"], 0))
    return best


def next_extra(db: Database) -> GrammarVideo | None:
    """Kursda darsi yo‘q, lekin vaqti kelgan video: topshirig‘i hali bajarilmagan birinchisi."""
    done = extra_scores(db)
    return next((one for one in grammar() if one.number in extras() and one.number not in done and is_ready(extras()[one.number].place, db)), None)


def own(db: Database, level: str = "", watched: int | None = None) -> list[dict]:
    """Foydalanuvchining o‘zi qo‘shgan videolari. Kurslardagi videolar alohida ko‘rsatiladi, eskisining konspekti bo‘lsa, u ham qoladi."""
    known = urls()
    return [row for row in db.videos(level=level, watched=watched) if row["url"] not in known and (not row["lesson"] or row["notes"])]


# --- ochilgan darslar ---------------------------------------------------------------------
def opened(db: Database) -> list[Opened]:
    """Hozirgacha ochilgan hamma darslar, kursdagi tartibda. Yuqori darajaning darsi faqat boshlangan bo‘lsa kiradi."""
    reached, found = content.levels_up_to(db.level), []
    for level in content.LEVELS:
        progress = Progress(db, level)
        for lesson in progress.lessons:
            if progress.is_open(lesson) and (level in reached or progress.done.get(lesson.number, {}).keys() - {VIDEO}):
                found.append(Opened(level, lesson.number, 0, lesson.title, lesson.title_de, _videos_of(db, lesson), lesson.words))
    return found


def opened_units(db: Database) -> list[Opened]:
    """Boshlangan yoki kerakli darslari o‘tilgan suhbat mavzulari."""
    steps = db.lesson_steps(STEPS)
    return [Opened(one.level, one.lesson, one.number, one.title, one.title_de, tuple((video.url, video.title) for video in one.videos), one.words)
            for one in units() if steps.get(one.number) or is_ready(one, db)]


def _videos_of(db: Database, lesson: Lesson) -> tuple[tuple[str, str], ...]:
    course_videos = of_lesson(lesson.level, lesson.number)
    if course_videos:
        return tuple((one.url, one.title) for one in course_videos)
    own_video = db.lesson_video(lesson.level, lesson.number)  # foydalanuvchi o‘zi biriktirgan
    return ((own_video["url"], own_video["title"]),) if own_video else ()


def playlists(addresses: Iterable[str]) -> list[str]:
    """Shu videolarni ketma-ket ochadigan manzillar, har birida PLAYLIST_SIZE tagacha. Takrorlangan video bir marta kiradi."""
    ids = list(dict.fromkeys(filter(None, map(video_id, addresses))))
    parts = [ids[at:at + PLAYLIST_SIZE] for at in range(0, len(ids), PLAYLIST_SIZE)]
    return [PLAYLIST + ",".join(part) if len(part) > 1 else f"https://www.youtube.com/watch?v={part[0]}" for part in parts]


def urls() -> set[str]:
    """Ikkala kursdagi hamma videolar: foydalanuvchi o‘zi qo‘shganlaridan ajratish uchun."""
    return {video.url for video in (*grammar(), *(video for one in units() for video in one.videos))}


def seed_words() -> list[dict]:
    return [word for one in units() for word in one.words]
