"""Ilovani yangilash: tekshirish va yuklash core/updates.py da, o‘rnatish oynasini MainActivity.java (installUpdate) ochadi."""
from __future__ import annotations

import logging
import threading
import time

from core import config, updates
from mobile.state import State, api

log = logging.getLogger("mobile.update")
FOLDER = config.UPDATES_DIR  # SharedFiles.java shu papkadagi APK ni o‘rnatuvchiga beradi, App.java yangilangach tozalaydi
FRESH = 3 * 3600  # shu soniya ichida qayta so‘ralmaydi


class _Update:
    """Yuklash fon oqimida boradi: sahifa almashsa ham to‘xtamaydi."""
    release = None  # updates.check topgan yangi versiya
    asked = 0.0  # oxirgi muvaffaqiyatli tekshirish vaqti
    step = ""  # "" | load | ready
    percent = 0
    file = ""
    error = ""  # sahifaga bir marta beriladi
    stop = threading.Event()


@api
def update_check(force: bool = False) -> dict:
    """Yangi versiya bormi. Bosh sahifa indamay so‘raydi: internet bo‘lmasa, xato ko‘rsatilmaydi."""
    due = State.db.setting("update_auto") == "1" and (not _Update.asked or time.monotonic() - _Update.asked > FRESH)
    if not _Update.step and (force or due):
        try:
            _Update.release, _Update.asked = updates.check("android"), time.monotonic()
        except updates.UpdateError as error:
            if force:
                raise ValueError(str(error)) from error
            log.info("Yangilanish tekshirilmadi: %s", error)
    return update_state()


@api
def update_state() -> dict:
    release, error, _Update.error = _Update.release, _Update.error, ""
    return {"version": release.version if release else "", "notes": list(release.notes) if release else [], "size": round(release.size / 1e6) if release else 0,
            "now": config.APP_VERSION, "step": _Update.step, "percent": _Update.percent, "file": _Update.file, "error": error}


@api
def update_load() -> dict:
    if _Update.release and _Update.step != "load":
        _Update.step, _Update.percent, _Update.file, _Update.error, _Update.stop = "load", 0, "", "", threading.Event()
        threading.Thread(target=_load, args=(_Update.release, _Update.stop), daemon=True).start()
    return update_state()


@api
def update_cancel() -> dict:
    _Update.stop.set()
    return update_state()


def _load(release, stop: threading.Event) -> None:
    def progress(share: float) -> None:
        _Update.percent = round(share * 100)

    State.host.downloading("Yuklanmoqda. Tugagach, ilovaga qaytib o‘rnating.")
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        file = updates.download(release, FOLDER, progress, stop.is_set)
        _Update.file, _Update.step = (file.name, "ready") if file else ("", "")
    except updates.UpdateError as error:
        _Update.step, _Update.error = "", str(error)
    except Exception:  # noqa: BLE001 - tugma “yuklanmoqda” holatida qotib qolmasin
        log.exception("Yangi versiya yuklanmadi")
        _Update.step, _Update.error = "", "Yangi versiya yuklanmadi. Telefonda joy borligini tekshirib, qayta urinib ko‘ring."
    finally:
        State.host.downloading("")
