"""Dars matni: sarlavha, jadval, misol, maslahat va ogohlantirish.

Hammasi bitta tk.Text ichida, shuning uchun uzun dars ham bir zumda ochiladi. Nemischa misol bosilsa, ovozda o‘qiladi.
Matn bo‘laklari core/course.py dagi Lesson.blocks ko‘rinishida keladi.
"""
from __future__ import annotations

import re
import tkinter
from typing import Callable

import customtkinter as ctk

from core.items import plain_text, segments
from ui import theme

# uslub: (o‘lcham, qalinmi, rang, chap chekka, tepadagi va pastdagi oraliq, fon)
STYLES = {
    "text": (15, False, theme.TEXT, 0, 6, 2, ""),
    "head": (18, True, theme.TEXT, 0, 22, 4, ""),
    "point": (15, False, theme.TEXT, 18, 3, 1, ""),
    "example": (16, True, theme.TEXT, 18, 9, 0, ""),
    "example_uz": (14, False, theme.MUTED, 46, 0, 2, ""),
    "tip": (15, False, theme.TEXT, 16, 11, 11, theme.INFO_BG),
    "warning": (15, False, theme.TEXT, 16, 11, 11, theme.BAD_BG),
}
ICONS = {"tip": ("lightbulb", theme.INFO), "warning": ("triangle-alert", theme.BAD), "example": ("volume-2", theme.ACCENT)}


