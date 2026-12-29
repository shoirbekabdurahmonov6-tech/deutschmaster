"""Imtihon qismlarining ko‘rinishi: savollar, saytlar, moslashtirish, blanka, yozma ish va gapirish.

Yangi ko‘rinish: shu yerda funksiya yozing, VIEWS ga qo‘shing va nomini core/exam.py dagi Teil.view da ishlating.
Har funksiya (parent, desk, part, teil) oladi. desk — ui/exam.py dagi RunView: javoblar va ovoz shu orqali.
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import exercises
from core.exam import Part, Passage, Teil, Unit
from ui import theme
from ui.voice_input import VoiceInput
from ui.widgets import Flow, UmlautBar, WordCounter, WrapLabel, button, card, label, plain, set_text, text_value

LETTERS = "abc"
SHORT_OPTION = 28  # shundan uzun variantlar bir qatorga sig‘maydi, ustma-ust chiqadi
SHORT_CARD, TINY_CARD = 330, 34  # kartochkalar shundan qisqa bo‘lsa ikki va uch ustunga joylashadi
SHORT_TITLE = 12  # “Montag”, “Lücke 1”: savol nomi va harflar bir qatorda chiqadi
FEW_CARDS = 5
SHORT_CUE = 34  # shundan uzun bandlar kartochkada ro‘yxat bo‘lib chiqadi
LONG_TALK = 20  # shuncha va undan ko‘p ball beriladigan topshiriq: bir necha daqiqalik nutq


class Choice(ctk.CTkFrame):
    """Variantlar: tanlangani ajralib turadi va on_pick(qiymat) ga beriladi. options: {qiymat: ko‘rinadigan matn}"""

    def __init__(self, parent, options: dict[str, str], value: str, on_pick: Callable[[str], None]) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=0)
        self._on_pick = on_pick
        self._buttons: dict[str, ctk.CTkButton] = {}
        in_row = all(len(text) <= SHORT_OPTION for text in options.values())
        for index, (option, text) in enumerate(options.items()):
            one = button(self, text, lambda picked=option: self._pick(picked), height=44, font=theme.font(15),
                         anchor="w" if len(options) > 2 and max(map(len, options.values())) > 1 else "center")
            one.grid(row=0 if in_row else index, column=index if in_row else 0, sticky="ew", padx=(0, 8), pady=3)
            self.grid_columnconfigure(index if in_row else 0, weight=1, uniform="choice")
            self._buttons[option] = one
        self._mark(value)

    def _pick(self, value: str) -> None:
        self._mark(value)
        self._on_pick(value)

    def _mark(self, value: str) -> None:
        for option, one in self._buttons.items():
            chosen = option == value
            one.configure(fg_color=theme.ACCENT if chosen else theme.RAISED, hover_color=theme.ACCENT_HOVER if chosen else theme.HOVER,
                          text_color=theme.ON_ACCENT if chosen else theme.TEXT)


def reading(parent, text: str) -> None:
    """O‘qiladigan matn. “joyi | yozuv” ko‘rinishidagisi e’lon taxtasi bo‘lib chiqadi."""
    place, separator, sign = text.partition(" | ")
    if separator:
        label(parent, place, 13, theme.MUTED).pack(anchor="w", padx=22, pady=(14, 0))
    sheet = ctk.CTkFrame(parent, fg_color=theme.BG, border_width=2 if separator else 0, border_color=theme.FAINT, corner_radius=8)
    sheet.pack(fill="x", padx=22, pady=(6 if separator else 18, 4))
    lines = (sign if separator else text).split("\n")
    titled = len(lines) > 2 and lines[0][-1].isalnum()  # birinchi qatori sarlavha: tinish belgisi bilan tugamaydi
    inner = plain(sheet)
    inner.pack(fill="x", padx=18, pady=(12, 6))
    for index, line in enumerate(lines):
        WrapLabel(inner, line, 16, bold=bool(separator) or titled and index == 0).pack(fill="x", pady=(0, 7))


def introduction(parent, text: str) -> None:
    """Butun Teil uchun umumiy kirish yoki vaziyat."""
    if text:
        box = card(parent)
        box.pack(fill="x", padx=6, pady=5)
        reading(box, text)
        plain(box, height=14).pack()


def listen_button(row, desk, passage: Passage, plays: int) -> None:
    listen = button(row, "", kind="secondary", icon="play", width=142, height=38)
    listen.configure(command=lambda: desk.listen(passage, plays, listen))
    desk.show_plays(listen, passage, plays)
    listen.pack(side="right", padx=(12, 0))


# --- savollar ---------------------------------------------------------------------------
def _questions(parent, desk, part: Part, teil: Teil) -> None:
    introduction(parent, part.text)
    steady = len(part.units) > 1 and len({unit.item.options for unit in part.units}) == 1  # “Kim aytdi?”: variantlar o‘rni almashmaydi
    number = 0
    for passage in part.passages:
        box = card(parent)
        box.pack(fill="x", padx=6, pady=5)
        if passage.text:
            reading(box, passage.text)
        single = len(passage.units) == 1
        if passage.say and not single:
            _recording(box, desk, passage, teil.plays, f"{number + 1}–{number + len(passage.units)}-savollar")
        for unit in passage.units:
            number += 1
            _question(box, desk, number, unit, teil, passage if single and passage.say else None, steady)
        plain(box, height=12).pack()


def _recording(box, desk, passage: Passage, plays: int, note: str) -> None:
    """Bir nechta savolli yozuv: avval savollar o‘qiladi, keyin eshitiladi."""
    row = plain(box)
    row.pack(fill="x", padx=22, pady=(16, 0))
    listen_button(row, desk, passage, plays)
    WrapLabel(row, f"{note}. Avval savollarni o‘qib chiqing, keyin yozuvni tinglang.", 14, theme.MUTED).pack(side="left", fill="x", expand=True)


def _question(box, desk, number: int, unit: Unit, teil: Teil, passage: Passage | None, steady: bool) -> None:
    row = plain(box)
    row.pack(fill="x", padx=22, pady=(14, 6))
    if passage:
        listen_button(row, desk, passage, teil.plays)
    WrapLabel(row, f"{number}. {unit.title}", 16, bold=True).pack(side="left", fill="x", expand=True)
    item = unit.item if steady else exercises.shuffled(unit.item, desk.attempt.seed)
    options = teil.names if item.kind == "truefalse" else {text: f"{LETTERS[index]}   {text}" for index, text in enumerate(item.options)}
    Choice(box, options, desk.attempt.answers.get(unit.key, ""), lambda value: desk.answer(unit.key, value)).pack(fill="x", padx=(22, 14))


def _match(parent, desk, part: Part, teil: Teil) -> None:
    """Kartochkalar (e’lon, odam, gap, sarlavha) va savollar: har savolga bitta harf tanlanadi.

    Bitta umumiy matn yoki yozuv kartochkalardan tepada, har savolning o‘z matni esa shu savolning ustida chiqadi.
    """
    introduction(parent, part.text)
    shared = part.passages[0] if len(part.passages) == 1 else None
    if shared and (shared.text or shared.say):
        box = card(parent)
        box.pack(fill="x", padx=6, pady=5)
        if shared.say:
            _recording(box, desk, shared, teil.plays, f"{len(shared.units)} ta savol")
        if shared.text:
            reading(box, shared.text)
        plain(box, height=14).pack()
    _cards(parent, part)
    if shared and all(len(unit.title) <= SHORT_TITLE for unit in part.units):
        box = card(parent)
        box.pack(fill="x", padx=6, pady=5)
        for number, unit in enumerate(part.units, 1):
            row = plain(box)
            row.pack(fill="x", padx=(22, 14), pady=(10 if number == 1 else 0, 10 if number == len(part.units) else 0))
            label(row, f"{number}. {unit.title}", 16, bold=True, width=130).pack(side="left")
            _letters(row, desk, part, unit).pack(side="left", fill="x", expand=True)
        return
    number = 0
    for passage in part.passages:
        for unit in passage.units:
            number += 1
            box = card(parent)
            box.pack(fill="x", padx=6, pady=5)
            if passage is not shared and passage.text:
                reading(box, passage.text)
            WrapLabel(box, f"{number}. {unit.title}", 16, bold=True).pack(fill="x", padx=22, pady=(14, 6))
            _letters(box, desk, part, unit).pack(fill="x", padx=(22, 14), pady=(0, 12))


def _letters(parent, desk, part: Part, unit: Unit) -> Choice:
    """Harf tugmalari. Kartochkalar oz bo‘lsa (4 kishining fikri), harf yonida ismi ham yoziladi."""
    named = {letter: f"{letter}   {title}" for letter, title, _text in part.cards if title}
    options = {letter: named.get(letter, letter) if len(part.cards) <= FEW_CARDS else letter for letter in unit.item.options}
    return Choice(parent, options, desk.attempt.answers.get(unit.key, ""), lambda value: desk.answer(unit.key, value))


def _cards(parent, part: Part) -> None:
    grid = plain(parent)
    grid.pack(fill="x", padx=2, pady=2)
    longest = max(len(text) for _name, _title, text in part.cards)
    columns = 3 if longest <= TINY_CARD else 2 if longest <= SHORT_CARD else 1
    grid.grid_columnconfigure(tuple(range(columns)), weight=1, uniform="cards")
    for index, (letter, title, text) in enumerate(part.cards):
        frame = card(grid)
        frame.grid(row=index // columns, column=index % columns, sticky="nsew", padx=4, pady=4)
        ctk.CTkLabel(frame, text=letter, width=34, height=34, corner_radius=8, fg_color=theme.RAISED, text_color=theme.ACCENT,
                     font=theme.font(16, bold=True)).pack(side="left", anchor="n", padx=(12, 8), pady=12)
        texts = plain(frame)
        texts.pack(side="left", anchor="n", fill="x", expand=True, padx=(0, 12), pady=12)
        if title:
            WrapLabel(texts, title, 15, theme.INFO, bold=True).pack(fill="x")
        WrapLabel(texts, text, 15).pack(fill="x")


def _ads(parent, desk, part: Part, _teil: Teil) -> None:
    for number, unit in enumerate(part.units, 1):
        box = card(parent)
        box.pack(fill="x", padx=6, pady=5)
        WrapLabel(box, f"{number}. {unit.title}", 16, bold=True).pack(fill="x", padx=22, pady=(16, 8))
        _sites(box, desk, unit).pack(fill="x", padx=17, pady=(0, 18))


def _sites(box, desk, unit: Unit) -> ctk.CTkFrame:
    """Ikkita sayt yonma-yon, bosilgani tanlanadi."""
    row = plain(box)
    row.grid_columnconfigure((0, 1), weight=1, uniform="sites")
    frames: dict[str, ctk.CTkFrame] = {}

    def choose(value: str) -> None:
        desk.answer(unit.key, value)
        show(value)

    def show(value: str) -> None:
        for option, frame in frames.items():
            frame.configure(border_color=theme.ACCENT if option == value else theme.BORDER, fg_color=theme.RAISED if option == value else theme.BG)

    for column, option in enumerate(exercises.shuffled(unit.item, desk.attempt.seed).options):
        site, _, text = option.partition(" | ")
        frame = ctk.CTkFrame(row, border_width=2, corner_radius=10, cursor="hand2")
        frame.grid(row=0, column=column, sticky="nsew", padx=5)
        label(frame, f"{LETTERS[column]}   {site}", 14, theme.INFO, bold=True).pack(anchor="w", padx=16, pady=(12, 2))
        WrapLabel(frame, text, 15).pack(fill="x", padx=16, pady=(0, 14))
        for widget in (frame, *frame.winfo_children()):
            widget.bind("<Button-1>", lambda _event, value=option: choose(value))
        frames[option] = frame
    show(desk.attempt.answers.get(unit.key, ""))
    return row


# --- yozish -------------------------------------------------------------------------------
def _form(parent, desk, part: Part, _teil: Teil) -> None:
    box = card(parent)
    box.pack(fill="x", padx=6, pady=5)
    reading(box, part.text)
    plain(box, height=14).pack()
    sheet = card(parent)
    sheet.pack(fill="x", padx=6, pady=5)
    label(sheet, "Formular", 18, bold=True).pack(anchor="w", padx=22, pady=(16, 8))
    for name, value, unit in part.fields:
        row = plain(sheet)
        row.pack(fill="x", padx=22, pady=4)
        row.grid_columnconfigure(0, weight=2, uniform="form")
        row.grid_columnconfigure(1, weight=3, uniform="form")
        WrapLabel(row, name, 15, theme.MUTED).grid(row=0, column=0, sticky="ew", padx=(0, 12))
        if unit is None:
            label(row, value, 16, bold=True, height=42).grid(row=0, column=1, sticky="w", padx=8)
            continue
        entry = ctk.CTkEntry(row, height=42, font=theme.font(16), border_color=theme.ACCENT)
        entry.insert(0, desk.attempt.answers.get(unit.key, ""))
        entry.bind("<KeyRelease>", lambda _event, key=unit.key, source=entry: desk.answer(key, source.get()))
        entry.grid(row=0, column=1, sticky="ew")
    plain(sheet, height=16).pack()


def _letter(parent, desk, part: Part, teil: Teil) -> None:
    box = card(parent)
    box.pack(fill="x", padx=6, pady=5)
    reading(box, part.text)
    for point in part.points:
        WrapLabel(box, f"•  {point}", 16, bold=True).pack(fill="x", padx=26, pady=3)
    plain(box, height=12).pack()
    editor = card(parent)
    editor.pack(fill="x", padx=6, pady=5)
    text = ctk.CTkTextbox(editor, height=min(400, 200 + teil.words), font=theme.font(16), wrap="word", undo=True, spacing3=4)
    set_text(text, desk.attempt.answers.get(part.key, ""))
    text.pack(fill="x", padx=16, pady=(16, 8))
    text.bind("<KeyRelease>", lambda _event: desk.answer(part.key, text_value(text)), add="+")
    bottom = plain(editor)
    bottom.pack(fill="x", padx=16, pady=(0, 16))
    UmlautBar(bottom, text).pack(side="left")
    WordCounter(bottom, text, teil.words).pack(side="right")


# --- gapirish --------------------------------------------------------------------------------
def _speaking(parent, desk, part: Part, _teil: Teil) -> None:
    introduction(parent, part.text)
    for number, unit in enumerate(part.units, 1):
        box = card(parent)
        box.pack(fill="x", padx=6, pady=5)
        WrapLabel(box, f"{number}. {unit.title}", 15, theme.MUTED).pack(fill="x", padx=22, pady=(16, 6))
        speaking_card(box, desk.app, unit)
        talk = unit.task.kind == "tell"
        height = 240 if unit.most >= LONG_TALK else 96 if talk or unit.task.kind in ("intro", "respond") else 48
        text = ctk.CTkTextbox(box, height=height, font=theme.font(16), wrap="word")
        set_text(text, desk.attempt.answers.get(unit.key, ""))
        text.bind("<KeyRelease>", lambda _event, key=unit.key, source=text: desk.answer(key, text_value(source)), add="+")
        row = plain(box)
        row.pack(fill="x", padx=22, pady=(10, 8))
        voice = VoiceInput(row, desk.app, target_lang=lambda: "de", speech_lang=lambda: "de", on_state=desk.voice_state,
                           on_text=lambda said, key=unit.key, target=text, add=talk: desk.said(key, target, said, add))
        voice.pack(side="left")
        note = "Bo‘laklab gapirsangiz ham bo‘ladi, davomi qo‘shib yoziladi" if talk else "Mikrofonga gapiring yoki javobni yozing"
        label(row, note, 13, theme.FAINT).pack(side="left", padx=14)
        desk.voices.append(voice)
        text.pack(fill="x", padx=22, pady=(0, 18))


def speaking_card(box, app, unit: Unit) -> None:
    """Kartochka: so‘zlari ko‘rinadi, imtihon oluvchining gapi esa eshitiladi (matni so‘ralsa ko‘rinadi)."""
    if unit.task.heard:
        row = plain(box)
        row.pack(fill="x", padx=22)
        button(row, "Tinglash", lambda: app.speak_german(unit.task.card), icon="volume-2", height=40).pack(side="left")
        text = WrapLabel(box, unit.task.card, 15)

        def reveal() -> None:
            show.pack_forget()
            text.pack(fill="x", padx=22, pady=(8, 0), after=row)

        show = button(row, "Matnini ko‘rsatish", reveal, kind="ghost", icon="eye", height=40)
        show.pack(side="left", padx=8)
        return
    theme_name, separator, cues = unit.task.card.partition(": ")
    words = (cues if separator else unit.task.card).split(" / ")
    if max(map(len, words)) > SHORT_CUE:
        for size, text in ((17, theme_name if separator else ""), *((15, f"•  {word}") for word in words)):
            if text:
                WrapLabel(box, text, size, bold=size == 17).pack(fill="x", padx=22, pady=2)
        return
    flow = Flow(box, gap=8)
    flow.pack(fill="x", padx=22)
    if separator:
        ctk.CTkLabel(flow, text=f"Thema: {theme_name}", font=theme.font(15), text_color=theme.MUTED, height=42)
    for text in words:
        ctk.CTkLabel(flow, text=f"  {text}  ", font=theme.font(17, bold=True), fg_color=theme.RAISED, corner_radius=10, height=42)
    flow.arrange()


VIEWS = {"questions": _questions, "ads": _ads, "match": _match, "form": _form, "letter": _letter, "speaking": _speaking}
