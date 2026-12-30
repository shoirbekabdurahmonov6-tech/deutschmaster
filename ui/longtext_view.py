"""Uzun matnlar: Lesen va Hören bo‘limlarining umumiy ko‘rinishlari. Matnlar va natijalar core/longtext.py da.

    TextTiles       daraja tugmalari va matnlar ro‘yxati
    LongTextView    bitta matn: chapda qismlari, o‘ngda matn (Lesen) yoki yozuv (Hören) va savollar, oxirida bo‘sh joylar
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import exercises, longtext
from core.items import Step, radio
from core.longtext import GAPS, HOEREN, LongText, Section
from ui import theme
from ui.cloze_view import Actions, ClozeView
from ui.exercise_view import Results, score_of
from ui.listen_player import LinePlayer
from ui.question_list import QuestionList
from ui.steps_view import StepsView
from ui.widgets import LevelTabs, Tile, WrapLabel, button, callout, card, clear, label, plain, short
from ui.word_text import WordHint, WordText


class TextTiles(ctk.CTkFrame):
    """on_open(matn): kartochka bosilganda. Darsi o‘tilmagan matn qulf bilan turadi."""

    def __init__(self, parent, app, section: str, on_open: Callable[[LongText], None]) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=0)
        self.app, self.db, self._section, self._on_open = app, app.db, section, on_open
        self._levels = LevelTabs(self, self.db.level, self.show)
        self._levels.pack(anchor="w", padx=6)
        self._body = plain(self)
        self._body.pack(fill="x", pady=(8, 0))
        self._body.grid_columnconfigure((0, 1), weight=1, uniform="texts")

    def show(self, level: str) -> None:
        self._levels.set(level)
        clear(self._body)
        found, done = longtext.texts(self._section, level), longtext.scores(self.db, self._section, level)
        if not found:
            callout(self._body, f"{level} matnlari keyingi yangilanishlarda qo‘shiladi.").grid(row=0, column=0, columnspan=2, sticky="ew", padx=6)
        for index, one in enumerate(found):
            ready, mine = longtext.is_ready(one, self.db), done.get(one.number, {})
            total = longtext.total(one, mine)
            note = (f"{one.lesson}-darsdan keyin ochiladi" if not ready else f"Natija {total} %" if total is not None else
                    f"{len(mine)} / {len(one.parts)} qism bajarildi" if mine else f"{one.title_uz}. {one.size} ta gap")
            icon_name, color = ("lock", theme.FAINT) if not ready else ("circle-check", theme.GOOD) if total is not None else (
                "headphones" if self._section == HOEREN else "book-open-text", theme.ACCENT)
            tile = Tile(self._body, lambda value=one, is_open=ready: self._open(value, is_open), height=68)
            tile.grid(row=index // 2, column=index % 2, sticky="ew", padx=6, pady=5)
            tile.show(one.title, note, icon_name, color, exercises.stars(total or 0), locked=not ready)

    def _open(self, one: LongText, ready: bool) -> None:
        if ready:
            self._on_open(one)
        else:
            self.app.toast(f"Bu matn {one.level} kursining {one.lesson}-darsidan keyin ochiladi: shunda hamma qoidasi tanish bo‘ladi.")


NARROW = 960  # bundan tor oynada lavha va matnga joy yetishi uchun bosqichlar ro‘yxati yashiriladi


class LongTextView(StepsView):
    one: LongText | None = None
    _player: LinePlayer | None = None

    def open(self, one: LongText, part: str = "") -> None:
        self.leave()
        self.one, self._answers = one, []
        done = longtext.scores(self.db, one.section, one.level).get(one.number, {})
        self._begin(one.title, f"{one.title_uz}. {one.level}, {one.size} ta gap", part or longtext.next_part(one, done) or one.parts[0])

    def _steps(self) -> list[Step]:
        icon_name = "headphones" if self.one.section == HOEREN else "book-open-text"
        return [*(Step(str(section.number), short(f"{section.number}. {section.title}", 26), icon_name, "Savollar") for section in self.one.sections),
                Step(GAPS, "Bo‘sh joylar", "file-text", "To‘ldirish")]

    def _done(self) -> set[str]:
        return set(longtext.scores(self.db, self.one.section, self.one.level).get(self.one.number, {}))

    def _save(self, score: int) -> None:
        longtext.save(self.db, self.one, self._active, score, self._answers)

    def leave(self) -> None:
        super().leave()
        if self._player is not None and self._player.winfo_exists():
            self._player.reset()

    def _show_step(self, step_id: str) -> None:
        self._show_list(step_id != GAPS or self.winfo_width() / self._get_widget_scaling() > NARROW)
        if step_id == GAPS:
            self._gaps_part()
        else:
            self._questions_part(self.one.sections[int(step_id) - 1])

    # --- matn yoki yozuv va savollari ---------------------------------------------------------
    def _questions_part(self, section: Section) -> None:
        listening = self.one.section == HOEREN
        hint = None if listening else self._hint()
        body = self._stage_body()
        box = card(body)
        box.pack(fill="x", padx=6, pady=4)
        label(box, section.title, 20, bold=True).pack(anchor="w", padx=22, pady=(16, 0))
        WrapLabel(box, section.title_uz, 14, theme.MUTED).pack(fill="x", padx=22)
        if listening:
            self._player = LinePlayer(box, self.app, section.lines)
            self._player.pack(fill="x", padx=22, pady=(14, 20))
        else:
            self._text(box, section, hint)
        after = plain(body)
        questions = QuestionList(body, self.app, [radio(item) for item in section.questions], lambda score, answers: self._checked(questions, after, section, score, answers))
        questions.pack(fill="x")
        after.pack(fill="x", padx=6)

    def _hint(self) -> WordHint:
        """So‘z ma’nosi pastda doim ko‘rinib turadi: uzun matnda uni qidirib yurilmaydi."""
        row = card(self._stage)
        row.pack(side="bottom", fill="x", padx=6, pady=(8, 0))
        hint = WordHint(row, self.app, self.one.level)
        hint.pack(fill="x", padx=16, pady=4)
        return hint

    def _text(self, box, section: Section, hint: WordHint | None) -> None:
        sheet = WordText(box, (lambda sentence, start, raw: hint.look(sentence, start, raw, self.one.words)) if hint else None)
        sheet.pack(fill="x", padx=22, pady=(10, 14))
        sheet.show("\n".join(f"**{line['speaker']}:** {line['text']}" if line["speaker"] else f"{line['text']}\n" for line in section.lines).strip())

    def _checked(self, questions: QuestionList, after, section: Section, score: int, answers: list[int]) -> None:
        self._answers = answers
        self._finish(score)
        following = self._next_step()
        button(questions.footer, "Keyingi qism" if following.id != GAPS else "Bo‘sh joylar", self._go_on, kind="primary", icon="arrow-right", height=44).pack(side="right")
        if self.one.section == HOEREN:
            box = card(after)
            box.pack(fill="x", pady=(0, 8))
            label(box, "Matni", 14, theme.MUTED).pack(anchor="w", padx=22, pady=(12, 0))
            self._text(box, section, None)
        box = card(after)
        box.pack(fill="x", pady=(0, 10))
        head = plain(box)
        head.pack(fill="x", padx=18, pady=(10, 0))
        label(head, "Tarjimasi", 14, theme.MUTED).pack(side="left", padx=4)
        if self.one.section != HOEREN:
            button(head, "Matnni tinglash", lambda: self.app.speak_german(" ".join(line["text"] for line in section.lines)), kind="ghost", icon="volume-2",
                   height=34).pack(side="right")
        WrapLabel(box, section.uz, 15).pack(fill="x", padx=22, pady=(2, 16))

    # --- bo‘sh joylar -----------------------------------------------------------------------------
    def _gaps_part(self) -> None:
        """Hören’da yozuv, ikkalasida ham so‘zlar lavhasi tepada qimirlamay turadi, tagida faqat matn aylanadi."""
        if self.one.section == HOEREN:
            box = card(self._stage)
            box.pack(fill="x", padx=6, pady=(0, 8))
            parts = {f" {section.number} ": section.lines for section in self.one.sections}
            self._player = LinePlayer(box, self.app, self.one.sections[0].lines, parts)
            self._player.pack(fill="x", padx=14, pady=(10, 12))
        view = ClozeView(self._stage, self.app, board=True, words=self.one.words)
        view.pack(fill="both", expand=True)
        view.start(self.one.gaps, lambda results: self._filled(view, results))

    def _filled(self, view: ClozeView, results: Results) -> Actions:
        score = score_of(results)
        self._answers = [item.answers[0] for item, ok in results if not ok]
        self._finish(score)
        again = ("Yana to‘ldirish", "rotate-ccw", view.restart)
        return [again] if score < exercises.PASS_SCORE else [("Davom etish", "arrow-right", self.app.next_action()[2]), again]
