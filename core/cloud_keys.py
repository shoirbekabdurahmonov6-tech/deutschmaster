"""AI kalitlarini foydalanuvchining o‘z Google Drive’i orqali boshqa qurilmasiga o‘tkazish: kalit bir marta joylanadi.

Kalitlar bulutdagi nusxaning "keys" qismida, faqat shu ilova ko‘radigan yashirin papkada turadi: {"GEMINI_API_KEY": [kalit, vaqt], …}.
"switch" yozuvi sozlamaning o‘zi: bir qurilmada o‘chirilsa, kalitlar Drive’dan o‘chadi va boshqa qurilmalar ham ularni qayta yozmaydi.

Qoidalar: keyinroq kiritilgan kalit ustun turadi. Bo‘sh kalit bulutdagini o‘chirmaydi, ataylab o‘chirilgan kalit esa shu qurilmaga qaytib kelmaydi.
Kalit qiymati jurnalga yozilmaydi.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from dotenv import dotenv_values

from core import config
from core.database import Database

SWITCH = "switch"
TIMES = "cloud_keys_at"  # {nom: {"at": vaqt, "cleared": o‘chirilgan}}, shu qurilmaning o‘zida turadi


def names() -> list[str]:
    return [provider["env_key"] for provider in config.models()["providers"].values()]


def enabled(db: Database) -> bool:
    return db.setting("cloud_keys") == "1"


def switch(db: Database, on: bool) -> None:
    db.set_setting("cloud_keys", "1" if on else "0")
    _note(db, SWITCH, _now())


def save(db: Database, name: str, value: str) -> None:
    """Foydalanuvchi kalit kiritdi yoki o‘chirdi. Sahifalar kalitni faqat shu yerdan saqlaydi."""
    value = "".join(value.split())
    config.save_api_key(name, value)
    _note(db, name, _now(), cleared=not value)


def merge(db: Database, remote: object) -> bool:
    """Bulutdagi yangiroq kalitlarni oladi. True: shu qurilmaga yangi kalit keldi."""
    found = _clean(remote)
    if SWITCH in found and found[SWITCH][1] > _times(db).get(SWITCH, {}).get("at", ""):
        db.set_setting("cloud_keys", "1" if found[SWITCH][0] == "1" else "0")
        _note(db, SWITCH, found[SWITCH][1])
    if not enabled(db):
        return False
    arrived = False
    for name in names():
        value, moment = found.get(name, ("", ""))
        own, own_moment = _own(db, name)
        if value and moment > own_moment:
            _note(db, name, moment)
            if value != own:
                config.save_api_key(name, value)
                arrived = True
    return arrived


def dump(db: Database, remote: object) -> dict[str, list[str]]:
    """Bulutga yoziladigan qism. Bu qurilmada kalit bo‘lmasa, bulutdagisi o‘z holicha qoladi."""
    moment = _times(db).get(SWITCH, {}).get("at", "")
    result = {SWITCH: ["1" if enabled(db) else "0", moment]} if moment else {}
    if not enabled(db):
        return result
    found = _clean(remote)
    for name in names():
        own = _own(db, name)
        if own[0]:
            result[name] = list(own)
        elif name in found:
            result[name] = list(found[name])
    return result


def _own(db: Database, name: str) -> tuple[str, str]:
    """Shu qurilmadagi kalit va u kiritilgan vaqt. 2.8.0 dan oldin kiritilganining vaqti .env faylidan olinadi."""
    note = _times(db).get(name, {})
    value = (dotenv_values(config.ENV_PATH).get(name) or "").strip() if config.ENV_PATH.exists() else ""
    if value:
        return value, note.get("at") or _iso(config.ENV_PATH.stat().st_mtime)
    return "", note.get("at", "") if note.get("cleared") else ""


def _clean(remote: object) -> dict[str, tuple[str, str]]:
    """Bulutdan kelgan matn .env ga yoziladi, shuning uchun faqat kalitga o‘xshagani qabul qilinadi."""
    result = {}
    for name, entry in remote.items() if isinstance(remote, dict) else ():
        if not (isinstance(entry, list) and len(entry) == 2 and all(isinstance(part, str) for part in entry)):
            continue
        if name == SWITCH or name in names() and re.fullmatch(r"[A-Za-z0-9._:\-]{8,300}", entry[0]):
            result[name] = (entry[0], entry[1])
    return result


def _times(db: Database) -> dict[str, dict]:
    return json.loads(db.setting(TIMES) or "{}")


def _note(db: Database, name: str, moment: str, cleared: bool = False) -> None:
    db.set_setting(TIMES, json.dumps(_times(db) | {name: {"at": moment, "cleared": cleared}}))


def _now() -> str:
    return _iso(datetime.now().timestamp())


def _iso(moment: float) -> str:
    """Hamma qurilmada bir xil soat (UTC), shunda vaqtlar matn sifatida solishtiriladi."""
    return datetime.fromtimestamp(moment, timezone.utc).isoformat(timespec="seconds")
