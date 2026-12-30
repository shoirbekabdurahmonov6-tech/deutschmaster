"""Umumiy holat: papkalar, baza, AI, bulut va @api bilan e’lon qilingan funksiyalar ro‘yxati.

start() ilova ochilganda bir marta chaqiriladi (MainActivity.java yoki dev_server.py), keyin har so‘rov call() orqali keladi.
"""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger("mobile")
METHODS: dict[str, Callable[..., Any]] = {}


class State:
    db: Any = None
    client: Any = None
    engine: Any = None
    sync: Any = None
    maker: Any = None  # o‘z so‘zlaringiz bilan mashqlarni fonda tayyorlaydi (core/own_words.py)
    host: Any = None  # Android tomoni: openUrl(url), connecting(matn), signedIn(), downloading(matn)
    notice = ""  # bosh sahifada bir marta ko‘rsatiladigan xabar
    fresh = False  # bulutdan yangi natija keldi, sahifani yangilash kerak


def api(function: Callable) -> Callable:
    METHODS[function.__name__] = function
    return function


def start(home: str, resources: str, host: Any = None) -> None:
    """home: foydalanuvchi fayllari (baza, kalitlar). resources: data_seed, prompts, rasmlar."""
    if State.db is not None:
        State.host = host or State.host
        return
    os.environ["DEUTSCHMASTER_HOME"] = home
    sys._MEIPASS = resources  # core/config.py o‘zgarmas fayllarni shu papkadan oladi
    from core import config

    config.ensure_dirs()
    handler = RotatingFileHandler(config.LOG_PATH, maxBytes=500_000, backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.WARNING, handlers=[handler], format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    from core.ai_client import AIClient
    from core.ai_engine import AIEngine
    from core.database import Database
    from core.google_drive import GoogleAccount
    from core.own_words import Maker
    from core.sync import CloudSync

    db = Database()
    State.host = host
    State.client = AIClient(lambda: db.setting("ai_preference"))
    State.engine = AIEngine(State.client)
    State.sync = CloudSync(db, GoogleAccount())
    State.maker = Maker(db, State.engine)
    from mobile import (course_pages, exam_page, guide_pages, handout_pages, home_pages, library_pages, longtext_pages, own_pages, practice_pages, settings_pages, stage_pages,  # noqa: F401 - @api ro‘yxati
                        translate_pages, update_pages, video_pages, weakness_pages, word_pages, workbook_pages, writing_pages)

    State.db = db
    threading.Thread(target=_background, daemon=True).start()


def _background() -> None:
    from core import tts_stt

    tts_stt.prune_cache()
    while True:
        if State.sync.due():
            save_to_cloud()
        if State.maker.due():
            _make_items()
        time.sleep(10)


def _make_items() -> None:
    try:
        State.maker.run()
    except Exception:  # noqa: BLE001 - fon ishi to‘xtab qolmasin
        log.exception("O‘z so‘zlaringiz bilan mashq tuzilmadi")


def sync_now() -> None:
    """Bulut bilan birlashtiradi. Boshqa qurilmadan AI kaliti kelgan bo‘lsa, u darhol ishlatiladi."""
    State.fresh = State.sync.run() or State.fresh
    if State.sync.keys_arrived:
        State.sync.keys_arrived = False
        State.client.reset()
        State.notice = "AI kaliti Google Drive’dan keldi, qayta kiritish shart emas."


def notice() -> str:
    text, State.notice = State.notice, ""
    return text


def save_to_cloud() -> None:
    """Indamay saqlash. Internet bo‘lmasa, keyingi safar qayta uriniladi."""
    try:
        sync_now()
    except Exception as error:  # noqa: BLE001 - fon ishi ilovani to‘xtatmasin
        log.warning("Bulutga saqlanmadi: %s", error)


def leaving() -> None:
    """Ilova yopilyapti yoki fonga o‘tdi."""
    if State.sync is not None and State.sync.wanted:
        save_to_cloud()


def call(method: str, arguments: str) -> str:
    """Javob: {"ok": natija} yoki {"error": matn, "kind": turi}. Xato matni foydalanuvchiga ko‘rsatiladi."""
    from core.ai_client import AIError
    from core.library import BookError
    from core.tts_stt import AudioError

    try:
        return json.dumps({"ok": METHODS[method](**json.loads(arguments or "{}"))}, ensure_ascii=False)
    except (AIError, AudioError, ValueError) as error:
        if type(error) is ValueError or isinstance(error, (AIError, AudioError, BookError)) or hasattr(error, "kind"):
            return json.dumps({"error": str(error), "kind": getattr(error, "kind", "")}, ensure_ascii=False)
        log.exception("%s bajarilmadi", method)
        return json.dumps({"error": f"Kutilmagan xato: {error}", "kind": "bug"}, ensure_ascii=False)
    except Exception as error:  # noqa: BLE001 - ilova yopilib qolmasin
        log.exception("%s bajarilmadi", method)
        return json.dumps({"error": f"Kutilmagan xato: {error}", "kind": "bug"}, ensure_ascii=False)


def level() -> str:
    """O‘quvchi hozir o‘qiyotgan daraja."""
    return State.db.level
