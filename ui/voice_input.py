"""Mikrofon tugmasi: bosilsa yozadi, yana bosilsa matnga aylantiradi. Speaking va Gap tuzish bo‘limlarida ishlatiladi."""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ui import theme
from ui.audio import MAX_RECORD_SECONDS
from ui.widgets import button, label


class VoiceInput(ctk.CTkFrame):
    """on_text(matn) tayyor matnni beradi. on_state: idle | recording | thinking.

    speech_lang: “auto” (o‘zbekcha va o‘rganilayotgan til aralash) yoki bitta til kodi. hint_words faqat bitta tilda ishlaydi.
    """

    def __init__(self, parent, app, *, target_lang: Callable[[], str], on_text: Callable[[str], None], on_state: Callable[[str], None],
                 speech_lang: Callable[[], str] = lambda: "auto", hint_words: Callable[[], list[str]] = lambda: [], text: str = "Gapirish",
                 kind: str = "primary") -> None:
        super().__init__(parent, fg_color="transparent")
        self._app, self._target_lang, self._speech_lang = app, target_lang, speech_lang
        self._on_text, self._on_state, self._hint_words, self._text = on_text, on_state, hint_words, text
        self.state = "idle"
        self._look = ((theme.ACCENT, theme.ACCENT_HOVER, theme.ON_ACCENT) if kind == "primary" else (theme.RAISED, theme.HOVER, theme.TEXT))
        self._button = button(self, text, self.toggle, kind=kind, icon="mic", width=150, height=44)
        self._button.pack(side="left")
        self._level = ctk.CTkProgressBar(self, width=90, height=8, progress_color=theme.GOOD)
        self._time = label(self, "", 13, theme.MUTED)

    def toggle(self) -> None:
        if self.state == "idle":
            self._start()
        elif self.state == "recording":
            self._finish()

    def lock(self, locked: bool) -> None:
        """Bir sahifada bir nechta mikrofon tugmasi bo‘lsa, bittasi yozayotganda qolganlari o‘chiriladi."""
        if self.state == "idle":
            self._button.configure(state="disabled" if locked else "normal")

    def cancel(self) -> None:
        """Sahifadan chiqilganda yozuvni tashlab yuboradi."""
        if self.state == "recording":
            self._set("idle")
            self._app.tasks.run(self._app.recorder.stop, on_error=lambda _error: None)

    def _start(self) -> None:
        self._app.player.stop()
        self._set("recording")
        device = self._app.db.setting("mic_device")
        self._app.tasks.run(lambda: self._app.recorder.start(device), on_error=self._failed)
        self._meter()

    def _meter(self) -> None:
        if self.state != "recording" or not self.winfo_exists():
            return
        recorder = self._app.recorder
        self._level.set(recorder.level)
        self._time.configure(text=f"{int(recorder.seconds)} s")
        if recorder.seconds >= MAX_RECORD_SECONDS:
            self._finish()
            return
        self.after(80, self._meter)

    def _finish(self) -> None:
        self._set("thinking")
        target, spoken, hints = self._target_lang(), self._speech_lang(), self._hint_words()

        def work() -> str:
            return self._app.engine.transcribe(self._app.recorder.stop(), target, spoken, hints)

        self._app.tasks.run(work, self._done, self._failed)

    def _done(self, text: str) -> None:
        self._set("idle")
        if text:
            self._on_text(text)
        else:
            self._app.toast("Nutq tanilmadi. Mikrofonga yaqinroq gapirib ko‘ring.", "bad")

    def _failed(self, error: Exception) -> None:
        self._set("idle")
        self._app.show_error(error)

    def _set(self, state: str) -> None:
        self.state = state
        if state == "recording":
            self._button.configure(text="Tugatish", image=theme.icon("square", 18, "#FFFFFF"), fg_color=theme.BAD,
                                   hover_color="#FF8791", text_color="#FFFFFF")
            self._level.pack(side="left", padx=(12, 8))
            self._time.pack(side="left")
        else:
            self._level.pack_forget()
            self._time.pack_forget()
            busy = state == "thinking"
            fill, hover, color = self._look
            self._button.configure(text="Tinglanmoqda…" if busy else self._text, image=theme.icon("mic", 18, color),
                                   fg_color=fill, hover_color=hover, text_color=color)
        self._button.configure(state="disabled" if state == "thinking" else "normal")
        self._on_state(state)