class RichText(ctk.CTkFrame):
    def __init__(self, parent, on_speak: Callable[[str], None]) -> None:
        super().__init__(parent, fg_color="transparent")
        self._on_speak = on_speak
        self._tables: list[tuple[tkinter.Canvas, list]] = []
        self._table_width = 0
        self._zoom = self._get_widget_scaling()
        family = theme.font_family()
        self._fonts = {bold: theme.pixel_font(self._px(14), bold) for bold in (False, True)}
        self._text = tkinter.Text(self, wrap="word", bg=theme.BG, fg=theme.TEXT, bd=0, highlightthickness=0, padx=self._px(6), pady=self._px(4),
                                  cursor="arrow", state="disabled", width=20, height=6, spacing2=self._px(4), insertwidth=0,
                                  selectbackground=theme.HOVER, selectforeground=theme.TEXT, inactiveselectbackground=theme.HOVER)
        bar = ctk.CTkScrollbar(self, command=self._text.yview)
        self._text.configure(yscrollcommand=bar.set)
        self._text.bind("<Configure>", self._fit_tables)
        bar.pack(side="right", fill="y")
        self._text.pack(side="left", fill="both", expand=True)
        for name, (size, bold, color, left, above, below, background) in STYLES.items():
            options = {"foreground": color, "lmargin1": self._px(left), "lmargin2": self._px(left + (30 if name in ICONS else 0)),
                       "rmargin": self._px(14), "spacing1": self._px(above), "spacing3": self._px(below)}
            if background:
                options.update(background=background, lmargincolor=background, rmargincolor=background)
            for style, weight, shade in (("", bold, color), ("bold", True, color), ("accent", True, theme.ACCENT)):
                self._text.tag_configure(f"{name}_{style}", **{**options, "foreground": shade},
                                         font=(family, -self._px(size), "bold" if weight else "normal"))
        self._text.tag_configure("speak")
        self._text.tag_bind("speak", "<Enter>", lambda _event: self._text.configure(cursor="hand2"))
        self._text.tag_bind("speak", "<Leave>", lambda _event: self._text.configure(cursor="arrow"))

    def _px(self, size: float) -> int:
        return round(size * self._zoom)

    def show(self, blocks: tuple[tuple, ...]) -> None:
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._tables, self._table_width = [], 0
        for tag in self._text.tag_names():
            if tag.startswith("say"):
                self._text.tag_delete(tag)
        for number, (kind, *content) in enumerate(blocks):
            if kind == "table":
                self._text.window_create("end", window=self._table(content[0]), padx=self._px(2), pady=self._px(8))
                self._text.insert("end", "\n")
            elif kind == "example":
                self._example(number, *content)
            else:
                self._line(kind, content[0])
        self._fit_tables()
        self._text.configure(state="disabled")
        self._text.yview_moveto(0)

    def _line(self, kind: str, text: str, extra: tuple[str, ...] = ()) -> None:
        if kind in ICONS:
            name, color = ICONS[kind]
            start = self._text.index("end-1c")
            self._text.image_create("end", image=theme.icon(name, 19, color).create_scaled_photo_image(self._zoom, "dark"),
                                    padx=self._px(5), align="center")
            self._text.tag_add(f"{kind}_", start)
        elif kind == "point":
            self._text.insert("end", "•  ", (f"{kind}_accent",))
        for piece, style in segments(text):
            self._text.insert("end", piece, (f"{kind}_{style}", *extra))
        self._text.insert("end", "\n", (f"{kind}_",))

    def _example(self, number: int, german: str, uzbek: str) -> None:
        tag = f"say{number}"
        self._text.tag_bind(tag, "<Button-1>", lambda _event: self._on_speak(plain_text(german)))
        start = self._text.index("end-1c")
        self._line("example", german, ("speak", tag))
        self._text.tag_add("speak", start)
        self._text.tag_add(tag, start)
        self._line("example_uz", uzbek)

    # --- jadval --------------------------------------------------------------------
    def _table(self, rows: list[tuple[str, ...]]) -> tkinter.Canvas:
        """Bitta Canvas: o‘nlab alohida katakcha vidjetidan ancha tez chiziladi."""
        canvas = tkinter.Canvas(self._text, bg=theme.CARD, bd=0, highlightthickness=0, cursor="arrow")
        self._tables.append((canvas, [[segments(cell) for cell in row] for row in rows]))
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            canvas.bind(event, self._wheel)
        return canvas

    def _fit_tables(self, _event=None) -> None:
        width = self._text.winfo_width() - self._px(20)
        if width > self._px(120) and width != self._table_width:
            self._table_width = width
            for canvas, rows in self._tables:
                self._draw_table(canvas, rows, width)

    def _draw_table(self, canvas: tkinter.Canvas, rows: list[list[list[tuple[str, str]]]], room: int) -> None:
        """Jadval sig‘masa, ustunlar torayadi va uzun matn katak ichida keyingi qatorga o‘tadi."""
        pad, line = self._px(14), self._px(20)
        widths = self._columns(rows, room, 2 * pad)
        total, top = sum(widths), 0
        canvas.delete("all")
        for index, row in enumerate(rows):
            cells = [self._lines(cell, index == 0, width - 2 * pad) for cell, width in zip(row, widths)]
            height = max(len(lines) for lines in cells) * line + pad
            if index == 0:
                canvas.create_rectangle(0, 0, total, height, fill=theme.RAISED, width=0)
            elif index > 1:
                canvas.create_line(pad, top, total - pad, top, fill=theme.BORDER)
            left = 0
            for lines, width in zip(cells, widths):
                for number, pieces in enumerate(lines):
                    x = left + pad
                    for piece, style in pieces:
                        bold = bool(style) or index == 0
                        color = theme.MUTED if index == 0 else theme.ACCENT if style else theme.TEXT
                        canvas.create_text(x, top + pad / 2 + (number + 0.5) * line, text=piece, anchor="w", font=self._fonts[bold], fill=color)
                        x += self._fonts[bold].measure(piece)
                left += width
            top += height
        canvas.configure(width=total, height=top)

    def _columns(self, rows: list, room: int, padding: int) -> list[int]:
        """Har ustunning kengligi: hammasi sig‘sa to‘liq, sig‘masa eng uzun so‘zidan kichik bo‘lmagan holda siqiladi."""
        full, least = [], []
        for column in range(len(rows[0])):
            cells = [(row[column], index == 0) for index, row in enumerate(rows)]
            full.append(max(self._measure(cell, header) for cell, header in cells) + padding)
            least.append(max(self._fonts[True].measure(word) for cell, _header in cells for piece, _style in cell for word in [*piece.split(), ""]) + padding)
        extra = sum(full) - sum(least)
        if sum(full) <= room or extra <= 0:
            return full
        share = max(0.0, min(1.0, (room - sum(least)) / extra))
        return [small + int((wide - small) * share) for wide, small in zip(full, least)]

    def _lines(self, cell: list[tuple[str, str]], header: bool, room: int) -> list[list[tuple[str, str]]]:
        """Katak matnini so‘zlar bo‘yicha qatorlarga bo‘ladi, qalin va rangli bo‘laklar saqlanadi."""
        if self._measure(cell, header) <= room:
            return [cell]
        lines: list[list[tuple[str, str]]] = [[]]
        used = 0
        for piece, style in cell:
            for word in re.findall(r"\s*\S+\s*?|\s+", piece):
                width = self._measure([(word, style)], header)
                if lines[-1] and used + width > room and word[0].isspace():
                    lines.append([])
                    word, used = word.lstrip(), 0
                    width = self._measure([(word, style)], header)
                lines[-1].append((word, style))
                used += width
        return lines

    def _measure(self, cell: list[tuple[str, str]], header: bool) -> int:
        return sum(self._fonts[header or bool(style)].measure(piece) for piece, style in cell)

    def _wheel(self, event) -> None:
        """Sichqoncha jadval ustida turganda ham matn aylanadi."""
        step = -1 if event.num == 4 or event.delta > 0 else 1
        self._text.yview_scroll(step * 3, "units")
