"""Lug‘atni PDF qilish: qaysi so‘zlar olinadi va ular qanday bo‘limlarga ajratiladi. Faylning o‘zini core/pdf.py yozadi.

    choices(db, "A1")            tanlash oynasi uchun: qamrovlar va har birida nechta so‘z borligi
    make(db, OPENED)             tayyor PDF, faylga yozish yoki ulashish mumkin
    file_name(OPENED)            tavsiya qilinadigan fayl nomi
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterable

from core import content, course, dates, own_words, srs, videos
from core.pdf import ARTICLE, BLACK, Cell, Pdf

if TYPE_CHECKING:
    from core.database import Database

OPENED, LEVEL, ALL, MISTAKES, OWN = "opened", "level", "all", "mistakes", "own"
TITLES = {OPENED: "Ochilgan darslar", LEVEL: "Bitta daraja", ALL: "Hamma so‘zlar", MISTAKES: "Xatolar banki", OWN: "O‘zim qo‘shganlarim"}
FILES = {OPENED: "ochilgan_darslar", LEVEL: "lugat", ALL: "lugat_hammasi", MISTAKES: "xatolar", OWN: "mening_sozlarim"}
COLUMNS = [("Nemischa", 0.36), ("O‘zbekcha", 0.27), ("Misol", 0.37)]
LIMIT = 100_000


@dataclass(frozen=True)
class Choice:
    scope: str
    title: str
    note: str
    count: int  # so‘zlar soni


@dataclass(frozen=True)
class Section:
    title: str
    note: str
    videos: tuple[tuple[str, str], ...]
    words: tuple[dict, ...]


def choices(db: Database, level: str) -> list[Choice]:
    """level: “Bitta daraja” uchun tanlangani."""
    lessons, units = videos.opened(db), videos.opened_units(db)
    counts = {OPENED: sum(len(one.words) + len(_mine(db, one)) for one in (*lessons, *units)), LEVEL: len(_words(db, LEVEL, level)), ALL: len(_words(db, ALL)),
              MISTAKES: len(_words(db, MISTAKES)), OWN: len(_words(db, OWN))}
    talks = f", {len(units)} ta suhbat mavzusi" if units else ""
    notes = {OPENED: f"{len(lessons)} ta dars{talks}: har birining videosi (havola) va so‘zlari", LEVEL: f"{level}: hamma darslar va suhbat mavzularining so‘zlari",
             ALL: f"{content.LEVELS[0]} dan {content.LEVELS[-1]} gacha, darslar bo‘yicha", MISTAKES: "Hozir qayta-qayta so‘ralayotgan so‘zlar",
             OWN: "Darsda, videoda, kitobda yoki suhbatda o‘zingiz qo‘shgan so‘zlar"}
    return [Choice(scope, title, notes[scope], counts[scope]) for scope, title in TITLES.items()]


def make(db: Database, scope: str, level: str = "") -> bytes:
    found = _sections(db, scope, level)
    count = sum(len(one.words) for one in found)
    if not count:
        raise ValueError("Bu ro‘yxatda hozircha so‘z yo‘q.")
    page = Pdf(f"{level} lug‘ati" if scope == LEVEL else TITLES[scope])
    page.text(f"{count} ta so‘z. {dates.uz_date(dates.today())}")
    if scope == OPENED:
        _playlists(page, "Dars videolarini ketma-ket ochish (YouTube)", videos.opened(db))
        _playlists(page, "Suhbat videolarini ketma-ket ochish (YouTube)", videos.opened_units(db))
    for one in found:
        page.heading(one.title, one.note)
        for address, title in one.videos:
            page.text(f"Video: {title}", url=address)
        if one.words:
            page.table(COLUMNS, map(_row, one.words))
    return page.bytes()


def file_name(scope: str, level: str = "") -> str:
    middle = f"{level}_{FILES[scope]}" if scope == LEVEL else FILES[scope]
    return f"DeutschMaster_{middle}_{dates.today().isoformat()}.pdf"


def _playlists(page: Pdf, text: str, lessons: list[videos.Opened]) -> None:
    links = videos.playlists(address for one in lessons for address, _title in one.videos)
    for number, link in enumerate(links, 1):
        page.text(f"{text}, {number}-qism" if len(links) > 1 else text, url=link)


def _row(word: dict) -> list[str | Cell]:
    return [Cell(srs.full_form(word), bold=True, color=ARTICLE.get(word["article"], BLACK)), word["uz"], Cell(word["example_de"], note=word["example_uz"])]


# --- so‘zlar va bo‘limlar -------------------------------------------------------------------
def _words(db: Database, scope: str, level: str = "") -> list[dict]:
    if scope == MISTAKES:
        return db.recent_mistakes(LIMIT)
    rows = [word for one in ([level] if scope == LEVEL else content.LEVELS) for word in db.words(level=one, limit=LIMIT)]
    linked = db.own_places() if scope == OWN else {}
    return [word for word in rows if word["source"] != "seed" or (word["pos"], word["article"], word["lemma"]) in linked] if scope == OWN else rows


def _mine(db: Database, one: videos.Opened) -> list[dict]:
    return own_words.mine(db, own_words.of_unit(one.unit) if one.unit else own_words.of_lesson(one.level, one.number))


def _sections(db: Database, scope: str, level: str) -> list[Section]:
    if scope == OPENED:
        sections = []
        for one in (*videos.opened(db), *videos.opened_units(db)):
            sections.append(Section(one.name, one.title_de, one.videos, one.words))
            if mine := _mine(db, one):
                sections.append(Section("Mening so‘zlarim", one.name, (), tuple(mine)))
        return sections
    words = _words(db, scope, level)
    return _by_topic(words) if scope in (MISTAKES, OWN) else _by_lesson(words)


def _by_lesson(words: list[dict]) -> list[Section]:
    """Avval darajaning darslari, keyin suhbat mavzulari va darsga kirmagan so‘zlar."""
    groups: dict[tuple, list[dict]] = {}
    for word in sorted(words, key=lambda word: word["id"]):  # darsdagi tartibda
        lesson, unit = word["lesson"], word["unit"]
        place = (0, lesson) if lesson else (1, unit) if unit else (2, 0)
        groups.setdefault((content.LEVELS.index(word["level"]), *place), []).append(word)
    return [Section(_name(content.LEVELS[at], kind, number), "", (), tuple(rows)) for (at, kind, number), rows in sorted(groups.items())]


def _name(level: str, kind: int, number: int) -> str:
    if kind == 0:
        lesson = course.lesson(level, number)
        return f"{level}, {number}-dars. {lesson.title}" if lesson else f"{level}, {number}-dars"
    unit = videos.unit(number) if kind == 1 else None
    return f"{level}, suhbat, {number}-mavzu. {unit.title}" if unit else f"{level}, boshqa so‘zlar"


def _by_topic(words: Iterable[dict]) -> list[Section]:
    groups: dict[str, list[dict]] = {}
    for word in words:
        groups.setdefault(word["topic"], []).append(word)
    return [Section(name, "", (), tuple(groups[topic])) for topic, name in content.TOPICS.items() if topic in groups]
