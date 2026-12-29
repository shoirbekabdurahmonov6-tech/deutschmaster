"""Yangi versiya: bor-yo‘qligini bilish va faylini yuklash. O‘rnatish har platformaning o‘zida (Windows: ui/updater.py).

Versiyalar GitHub’dagi ochiq omborning “Releases” sahifasida turadi (config.UPDATE_PAGE). Har versiya v<versiya> yorlig‘i bilan chiqadi va
unda yangilanish.json bo‘ladi, uni tools/nashr.py yozadi:

    {"version": "2.9.0", "notes": ["Nima yangi, bir gapda"],
     "files": {"windows": {"name": "DeutschMaster_AI_2.9.0_ornatish.exe", "size": 123, "sha256": "…"}, "android": {…}}}

Fayl manzili ro‘yxatdan olinmaydi, u doim config.UPDATE_PAGE dan tuziladi: ilova boshqa saytdan hech narsa yuklamaydi.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from core import config

log = logging.getLogger(__name__)
LIST_NAME = "yangilanish.json"
SUFFIX = {"windows": ".exe", "android": ".apk"}
PART = ".qism"  # hali to‘liq yuklanmagan yoki tekshirilmagan fayl
TIMEOUT = (10, 30)
LIST_LIMIT, FILE_LIMIT = 100_000, 500_000_000  # bayt
NOTES, NOTE_LENGTH = 5, 160
ROOM = 6  # yuklangan fayl ochilib o‘rnatilganda necha baravar joy egallaydi
BLOCK = 256 * 1024


class UpdateError(Exception):
    """Matni foydalanuvchiga shundayligicha ko‘rsatiladi. kind: offline, missing, broken, room, other."""

    def __init__(self, text: str, kind: str = "other") -> None:
        super().__init__(text)
        self.kind = kind


@dataclass(frozen=True)
class Update:
    version: str
    notes: tuple[str, ...]
    name: str
    url: str
    size: int
    sha256: str


def numbers(version: str) -> tuple[int, ...]:
    """“2.10.0” 2.9.0 dan yangi: qismlar son sifatida solishtiriladi, oxiridagi nollar ahamiyatsiz."""
    if not re.fullmatch(r"\d{1,4}(\.\d{1,4}){1,3}", version):
        raise ValueError(f"Versiya raqami noto‘g‘ri: {version[:40]!r}")
    parts = [int(part) for part in version.split(".")]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def check(platform: str, current: str = config.APP_VERSION) -> Update | None:
    """Shu platforma (“windows”, “android”) uchun yangi versiya yoki None. Fon oqimida chaqiring."""
    try:
        with requests.get(f"{config.UPDATE_PAGE}/latest/download/{LIST_NAME}", timeout=TIMEOUT, stream=True) as response:
            if response.status_code == 404:
                raise UpdateError("Yangi versiyalar sahifasi topilmadi. Birozdan keyin qayta urinib ko‘ring.", "missing")
            if not response.ok:
                raise UpdateError(f"Yangi versiyalar sahifasi javob bermadi ({response.status_code}). Birozdan keyin qayta urinib ko‘ring.")
            content = b""
            for block in response.iter_content(BLOCK):
                content += block
                if len(content) > LIST_LIMIT:
                    raise _broken_list("juda katta")
    except requests.RequestException as error:
        raise _offline(error) from error
    return read_list(content, platform, current)


def read_list(content: bytes, platform: str, current: str = config.APP_VERSION) -> Update | None:
    """yangilanish.json ni o‘qiydi. Noma’lum maydonlar e’tiborsiz qoladi, kerakligi noto‘g‘ri bo‘lsa UpdateError."""
    try:
        data = json.loads(content.decode("utf-8-sig"))
        version, file = data["version"], data["files"].get(platform)
        if file is None or numbers(version) <= numbers(current):
            return None
        name, size, digest = file["name"], int(file["size"]), file["sha256"].lower()
        notes = tuple(str(note).strip()[:NOTE_LENGTH] for note in data.get("notes", [])[:NOTES] if str(note).strip())
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise _broken_list(repr(error)) from error
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}", name) or not name.endswith(SUFFIX[platform]):
        raise _broken_list(f"fayl nomi {name[:60]!r}")
    if not 0 < size <= FILE_LIMIT or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise _broken_list("hajm yoki sha256")
    return Update(version, notes, name, f"{config.UPDATE_PAGE}/download/v{version}/{name}", size, digest)


def download(update: Update, folder: Path, on_progress: Callable[[float], None] | None = None,
             cancelled: Callable[[], bool] | None = None) -> Path | None:
    """Faylni folder ichiga yuklab, sha256 mos kelsagina asl nomini beradi. Bekor qilinsa None. Fon oqimida chaqiring.

    on_progress 0 dan 1 gacha ulush oladi. Yuklash uzilsa yoki bekor qilinsa, keyingi safar qolgan joyidan davom etadi.
    """
    folder.mkdir(parents=True, exist_ok=True)
    target, part = folder / update.name, folder / (update.name + PART)
    tidy(folder, keep=update)
    if _matches(target, update):
        return target
    if shutil.disk_usage(folder).free < update.size * ROOM:
        raise UpdateError(f"Diskda joy yetmaydi: yangilash uchun {update.size * ROOM // 1_000_000} MB bo‘sh joy kerak.", "room")
    done = part.stat().st_size if part.exists() else 0
    if done > update.size:
        part.unlink()
        done = 0
    if done < update.size and not _fetch(update, part, done, on_progress, cancelled or (lambda: False)):
        return None
    if not _matches(part, update):
        part.unlink(missing_ok=True)
        raise UpdateError("Yuklangan fayl to‘liq emas yoki o‘zgargan, shuning uchun o‘rnatilmadi. Qayta urinib ko‘ring.", "broken")
    part.replace(target)
    return target


def tidy(folder: Path, keep: Update | None = None) -> None:
    """Oldingi versiyalarning o‘rnatgichlari joy egallab yotmasin. Papkada faqat yangilanish fayllari turishi kerak."""
    names = {keep.name, keep.name + PART} if keep else set()
    for path in folder.glob("*") if folder.exists() else ():
        if path.is_file() and path.name not in names:
            try:
                path.unlink()
            except OSError:  # o‘rnatgich hali ishlayapti, keyingi safar o‘chadi
                log.info("Eski o‘rnatgich o‘chirilmadi: %s", path.name)


def _fetch(update: Update, part: Path, done: int, on_progress: Callable[[float], None] | None, cancelled: Callable[[], bool]) -> bool:
    """Bekor qilinsa False."""
    headers = {"Accept-Encoding": "identity"} | ({"Range": f"bytes={done}-"} if done else {})
    try:
        with requests.get(update.url, headers=headers, timeout=TIMEOUT, stream=True) as response:
            if not response.ok:
                log.warning("Yangi versiya yuklanmadi: %s %s", response.status_code, update.url)
                raise UpdateError(f"Yangi versiya fayli yuklanmadi ({response.status_code}). Birozdan keyin qayta urinib ko‘ring.")
            if response.status_code != 206:  # server qolgan qismini emas, butun faylni berdi
                done = 0
            with part.open("ab" if done else "wb") as file:
                for block in response.iter_content(BLOCK):
                    if cancelled():
                        return False
                    done += len(block)
                    if done > update.size:
                        break  # e’lon qilinganidan katta fayl: sha256 baribir mos kelmaydi
                    file.write(block)
                    if on_progress:
                        on_progress(done / update.size)
    except requests.RequestException as error:
        raise _offline(error) from error
    if done < update.size:
        raise _offline("fayl oxirigacha kelmadi")
    return True


def _matches(path: Path, update: Update) -> bool:
    return path.exists() and path.stat().st_size == update.size and digest(path) == update.sha256


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _offline(error: object) -> UpdateError:
    log.info("Yangilanish: aloqa yo‘q: %s", error)
    return UpdateError("Internetga ulanib bo‘lmadi. Aloqani tekshirib, qayta urinib ko‘ring.", "offline")


def _broken_list(reason: str) -> UpdateError:
    log.warning("yangilanish.json noto‘g‘ri: %s", reason)
    return UpdateError("Yangi versiya haqidagi ma’lumot buzilgan. Birozdan keyin qayta urinib ko‘ring.", "broken")
