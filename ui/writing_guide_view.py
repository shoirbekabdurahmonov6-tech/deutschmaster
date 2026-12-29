"""“Qanday yoziladi” darsi: qoidalar, qolip, iboralar, namuna, mashq va oxirida o‘zi yozish.

Mazmuni va natijalari core/writing_guide.py da. Ro‘yxat (GuideList) va bitta dars (GuideView) Email va Esse sahifalarida bir xil.
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import writing_guide
from core.exercises import PASS_SCORE
from core.items import Step
from core.writing_guide import PRACTICE, RULES, Guide, Line
from ui import theme
from ui.exercise_view import ExerciseView, Results, result_card, score_of
from ui.richtext import RichText
from ui.steps_view import StepsView
from ui.widgets import Tile, View, WrapLabel, button, callout, card, clear, label, plain, scroll

STYLES = {"formell": "Rasmiy uslub: Sie", "informell": "Do‘stona uslub: du", "neutral": "Fikr bildirish"}


class GuideList(View):
    """Tanlangan darajadagi darslar: tepada navbatdagisi, tagida hammasi."""

    def __init__(self, page, parent) -> None:
        super().__init__(page, parent)
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))

    def show(self, level: str) -> None:
        clear(self._body)
        kind, name = self._page.kind, writing_guide.KINDS[self._page.kind]
        guides, following = writing_guide.guides(level, kind), writing_guide.suggestion(self.db, level, kind)
        if not guides:
            callout(self._body, f"{level} darajasi uchun dars hali yo‘q. “Yozish” varag‘ida mashq qilishingiz mumkin.", "Yozish",
                    lambda: self._page.show_home("write")).pack(fill="x", padx=6)
            return
        box = card(self._body)
        box.pack(fill="x", padx=6)
        text, icon_name, command = (("Boshlash" if not writing_guide.done(self.db, following) else "Davom etish"), "arrow-right",
                                    lambda: self._page.show_guide(following)) if following else ("Yozish", "pencil-line", lambda: self._page.show_home("write"))
        button(box, text, command, kind="primary", icon=icon_name, height=48).pack(side="right", padx=22, pady=22)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, padx=22, pady=16)
        WrapLabel(texts, following.title if following else f"{level} darslari o‘zlashtirildi", 20, bold=True).pack(fill="x")
        note = f"{STYLES[following.register]}, taxminan {following.words} so‘z. Qoida, qolip, namuna va {len(following.items)} ta savol." if following else (
            f"Endi {name.lower()} yozib mashq qiling: qolip va iboralar yoningizda turadi.")
        WrapLabel(texts, note, 14, theme.MUTED).pack(fill="x")
        label(self._body, f"{level}: {name.lower()} qanday yoziladi", 17, bold=True).pack(anchor="w", padx=8, pady=(18, 6))
        for one in guides:
            steps, ended = writing_guide.done(self.db, one), writing_guide.finished(self.db, one)
            tile = Tile(self._body, lambda one=one: self._page.show_guide(one), height=72)
            tile.pack(fill="x", padx=6, pady=5)
            tile.show(f"{one.number}. {one.title}", f"{one.title_de}, {one.words} so‘z", "circle-check" if ended else "book-open",
                      theme.GOOD if ended else theme.ACCENT if one is following else theme.INFO, current=one is following, quiet=ended,
                      tail=f"mashq {steps[PRACTICE]} %" if PRACTICE in steps else "")


class GuideView(StepsView):
    guide: Guide

    def open(self, one: Guide, step: str = "") -> None:
        self.guide = one
        self._begin(one.title, f"{one.title_de}, {one.level}, {STYLES[one.register]}, taxminan {one.words} so‘z", step or writing_guide.next_step(self.db, one))

    def _steps(self) -> list[Step]:
        return self.guide.steps

    def _done(self) -> set[str]:
        steps = writing_guide.done(self.db, self.guide)
        return {name for name, score in steps.items() if name != PRACTICE or score >= PASS_SCORE}

    def _save(self, score: int) -> None:
        writing_guide.save(self.db, self.guide, self._active, score)

    # --- matnli bosqichlar ------------------------------------------------------------------
    def _step_rules(self) -> None:
        self._read([("Ustozdan so‘rash", "message-circle", self._ask_tutor)])

    def _step_phrases(self) -> None:
        self._read()

    def _read(self, extra: list = ()) -> None:
        self._footer("Tushundim", extra)
        text = RichText(self._stage, self.app.speak_german)
        text.pack(fill="both", expand=True)
        text.show(self.guide.blocks(self._active))

    def _ask_tutor(self) -> None:
        self.app.open_page("speaking", question=f"Menga {self.guide.level} darajasida “{self.guide.title}” qanday yozilishini sodda misol bilan tushuntiring.")

    def _step_frame(self) -> None:
        self._footer("Tushundim")
        body = self._stage_body()
        callout(body, "Qolipni yodlab oling: imtihonda faqat “…” o‘rnini o‘z gapingiz bilan to‘ldirasiz.").pack(fill="x", padx=2, pady=(0, 10))
        letter(body, self.guide.frame, self.app.speak_german).pack(fill="x", padx=2)

    def _step_sample(self) -> None:
        guide, text = self.guide, "\n".join(line.de for line in self.guide.sample)
        self._footer("Tushundim", [("Tinglash", "volume-2", lambda: self.app.speak_german(text))])
        body = self._stage_body()
        box = card(body)
        box.pack(fill="x", padx=2, pady=(0, 10))
        label(box, "Topshiriq", 14, theme.ACCENT, bold=True).pack(anchor="w", padx=18, pady=(12, 0))
        WrapLabel(box, guide.task, 15).pack(fill="x", padx=18, pady=(2, 4))
        for point in guide.points:
            WrapLabel(box, f"•  {point}", 14, theme.MUTED).pack(fill="x", padx=18, pady=1)
        plain(box, height=10).pack()
        letter(body, guide.sample, self.app.speak_german).pack(fill="x", padx=2)

    # --- mashq ------------------------------------------------------------------------------
    def _step_practice(self) -> None:
        view = ExerciseView(self._stage, self.app, self.guide.level)
        view.pack(fill="both", expand=True)
        view.start(self.guide.items, self._practice_done)

    def _practice_done(self, results: Results) -> None:
        score = score_of(results)
        self._finish(score)
        clear(self._stage)
        again = ("Yana bir marta", "rotate-ccw", lambda: self.open_step(PRACTICE))
        rules = ("Qoidalarga qaytish", "book-open", lambda: self.open_step(RULES))
        result_card(self._stage_body(), f"{len(results)} tadan {sum(ok for _item, ok in results)} tasi birinchi urinishda to‘g‘ri",
                    "Xato qilingan savollar ertaga takrorlashga qaytadi." if score < 100 else "", score, results,
                    [(self._next_step().title, "arrow-right", self._go_on), again] if score >= PASS_SCORE else [rules, again])

    # --- o‘zi yozish --------------------------------------------------------------------------
    def _step_write(self) -> None:
        guide, following = self.guide, writing_guide.suggestion(self.db, self.guide.level, self.guide.kind)
        write = ("Yozishni boshlash", "pencil-line", lambda: self._page.write(guide))
        if writing_guide.WRITE in self._done():
            text, icon_name, command = (f"Keyingi dars: {following.title}", "arrow-right", lambda: self.open(following)) if following else self.app.next_action()
            self._footer(text, [write], command, icon_name)
        else:
            text, icon_name, command = write
            self._footer(text, [], command, icon_name)
        box = card(self._stage_body())
        box.pack(fill="x", padx=2)
        ctk.CTkLabel(box, text="", image=theme.icon("pencil-line", 34, theme.ACCENT)).pack(anchor="w", padx=24, pady=(24, 8))
        label(box, "Endi o‘zingiz yozing", 20, bold=True).pack(anchor="w", padx=24)
        WrapLabel(box, f"Shu qolipga mos topshiriq beriladi: taxminan {guide.words} so‘z. Qolip va iboralar yoningizda turadi, AI esa matnni 100 ballik mezon "
                  "bilan tekshirib, xatolarini tushuntiradi.", 15, theme.MUTED).pack(fill="x", padx=24, pady=(4, 24))


def letter(parent, lines: tuple[Line, ...], speak: Callable[[str], None]) -> ctk.CTkFrame:
    """Xat yoki esse bo‘laklarga ajratilgan holda: bo‘lak nomi, nemischasi, o‘zbekchasi va izohi."""
    box, previous = card(parent), ""
    for line in lines:
        if line.part != previous:
            label(box, line.part, 13, theme.ACCENT, bold=True).pack(anchor="w", padx=20, pady=(14, 0))
        previous = line.part
        row = plain(box)
        row.pack(fill="x", padx=(20, 10))
        button(row, "", lambda text=line.de: speak(text.replace(writing_guide.GAP, " ")), kind="ghost", icon="volume-2", width=34, height=32).pack(side="right", anchor="n")
        texts = plain(row)
        texts.pack(side="left", fill="x", expand=True)
        WrapLabel(texts, line.de, 16).pack(fill="x")
        WrapLabel(texts, line.uz, 13, theme.MUTED).pack(fill="x")
        if line.note:
            WrapLabel(texts, line.note, 13, theme.INFO).pack(fill="x")
    plain(box, height=14).pack()
    return box
