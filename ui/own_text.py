"""Darsning “O‘zingiz haqingizda” bosqichi: savollar, ustoz bilan suhbatga yo‘l va yozib berish maydoni.

Talablari (core/flow.py dagi check_own) shu yerning o‘zida tekshiriladi, shuning uchun internet yoki AI kaliti bo‘lmasa ham dars to‘xtamaydi.
AI bo‘lsa, matnni tuzatib ham beradi.
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import flow
from core.course import Lesson
from ui import theme
from ui.widgets import Busy, UmlautBar, WrapLabel, button, callout, card, clear, label, plain, reveal, set_text, text_value

DRAFT = "own_draft"  # sozlama: yozib tugatilmagan matn, birinchi qatori qaysi dars ekani


class OwnText(ctk.CTkFrame):
    """on_done: talab bajarilganda chaqiriladi. on_next: keyingi bosqichga o‘tish."""

    def __init__(self, parent, app, lesson: Lesson, on_done: Callable[[], None], on_next: Callable[[], None]) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=0)
        self.app, self.db, self._lesson, self._on_done, self._on_next = app, app.db, lesson, on_done, on_next
        self._place = f"{lesson.level}/{lesson.number}"
        self._ask_card()
        self._write_card()
        self._after = plain(self)
        self._after.pack(fill="x")
        self._update_checks()

    # --- savollar va suhbat ---------------------------------------------------------------
    def _ask_card(self) -> None:
        box = card(self)
        box.pack(fill="x")
        label(box, "O‘zingiz haqingizda", 20, bold=True).pack(anchor="w", padx=24, pady=(18, 2))
        WrapLabel(box, "Yangi qoida va so‘zlar bilan o‘z hayotingiz haqida gapiring yoki yozing. Bittasi yetadi.", 14, theme.MUTED).pack(fill="x", padx=24)
        for number, prompt in enumerate(flow.own_prompts(self._lesson), 1):
            row = plain(box)
            row.pack(fill="x", padx=24, pady=(8 if number == 1 else 2, 0))
            label(row, f"{number}.", 16, theme.ACCENT, bold=True, width=22).pack(side="left", anchor="n")
            WrapLabel(row, prompt, 16).pack(side="left", fill="x", expand=True)
        row = plain(box)
        row.pack(fill="x", padx=20, pady=(12, 18))
        button(row, "Ustoz bilan gaplashish", lambda: self.app.open_page("speaking", lesson=self._lesson.number, level=self._lesson.level), kind="primary",
               icon="mic", height=44).pack(side="left", padx=4)
        WrapLabel(row, "Uchta javob bersangiz, bosqich bajariladi.", 13, theme.MUTED).pack(side="left", fill="x", expand=True, padx=8)

    # --- yozish -----------------------------------------------------------------------------
    def _write_card(self) -> None:
        box = card(self)
        box.pack(fill="x", pady=(12, 0))
        label(box, "Yoki nemischa yozing", 15, bold=True).pack(anchor="w", padx=24, pady=(16, 6))
        self._text = ctk.CTkTextbox(box, height=120, font=theme.font(17), wrap="word", undo=True, fg_color=theme.BG)
        self._text.pack(fill="x", padx=20)
        set_text(self._text, self._draft())
        self._text.bind("<KeyRelease>", lambda _event: self._update_checks(), add="+")
        self._text.bind("<FocusOut>", lambda _event: self.save(), add="+")
        UmlautBar(box, self._text).pack(anchor="w", padx=20, pady=(8, 6))
        checks = plain(box)
        checks.pack(fill="x", padx=22)
        self._checks = []
        for _check in flow.check_own(self._lesson, ""):
            row = plain(checks)
            row.pack(fill="x", pady=1)
            mark, text = ctk.CTkLabel(row, text="", width=20), WrapLabel(row, "", 14, theme.MUTED)
            mark.pack(side="left", padx=(0, 8))
            text.pack(side="left", fill="x", expand=True)
            self._checks.append((mark, text))
        row = plain(box)
        row.pack(fill="x", padx=20, pady=(12, 18))
        self._send = button(row, "Tekshirish", self._submit, kind="primary", icon="check", height=44, width=150)
        self._send.pack(side="right", padx=4)
        self._sample = button(row, "Namuna", self._show_sample, kind="ghost", icon="lightbulb", height=44)
        self._sample.pack(side="left", padx=4)

    def _draft(self) -> str:
        place, _, text = self.db.setting(DRAFT).partition("\n")
        return text if place == self._place else ""

    def save(self) -> None:
        """Yozilayotgan matn boshqa bosqichga o‘tilganda ham yo‘qolmaydi."""
        if self._text.winfo_exists() and text_value(self._text) != self._draft():
            self.db.set_setting(DRAFT, f"{self._place}\n{text_value(self._text)}")

    def _update_checks(self) -> bool:
        found = flow.check_own(self._lesson, text_value(self._text))
        for (mark, text), check in zip(self._checks, found):
            mark.configure(image=theme.icon("circle-check" if check.ok else "circle-dashed", 18, theme.GOOD if check.ok else theme.FAINT))
            text.configure(text=check.text, text_color=theme.TEXT if check.ok else theme.MUTED)
        return all(check.ok for check in found)

    def _show_sample(self) -> None:
        clear(self._after)
        self._german_card("Namuna: ko‘chirmang, o‘zingiznikini yozing", flow.own_sample(self._lesson))

    # --- tekshirish -----------------------------------------------------------------------------
    def _submit(self) -> None:
        text, lesson = text_value(self._text), self._lesson
        if not self._update_checks():
            self.app.toast("Avval pastdagi to‘rtta talabni bajaring: qaysilari qolgani ko‘rinib turibdi.")
            return
        if self._send.cget("state") == "disabled":
            return
        if not self.app.ai_client.has_any_key():
            self._done(text, None, "AI kaliti kiritilmagan, shuning uchun matningizni namuna bilan o‘zingiz solishtiring.")
            return
        self._send.configure(state="disabled")
        clear(self._after)
        Busy(self._after, "Ustoz matningizni o‘qiyapti…").pack(pady=10)
        self.app.tasks.run(lambda: self.app.engine.review_own(lesson, flow.own_prompts(lesson), text), lambda review: self._done(text, review),
                           lambda _error: self._done(text, None, "AI hozir javob bermadi. Matningiz qabul qilindi, uni namuna bilan solishtiring."))

    def _done(self, text: str, review: dict | None, note: str = "") -> None:
        """Talab bajarilgan: AI javob bermasa ham bosqich o‘tiladi."""
        flow.save_own(self.db, self._lesson, text, review)
        if not self.winfo_exists():
            self.db.finish_step(self._lesson.level, self._lesson.number, "talk", 100)  # javob kelguncha boshqa sahifaga o‘tilgan
            return
        self._send.configure(state="normal")
        clear(self._after)
        if review:
            self._review(review)
        else:
            callout(self._after, note).pack(fill="x", pady=(12, 0))
            self._german_card("Namuna", flow.own_sample(self._lesson))
        self._on_done()
        row = plain(self._after)
        row.pack(fill="x", pady=(12, 6))
        button(row, "Keyingi bosqich", self._on_next, kind="primary", icon="arrow-right", height=44).pack(side="left", padx=4)
        reveal(row)

    def _review(self, review: dict) -> None:
        self._german_card("Tuzatilgan matn" if review["mistakes"] else "Xato topilmadi!", review["corrected"], review["praise"])
        for one in review["mistakes"]:
            box = card(self._after)
            box.pack(fill="x", pady=(8, 0))
            for value, icon_name, color, tone in ((one["original"], "x", theme.BAD, theme.MUTED), (one["corrected"], "check", theme.GOOD, theme.TEXT)):
                row = plain(box)
                row.pack(fill="x", padx=20, pady=(10 if icon_name == "x" else 0, 0))
                ctk.CTkLabel(row, text="", image=theme.icon(icon_name, 16, color)).pack(side="left", anchor="n", padx=(0, 8), pady=3)
                WrapLabel(row, value, 16, tone).pack(side="left", fill="x", expand=True)
            WrapLabel(box, one["why"], 14, theme.WARN).pack(fill="x", padx=20, pady=(4, 12))

    def _german_card(self, title: str, text: str, note: str = "") -> None:
        box = card(self._after)
        box.pack(fill="x", pady=(12, 0))
        head = plain(box)
        head.pack(fill="x", padx=20, pady=(12, 0))
        label(head, title, 14, theme.MUTED, bold=True).pack(side="left")
        button(head, "Tinglash", lambda: self.app.speak_german(text), kind="ghost", icon="volume-2", height=32).pack(side="right")
        WrapLabel(box, text, 17).pack(fill="x", padx=20, pady=(2, 6 if note else 16))
        if note:
            WrapLabel(box, note, 14, theme.GOOD).pack(fill="x", padx=20, pady=(0, 14))
