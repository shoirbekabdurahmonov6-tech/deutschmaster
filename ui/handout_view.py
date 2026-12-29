"""Lug‘at bo‘limining “PDF” varag‘i: qaysi so‘zlar kerakligi tanlanadi, fayl saqlanadi va ochiladi. Mazmuni core/handout.py da."""
from __future__ import annotations

import webbrowser
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from core import config, handout
from ui import theme
from ui.widgets import LevelMenu, WrapLabel, button, card, label, plain, scroll

ICONS = {handout.OPENED: "graduation-cap", handout.LEVEL: "book-open", handout.ALL: "library", handout.MISTAKES: "target", handout.OWN: "user"}


def save_pdf(app, parent, scope: str, level: str = "") -> None:
    """Joyini so‘raydi, faylni fon oqimida yozadi va PDF dasturida ochadi."""
    path = filedialog.asksaveasfilename(parent=parent, title="PDF faylni saqlash", filetypes=[("PDF fayl", "*.pdf")], defaultextension=".pdf",
                                        initialdir=str(config.user_folder("Downloads")), initialfile=handout.file_name(scope, level))
    if not path:
        return

    def write() -> Path:
        file = Path(path)
        data = handout.make(app.db, scope, level)
        try:
            file.write_bytes(data)
        except OSError as error:  # shu nomli fayl PDF dasturida ochiq yoki papkaga yozib bo‘lmaydi
            raise ValueError("Fayl saqlanmadi. Shu nomli PDF ochiq bo‘lsa, yoping yoki boshqa papkani tanlang.") from error
        return file

    def saved(file: Path) -> None:
        app.toast(f"Saqlandi: {file.name}", "good")
        app.tasks.run(lambda: webbrowser.open(file.as_uri()))

    app.tasks.run(write, saved, app.show_error)


class HandoutView(ctk.CTkFrame):
    def __init__(self, page, app) -> None:
        super().__init__(page, fg_color="transparent")
        self.app, self.db = app, app.db
        WrapLabel(self, "So‘zlar artikli, ko‘pligi, tarjimasi va misoli bilan jadval bo‘lib chiqadi. Faylni chop etish yoki telefonga yuborish mumkin.",
                  14, theme.MUTED).pack(fill="x", pady=(0, 10))
        body = scroll(self)
        body.pack(fill="both", expand=True)
        self._notes: dict[str, WrapLabel] = {}
        self._buttons: dict[str, ctk.CTkButton] = {}
        for scope, title in handout.TITLES.items():
            self._row(body, scope, title)

    def _row(self, body, scope: str, title: str) -> None:
        box = card(body)
        box.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(box, text="", image=theme.icon(ICONS[scope], 24, theme.ACCENT)).pack(side="left", padx=(20, 16), pady=16)
        self._buttons[scope] = button(box, "PDF qilib saqlash", lambda: save_pdf(self.app, self, scope, self._levels.get()), icon="save", height=40,
                                      kind="primary" if scope == handout.OPENED else "secondary")
        self._buttons[scope].pack(side="right", padx=16)
        if scope == handout.LEVEL:
            self._levels = LevelMenu(box, self.db.level, lambda _level: self._count())
            self._levels.pack(side="right")
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, pady=12)
        label(texts, title, 16, bold=True).pack(anchor="w")
        self._notes[scope] = WrapLabel(texts, "", 13, theme.MUTED)
        self._notes[scope].pack(fill="x")

    def refresh(self) -> None:
        self._levels.follow(self.db.level)
        self._count()

    def _count(self) -> None:
        """Sanash bazadagi hamma so‘zni o‘qiydi, shuning uchun fon oqimida."""
        level = self._levels.get()
        self.app.tasks.run(lambda: handout.choices(self.db, level), self._show)

    def _show(self, choices: list[handout.Choice]) -> None:
        for one in choices:
            self._notes[one.scope].configure(text=f"{one.count} ta so‘z. {one.note}." if one.count else f"Hozircha so‘z yo‘q. {one.note}.")
            self._buttons[one.scope].configure(state="normal" if one.count else "disabled")
