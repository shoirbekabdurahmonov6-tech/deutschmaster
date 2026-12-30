"""O‘qiladigan nemischa matn: so‘zi bosilsa, ma’nosi chiqadi.

WordText matnning o‘zi (to‘ldiriladigan matn va tarjima arenasi), WordHint bosilgan so‘z ma’nosi turadigan qator.
Kitob oynasi (reader.py) ham sichqoncha ostidagi so‘zni word_under() bilan topadi.
"""
from __future__ import annotations

import tkinter
from typing import Callable

import customtkinter as ctk

from core import german, glossary, srs
from core.glossary import Glossary
from core.items import plain_text, segments
from ui import theme
from ui.widgets import WrapLabel, button, plain

HOLE = "\uFFFC"  # matn ichida vidjet turadigan joy


def word_under(text: tkinter.Text, x: int, y: int, source: Callable[[int], str]) -> tuple[int, int, int] | None:
    """Sichqoncha ostidagi so‘z: (qator, boshi, oxiri). source(qator) shu qator matnini beradi. Bo‘sh joyda None."""
    line, column = map(int, text.index(f"@{x},{y}").split("."))
    box = text.bbox(f"{line}.{column}")
    if not box or not (box[0] <= x <= box[0] + box[2] and box[1] <= y <= box[1] + box[3]):
        return None
    return next(((line, *match.span()) for match in glossary.WORD.finditer(source(line)) if match.start() <= column < match.end()), None)


class WordText(ctk.CTkFrame):
    """Balandligi matnga moslashadi, o‘zi aylanmaydi. on_word(gap, so‘zning gapdagi o‘rni, so‘z) so‘z bosilganda chaqiriladi."""

    def __init__(self, parent, on_word: Callable[[str, int, str], None] | None = None, size: int = 18) -> None:
        super().__init__(parent, fg_color=theme.CARD, corner_radius=0, width=0, height=60)
        self.pack_propagate(False)
        self._on_word, self._lines = on_word, [""]
        self._zoom = self._get_widget_scaling()
        self._seen_width = 0
        self._over: tuple[int, int, int] | None = None
        pixels = round(size * self._zoom)
        self.sheet = tkinter.Text(self, wrap="word", bg=theme.CARD, fg=theme.TEXT, bd=0, highlightthickness=0, cursor="arrow", state="disabled", width=20,
                                  height=2, insertwidth=0, font=theme.pixel_font(pixels), spacing2=round(pixels * 0.5), spacing3=round(pixels * 0.5),
                                  selectbackground=theme.HOVER, selectforeground=theme.TEXT, inactiveselectbackground=theme.HOVER)
        self.sheet.pack(fill="both", expand=True)
        self.sheet.tag_configure("mark", foreground=theme.ACCENT, font=theme.pixel_font(pixels, True))
        self.sheet.tag_configure("over", background=theme.RAISED)
        self.sheet.tag_configure("picked", background=theme.ACCENT, foreground=theme.ON_ACCENT)
        self.sheet.bind("<Configure>", self._resized)
        if on_word:
            self.sheet.bind("<Button-1>", self._click)
            self.sheet.bind("<Motion>", self._hover)
            self.sheet.bind("<Leave>", lambda _event: self._show_over(None))

    def show(self, text: str, holes: list[tkinter.Misc] = ()) -> None:
        """holes: matndagi HOLE belgilari o‘rnida turadigan vidjetlar (otasi self.sheet bo‘lsin). **Qalin** joylar rangli ko‘rinadi."""
        self._lines, self._over = plain_text(text).split("\n"), None
        self.sheet.configure(state="normal")
        self.sheet.delete("1.0", "end")
        for place, piece in enumerate(text.split(HOLE)):
            if place:
                self.sheet.window_create("end", window=holes[place - 1], padx=round(3 * self._zoom), pady=round(2 * self._zoom), align="center")
            for part, style in segments(piece):
                self.sheet.insert("end", part, ("mark",) if style else ())
        self.sheet.configure(state="disabled")
        self.fit()

    def fit(self) -> None:
        """Matn yoki ichidagi vidjet o‘zgardi: balandlik qayta o‘lchanadi."""
        self.after_idle(self._measure)

    def _resized(self, event) -> None:
        if abs(event.width - self._seen_width) > 2:
            self._seen_width = event.width
            self._measure()

    def _measure(self) -> None:
        if self.winfo_exists() and self.sheet.winfo_width() > 40:
            found = self.sheet.count("1.0", "end", "update", "ypixels")
            pixels = found[0] if isinstance(found, tuple) else found
            if pixels:
                self.configure(height=round(pixels / self._zoom) + 4)

    # --- so‘zga bosish --------------------------------------------------------------------
    def _word_at(self, event) -> tuple[int, int, int] | None:
        return word_under(self.sheet, event.x, event.y, lambda line: self._lines[line - 1] if line <= len(self._lines) else "")

    def _hover(self, event) -> None:
        self._show_over(self._word_at(event))

    def _show_over(self, spot: tuple[int, int, int] | None) -> None:
        if spot != self._over:
            self._over = spot
            self.sheet.tag_remove("over", "1.0", "end")
            self.sheet.configure(cursor="hand2" if spot else "arrow")
            if spot:
                self.sheet.tag_add("over", f"{spot[0]}.{spot[1]}", f"{spot[0]}.{spot[2]}")

    def _click(self, event) -> None:
        spot = self._word_at(event)
        if spot:
            line, start, end = spot
            self.sheet.tag_remove("picked", "1.0", "end")
            self.sheet.tag_add("picked", f"{line}.{start}", f"{line}.{end}")
            text = self._lines[line - 1].replace(HOLE, "…")
            first, last = next((left, right) for left, right in german.spans(text) if left <= start < right)
            self._on_word(text[first:last], start - first, text[start:end])


