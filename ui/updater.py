"""Yangi versiya: bosh sahifadagi xabar, yuklash va Windows’da o‘rnatish. Tekshirish va yuklashning o‘zi core/updates.py da.

Yo‘l: topildi → “Yangilash” → yuklanadi va tekshiriladi → o‘rnatgich /YANGILASH bilan ochiladi, ilova yopiladi. O‘rnatgich (tools/ornatgich.nsi)
ilova yopilishini kutadi, fayllarni almashtiradi va ilovani qayta ochadi. Baza va kalitlar boshqa papkada, ularga hech kim tegmaydi.
"""
from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import customtkinter as ctk

from core import config, dates, updates
from core.updates import Update
from ui import theme
from ui.widgets import WrapLabel, button, clear, label, plain

log = logging.getLogger(__name__)
CAN_INSTALL = config.FROZEN and sys.platform.startswith("win")  # ZIP nusxada yangi versiya qo‘lda olinadi
EVERY, AFTER_ERROR = 6 * 3600, 1800  # soniya


class Updater:
    """Bitta holat: "" (yangilik yo‘q), found, loading, ready. Uni UpdateCard ko‘rsatadi."""

    def __init__(self, app) -> None:
        self.app = app
        self.state, self.share = "", 0.0
        self.update: Update | None = None
        self._file: Path | None = None
        self._next, self._checking, self._stop = 0.0, False, False

    def started(self) -> None:
        """Ilova ochilganda: yangilangan bo‘lsa aytadi va ishlatilgan o‘rnatgichni o‘chiradi."""
        before = self.app.db.setting("app_version")
        if before != config.APP_VERSION:
            self.app.db.set_setting("app_version", config.APP_VERSION)
            if before and updates.numbers(before) < updates.numbers(config.APP_VERSION):
                self.app.toast(f"Ilova {config.APP_VERSION} versiyasiga yangilandi. Natijalaringiz joyida.", "good")
        self.app.tasks.run(lambda: updates.tidy(config.UPDATES_DIR))

    # --- tekshirish ------------------------------------------------------------------
    def check_when_due(self) -> None:
        """Har necha soniyada chaqiriladi. Internet bo‘lmasa jim turadi."""
        if self.app.db.setting("update_auto") == "1" and self.state in ("", "found") and time.monotonic() >= self._next:
            self.check()

    def check(self, on_done=None, on_error=None) -> None:
        if self._checking:
            return
        self._checking = True

        def work() -> Update | Exception | None:
            try:
                return updates.check("windows")
            except updates.UpdateError as error:  # internet yo‘qligi jurnalga xato bo‘lib yozilmasin
                return error

        def done(found: Update | Exception | None) -> None:
            if isinstance(found, Exception):
                failed(found)
                return
            self._checking, self._next = False, time.monotonic() + EVERY
            if self.state in ("", "found") and found != self.update:
                self.update, self.state = found, "found" if found else ""
                self.app.refresh_home()
            if on_done:
                on_done(found)

        def failed(error: Exception) -> None:
            self._checking, self._next = False, time.monotonic() + AFTER_ERROR
            if on_error:
                on_error(error)

        self.app.tasks.run(work, done, failed)

    @property
    def visible(self) -> bool:
        return bool(self.state) and (self.state != "found" or self.app.db.setting("update_later") != self._today())

    def _today(self) -> str:
        return f"{dates.today().isoformat()} {self.update.version}"

    def later(self) -> None:
        self.app.db.set_setting("update_later", self._today())
        self.app.refresh_home()

    def remind(self) -> None:
        """Foydalanuvchi o‘zi tekshirdi: “Keyinroq” bekor bo‘ladi."""
        self.app.db.set_setting("update_later", "")

    # --- yuklash va o‘rnatish -----------------------------------------------------------
    def start(self) -> None:
        if self.state != "found":
            return
        if not CAN_INSTALL:
            self.app.tasks.run(lambda: webbrowser.open(f"{config.UPDATE_PAGE}/latest"))
            return
        self.state, self.share, self._stop = "loading", 0.0, False
        update = self.update
        self.app.tasks.run(lambda: updates.download(update, config.UPDATES_DIR, self._progress, lambda: self._stop), self._loaded, self._failed)

    def _progress(self, share: float) -> None:
        self.share = share

    def cancel(self) -> None:
        self._stop = True

    def _loaded(self, file: Path | None) -> None:
        if file is None:
            self.state = "found"
            self.app.refresh_home()
            return
        self.state, self._file = "ready", file
        if self.app.current_page == "home":
            self.install()
        else:  # mashq yoki yozma ish o‘rtasida ilova yopilib qolmasin
            self.app.toast("Yangi versiya yuklandi. Bo‘shaganingizda bosh sahifada “O‘rnatish” ni bosing.", "good")

    def _failed(self, error: Exception) -> None:
        self.state = "found"
        self.app.refresh_home()
        self.app.show_error(error)

    def install(self) -> None:
        try:
            run_installer(self._file)
        except OSError:
            log.exception("O‘rnatgich ochilmadi: %s", self._file)
            self._failed(updates.UpdateError("O‘rnatgich ochilmadi. Antivirus to‘sgan bo‘lishi mumkin. “Yangilash” ni qayta bosing."))
            return
        self.app.quit_app(restarting=True)


