"""YouTube videosining kartochkasi (rasm, nomi, ochish tugmasi) va unga yoziladigan konspekt. Dars, suhbat mavzusi va grammatika videosi ishlatadi."""
from __future__ import annotations

import tkinter
import webbrowser

import customtkinter as ctk

from core import video_info
from ui import theme
from ui.widgets import WrapLabel, button, card, label, plain, set_text, text_value

NARROW = 540  # bundan tor joyda matn rasmning yonida emas, tagida turadi


class VideoCard(ctk.CTkFrame):
    """Asosiy video. Rasmi YouTube’dan olinadi, internet bo‘lmasa o‘rnida belgi turadi."""

    def __init__(self, parent, app, url: str, title: str, note: str) -> None:
        super().__init__(parent, fg_color=theme.CARD, corner_radius=theme.RADIUS, width=0, height=0)
        self._picture = ctk.CTkLabel(self, text="", image=theme.icon("square-play", 54, theme.BAD), width=250, height=150, fg_color=theme.RAISED, corner_radius=12)
        self._picture.pack(side="left", padx=18, pady=18)
        self._texts = plain(self)
        self._texts.pack(side="left", fill="both", expand=True, padx=(4, 18), pady=18)
        WrapLabel(self._texts, title, 18, bold=True).pack(fill="x")
        WrapLabel(self._texts, note, 14, theme.MUTED).pack(fill="x", pady=(2, 12))
        button(self._texts, "Videoni ochish", lambda: webbrowser.open(url), kind="primary", icon="play", height=44).pack(anchor="w")
        tkinter.Misc.bind(self, "<Configure>", self._arrange, add="+")
        app.tasks.run(lambda: video_info.thumbnail(video_info.video_id(url)), self._show_picture)

    def _arrange(self, event) -> None:
        side = "top" if event.width / self._get_widget_scaling() < NARROW else "left"
        if self._picture.pack_info()["side"] != side:
            self._picture.pack_configure(side=side, anchor="w")
            self._texts.pack_configure(side=side, padx=(18 if side == "top" else 4, 18), pady=(0 if side == "top" else 18, 18))

    def _show_picture(self, data: bytes) -> None:
        if data and self._picture.winfo_exists():
            self._picture.configure(image=theme.photo(data, 250, 141))


def video_row(parent, url: str, title: str, note: str = "") -> ctk.CTkFrame:
    """Qo‘shimcha video: bitta qator."""
    box = card(parent)
    button(box, "Ochish", lambda: webbrowser.open(url), icon="external-link", height=36).pack(side="right", padx=14, pady=10)
    texts = plain(box)
    texts.pack(side="left", fill="x", expand=True, padx=(18, 0), pady=8)
    WrapLabel(texts, title, 15).pack(fill="x")
    if note:
        WrapLabel(texts, note, 13, theme.MUTED).pack(fill="x")
    return box


class NotesBox(ctk.CTkFrame):
    """Videoga konspekt. O‘zi saqlanadi: maydondan chiqilganda va egasi save() ni chaqirganda."""

    def __init__(self, parent, db, url: str, title: str, topic: str, level: str) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=0)
        self._save = lambda text: db.save_video_notes(url, text, title, topic, level)
        row = db.video_by_url(url)
        self._saved = row["notes"] if row else ""
        label(self, "Konspekt (o‘zi saqlanadi)", 15, bold=True).pack(anchor="w", padx=6, pady=(18, 6))
        self._text = ctk.CTkTextbox(self, height=120, font=theme.font(14), wrap="word", undo=True)
        self._text.pack(fill="x", padx=4)
        set_text(self._text, self._saved)
        self._text.bind("<FocusOut>", lambda _event: self.save(), add="+")

    def save(self) -> None:
        if not self._text.winfo_exists():
            return
        text = text_value(self._text)
        if text != self._saved:
            self._save(text)
            self._saved = text
