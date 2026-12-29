"""“Mening kitoblarim”: foydalanuvchi qo‘shgan fayllar va har birida to‘xtagan joyi.

Fayl data/kitoblar/ ga nusxalanadi: asl fayl ko‘chirilsa ham kitob ochiladi. O‘qilgan joy bazadagi books jadvalida turadi.
Fayllar bulutga yuborilmaydi: ular katta va mualliflik huquqi bilan himoyalangan bo‘lishi mumkin.
"""
from __future__ import annotations

import filecmp
import logging
import re
import shutil
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from core import config, ebooks
from core.library import Book, BookError, Chapter

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
PDF = ".pdf"
SUFFIXES = (PDF, *ebooks.READERS)
ID = "own/"  # Book.id tayyor kitobnikidan shu bilan farq qiladi


def folder() -> Path:
    return config.DATA_DIR / "kitoblar"


def path(file: str) -> Path:
    return folder() / file


def add(db: Database, source: Path) -> dict:
    """Kitobni javonga qo‘yadi va bazadagi yozuvini qaytaradi. Buzilgan fayl qo‘shilmaydi. Fon oqimida chaqiring."""
    if source.suffix.lower() not in SUFFIXES:
        raise BookError(f"Bu turdagi fayl ochilmaydi. {ebooks.FILE_KINDS} fayl tanlang.")
    if not source.is_file():
        raise BookError("Fayl topilmadi.")
    title, author = _clean_name(source), ""
    if source.suffix.lower() == PDF:
        if source.stat().st_size > ebooks.MAX_FILE * 5 or b"%PDF" not in _head(source):
            raise BookError("Bu fayl PDF emas yoki juda katta.")
    else:
        found = ebooks.load(source)
        title, author = found.title if found.title != source.stem.replace("_", " ") else title, found.author
    target = _place_for(source)
    if not target.exists():
        folder().mkdir(parents=True, exist_ok=True)
        draft = target.with_name(target.name + ".tmp")
        shutil.copyfile(source, draft)
        draft.replace(target)
    db.add_book(target.name, title, author)
    return db.book(target.name)


def _head(source: Path) -> bytes:
    with source.open("rb") as file:
        return file.read(1024)


def _clean_name(source: Path) -> str:
    """“menschen_a1-kursbuch (1).pdf” -> menschen a1-kursbuch"""
    name = re.sub(r"\s*\(\d+\)$", "", source.stem.removesuffix(".fb2").replace("_", " "))
    return " ".join(name.split()) or source.name


def _place_for(source: Path) -> Path:
    """Shu fayl javonda bo‘lsa, o‘sha. Nomi bir xil boshqa kitob bo‘lsa, yangisiga raqam qo‘shiladi."""
    number, target = 1, folder() / source.name
    while target.exists() and not filecmp.cmp(source, target, shallow=False):
        number += 1
        target = folder() / f"{source.stem} ({number}){source.suffix}"
    return target


def books(db: Database) -> list[dict]:
    """Javondagi kitoblar, oxirgi ochilgani birinchi. Fayli yo‘qolganlari ko‘rinmaydi."""
    return [row for row in db.books() if path(row["file"]).is_file()]


def remove(db: Database, file: str) -> None:
    db.delete_book(file)
    path(file).unlink(missing_ok=True)


def is_pdf(row: dict) -> bool:
    return row["file"].lower().endswith(PDF)


def unit(row: dict) -> str:
    """Kitob nimalardan iborat: PDF sahifalardan, qolganlari boblardan."""
    return "sahifa" if is_pdf(row) else "bob"


def share(row: dict) -> float:
    """Kitobning qancha qismi o‘qilgan: 0 dan 1 gacha."""
    return min(1.0, (row["chapter"] - 1 + row["place"]) / max(1, row["total"]))


def load(row: dict, level: str) -> Book:
    """Kitobni o‘qish oynasi tushunadigan ko‘rinishda ochadi. Katta kitobda bir necha soniya ketadi: fon oqimida chaqiring."""
    file = path(row["file"])
    return Book(ID + row["file"], level, row["title"], "", 0, row["author"], "", "book-open", _chapters(file, file.stat().st_mtime_ns), ())


@lru_cache(maxsize=3)
def _chapters(file: Path, _changed: int) -> tuple[Chapter, ...]:
    return ebooks.load(file).chapters


def bring(other_data: Path) -> None:
    """Eski ilova papkasidagi kitob fayllarini shu yerga nusxalaydi (core/upgrade.py). Bittasi ko‘chmasa, qolganlari ko‘chaveradi."""
    for source in (other_data / "kitoblar").glob("*"):
        target = path(source.name)
        if source.is_file() and not target.exists() and source.suffix.lower() in SUFFIXES:
            try:
                folder().mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            except OSError:
                log.exception("Kitob ko‘chirilmadi: %s", source.name)


def suggestion(db: Database) -> dict | None:
    """Oxirgi ochilgan va hali tugamagan kitob."""
    return next((row for row in books(db) if row["opened_at"] and share(row) < 0.99), None)