class WordHint(ctk.CTkFrame):
    """Bosilgan so‘zning ma’nosi bitta qatorda, yonida tinglash va kartochkaga qo‘shish tugmalari."""

    def __init__(self, parent, app, level: str) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=40)
        self.app, self.db, self._level = app, app.db, level
        self._buttons = plain(self)
        self._buttons.pack(side="right")
        self._line = WrapLabel(self, "Notanish so‘zni bosing, ma’nosi shu yerda chiqadi.", 14, theme.FAINT)
        self._line.pack(side="left", fill="x", expand=True, pady=8)

    def look(self, sentence: str, start: int, raw: str, own: Glossary | None = None) -> None:
        for child in self._buttons.winfo_children():
            child.destroy()
        found = glossary.find(sentence, start, own)
        if not found:
            self._line.configure(text=f"{raw}: lug‘atda topilmadi. Ism yoki joy nomi bo‘lishi mumkin.", text_color=theme.MUTED)
            return
        word = found[0].word
        self._line.configure(text=f"{srs.full_form({'forms': '', **word})} — {word['uz']}", text_color=theme.ARTICLE_COLORS[word["article"]])
        button(self._buttons, "", lambda: self.app.speak_german(srs.headword(word)), kind="ghost", icon="volume-2", width=36, height=34).pack(side="left")
        if found[0].is_word and not self.db.is_card(word):
            add = button(self._buttons, "Kartochkaga", kind="ghost", icon="plus", height=34)
            add.configure(command=lambda: self._save(add, word, sentence))
            add.pack(side="left")

    def _save(self, add: ctk.CTkButton, word: dict, sentence: str) -> None:
        try:
            self.db.collect_word(word, word.get("level") or self._level, sentence)
        except ValueError as error:
            self.app.show_error(error)
            return
        add.configure(text="Qo‘shildi", image=theme.icon("check", 18, theme.GOOD), state="disabled")
