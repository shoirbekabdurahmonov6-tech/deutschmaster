"""Bir nechta gapdan iborat yozuvni eshittirish: tinglash, pauza, tezlik va ijro chizig‘i. Dialoglar (dialog_view.py) va Hören matnlari ishlatadi."""
from __future__ import annotations

import customtkinter as ctk

from core import tts_stt
from ui import theme
from ui.widgets import button, plain

SPEEDS = {"0.75x": 0.75, "1.0x": 1.0, "1.25x": 1.25}


class LinePlayer(ctk.CTkFrame):
    """lines: {"speaker", "gender", "text"} qatorlari. load() boshqa yozuvga almashtiradi. parts: yozuv qismlari {nomi: qatorlari}, tugma bilan tanlanadi."""

    def __init__(self, parent, app, lines: list[dict], parts: dict[str, list[dict]] | None = None) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=0)
        self.app, self._lines = app, list(lines)
        self._audio: dict[float, bytes] = {}
        self._token = 0
        controls = plain(self)
        controls.pack(fill="x")
        if parts:
            choice = ctk.CTkSegmentedButton(controls, values=list(parts), height=36, font=theme.font(14), command=lambda name: self.load(parts[name]))
            choice.set(next(iter(parts)))
            choice.pack(side="left", padx=(0, 10))
        self._play_button = button(controls, "Tinglash", self._toggle, kind="primary", icon="play", height=44, width=104 if parts else 126)
        self._play_button.pack(side="left")
        button(controls, "", self._play, icon="rotate-ccw", width=44, height=44).pack(side="left", padx=8)
        self._speed = ctk.CTkSegmentedButton(controls, values=list(SPEEDS)[:2] if parts else list(SPEEDS), height=36, font=theme.font(14), command=lambda _value: self._speed_changed())
        self._speed.set("1.0x")
        self._speed.pack(side="right")
        self._bar = ctk.CTkProgressBar(self, height=6)
        self._bar.set(0)
        self._bar.pack(fill="x", pady=(10, 0))

    def load(self, lines: list[dict]) -> None:
        self.app.player.stop()
        self._lines, self._audio, self._token = list(lines), {}, 0
        self._bar.set(0)
        self._play_button.configure(state="normal")
        self.reset()

    def reset(self) -> None:
        """Boshqa sahifaga o‘tilganda audio to‘xtaydi, tugma holati shu yerda tiklanadi."""
        self._set_play("Tinglash", "play")

    # --- audio ------------------------------------------------------------------------
    def _toggle(self) -> None:
        if self.app.player.active(self._token):
            paused = self.app.player.toggle_pause(self._token)
            self._set_play("Davom" if paused else "Pauza", "play" if paused else "pause")
        else:
            self._play()

    def _speed_changed(self) -> None:
        """Ijro paytida tezlik o‘zgarsa, xuddi shu joydan yangi tezlikda davom etadi."""
        if self.app.player.active(self._token):
            old = self._audio.get(self._playing_speed, b"")
            share = self.app.player.position() / max(1.0, self.app.player.duration(old))
            self._play(min(0.98, share))

    def _play(self, share: float = 0.0) -> None:
        speed = SPEEDS[self._speed.get()]
        self.app.player.stop()
        if speed in self._audio:
            self._start(self._audio[speed], speed, share)
            return
        self._play_button.configure(state="disabled", text="Tayyorlanmoqda…")
        lines = self._lines

        def ready(data: bytes) -> None:
            if not self.winfo_exists() or lines is not self._lines:
                return
            self._audio[speed] = data
            self._play_button.configure(state="normal")
            if self.winfo_ismapped():
                self._start(data, speed, share)
            else:
                self.reset()

        def failed(error: Exception) -> None:
            if self.winfo_exists() and lines is self._lines:
                self._play_button.configure(state="normal")
                self.reset()
            self.app.show_error(error)

        self.app.tasks.run(lambda: self.app.player.prepare(tts_stt.dialogue_phrases(lines, speed)), ready, failed)

    def _start(self, data: bytes, speed: float, share: float) -> None:
        self._playing_speed = speed
        try:
            self._token = self.app.player.play(data, share * self.app.player.duration(data))
        except tts_stt.AudioError as error:
            self.reset()
            self.app.show_error(error)
            return
        self._set_play("Pauza", "pause")
        self._watch(self._token, self.app.player.duration(data))

    def _watch(self, token: int, duration: float) -> None:
        if token != self._token or not self.winfo_exists():
            return
        if self.app.player.active(token):
            self._bar.set(min(1.0, self.app.player.position() / max(0.1, duration)))
            self.after(120, self._watch, token, duration)
        else:
            self._bar.set(0)
            self.reset()

    def _set_play(self, text: str, icon_name: str) -> None:
        self._play_button.configure(text=text, image=theme.icon(icon_name, 18, theme.ON_ACCENT))
