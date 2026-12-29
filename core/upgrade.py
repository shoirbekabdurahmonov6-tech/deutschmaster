"""Yangi versiyaga o‘tish.

tidy: ZIP eski papka ustiga ochilgan, endi ishlatilmaydigan fayllar eski_versiya/ papkasiga ko‘chadi (data/ va .env ga tegilmaydi).
previous, adopt: birinchi ochilish, natijalar va kalitlar eski papkadan nusxalanadi. ZIP versiya eski papkani yonidan, o‘rnatilgan .exe
esa eslatma jadvalidan, ish stoli, yuklamalar, hujjatlar va disklardan qidiradi.
join: Sozlamalarda qo‘lda ko‘rsatilgan papkadagi natijalar hozirgilariga qo‘shiladi.
Eski papkada hech narsa o‘zgarmaydi va o‘chirilmaydi.
"""
from __future__ import annotations

import ctypes
import logging
import os
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from dotenv import dotenv_values

from core import config, merge, reminders, shelf
from core.database import Database

log = logging.getLogger(__name__)
# 1.x versiyada ildiz papkada turgan, 2.0 da core/ va ui/ ga ko‘chgan yoki almashgan fayllar.
OBSOLETE = (
    "ai_client.py", "ai_engine.py", "background.py", "config.py", "content.py", "database.py", "importer.py", "schemas.py", "srs.py",
    "tts_stt.py", "video_info.py", "modes.json", "assets/avatars/coach", "assets/avatars/friend", "assets/avatars/teacher",
)


def tidy() -> list[str]:
    """Ko‘chirilgan fayllar ro‘yxatini qaytaradi."""
    moved = []
    for name in OBSOLETE:
        source, target = config.PROJECT_DIR / name, config.PROJECT_DIR / "eski_versiya" / name
        if config.FROZEN or not source.exists():
            continue
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                shutil.rmtree(target) if target.is_dir() else target.unlink()
            shutil.move(str(source), str(target))
            moved.append(name)
        except OSError:
            log.exception("Eski fayl ko‘chirilmadi: %s", name)
    return moved


def previous() -> Path | None:
    """Bu versiyada natijalar hali yo‘q bo‘lsa, eski ilova papkasi (bir nechta bo‘lsa, eng oxirgi ishlatilgani)."""
    if config.DB_PATH.exists():
        return None
    if config.FROZEN:
        registered = reminders.scheduled_folder()
        places, depths = _usual_places(), ("DeutschMaster*/", "DeutschMaster*/DeutschMaster*/", "*/DeutschMaster*/")
        found = {registered: _last_used(registered)} if registered and _last_used(registered) else {}
    else:
        places, depths, found = [config.HOME_DIR.parent, config.HOME_DIR.parent.parent], ("", "DeutschMaster*/", "DeutschMaster*/DeutschMaster*/"), {}
    for place in places:
        try:
            for database in (path for depth in depths for path in place.glob(f"{depth}data/{config.DB_PATH.name}")):
                found[database.parent.parent] = _last_used(database.parent.parent)
        except OSError:
            log.exception("Papka to‘liq qidirilmadi: %s", place)
    return max(found, key=found.get, default=None)


def _last_used(folder: Path) -> float:
    """0 — bu papkada ilova bazasi yo‘q."""
    database = folder / "data" / config.DB_PATH.name
    return database.stat().st_mtime if database.is_file() else 0.0


def _usual_places() -> list[Path]:
    """ZIP odatda ochiladigan joylar: foydalanuvchi papkalari (OneDrive’dagisi ham) va kompyuterning ichki disklari."""
    homes = [Path.home(), *([Path(os.environ["OneDrive"])] if os.environ.get("OneDrive") else [])]
    drives = [Path(name) for name in os.listdrives() if ctypes.windll.kernel32.GetDriveTypeW(name) == 3]
    return [*homes, *(home / name for home in homes for name in ("Desktop", "Downloads", "Documents")), *drives]


def adopt(folder: Path) -> None:
    """Baza oxirida bir harakatda joyiga qo‘yiladi: yarim ko‘chgan holat bo‘lmaydi."""
    draft = config.DB_PATH.with_suffix(".nusxa")
    _copy_database(folder, draft)
    _copy_keys(folder)
    shelf.bring(folder / "data")
    draft.replace(config.DB_PATH)


def join(db: Database, folder: Path) -> None:
    """Boshqa papkadagi natijalarni hozirgilariga qo‘shadi. Eski bazaning nusxasi bilan ishlaydi, o‘ziga tegmaydi."""
    if not _last_used(folder):
        raise ValueError("Bu papkada ilova natijalari topilmadi. Ichida “data” papkasi bor DeutschMaster papkasini tanlang.")
    with tempfile.TemporaryDirectory() as place:
        copy = Path(place) / config.DB_PATH.name
        _copy_database(folder, copy)
        with closing(Database(copy)) as old:
            merge.merge(db, merge.dump(old))
            for book in old.books():
                db.add_book(book["file"], book["title"], book["author"])
    _copy_keys(folder)
    shelf.bring(folder / "data")


def _copy_database(folder: Path, target: Path) -> None:
    with closing(sqlite3.connect(folder / "data" / config.DB_PATH.name)) as old, closing(sqlite3.connect(target)) as new:
        old.backup(new)


def _copy_keys(folder: Path) -> None:
    for name, value in dotenv_values(folder / ".env").items():
        if value and not config.api_key(name):
            config.save_api_key(name, value)
