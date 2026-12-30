"""Oraliq imtihon oynasi: savollar, matn, o‘qish va eshitish, yozma ish, natija. Tarkibi va ballari core/checkpoint.py da."""
from __future__ import annotations

import time

import customtkinter as ctk

from core import checkpoint, course, exercises, workbooks
from core.checkpoint import Checkpoint
from core.progress import Progress
from ui import theme
from ui.cloze_view import Actions
from ui.exercise_view import Results, result_card
from ui.stage_view import StageView
from ui.widgets import Busy, UmlautBar, WordCounter, WrapLabel, button, callout, card, label, plain, text_value

MINUTES = 20
PARTS = 4  # savollar, matn, o‘qish va eshitish, yozish
RESULTS = {"full": ("bajarildi", theme.GOOD), "half": ("qisman", theme.WARN), "none": ("bajarilmadi", theme.BAD)}


class CheckpointView(StageView):
    def start(self, one: Checkpoint) -> None:
        """Kirish: nimalar so‘raladi va o‘tilsa nima bo‘ladi."""
        self._one, self._results, self._warned, self.running = one, [], 0.0, False
        self._turn = object()  # yozma ish tekshirilayotganda imtihon qayta boshlansa, kechikkan javob e’tiborga olinmaydi
        state = Progress(self.db, one.level)
        best = state.score(one)
        self._show_head(one.title, f"{one.level} kursi, taxminan {MINUTES} daqiqa")
        box = card(self._page_body())
        box.pack(fill="x", padx=2)
        ctk.CTkLabel(box, text="", image=theme.icon("list-checks", 36, theme.ACCENT)).pack(anchor="w", padx=24, pady=(24, 8))
        label(box, f"{len(one.lessons)} ta mavzuni birga tekshiramiz", 20, bold=True).pack(anchor="w", padx=24)
        for icon_name, text in (("puzzle", f"{len(one.lessons)} ta so‘z va {len(one.grammar)} ta grammatika savoli"), ("file-text", "Matnni to‘ldirish"),
                                ("headphones", f"O‘qish va eshitish: {len(one.reading) + len(one.listening)} ta savol"),
                                ("pencil-line", "Bir nechta gapli qisqa xat yoki xabar")):
            row = plain(box)
            row.pack(fill="x", padx=24, pady=(8, 0))
            ctk.CTkLabel(row, text="", image=theme.icon(icon_name, 18, theme.MUTED)).pack(side="left", padx=(0, 12))
            WrapLabel(row, text, 15).pack(side="left", fill="x", expand=True)
        WrapLabel(box, f"O‘tish uchun {exercises.PASS_SCORE} % kerak. {state.promise(one)} Xato ko‘p chiqqan mavzular bugungi takrorga o‘zi qo‘shiladi."
                  .replace("  ", " "), 14, theme.MUTED).pack(fill="x", padx=24, pady=(14, 0))
        if best:
            label(box, f"Eng yaxshi natijangiz: {best} %", 14, theme.score_color(best), bold=True).pack(anchor="w", padx=24, pady=(6, 0))
        button(box, "Imtihonni boshlash", self._begin, kind="primary", icon="play", height=48).pack(anchor="w", padx=24, pady=(16, 24))
        if book := workbooks.before(one.level, one.number):
            callout(box.master, f"Avval mashq qilmoqchimisiz? {book.title}: {book.size} ta topshiriq, qog‘ozga chop etsa ham bo‘ladi.", "Kitobni ko‘rish",
                    lambda: self.app.open_page("library", tab="tasks")).pack(fill="x", padx=2, pady=(10, 0))

    def _show_part(self, number: int, name: str) -> None:
        self._show_head(self._one.title, name, f"{number} / {PARTS} qism")

    # --- qismlar ---------------------------------------------------------------------------
    def _begin(self) -> None:
        self._paper, self.running = checkpoint.paper(self._one), True
        self._show_part(1, "So‘zlar va grammatika")
        self._ask(self._paper.questions, self._one.level, self._questions_done, repeat=False)

    def _questions_done(self, results: Results) -> None:
        self._results += results
        if self._paper.text is None:
            self._read_and_listen()
            return
        self._show_part(2, "Matnni to‘ldirish")
        self._fill(self._paper.text, self._text_done, exam=True)

    def _text_done(self, results: Results) -> Actions:
        self._results += results
        return [("Keyingi qism", "arrow-right", self._read_and_listen)]

    def _read_and_listen(self) -> None:
        self._show_part(3, "O‘qish va eshitish")
        self._ask(self._paper.tasks, self._one.level, self._tasks_done, repeat=False)

    def _tasks_done(self, results: Results) -> None:
        self._results += results
        self._show_part(4, "Yozish")
        letter, body = self._one.letter, self._page_body()
        task = card(body)
        task.pack(fill="x", padx=2)
        WrapLabel(task, letter.text, 17).pack(fill="x", padx=24, pady=(18, 6))
        for point in letter.points:
            WrapLabel(task, f"•  {point}", 16, bold=True).pack(fill="x", padx=28, pady=2)
        plain(task, height=14).pack()
        editor = card(body)
        editor.pack(fill="x", padx=2, pady=(10, 0))
        self._text = ctk.CTkTextbox(editor, height=190, font=theme.font(16), wrap="word", undo=True, spacing3=4)
        self._text.pack(fill="x", padx=16, pady=(16, 8))
        row = plain(editor)
        row.pack(fill="x", padx=16, pady=(0, 14))
        UmlautBar(row, self._text).pack(side="left")
        WordCounter(row, self._text, max(20, len(letter.model.split()) // 10 * 10)).pack(side="right")
        button(body, "Imtihonni yakunlash", self._letter_done, kind="primary", icon="check", height=46).pack(anchor="e", padx=2, pady=(12, 6))
        self._text.focus_set()

    # --- yozma ish va natija ------------------------------------------------------------------
    def _letter_done(self) -> None:
        text = text_value(self._text)
        if not text:
            if time.monotonic() - self._warned > 6:
                self._warned = time.monotonic()
                self.app.toast("Yozma ish bo‘sh. Shu holida yakunlash uchun yana bir marta bosing.")
                return
            self._finish("", 0.0)
            return
        if not self.app.ai_client.has_any_key():
            self._finish(text, None)
            return
        letter, level, turn = self._one.letter, self._one.level, self._turn
        Busy(self._page_body(), "Yozma ishingiz tekshirilmoqda…").pack()

        def graded(grade: dict) -> None:
            if self._turn is turn:
                self._finish(text, grade["share"], grade)

        def failed(error: Exception) -> None:
            if self._turn is turn:
                self.app.show_error(error)
                self._finish(text, None)

        self.app.tasks.run(lambda: self.app.engine.grade_letter(letter, text, level), graded, failed)

    def _finish(self, text: str, share: float | None, grade: dict | None = None) -> None:
        """share=None: AI bo‘lmagani uchun yozma ish baholanmadi, natija qolgan qismlardan hisoblanadi."""
        one, score = self._one, checkpoint.score(self._results, share)
        lesson = Progress(self.db, one.level).opened_by(one)  # hali yopiq dars: imtihondan o‘tilsa ochiladi
        weak, self.running = checkpoint.finish(self.db, one, score, self._results), False
        self.app.refresh_today()
        self._show_head(one.title, "Natija")
        body = self._page_body()
        following, again = self.app.next_action(), ("Yana topshirish", "rotate-ccw", lambda: self.start(one))
        if score >= exercises.PASS_SCORE:
            ended = Progress(self.db, one.level).complete
            title, note = f"O‘tdingiz, {lesson.number}-dars ochildi!" if lesson else f"O‘tdingiz, {one.level} kursi tugadi!" if ended else "O‘tdingiz!", ""
            opened = [(f"{lesson.number}. {lesson.title}", "arrow-right", lambda: self._page.show_lesson(lesson.number, "", lesson.level))] if lesson else []
            actions = [following, *opened] if weak else [*opened, following]
        else:
            title, note = f"Hali {exercises.PASS_SCORE} % emas", "Avval zaif mavzularni takrorlang, keyin qayta topshiring. Savollar har safar boshqacha tuziladi."
            actions = [following, again]
        result_card(body, title, note, score, self._results, actions)
        if weak:
            self._weak_topics(body, weak)
        self._letter_result(body, text, grade, share is None)

    def _weak_topics(self, body, numbers: list[int]) -> None:
        box = card(body)
        box.pack(fill="x", padx=6, pady=4)
        label(box, "Bugungi takrorga qo‘shildi", 16, bold=True).pack(anchor="w", padx=24, pady=(16, 4))
        for number in numbers:
            row = plain(box)
            row.pack(fill="x", padx=24, pady=2)
            ctk.CTkLabel(row, text="", image=theme.icon("repeat-2", 17, theme.WARN)).pack(side="left", padx=(0, 10))
            WrapLabel(row, f"{number}-dars. {course.lesson(self._one.level, number).title}", 15).pack(side="left", fill="x", expand=True)
        plain(box, height=14).pack()

    def _letter_result(self, body, text: str, grade: dict | None, skipped: bool) -> None:
        box = card(body)
        box.pack(fill="x", padx=6, pady=4)
        label(box, "Yozma ish", 16, bold=True).pack(anchor="w", padx=24, pady=(16, 2))
        if skipped and text:
            callout(box, "AI tekshira olmadi, shuning uchun yozma ish ballga qo‘shilmadi. Javobingizni namuna bilan solishtiring.").pack(
                fill="x", padx=20, pady=(6, 4))
        for title, result, comment in grade["marks"] if grade else ():
            name, color = RESULTS[result]
            row = plain(box)
            row.pack(fill="x", padx=24, pady=(6, 0))
            label(row, name, 14, color, bold=True).pack(side="right", anchor="n", padx=(12, 0))
            WrapLabel(row, title, 15).pack(fill="x")
            if comment:
                WrapLabel(row, comment, 14, theme.MUTED).pack(fill="x")
        rows = [("Sizning javobingiz", text, theme.TEXT), ("Tuzatilgani", grade["corrected"] if grade else "", theme.GOOD),
                ("Namuna", self._one.letter.model, theme.TEXT), ("Maslahat", grade["summary"] if grade else "", theme.TEXT)]
        for name, value, color in rows:
            if value:
                label(box, name, 13, theme.MUTED).pack(anchor="w", padx=24, pady=(12, 0))
                WrapLabel(box, value, 15, color).pack(fill="x", padx=24)
        plain(box, height=16).pack()
