"""Tarjima arenasi: nemischa ertak, hikoya yoki gazeta xabari gapma-gap o‘zbekchaga o‘giriladi.

Har gap ostida o‘z maydoni bor, notanish so‘z bosilsa, ma’nosi o‘ng ustunda chiqadi. Butun matnni AI bitta so‘rovda baholaydi. Kalit yoki
internet bo‘lmasa, o‘quvchi namunaga qarab o‘zi belgilaydi. Tushunilmagan so‘zlar ertaga kartochkada so‘raladi (core/translation.py).
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import content, exercises, srs, translation
from core.translation import Line, Text
from ui import theme
from ui.exercise_view import result_card
from ui.widgets import StackPage, Tile, View, WrapLabel, button, callout, card, clear, focus_soon, header, label, plain, scroll, scroll_to, text_value
from ui.word_panel import WordPanel
from ui.word_text import WordText

MARKS = {"full": ("To‘g‘ri", theme.GOOD), "half": ("Qisman", theme.WARN), "none": ("Xato", theme.BAD)}
CODES = {name: code for code, (name, _color) in MARKS.items()}
GROUPS = {"ertak": "Ertaklar", "hikoya": "Hikoyalar", "gazeta": "Gazeta xabarlari"}


class TranslatePage(StackPage):
    def on_show(self) -> None:
        """Boshlangan tarjima joyida turadi."""
        if not isinstance(self._shown, WorkView):
            self.show_choice()

    def on_context(self, text: str) -> None:
        level = text.partition("/")[0].upper()
        self.start(next(one for one in translation.texts(level) if one.id == text))

    def start(self, text: Text) -> None:
        """O‘sha matn qayta ochilsa, yozilgani yo‘qolmaydi."""
        work = self.open_view(WorkView, lambda: WorkView(self))
        if work.text is not text or work.checked:
            work.start(text)

    def show_choice(self) -> None:
        self.open_view(ChoiceView, lambda: ChoiceView(self)).refresh()


class ChoiceView(View):
    """Matnlar ro‘yxati. Tepada ilova tanlagan navbatdagi matn turadi."""

    def __init__(self, page: TranslatePage) -> None:
        super().__init__(page)
        side = header(self, "Tarjima", "Nemischa ertak, hikoya va gazeta xabarlarini o‘zbekchaga o‘giring. Matnlar o‘tgan darslaringizga qarab ochiladi.")
        self._levels = ctk.CTkSegmentedButton(side, values=list(content.ACTIVE_LEVELS), height=40, font=theme.font(15), fg_color=theme.CARD,
                                              unselected_color=theme.CARD, command=lambda _level: self._fill())
        self._levels.pack()
        self._followed = ""
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))

    def refresh(self) -> None:
        if self._followed != self.db.level:  # kursdagi daraja almashgan
            self._followed = self.db.level
            self._levels.set(self.db.level)
        self._fill()

    def _fill(self) -> None:
        clear(self._body)
        scores, following, level = translation.scores(self.db), translation.suggestion(self.db), self._levels.get()
        if following and level == self.db.level:
            self._next_text(following)
        for kind, name in GROUPS.items():
            texts = [text for text in translation.texts(level) if text.kind == kind]
            if not texts:
                continue
            label(self._body, name, 17, bold=True).pack(anchor="w", padx=8, pady=(16, 4))
            grid = plain(self._body)
            grid.pack(fill="x")
            grid.grid_columnconfigure((0, 1), weight=1, uniform="texts")
            for index, text in enumerate(texts):
                self._tile(grid, text, scores.get(text.id)).grid(row=index // 2, column=index % 2, sticky="ew", padx=6, pady=5)

    def _next_text(self, text: Text) -> None:
        box = card(self._body)
        box.pack(fill="x", padx=6, pady=(0, 4))
        name, icon_name = translation.KINDS[text.kind]
        ctk.CTkLabel(box, text="", image=theme.icon(icon_name, 34, theme.ACCENT)).pack(side="left", padx=(24, 16), pady=22)
        button(box, "Boshlash", lambda: self._page.start(text), kind="primary", icon="arrow-right", height=48, width=150).pack(side="right", padx=22)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, pady=16)
        WrapLabel(texts, text.title, 20, bold=True).pack(fill="x")
        WrapLabel(texts, f"Navbatdagi matn: {name.lower()}, {text.level}, {len(text.lines)} ta gap", 14, theme.MUTED).pack(fill="x")

    def _tile(self, parent, text: Text, best: int | None) -> Tile:
        opened = translation.is_ready(text, self.db)
        tile = Tile(parent, lambda: self._page.start(text) if opened else self._locked(text))
        note = f"Eng yaxshi natija {best} %" if best is not None else f"{len(text.lines)} ta gap" if opened else f"{text.lesson}-darsdan keyin ochiladi"
        tile.show(text.title, f"{text.title_uz}. {note}" if opened else note, translation.KINDS[text.kind][1] if opened else "lock",
                  theme.INFO if opened else theme.FAINT, exercises.stars(best) if best is not None else 0, locked=not opened)
        return tile

    def _locked(self, text: Text) -> None:
        self.app.toast(f"Bu matnda {text.level} {text.lesson}-dargacha o‘tiladigan so‘zlar bor. U o‘sha darsdan keyin ochiladi.")


class LineCard(ctk.CTkFrame):
    """Matnning bitta gapi: nemischasi, tarjima yoziladigan maydon va tekshirilgandan keyin bahosi."""

    def __init__(self, parent, app, line: Line, on_word: Callable[[str, int, str], None], on_enter: Callable[[], None], on_change: Callable[[], None]) -> None:
        super().__init__(parent, fg_color=theme.CARD, corner_radius=theme.RADIUS, width=0, height=0)
        self._line = line
        row = plain(self)
        row.pack(fill="x", padx=(18, 8), pady=(10, 0))
        button(row, "", lambda: app.speak_german(line.de), kind="ghost", icon="volume-2", width=36, height=34).pack(side="right", anchor="n")
        sheet = WordText(row, on_word, 17)
        sheet.pack(side="left", fill="x", expand=True)
        sheet.show(line.de)
        self._answer = ctk.CTkTextbox(self, height=58, font=theme.font(15), wrap="word", undo=True)
        self._answer.pack(fill="x", padx=16, pady=(2, 12))
        for key in ("<Return>", "<Tab>"):
            self._answer.bind(key, lambda _event: (on_enter(), "break")[1])
        self._answer.bind("<KeyRelease>", lambda _event: on_change(), add="+")
        self._mark: ctk.CTkSegmentedButton | None = None

    @property
    def answer(self) -> str:
        return text_value(self._answer)

    def start_writing(self) -> None:
        focus_soon(self, self._answer)

    def show_result(self, found: dict) -> None:
        """AI bahosi: {"result", "comment", "better"}. To‘g‘ri gapda ortiqcha yozuv yo‘q."""
        name, color = self._lock(found["result"])
        label(self, name, 14, color, bold=True).pack(anchor="w", padx=20)
        better = found["better"] or ("" if found["result"] == "full" else self._line.uz[0])
        for text, shade in ((found["comment"], theme.MUTED), (better, theme.TEXT)):
            if text:
                WrapLabel(self, text, 14, shade).pack(fill="x", padx=20, pady=(2, 0))
        plain(self, height=14).pack()

    def ask_self(self) -> None:
        """AI yo‘q: namuna ko‘rinadi, taxminiy bahoni o‘quvchi tasdiqlaydi yoki almashtiradi."""
        self._lock("")
        row = plain(self)
        row.pack(fill="x", padx=20, pady=(0, 14))
        self._mark = ctk.CTkSegmentedButton(row, values=list(CODES), height=32, font=theme.font(13))
        self._mark.set(MARKS[translation.guess(self.answer, self._line.uz)][0])
        self._mark.pack(side="right", anchor="n", padx=(12, 0))
        WrapLabel(row, f"Namuna: {self._line.uz[0]}", 14).pack(side="left", fill="x", expand=True)

    def settle(self) -> str:
        """O‘quvchi o‘zi qo‘ygan baho. Shundan keyin almashmaydi."""
        result, row = CODES[self._mark.get()], self._mark.master
        self._mark.destroy()
        name, color = self._lock(result)
        label(row, name, 14, color, bold=True).pack(side="right", anchor="n", padx=(12, 0))
        return result

    def _lock(self, result: str) -> tuple[str, str]:
        name, color = MARKS.get(result, ("", theme.BORDER))
        self._answer.configure(state="disabled", border_color=color, text_color=theme.MUTED)
        return name, color


class WorkView(View):
    """Bitta matnni tarjima qilish: chapda gaplar, o‘ngda bosilgan so‘zning ma’nosi, pastda tekshirish tugmasi."""

    def __init__(self, page: TranslatePage) -> None:
        super().__init__(page)
        self.text: Text | None = None
        self.checked = False
        head = plain(self)
        head.pack(fill="x", padx=22, pady=(18, 10))
        button(head, "", page.show_choice, kind="ghost", icon="arrow-left", width=42, height=42).pack(side="left", padx=(0, 8))
        button(head, "Tinglash", lambda: self.app.speak_german(" ".join(line.de for line in self.text.lines)), icon="volume-2", height=40).pack(side="right")
        names = plain(head)
        names.pack(side="left", fill="x", expand=True)
        self._title = label(names, "", 21, bold=True)
        self._title.pack(anchor="w")
        self._note = label(names, "", 14, theme.MUTED)
        self._note.pack(anchor="w")
        self._words = WordPanel(self, self.app)
        self._words.pack(side="right", fill="y", padx=(0, 24), pady=(0, 18))
        left = plain(self)
        left.pack(side="left", fill="both", expand=True, padx=(22, 12), pady=(0, 18))
        self._panel = card(left)
        self._panel.pack(side="bottom", fill="x", padx=6, pady=(8, 0))
        self._body = scroll(left)
        self._body.pack(fill="both", expand=True)
        self._lines: list[LineCard] = []

    def start(self, text: Text) -> None:
        self.text, self.checked = text, False
        self._turn = object()  # tekshirish tugamasidan boshqa matn ochilsa, kechikkan javob e’tiborga olinmaydi
        self._title.configure(text=text.title)
        self._note.configure(text=f"{translation.KINDS[text.kind][0]}, {text.level}, {len(text.lines)} ta gap")
        self._words.reset()
        clear(self._body)
        self._top = plain(self._body)
        self._top.pack(fill="x")
        self._lines = [LineCard(self._body, self.app, line, self._look, lambda place=place: self._forward(place), self._show_panel)
                       for place, line in enumerate(text.lines)]
        for line in self._lines:
            line.pack(fill="x", padx=2, pady=(0, 8))
        self._show_panel()
        self._lines[0].start_writing()

    def _look(self, sentence: str, start: int, raw: str) -> None:
        self._words.look(raw, sentence, start, self.text.words, self.text.level)

    def _forward(self, place: int) -> None:
        """Enter keyingi gapga o‘tkazadi, oxirgisida tekshiradi."""
        if place + 1 < len(self._lines):
            self._lines[place + 1].start_writing()
            scroll_to(self._body, place / len(self._lines))
        else:
            self._check()

    def _show_panel(self) -> None:
        written = sum(bool(line.answer) for line in self._lines)
        if getattr(self, "_written", None) == (self._turn, written):  # har bosilgan harfda qayta chizilmasin
            return
        self._written = (self._turn, written)
        ready = written == len(self._lines)
        self._fill_panel(f"{written} / {len(self._lines)} gap tarjima qilindi. Enter keyingi gapga o‘tkazadi.", "Tekshirish", "check", self._check,
                         "primary" if ready else "secondary")

    def _fill_panel(self, note: str, action: str, icon_name: str, command: Callable[[], None], kind: str = "primary") -> None:
        clear(self._panel)
        button(self._panel, action, command, kind=kind, icon=icon_name, height=44, width=150).pack(side="right", padx=14, pady=10)
        WrapLabel(self._panel, note, 13, theme.MUTED).pack(side="left", fill="x", expand=True, padx=20)

    # --- tekshirish ----------------------------------------------------------------------
    def _check(self) -> None:
        answers = [line.answer for line in self._lines]
        if not any(answers):
            self.app.toast("Avval kamida bitta gapni tarjima qiling.")
            return
        if not self.app.ai_client.has_any_key():
            self._compare()
            return
        text, turn = self.text, self._turn
        clear(self._panel)
        label(self._panel, "Tarjimangiz tekshirilmoqda…", 14, theme.MUTED).pack(side="left", padx=20, pady=(20, 20))
        wait = ctk.CTkProgressBar(self._panel, mode="indeterminate", width=160, height=6)
        wait.pack(side="right", padx=20)
        wait.start()

        def ready(grade: dict) -> None:
            if self._turn is turn:
                self._graded(grade)

        def failed(error: Exception) -> None:
            if self._turn is turn:
                self.app.show_error(error)
                self._compare()

        self.app.tasks.run(lambda: self.app.engine.check_translation(text, answers), ready, failed)

    def _compare(self) -> None:
        """Kalit yoki internet yo‘q: namunalar ochiladi, bahoni o‘quvchining o‘zi qo‘yadi."""
        for line in self._lines:
            line.ask_self()
        self._fill_panel("Namuna bilan solishtiring va har gapni o‘zingiz baholang.", "Natijani saqlash", "check", self._settle)
        scroll_to(self._body, 0)

    def _settle(self) -> None:
        self._finish([line.settle() for line in self._lines])

    def _graded(self, grade: dict) -> None:
        for line, found in zip(self._lines, grade["lines"]):
            line.show_result(found)
        words = translation.remember(self.db, self.text, [found["missed"] for found in grade["lines"]])
        self._finish([found["result"] for found in grade["lines"]], grade["summary"], words)

    def _finish(self, results: list[str], summary: str = "", words: list[dict] = ()) -> None:
        self.checked = True
        text, points = self.text, translation.finish(self.db, self.text, results)
        self.app.refresh_today()
        right = results.count("full")
        result_card(self._top, f"{len(results)} ta gapdan {right} tasi to‘g‘ri tarjima qilindi", summary, points, [],
                    [self.app.next_action(), ("Boshqa matn", "languages", self._page.show_choice)])
        if words:
            names = ", ".join(f"{srs.headword(word)} ({srs.meanings(word['uz'])[0]})" for word in words)
            callout(self._top, f"Ertaga kartochkada so‘raladi: {names}.").pack(fill="x", padx=6, pady=(4, 0))
        plain(self._top, height=10).pack()
        self._fill_panel(f"{text.title_uz}: {points} %.", "Qayta tarjima", "rotate-ccw", lambda: self.start(text), "secondary")
        scroll_to(self._body, 0)
