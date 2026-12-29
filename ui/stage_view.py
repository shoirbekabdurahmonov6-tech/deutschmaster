"""Sahifa ichida ochiladigan alohida oyna asosi: tepada orqaga tugmasi va sarlavha, tagida ketma-ket almashadigan sahnalar.

Xatolar va mavzu takrori (repeat_view.py), oraliq imtihon (checkpoint_view.py), grammatika videosi (videos.py) shundan meros oladi.
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core.cloze import Cloze
from core.items import Item
from ui import theme
from ui.cloze_view import Actions, ClozeView
from ui.exercise_view import ExerciseView, Results
from ui.widgets import View, button, clear, label, plain, scroll


class StageView(View):
    def __init__(self, page, back: Callable[[], None]) -> None:
        super().__init__(page)
        self.running = False  # boshlangan ish: boshqa sahifadan qaytilganda ham joyida turadi
        head = plain(self)
        head.pack(fill="x", padx=22, pady=(18, 10))
        button(head, "", back, kind="ghost", icon="arrow-left", width=42, height=42).pack(side="left", padx=(0, 8))
        self._part = label(head, "", 14, theme.MUTED)
        self._part.pack(side="right", padx=8)
        names = plain(head)
        names.pack(side="left", fill="x", expand=True)
        self._title = label(names, "", 21, bold=True)
        self._title.pack(anchor="w")
        self._subtitle = label(names, "", 14, theme.MUTED)
        self._stage = plain(self)
        self._stage.pack(fill="both", expand=True, padx=(22, 24), pady=(0, 18))

    def _show_head(self, title: str, note: str = "", part: str = "") -> None:
        """part: o‘ng tomondagi qisqa yozuv, masalan “2 / 4 qism”."""
        self._title.configure(text=title)
        self._subtitle.configure(text=note)
        self._subtitle.pack(anchor="w") if note else self._subtitle.pack_forget()
        self._part.configure(text=part)

    def _page_body(self) -> ctk.CTkScrollableFrame:
        """Bo‘sh sahna: kartochkalar shu yerga joylanadi."""
        self.app.player.stop()
        clear(self._stage)
        body = scroll(self._stage)
        body.pack(fill="both", expand=True)
        return body

    def _ask(self, items: list[Item], level: str, on_done: Callable[[Results], None], repeat: bool = True) -> None:
        clear(self._stage)
        view = ExerciseView(self._stage, self.app, level)
        view.pack(fill="both", expand=True)
        view.start(items, on_done, repeat=repeat)

    def _fill(self, text: Cloze, on_checked: Callable[[Results], Actions], exam: bool = False) -> ClozeView:
        clear(self._stage)
        view = ClozeView(self._stage, self.app, exam)
        view.pack(fill="both", expand=True)
        view.start(text, on_checked)
        return view
