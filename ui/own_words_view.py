"""“Mening so‘zlarim” ko‘rinishlari, dars, suhbat mavzusi, grammatika videosi va mavzu takrori uchun bitta. Qoidasi core/own_words.py da.

    WordAdder(parent, app, spot)      so‘z qo‘shish kartochkasi: nemischasi yoziladi, artikli va ma’nosini ilova topadi
    TopicWords(parent, app, spot)     mavzu lug‘ati va o‘z so‘zlaringiz yonma-yon, tor oynada o‘z so‘zlaringiz tepada
"""
from __future__ import annotations

import tkinter
from typing import Callable

import customtkinter as ctk

from core import own_words, srs
from core.own_words import CLOSE, EXACT, HERE, KNOWN, Found, Spot
from ui import theme
from ui.widgets import Flow, WrapLabel, bind_enter, button, card, clear, field_label, focus_soon, label, plain, reveal

POS = {"Ot": "n", "Fe’l": "v", "Sifat": "a", "Ravish": "d", "Ibora": "x"}
WIDE = 600  # shundan keng joyda ikki ustun sig‘adi


class WordAdder(ctk.CTkFrame):
    """on_change: so‘z qo‘shilgach yoki olib tashlangach chaqiriladi. small: joy kam, izoh va qo‘shilgan so‘zlar ro‘yxati ko‘rsatilmaydi."""

    def __init__(self, parent, app, spot: Spot, on_change: Callable[[], None] | None = None, small: bool = False) -> None:
        super().__init__(parent, fg_color=theme.CARD, corner_radius=theme.RADIUS, width=0, height=0)
        self.app, self.db, self._spot, self._on_change, self._small = app, app.db, spot, on_change, small
        self._offered: tuple[str, dict] | None = None  # (yozilgan matn, taklif qilingan yagona so‘z): yana Enter bosilsa, shu qo‘shiladi
        title = plain(self)
        title.pack(fill="x", padx=16, pady=(12, 0))
        ctk.CTkLabel(title, text="", image=theme.icon("book-plus", 20, theme.ACCENT)).pack(side="left", padx=(0, 8))
        label(title, "Yangi so‘z qo‘shish", 15, bold=True).pack(side="left")
        if not small:
            WrapLabel(self, f"Eshitganingizni yozing, artikli va ma’nosini ilova topadi. So‘z {spot.name}ning lug‘ati yonida turadi va u bilan birga so‘raladi.",
                      13, theme.MUTED).pack(fill="x", padx=16, pady=(2, 0))
        row = plain(self)
        row.pack(fill="x", padx=12, pady=(8, 12))
        self._button = button(row, "Qo‘shish", self._search, kind="primary", icon="plus", height=40)
        self._button.pack(side="right", padx=4)
        self._entry = ctk.CTkEntry(row, height=40, font=theme.font(15), placeholder_text="Masalan: Stau")
        self._entry.pack(side="left", fill="x", expand=True, padx=4)
        bind_enter(self._entry, self._search)
        self._answer = plain(self)
        self._chips = Flow(self, gap=6)
        self._show_chips()

    def focus_entry(self) -> None:
        focus_soon(self, self._entry)

    # --- qidirish -------------------------------------------------------------------------
    def _search(self) -> None:
        if self._button.cget("state") == "disabled":
            return
        text = self._entry.get()
        if self._offered and self._offered[0] == text:
            self._add(self._offered[1])
            return
        try:
            own_words.tidy(text)
        except ValueError as error:
            self.app.toast(str(error), "bad")
            return
        self._hide_answer()
        self._button.configure(state="disabled", text="Qidirilmoqda…")
        self.app.tasks.run(lambda: own_words.look_up(self.db, self.app.engine, self._spot, text), self._found, self._failed)

    def _failed(self, error: Exception) -> None:
        if self.winfo_exists():
            self._button.configure(state="normal", text="Qo‘shish")
            self.app.show_error(error)

    def _found(self, found: Found) -> None:
        if not self.winfo_exists():
            return
        self._button.configure(state="normal", text="Qo‘shish")
        if found.how == EXACT and len(found.words) == 1:
            self._add(found.words[0])
        elif found.words:
            self._choose(found)
        else:
            self._form(found)

    def _choose(self, found: Found) -> None:
        """Bir nechta mos so‘z yoki to‘liq ishonch yo‘q: qaysi biri ekanini foydalanuvchi aytadi."""
        self._answer.pack(fill="x", padx=16, pady=(0, 12), before=self._chips)
        self._offered = (self._entry.get(), found.words[0]) if len(found.words) == 1 and found.how != CLOSE else None
        text = "Aynan bunday so‘z topilmadi. Balki shudir?" if found.how == CLOSE else "Shu so‘zmi?" if len(found.words) == 1 else "Qaysi biri?"
        WrapLabel(self._answer, f"{found.problem} {text}".strip(), 14, theme.MUTED).pack(fill="x", pady=(0, 4))
        for word in found.words:
            line = ctk.CTkFrame(self._answer, fg_color=theme.RAISED, corner_radius=10, width=0, height=0)
            line.pack(fill="x", pady=3)
            button(line, "Qo‘shish", lambda one=word: self._add(one), kind="primary", icon="check", height=34).pack(side="right", padx=10, pady=8)
            WrapLabel(line, srs.full_form(word), 15, theme.ARTICLE_COLORS[word["article"]], bold=True).pack(fill="x", padx=(14, 8), pady=(6, 0))
            WrapLabel(line, word["uz"], 14, theme.MUTED).pack(fill="x", padx=(14, 8), pady=(0, 6))
        if found.draft:
            button(self._answer, "Yo‘q, o‘zim yozaman", lambda: self._form(found), kind="ghost", icon="pencil-line", height=34).pack(anchor="w")
        reveal(self._answer)

    # --- qo‘lda kiritish --------------------------------------------------------------------
    def _form(self, found: Found) -> None:
        draft = found.draft or {"pos": "n", "article": "", "lemma": self._entry.get().strip(), "plural": "", "uz": ""}
        self._hide_answer()
        self._answer.pack(fill="x", padx=16, pady=(0, 12), before=self._chips)
        hint = found.problem or ("" if self.app.ai_client.has_any_key() else "AI kalitini kiritsangiz, bunday so‘zlarni ham ilovaning o‘zi topadi.")
        WrapLabel(self._answer, f"Bu so‘z ilova lug‘atida yo‘q, ma’nosini o‘zingiz yozing. {hint}".strip(), 14, theme.MUTED).pack(fill="x", pady=(0, 6))
        choices = Flow(self._answer, gap=10)
        choices.pack(fill="x", pady=(0, 6))
        pos = ctk.CTkSegmentedButton(choices, values=list(POS), height=34, font=theme.font(14))
        pos.set(next(name for name, code in POS.items() if code == draft["pos"]))
        article = ctk.CTkSegmentedButton(choices, values=list(srs.ARTICLES), height=34, font=theme.font(14))
        article.set(draft["article"])
        choices.arrange()
        grid = plain(self._answer)
        grid.pack(fill="x")
        grid.grid_columnconfigure((0, 1), weight=1, uniform="fields")
        fields = {}
        for place, (name, title) in enumerate((("lemma", "Nemischasi"), ("uz", "O‘zbekchasi"), ("plural", "Ko‘pligi (yo‘q bo‘lsa —)"))):
            cell = plain(grid)
            cell.grid(row=place // 2, column=place % 2, sticky="ew", padx=(0 if place % 2 == 0 else 6, 6 if place % 2 == 0 else 0), pady=(0, 8))
            field_label(cell, title).pack(anchor="w", pady=(0, 2))
            fields[name] = ctk.CTkEntry(cell, height=38, font=theme.font(15))
            fields[name].insert(0, draft[name])
            fields[name].pack(fill="x")

        def save() -> None:
            word = {name: field.get().strip() for name, field in fields.items()} | {"pos": POS[pos.get()], "article": article.get()}
            if word["pos"] != "n":
                word |= {"article": "", "plural": ""}
            self._add(word)

        def toggle(_value: str = "") -> None:
            state = "normal" if pos.get() == "Ot" else "disabled"
            article.configure(state=state)
            fields["plural"].configure(state=state)

        pos.configure(command=toggle)
        toggle()
        for field in fields.values():
            bind_enter(field, save)
        actions = plain(grid)
        actions.grid(row=1, column=1, sticky="se", pady=(0, 8))
        button(actions, "Bekor qilish", self._hide_answer, kind="ghost", height=38).pack(side="left", padx=(0, 6))
        button(actions, "Saqlash", save, kind="primary", icon="check", height=38).pack(side="left")
        focus_soon(self, fields["uz"] if draft["lemma"] else fields["lemma"])
        reveal(self._answer)

    # --- saqlash ------------------------------------------------------------------------------
    def _add(self, word: dict) -> None:
        try:
            result = own_words.add(self.db, self._spot, word)
        except ValueError as error:
            self.app.toast(str(error), "bad")
            return
        name = f"“{srs.headword(word)}”: {word['uz']}"
        if result == HERE:
            self.app.toast(f"{name}. Bu so‘z shu mavzuda allaqachon bor.")
        else:
            self.app.toast(f"{name}. {'Lug‘atda bor edi, mavzuga ulandi' if result == KNOWN else 'Qo‘shildi'}, ertadan so‘raladi.", "good")
        self._hide_answer()
        self._entry.delete(0, "end")
        self.focus_entry()
        self._changed()

    def _changed(self) -> None:
        self._show_chips()
        if self._on_change:
            self._on_change()

    def _hide_answer(self) -> None:
        clear(self._answer)
        self._answer.pack_forget()
        self._offered = None

    def _show_chips(self) -> None:
        """Shu joyga qo‘shilgan so‘zlar: bosilsa, talaffuzi eshitiladi."""
        clear(self._chips)
        words = [] if self._small else own_words.mine(self.db, self._spot)
        for word in words:
            chip = ctk.CTkFrame(self._chips, fg_color=theme.RAISED, corner_radius=10, width=0, height=0)
            button(chip, f"{srs.headword(word)}: {srs.meanings(word['uz'])[0]}", lambda text=srs.headword(word): self.app.speak_german(text), kind="ghost",
                   height=30, font=theme.font(13), text_color=theme.ARTICLE_COLORS[word["article"]]).pack(side="left", padx=(2, 0), pady=1)
            button(chip, "", lambda one=word: self._remove(one), kind="ghost", icon="x", width=28, height=28).pack(side="left", padx=(0, 2))
        self._chips.pack(fill="x", padx=16, pady=(0, 12) if words else 0)
        self._chips.arrange()

    def _remove(self, word: dict) -> None:
        remove(self.app, self._spot, word)
        self._changed()


def remove(app, spot: Spot, word: dict) -> None:
    deleted = own_words.remove(app.db, spot, word)
    app.toast(f"“{srs.headword(word)}” olib tashlandi." if deleted else f"“{srs.headword(word)}” mavzudan olindi, lug‘atda qoldi.")


class TopicWords(ctk.CTkFrame):
    """Mavzuning ikki xil so‘zi bitta joyda. on_change: o‘z so‘zlari o‘zgarganda chaqiriladi."""

    def __init__(self, parent, app, spot: Spot, on_change: Callable[[], None] | None = None) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=0)
        self.app, self._spot, self._on_change, self._columns = app, spot, on_change, 0
        words = own_words.course(app.db, spot)
        self._course = plain(self) if words else None
        self._mine = plain(self)
        if self._course:
            self._title(self._course, "Mavzu lug‘ati", len(words))
            for word in words:
                self._row(self._course, word)
        self._count = self._title(self._mine, "Mening so‘zlarim", 0)
        WordAdder(self._mine, app, spot, self._changed, small=True).pack(fill="x", pady=(0, 3))
        self._list = plain(self._mine)
        self._list.pack(fill="x")
        self._show_mine()
        self._place(1)
        tkinter.Misc.bind(self, "<Configure>", lambda event: self._place(2 if event.width / self._get_widget_scaling() >= WIDE else 1), add="+")

    def _place(self, columns: int) -> None:
        if columns == self._columns:
            return
        self._columns = columns
        side_by_side = columns == 2 and self._course is not None
        self.grid_columnconfigure(0, weight=1, uniform="words" if side_by_side else "")
        self.grid_columnconfigure(1, weight=1 if side_by_side else 0, uniform="words" if side_by_side else "")
        if self._course:
            self._course.grid(row=0 if side_by_side else 1, column=0, sticky="new", padx=(0, 6 if side_by_side else 0), pady=(0 if side_by_side else 14, 0))
        self._mine.grid(row=0, column=1 if side_by_side else 0, sticky="new", padx=(6 if side_by_side else 0, 0))

    @staticmethod
    def _title(parent, text: str, count: int) -> ctk.CTkLabel:
        row = plain(parent)
        row.pack(fill="x", padx=6, pady=(0, 6))
        label(row, text, 16, bold=True).pack(side="left")
        note = label(row, f"{count} ta" if count else "", 13, theme.MUTED)
        note.pack(side="right")
        return note

    def _changed(self) -> None:
        self._show_mine()
        if self._on_change:
            self._on_change()

    def _show_mine(self) -> None:
        words = own_words.mine(self.app.db, self._spot)
        self._count.configure(text=f"{len(words)} ta" if words else "")
        clear(self._list)
        self._list.configure(height=1)
        for word in reversed(words):  # yangi qo‘shilgani tepada
            self._row(self._list, word, lambda one=word: self._remove(one))

    def _remove(self, word: dict) -> None:
        remove(self.app, self._spot, word)
        self._changed()

    def _row(self, parent, word: dict, on_remove: Callable[[], None] | None = None) -> None:
        box = card(parent)
        box.pack(fill="x", pady=3)
        speak = f"{srs.headword(word)}. {word['example_de']}"
        button(box, "", lambda: self.app.speak_german(speak), kind="ghost", icon="volume-2", width=38, height=38).pack(side="left", padx=(6, 2))
        if on_remove:
            button(box, "", on_remove, kind="ghost", icon="x", width=32, height=32).pack(side="right", padx=6)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=8)
        WrapLabel(texts, srs.full_form(word), 16, theme.ARTICLE_COLORS[word["article"]], bold=True).pack(fill="x")
        WrapLabel(texts, word["uz"], 14, theme.TEXT).pack(fill="x")
        if word["example_de"]:
            WrapLabel(texts, f"{word['example_de']}  {word['example_uz']}".strip(), 13, theme.MUTED).pack(fill="x")
