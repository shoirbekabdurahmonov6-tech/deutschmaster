"""Hammasi birdaniga ko‘rinadigan testlar: javoblar belgilanadi, keyin birga tekshiriladi. Dialoglar, Lesen va Hören ishlatadi."""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from ui import theme
from ui.widgets import WrapLabel, button, card, label, plain


class QuestionList(ctk.CTkFrame):
    """questions: {"question", "options", "correct", "why"} (core/items.py dagi radio). on_checked(ball, javoblar) tekshirilgach chaqiriladi.

    Tekshirilgandan keyingi qo‘shimcha tugmalar footer ga joylanadi.
    """

    def __init__(self, parent, app, questions: list[dict], on_checked: Callable[[int, list[int]], None]) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=0)
        self.app, self._questions, self._on_checked = app, questions, on_checked
        self._choices: list[ctk.IntVar] = []
        self._radios: list[list[ctk.CTkRadioButton]] = []
        self._explanations: list[WrapLabel] = []
        for number, question in enumerate(questions, 1):
            self._question(number, question)
        self.footer = plain(self)
        self.footer.pack(fill="x", padx=6, pady=(6, 12))
        self._check_button = button(self.footer, "Javoblarni tekshirish", self._check, kind="primary", icon="check", height=44)
        self._check_button.pack(side="left")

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

    def _check(self) -> None:
        if any(choice.get() < 0 for choice in self._choices):
            self.app.toast("Avval hamma savolga javob bering.")
            return
        good = 0
        for question, choice, buttons, why in zip(self._questions, self._choices, self._radios, self._explanations):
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
        score = round(good / len(self._questions) * 100)
        self._check_button.destroy()
        label(self.footer, f"{len(self._questions)} tadan {good} tasi to‘g‘ri", 18, theme.score_color(score), bold=True).pack(side="left", padx=(4, 18))
        self._on_checked(score, [choice.get() for choice in self._choices])
