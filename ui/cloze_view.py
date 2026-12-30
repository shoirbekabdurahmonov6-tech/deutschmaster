"""Matnni to‘ldirish oynasi: tushib qolgan so‘zlar pastdagi ro‘yxatdan joyiga qo‘yiladi. Dars, mavzu takrori va oraliq imtihon ishlatadi."""
from __future__ import annotations

import tkinter
from typing import Callable

import customtkinter as ctk

from core import exercises
from core.cloze import Cloze
from core.glossary import Glossary
from ui import theme
from ui.exercise_view import Results, score_of
from ui.widgets import Flow, WrapLabel, button, card, clear, label, plain, scroll
from ui.word_text import HOLE, WordHint, WordText

Actions = list[tuple[str, str, Callable[[], None]]]


class ClozeView(ctk.CTkFrame):
    """start(matn, on_checked) boshlaydi. on_checked(natijalar) tekshirilgach chaqiriladi va pastki tugmalarni qaytaradi: [(matn, ikonka, buyruq)].

    So‘z bosilsa, tanlangan (bo‘lmasa birinchi) bo‘sh joyga tushadi, to‘ldirilgan joy bosilsa, so‘z ro‘yxatga qaytadi.
    Klaviatura: raqam so‘zni qo‘yadi, Backspace oxirgisini qaytaradi, Enter tekshiradi va davom ettiradi.
    """

    def __init__(self, parent, app, exam: bool = False, board: bool = False, words: Glossary | None = None) -> None:
        """exam: imtihonda so‘zlarning ma’nosi ko‘rsatilmaydi. board: uzun matnda so‘zlar tepadagi ko‘k lavhada qimirlamay turadi.

        words: matnning o‘z lug‘ati.
        """
        super().__init__(parent, fg_color="transparent")
        self.app, self.db, self._exam, self._own = app, app.db, exam, words
        self._board = card(self, fg_color=theme.INFO_BG) if board else None
        if self._board:
            self._board.pack(fill="x", padx=6, pady=(0, 8))
        self._panel = card(self)
        self._panel.pack(side="bottom", fill="x", padx=6, pady=(8, 2))
        self._stage = scroll(self)
        self._stage.pack(fill="both", expand=True)
        tkinter.Misc.bind(self, "<Key>", self._key)

    def start(self, text: Cloze, on_checked: Callable[[Results], Actions]) -> None:
        self._text, self._on_checked, self._recorded = text, on_checked, False
        self.restart()

    def restart(self) -> None:
        """Xato bilan to‘ldirilgan matn boshidan: bo‘sh joylar tozalanadi, so‘zlar qayta aralashadi."""
        self.app.player.stop()
        clear(self._stage)
        self._bank = self._text.bank()
        self._chosen: list[int | None] = [None] * len(self._text.gaps)  # har bo‘sh joyga ro‘yxatdagi qaysi so‘z qo‘yilgan
        self._target, self._checked = 0, False
        self._actions: Actions = []
        box = card(self._stage)
        box.pack(fill="x", padx=2)
        note = f"Bo‘sh joylarga mos so‘zni qo‘ying. {len(self._text.extra)} ta so‘z ortiqcha." if self._text.extra else "Bo‘sh joylarga mos so‘zni qo‘ying."
        WrapLabel(box, note, 14, theme.MUTED).pack(fill="x", padx=24, pady=(14 if self._board else 18, 2))
        if not self._board:
            self._show_head(box)
        if self._board:
            clear(self._board)
        hint = None if self._exam else WordHint(self._board or box, self.app, self._text.level)
        sheet = WordText(box, (lambda sentence, start, raw: hint.look(sentence, start, raw, self._own)) if hint else None)
        sheet.pack(fill="x", padx=24, pady=(0, 6 if hint else 18))
        self._gaps = [ctk.CTkButton(sheet.sheet, text="", width=92, height=30, corner_radius=8, border_width=2, font=theme.font(16, bold=True),
                                    bg_color=theme.CARD, text_color_disabled=theme.TEXT, command=lambda place=place: self._touch(place))
                      for place in range(len(self._text.gaps))]
        sheet.show(HOLE.join(self._text.parts), self._gaps)
        self._sheet = sheet
        self._words = Flow(self._board or self._stage, gap=6 if self._board else 8)
        self._words.pack(fill="x", padx=16 if self._board else 4, pady=(12, 0) if self._board else (14, 8))
        if hint:
            hint.pack(fill="x", padx=18 if self._board else 24, pady=(0, 2 if self._board else 10))
        used = theme.INFO_BG if self._board else theme.BG
        self._chips = [button(self._words, word, lambda place=place: self._put(place), height=34 if self._board else 44, font=theme.font(15 if self._board else 16),
                              text_color_disabled=used) for place, word in enumerate(self._bank)]
        self._words.arrange()
        self._after = plain(self._stage)
        self._after.pack(fill="x")
        self._refresh()
        self.focus_set()

    def _show_head(self, box) -> None:
        head = plain(box)
        head.pack(fill="x", padx=24, pady=(0, 8))
        label(head, self._text.title, 20, bold=True).pack(side="left")
        if not self._exam:
            button(head, "Tarjimasi", self._toggle_translation, kind="ghost", icon="languages", height=32).pack(side="right")

    # --- to‘ldirish ---------------------------------------------------------------------
    def _put(self, word: int) -> None:
        if self._checked or word in self._chosen:
            return
        if self._chosen[self._target] is not None:
            self._target = self._chosen.index(None) if None in self._chosen else self._target
        self._chosen[self._target] = word
        if None in self._chosen:
            following = [*range(self._target + 1, len(self._chosen)), *range(self._target)]
            self._target = next(place for place in following if self._chosen[place] is None)
        self._refresh()

    def _touch(self, place: int) -> None:
        if not self._checked:
            self._target, self._chosen[place] = place, None
            self._refresh()

    def _refresh(self) -> None:
        for place, gap in enumerate(self._gaps):
            word, active = self._chosen[place], place == self._target and None in self._chosen
            gap.configure(text="……" if word is None else self._bank[word], fg_color=theme.BG if word is None else theme.HOVER,
                          border_color=theme.ACCENT if active else theme.BORDER, text_color=theme.FAINT if word is None else theme.TEXT)
        for place, chip in enumerate(self._chips):
            used = place in self._chosen
            chip.configure(state="disabled" if used else "normal", fg_color=(theme.INFO_BG if self._board else theme.BG) if used else theme.RAISED)
        self._sheet.fit()
        clear(self._panel)
        self._panel.configure(fg_color=theme.CARD)
        ready = None not in self._chosen
        button(self._panel, "Tekshirish", self._check, kind="primary" if ready else "secondary", icon="check", height=44, width=150).pack(
            side="right", padx=14, pady=10)
        filled = sum(word is not None for word in self._chosen)
        WrapLabel(self._panel, f"{filled} / {len(self._chosen)} joy to‘ldirildi. Qo‘yilgan so‘zni bossangiz, u ro‘yxatga qaytadi.", 13, theme.MUTED).pack(
            side="left", fill="x", expand=True, padx=20)

    # --- tekshirish -----------------------------------------------------------------------
    def _check(self) -> None:
        if None in self._chosen:
            self.app.toast("Avval hamma bo‘sh joyni to‘ldiring.")
            return
        given = [self._bank[word] for word in self._chosen]
        results = self._text.check(given)
        self._checked = True
        for gap, answer, (item, ok) in zip(self._gaps, given, results):
            gap.configure(state="disabled", text=answer if ok else f"{answer}  →  {item.answers[0]}", fg_color=theme.GOOD_BG if ok else theme.BAD_BG,
                          border_color=theme.GOOD if ok else theme.BAD)
        self._sheet.fit()
        if not self._recorded:  # takrorlash ro‘yxatiga faqat birinchi urinish ta’sir qiladi
            self._recorded = True
            for answer, (item, ok) in zip(given, results):
                exercises.record(self.db, self._text.level, item, ok, answer)
        self._words.pack_forget()
        if self._board:
            self._board.configure(height=1)
        self._show_translation()
        self._actions = self._on_checked(results)
        self._show_panel(results)
        self.focus_set()

    def _toggle_translation(self) -> None:
        """Matnni tushunmagan o‘quvchi tarjimasini oldindan ham ochib ko‘ra oladi."""
        if self._checked:
            return
        if self._after.winfo_children():
            clear(self._after)
            self._after.configure(height=1)  # bo‘shagan freym o‘zi qisqarmaydi
        else:
            self._show_translation()

    def _show_translation(self) -> None:
        clear(self._after)
        box = card(self._after)
        box.pack(fill="x", padx=2, pady=(12, 4))
        row = plain(box)
        row.pack(fill="x", padx=20, pady=(12, 2))
        label(row, "Tarjimasi", 14, theme.MUTED).pack(side="left", padx=4)
        if self._checked:  # undan oldin ovoz javoblarni aytib qo‘ygan bo‘lardi
            button(row, "Matnni tinglash", lambda: self.app.speak_german(self._text.text), kind="ghost", icon="volume-2", height=36).pack(side="right")
        WrapLabel(box, self._text.uz, 15).pack(fill="x", padx=24, pady=(0, 16))

    def _show_panel(self, results: Results) -> None:
        right, passed = sum(ok for _item, ok in results), score_of(results) >= exercises.PASS_SCORE
        color, background, name = ((theme.GOOD, theme.GOOD_BG, "circle-check") if right == len(results) else
                                   (theme.WARN, theme.WARN_BG, "circle-check") if passed else (theme.BAD, theme.BAD_BG, "circle-x"))
        clear(self._panel)
        self._panel.configure(fg_color=background)
        for index, (text, icon_name, command) in enumerate(self._actions):
            button(self._panel, text, command, kind="secondary" if index else "primary", icon=icon_name, height=44).pack(
                side="right", padx=(4, 14 if index == 0 else 0), pady=10)
        ctk.CTkLabel(self._panel, text="", image=theme.icon(name, 26, color)).pack(side="left", padx=(18, 12), pady=12)
        note = "" if passed or self._exam else " Xatolaringizga qarang va matnni yana to‘ldiring."
        WrapLabel(self._panel, f"{len(results)} tadan {right} tasi to‘g‘ri.{note}", 15, bold=True).pack(side="left", fill="x", expand=True, pady=10)

    def _key(self, event) -> None:
        if event.keysym in ("Return", "KP_Enter"):
            if self._checked and self._actions:
                self._actions[0][2]()
            elif not self._checked:
                self._check()
        elif event.keysym == "BackSpace" and not self._checked:
            filled = [place for place, word in enumerate(self._chosen) if word is not None]
            if filled:
                self._touch(filled[-1])
        elif event.char.isdigit() and 0 < int(event.char) <= len(self._bank):
            self._put(int(event.char) - 1)
