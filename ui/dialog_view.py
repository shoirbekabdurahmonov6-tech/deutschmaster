"""Eshitish dialogi: audio, tezlik, savollar va transkript. Eshitish arenasi va kurs darslari ishlatadi."""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import tts_stt
from ui import theme
from ui.widgets import WrapLabel, button, card, clear, field_label, label, plain

SPEEDS = {"0.75x": 0.75, "1.0x": 1.0, "1.25x": 1.25}


class DialogView(ctk.CTkFrame):
    """task: {"title", "intro", "lines", "questions"}. on_checked(ball, javoblar) tekshirilgandan keyin chaqiriladi."""

    def __init__(self, parent, app, task: dict, on_checked: Callable[[int, list[int]], None]) -> None:
        super().__init__(parent, fg_color="transparent")
        self.app, self._task, self._on_checked = app, task, on_checked
        self._audio: dict[float, bytes] = {}
        self._token = 0
        self._build_player()
        self._choices: list[ctk.IntVar] = []
        self._radios: list[list[ctk.CTkRadioButton]] = []
        self._explanations: list[WrapLabel] = []
        for number, question in enumerate(task["questions"], 1):
            self._question(number, question)
        self.footer = plain(self)
        self.footer.pack(fill="x", padx=6, pady=(6, 12))
        self._check_button = button(self.footer, "Javoblarni tekshirish", self._check, kind="primary", icon="check", height=44)
        self._check_button.pack(side="left")
        self._transcript_box = plain(self)

    def _build_player(self) -> None:
        box = card(self)
        box.pack(fill="x", padx=6, pady=4)
        label(box, self._task["title"], 20, bold=True).pack(anchor="w", padx=22, pady=(18, 2))
        WrapLabel(box, self._task["intro"], 14, theme.MUTED).pack(fill="x", padx=22)
        controls = plain(box)
        controls.pack(fill="x", padx=22, pady=(14, 6))
        self._play_button = button(controls, "Tinglash", self._toggle, kind="primary", icon="play", height=46, width=140)
        self._play_button.pack(side="left")
        button(controls, "Qayta eshitish", self._play, icon="rotate-ccw", height=46).pack(side="left", padx=8)
        self._speed = ctk.CTkSegmentedButton(controls, values=list(SPEEDS), height=36, font=theme.font(14), command=lambda _value: self._speed_changed())
        self._speed.set("1.0x")
        self._speed.pack(side="right")
        self._bar = ctk.CTkProgressBar(box, height=6)
        self._bar.set(0)
        self._bar.pack(fill="x", padx=22, pady=(6, 20))

    def _question(self, number: int, question: dict) -> None:
        box = card(self)
        box.pack(fill="x", padx=6, pady=4)
        WrapLabel(box, f"{number}. {question['question']}", 16, bold=True).pack(fill="x", padx=22, pady=(14, 6))
        choice = ctk.IntVar(value=-1)
        buttons = []
        for index, option in enumerate(question["options"]):
            radio = ctk.CTkRadioButton(box, text=option, variable=choice, value=index, font=theme.font(15), radiobutton_width=20, radiobutton_height=20)
            radio.pack(anchor="w", padx=24, pady=4)
            buttons.append(radio)
        plain(box, height=10).pack(side="bottom")
        self._choices.append(choice)
        self._radios.append(buttons)
        self._explanations.append(WrapLabel(box, "", 14, theme.MUTED))

    def paused_by_page(self) -> None:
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

        def ready(data: bytes) -> None:
            if not self.winfo_exists():
                return
            self._audio[speed] = data
            self._play_button.configure(state="normal")
            if self.winfo_ismapped():
                self._start(data, speed, share)
            else:
                self._set_play("Tinglash", "play")

        def failed(error: Exception) -> None:
            if self.winfo_exists():
                self._play_button.configure(state="normal")
                self._set_play("Tinglash", "play")
            self.app.show_error(error)

        self.app.tasks.run(lambda: self.app.player.prepare(tts_stt.dialogue_phrases(self._task["lines"], speed)), ready, failed)

    def _start(self, data: bytes, speed: float, share: float) -> None:
        self._playing_speed = speed
        try:
            self._token = self.app.player.play(data, share * self.app.player.duration(data))
        except tts_stt.AudioError as error:
            self._set_play("Tinglash", "play")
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
            self._set_play("Tinglash", "play")

    def _set_play(self, text: str, icon_name: str) -> None:
        self._play_button.configure(text=text, image=theme.icon(icon_name, 18, theme.ON_ACCENT))

    # --- javoblar ------------------------------------------------------------------------
    def _check(self) -> None:
        if any(choice.get() < 0 for choice in self._choices):
            self.app.toast("Avval hamma savolga javob bering.")
            return
        good = 0
        questions = self._task["questions"]
        for question, choice, buttons, why in zip(questions, self._choices, self._radios, self._explanations):
            right = choice.get() == question["correct"]
            good += right
            for index, radio in enumerate(buttons):
                radio.configure(state="disabled", text_color_disabled=theme.MUTED)
                if index == question["correct"]:
                    radio.configure(text_color_disabled=theme.GOOD, fg_color=theme.GOOD, font=theme.font(15, bold=True))
                elif index == choice.get():
                    radio.configure(text_color_disabled=theme.BAD, fg_color=theme.BAD)
            why.configure(text=question["why"], text_color=theme.GOOD if right else theme.WARN)
            why.pack(fill="x", padx=24, pady=(6, 0))
        score = round(good / len(questions) * 100)
        self._check_button.destroy()
        label(self.footer, f"{len(questions)} tadan {good} tasi to‘g‘ri", 18, theme.score_color(score), bold=True).pack(side="left", padx=(4, 18))
        self._transcript_button = button(self.footer, "Transkriptni ko‘rsatish", self._transcript, icon="eye", height=42)
        self._transcript_button.pack(side="left")
        self._on_checked(score, [choice.get() for choice in self._choices])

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
