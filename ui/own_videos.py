"""Foydalanuvchi o‘zi qo‘shgan YouTube darslari: havola qo‘shish, konspekt yozish, ko‘rilgan belgisi va mavzu lug‘ati."""
from __future__ import annotations

import webbrowser

import customtkinter as ctk

from core import content, srs, video_info, videos
from ui import theme
from ui.widgets import (LevelMenu, Table, TopicFilter, View, WrapLabel, bind_enter, button, card, clear, field_label, label, menu, plain, scroll,
                        set_text, text_value)

STATUSES = {"Hammasi": None, "Ko‘rilmagan": 0, "Ko‘rilgan": 1}


class OwnVideos(View):
    """Videolar bo‘limining oxirgi varag‘i (videos.py)."""

    def __init__(self, page, parent) -> None:
        super().__init__(page, parent)
        self._current: dict | None = None
        self._build_add_row()
        body = plain(self)
        body.pack(fill="both", expand=True, padx=28, pady=(0, 22))
        body.grid_columnconfigure(0, weight=5, uniform="videos")
        body.grid_columnconfigure(1, weight=6, uniform="videos")
        body.grid_rowconfigure(0, weight=1)
        left = plain(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        filters = plain(left)
        filters.pack(fill="x", pady=(0, 8))
        self._status = menu(filters, list(STATUSES), command=lambda _value: self.refresh(), width=125)
        self._status.pack(side="right")
        self._level = LevelMenu(filters, command=lambda _level: self.refresh(), any_level=True)
        self._level.pack(side="left")
        self._table = Table(left, [("title", "Video", 130, True), ("level", "Daraja", 64, False), ("state", "Holat", 96, False)],
                            self._select, lambda _id: self._open())
        self._table.pack(fill="both", expand=True)
        self._details = scroll(body)
        self._details.grid(row=0, column=1, sticky="nsew")

    def _build_add_row(self) -> None:
        box = card(self)
        box.pack(fill="x", padx=28, pady=(0, 14))
        link, place = plain(box), plain(box)
        link.pack(fill="x", padx=14, pady=(12, 4))
        place.pack(fill="x", padx=14, pady=(0, 12))
        self._add_button = button(link, "Qo‘shish", self._add, kind="primary", icon="plus")
        self._add_button.pack(side="right", padx=(8, 0))
        self._url = ctk.CTkEntry(link, height=38, font=theme.font(14), placeholder_text="https://www.youtube.com/watch?v=…")
        self._url.pack(side="left", fill="x", expand=True)
        bind_enter(self._url, self._add)
        self._add_filter = TopicFilter(place, level=self.db.level, topic="KH", any_level=False, any_topic=False)
        self._add_filter.pack(side="left")
        button(place, "YouTube’da qidirish", self._search, kind="ghost", icon="external-link").pack(side="right")

    def leave(self) -> None:
        self._save()

    def refresh(self) -> None:
        self._add_filter.follow(self.db.level)
        rows = videos.own(self.db, self._level.get(), STATUSES[self._status.get()])
        self._table.fill([(str(v["id"]), (v["title"], v["level"], "Ko‘rilgan" if v["watched"] else "Ko‘rilmagan"), "muted" if v["watched"] else "")
                          for v in rows])
        visible = {v["id"] for v in rows}
        if self._current and self._current["id"] in visible:
            self._table.tree.selection_set(str(self._current["id"]))
        else:
            self._current = None
            self._empty(bool(rows))

    def _empty(self, has_rows: bool) -> None:
        clear(self._details)
        text = "Chapdagi ro‘yxatdan videoni tanlang." if has_rows else ("Bu yerda o‘zingiz topgan videolar turadi. YouTube havolasini yuqoriga joylab, "
                                                                        "“Qo‘shish” tugmasini bosing.")
        WrapLabel(self._details, text, 15, theme.MUTED).pack(fill="x", padx=8, pady=20)

    # --- qo‘shish -----------------------------------------------------------------
    def _search(self) -> None:
        webbrowser.open(video_info.search_url(f"Deutsch lernen {self._add_filter.level} {content.TOPICS[self._add_filter.topic]}"))

    def _add(self) -> None:
        try:
            url = video_info.normalize_url(self._url.get())
        except ValueError as error:
            self.app.toast(str(error), "bad")
            return
        self._add_button.configure(state="disabled", text="Qo‘shilmoqda…")
        topic, level = self._add_filter.topic, self._add_filter.level
        self.app.tasks.run(lambda: self.db.add_video(url, video_info.fetch_title(url) or "Nomsiz video", topic, level), self._added, self._add_failed)

    def _added(self, video_id: int) -> None:
        self._add_button.configure(state="normal", text="Qo‘shish")
        self._url.delete(0, "end")
        self._save()
        self._current = self.db.video(video_id)
        self._status.set("Hammasi")
        self._level.set("")
        self.refresh()

    def _add_failed(self, error: Exception) -> None:
        self._add_button.configure(state="normal", text="Qo‘shish")
        self.app.show_error(error)

    # --- tafsilot ---------------------------------------------------------------------
    def _select(self, video_id: str) -> None:
        if self._current and self._current["id"] == int(video_id) and hasattr(self, "_title") and self._title.winfo_exists():
            return
        self._save()
        self._current = self.db.video(int(video_id))
        clear(self._details)
        video = self._current
        field_label(self._details, "Video nomi").pack(anchor="w", padx=6)
        self._title = ctk.CTkEntry(self._details, height=40, font=theme.font(15, bold=True))
        self._title.insert(0, video["title"])
        self._title.pack(fill="x", padx=6, pady=(4, 10))
        row = plain(self._details)
        row.pack(fill="x", padx=6)
        button(row, "Videoni ochish", self._open, kind="primary", icon="play", height=42).pack(side="left")
        self._watched = ctk.CTkSwitch(row, text="Ko‘rilgan", font=theme.font(14), command=self._save_and_refresh)
        if video["watched"]:
            self._watched.select()
        self._watched.pack(side="left", padx=16)
        button(row, "O‘chirish", self._delete, kind="danger", icon="trash-2").pack(side="right")
        self._place = TopicFilter(self._details, self._save_and_refresh, level=video["level"], topic=video["topic"], any_level=False, any_topic=False)
        self._place.pack(anchor="w", padx=6, pady=(12, 0))
        field_label(self._details, "Konspekt va izohlar (o‘zi saqlanadi)").pack(anchor="w", padx=6, pady=(14, 4))
        self._notes = ctk.CTkTextbox(self._details, height=150, font=theme.font(14), wrap="word", undo=True)
        set_text(self._notes, video["notes"])
        self._notes.pack(fill="x", padx=6)
        self._notes.bind("<FocusOut>", lambda _event: self._save())
        self._word_list()

    def _word_list(self) -> None:
        level, topic = self._place.level, self._place.topic
        words = self.db.words(level, topic)
        label(self._details, f"Mavzu lug‘ati: {content.TOPICS[topic]}, {level}", 15, bold=True).pack(anchor="w", padx=6, pady=(20, 6))
        if not words:
            WrapLabel(self._details, "Bu mavzu va darajada hali so‘z yo‘q.", 14, theme.MUTED).pack(fill="x", padx=6)
            return
        box = card(self._details)
        box.pack(fill="x", padx=6, pady=(0, 10))
        for index, word in enumerate(words):
            line = plain(box)
            line.pack(fill="x", padx=14, pady=(10 if index == 0 else 2, 10 if index == len(words) - 1 else 2))
            label(line, srs.headword(word), 14, theme.ARTICLE_COLORS[word["article"]], bold=True).pack(side="left")
            label(line, word["uz"], 14, theme.MUTED).pack(side="right")

    def _save(self) -> None:
        if not self._current or not hasattr(self, "_title") or not self._title.winfo_exists():
            return
        self.db.update_video(self._current["id"], title=self._title.get() or self._current["title"], topic=self._place.topic,
                             level=self._place.level, notes=text_value(self._notes), watched=self._watched.get() == 1)

    def _save_and_refresh(self) -> None:
        self._save()
        video_id = str(self._current["id"])
        self._title.master.focus_set()
        clear(self._details)
        self._current = None
        self._status.set("Hammasi")
        self.refresh()
        if self._table.tree.exists(video_id):
            self._table.tree.selection_set(video_id)

    def _open(self) -> None:
        if self._current:
            webbrowser.open(self._current["url"])

    def _delete(self) -> None:
        title, video_id = self._current["title"], self._current["id"]
        self._current = None
        self.db.delete_video(video_id)
        self.app.toast(f"O‘chirildi: {title}")
        self.refresh()
