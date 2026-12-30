"""Eshitish dialogi: audio, savollar va transkript. Eshitish arenasi va kurs darslari ishlatadi."""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ui import theme
from ui.listen_player import LinePlayer
from ui.question_list import QuestionList
from ui.widgets import WrapLabel, button, card, clear, field_label, label, plain


class DialogView(ctk.CTkFrame):
    """task: {"title", "intro", "lines", "questions"}. on_checked(ball, javoblar) tekshirilgandan keyin chaqiriladi."""

    def __init__(self, parent, app, task: dict, on_checked: Callable[[int, list[int]], None]) -> None:
        super().__init__(parent, fg_color="transparent")
        self._task, self._on_checked = task, on_checked
        box = card(self)
        box.pack(fill="x", padx=6, pady=4)
        label(box, task["title"], 20, bold=True).pack(anchor="w", padx=22, pady=(18, 2))
        WrapLabel(box, task["intro"], 14, theme.MUTED).pack(fill="x", padx=22)
        self._player = LinePlayer(box, app, task["lines"])
        self._player.pack(fill="x", padx=22, pady=(14, 20))
        self._list = QuestionList(self, app, task["questions"], self._checked)
        self._list.pack(fill="x")
        self.footer = self._list.footer
        self._transcript_box = plain(self)

    def paused_by_page(self) -> None:
        self._player.reset()

    def _checked(self, score: int, answers: list[int]) -> None:
        self._transcript_button = button(self.footer, "Transkriptni ko‘rsatish", self._transcript, icon="eye", height=42)
        self._transcript_button.pack(side="left")
        self._on_checked(score, answers)

    def _transcript(self) -> None:
        if self._transcript_box.winfo_manager():
            self._transcript_box.pack_forget()
            self._transcript_button.configure(text="Transkriptni ko‘rsatish", image=theme.icon("eye", 18))
            return
        self._transcript_button.configure(text="Transkriptni yashirish", image=theme.icon("eye-off", 18))
        clear(self._transcript_box)
        box = card(self._transcript_box)
        box.pack(fill="x")
        for index, line in enumerate(self._task["lines"]):
            row = plain(box)
            row.pack(fill="x", padx=22, pady=(16 if index == 0 else 4, 16 if index == len(self._task["lines"]) - 1 else 4))
            field_label(row, line["speaker"]).pack(anchor="w")
            WrapLabel(row, line["text"], 15).pack(fill="x")
        self._transcript_box.pack(fill="x", padx=6, pady=(0, 16))