def run_installer(path: Path) -> None:
    """O‘rnatgich eski versiya papkasidan hech narsa olmasligi kerak: PyInstaller muhiti va DLL yo‘li unga o‘tmaydi."""
    keep = {name: value for name, value in os.environ.items() if not name.startswith("_PYI") and name not in ("TCL_LIBRARY", "TK_LIBRARY")}
    if sys.platform.startswith("win"):
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    subprocess.Popen([str(path), "/YANGILASH"], cwd=str(path.parent), env=keep | {"PYINSTALLER_RESET_ENVIRONMENT": "1"}, close_fds=True)


class UpdateCard(ctk.CTkFrame):
    """Bosh sahifaning tepasidagi xabar."""

    def __init__(self, parent, updater: Updater) -> None:
        super().__init__(parent, fg_color=theme.INFO_BG, corner_radius=theme.RADIUS)
        self._updater, self._shown = updater, ""
        self._draw_state()

    def _draw_state(self) -> None:
        """Yuklanayotganda foiz har 200 ms da yangilanadi, tugmalar esa faqat holat almashganda qayta chiziladi."""
        if not self.winfo_exists():
            return
        updater = self._updater
        if updater.state != self._shown:
            self._shown = updater.state
            clear(self)
            {"found": self._found, "loading": self._loading, "ready": self._ready}.get(self._shown, lambda: None)()
        if self._shown == "loading":
            size = updater.update.size / 1_000_000
            self._bar.set(updater.share)
            self._done.configure(text=f"{updater.share * size:.0f} / {size:.0f} MB")
            self.after(200, self._draw_state)

    def _side(self) -> ctk.CTkFrame:
        side = plain(self)
        side.pack(side="right", padx=(8, 16), pady=14)
        return side

    def _texts(self, title: str) -> ctk.CTkFrame:
        ctk.CTkLabel(self, text="", image=theme.icon("sparkles", 22, theme.INFO)).pack(side="left", padx=(20, 12), pady=14, anchor="n")
        texts = plain(self)
        texts.pack(side="left", fill="x", expand=True, pady=14)
        label(texts, title, 16, bold=True).pack(anchor="w")
        return texts

    def _found(self) -> None:
        side = self._side()
        button(side, "Yangilash" if CAN_INSTALL else "Yuklab olish", self._start, kind="primary", icon="refresh-cw", height=40, width=150).pack()
        button(side, "Keyinroq", self._updater.later, kind="ghost", height=28, font=theme.font(13)).pack(pady=(4, 0))
        update = self._updater.update
        texts = self._texts(f"Yangi versiya keldi: {update.version}")
        for note in update.notes:
            WrapLabel(texts, f"•  {note}", 14).pack(fill="x", pady=(2, 0))
        size = f"{update.size / 1_000_000:.0f} MB"
        WrapLabel(texts, f"{size} yuklanadi, ilova yopilib, yangilanadi va o‘zi qayta ochiladi. Natijalaringiz joyida qoladi." if CAN_INSTALL else
                  f"Yuklab olish sahifasi ochiladi ({size}).", 13, theme.MUTED).pack(fill="x", pady=(4, 0))

    def _start(self) -> None:
        self._updater.start()
        self._draw_state()

    def _loading(self) -> None:
        button(self._side(), "Bekor qilish", self._updater.cancel, kind="ghost", icon="x", height=40).pack()
        texts = self._texts(f"{self._updater.update.version} yuklanmoqda")
        self._bar = ctk.CTkProgressBar(texts, height=8, progress_color=theme.ACCENT)
        self._bar.pack(fill="x", pady=(10, 4))
        self._done = label(texts, "", 13, theme.MUTED)
        self._done.pack(anchor="w")

    def _ready(self) -> None:
        button(self._side(), "O‘rnatish", self._updater.install, kind="primary", icon="refresh-cw", height=40, width=150).pack()
        texts = self._texts(f"{self._updater.update.version} o‘rnatishga tayyor")
        WrapLabel(texts, "Ilova yopiladi, yangilanadi va bir daqiqada o‘zi qayta ochiladi.", 13, theme.MUTED).pack(fill="x", pady=(4, 0))
