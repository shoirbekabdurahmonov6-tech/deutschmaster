"""Imtihon arenasi: variant tanlash, topshirish va natija. Tuzilishi va ballari core/exam.py da, qismlari ui/exam_parts.py da."""
from __future__ import annotations

import time

import customtkinter as ctk

from core import course, exam, tts_stt
from core.exam import FULL, Attempt, Part, Passage, Section, Unit, Variant
from ui import theme
from ui.exam_parts import VIEWS, reading, speaking_card
from ui.widgets import (Busy, ExamTimer, Page, Tile, WrapLabel, button, callout, card, clear, header, label, plain, scroll, scroll_to, set_text,
                        text_value)

NONSTOP_SECONDS = 30
RATES = (("To‘liq", 1.0), ("Qisman", 0.5), ("Yo‘q", 0.0))


class ExamPage(Page):
    def build(self) -> None:
        self._hub: HubView | None = None
        self._run: RunView | None = None
        self._shown: ctk.CTkFrame | None = None

    def on_show(self) -> None:
        if self._shown is None or self._shown is self._hub:  # boshlangan imtihon yoki ochiq natija joyida qoladi
            self.show_hub()

    def on_hide(self) -> None:
        if self._run:
            self._run.page_left()

    def on_context(self, variant: int = 1, section: str = "") -> None:
        if self._run:
            self.app.toast("Boshlangan imtihon davom etyapti.")
        else:
            self.start(exam.variant(exam.level_for(self.db.level), variant), section)

    def _swap(self, view: ctk.CTkFrame) -> None:
        self.app.player.stop()
        old, self._shown = self._shown, view
        if old is self._hub:
            old.pack_forget()
        elif old is not None:
            old.destroy()
        view.pack(fill="both", expand=True)

    def show_hub(self) -> None:
        if self._run:
            self._run.page_left()
            self._run = None
        level = exam.level_for(self.db.level)
        if self._hub is None or self._hub.level != level:
            old, self._hub = self._hub, HubView(self, level)
            if old is not None and old is not self._shown:
                old.destroy()
        if self._shown is not self._hub:
            self._swap(self._hub)
        self._hub.refresh()

    def start(self, variant: Variant, section: str = "") -> None:
        self._run = RunView(self, Attempt(variant, section))
        self._swap(self._run)

    def finish(self, attempt: Attempt) -> None:
        self._run = None
        self._swap(ResultView(self, attempt))


# --- variantlar ------------------------------------------------------------------------------
class HubView(ctk.CTkFrame):
    def __init__(self, page: ExamPage, level: str) -> None:
        super().__init__(page, fg_color="transparent")
        self._page, self.db, self.level = page, page.db, level
        self._format, self._variants = exam.FORMATS[level], exam.variants(level)
        header(self, "Imtihon", f"{self._format.name} tuzilishida. {self._format.rule}")
        self._chosen = exam.suggestion(level, exam.best_scores(self.db.attempts("exam", exam.HISTORY), level))[0]
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        self._advice = plain(self._body)
        self._advice.pack(fill="x", padx=6)
        row = plain(self._body)
        row.pack(fill="x", padx=4, pady=(0, 10))
        self._numbers = {one.number: button(row, str(one.number), lambda one=one: self._choose(one), height=40, width=54) for one in self._variants}
        for number in self._numbers.values():
            number.pack(side="left", padx=3)
        self._passed = label(row, "", 14, theme.MUTED)
        self._passed.pack(side="left", padx=12)
        self._full = card(self._body)
        self._full.pack(fill="x", padx=6, pady=(0, 16))
        label(self._body, "Bo‘limlarni alohida mashq qilish", 17, bold=True).pack(anchor="w", padx=8, pady=(0, 6))
        grid = plain(self._body)
        grid.pack(fill="x")
        grid.grid_columnconfigure((0, 1), weight=1, uniform="sections")
        self._tiles: dict[str, Tile] = {}
        for index, section in enumerate(self._format.sections):
            self._tiles[section.id] = Tile(grid, lambda section_id=section.id: page.start(self._chosen, section_id), height=72)
            self._tiles[section.id].grid(row=index // 2, column=index % 2, sticky="ew", padx=6, pady=5)
        WrapLabel(self._body, "Topshiriqlar shu ilova uchun yozilgan. Rasmiy sertifikat faqat Goethe-Institut o‘tkazadigan imtihonda beriladi.", 13,
                  theme.FAINT).pack(fill="x", padx=8, pady=(16, 0))

    def _choose(self, one: Variant) -> None:
        self._chosen = one
        self._show_variant()

    def refresh(self) -> None:
        self._best = exam.best_scores(self.db.attempts("exam", exam.HISTORY), self.level)
        opened, total = self.db.open_lesson(), len(course.lessons(self.level))
        clear(self._advice)
        if self.level != self.db.level:
            callout(self._advice, f"{self.db.level} imtihoni hali tayyor emas. Hozircha {self.level} imtihonida bilimingizni sinab ko‘ring.").pack(
                fill="x", pady=(0, 14))
        elif opened <= total:
            callout(self._advice, f"Kursda {opened}-darsdasiz. Imtihon {total} ta darsning hammasini qamraydi, lekin bo‘limlarini hozir ham sinab ko‘rish mumkin.",
                    "Kursga o‘tish", lambda: self._page.app.open_page("course")).pack(fill="x", pady=(0, 14))
        self._show_variant()

    def _show_variant(self) -> None:
        variant, form = self._chosen, self._format
        for number, one in self._numbers.items():
            chosen, ended = number == variant.number, self._best.get((number, FULL), 0) >= form.pass_score
            color = theme.ON_ACCENT if chosen else theme.GOOD if ended else theme.TEXT
            one.configure(fg_color=theme.ACCENT if chosen else theme.RAISED, hover_color=theme.ACCENT_HOVER if chosen else theme.HOVER, text_color=color,
                          image=theme.icon("check", 16, color) if ended else None)
        self._passed.configure(text=f"{exam.passed(self._best, self.level)} / {len(self._variants)} variantdan o‘tdingiz")
        clear(self._full)
        best = self._best.get((variant.number, FULL))
        ctk.CTkLabel(self._full, text="", image=theme.icon("trophy", 34, theme.ACCENT)).pack(side="left", padx=(24, 16), pady=22)
        button(self._full, "Boshlash", lambda: self._page.start(variant), kind="primary", icon="play", height=48, width=150).pack(side="right", padx=22)
        texts = plain(self._full)
        texts.pack(side="left", fill="x", expand=True)
        label(texts, f"To‘liq imtihon: {variant.title}", 20, bold=True).pack(anchor="w")
        written = sum(section.minutes for section in form.sections if section.id in form.nonstop)
        note = (f"Haqiqiy imtihondagidek: yozma qism {written} daqiqa tanaffussiz, keyin gapirish {form.minutes - written} daqiqa." if written else
                f"{form.minutes} daqiqa, {len(form.sections)} bo‘lim ketma-ket, natija 100 ballik.")
        WrapLabel(texts, note if best is None else f"{note} Eng yaxshi natijangiz: {best} ball.", 14, theme.MUTED).pack(fill="x")
        for section in self._format.sections:
            done = self._best.get((variant.number, section.id))
            passed = done is not None and done >= self._format.pass_score
            note = f"{section.uz}, {section.minutes} daqiqa" if done is None else f"{section.uz}, eng yaxshi natija {done} %"
            self._tiles[section.id].show(section.title, note, "circle-check" if passed else section.icon, theme.GOOD if passed else theme.INFO)


# --- topshirish --------------------------------------------------------------------------------
class RunView(ctk.CTkFrame):
    """Bo‘limlar ketma-ket, har Teil alohida ekranda. Vaqt tugasa, bo‘lim o‘zi yopiladi."""

    def __init__(self, page: ExamPage, attempt: Attempt) -> None:
        super().__init__(page, fg_color="transparent")
        self._page, self.app, self.attempt = page, page.app, attempt
        self.voices: list = []
        self._heard: dict[str, int] = {}
        self._playing = 0  # hozir yangrayotgan yozuvning tartib raqami, 0: jim
        self._listens = 0
        self._warned: dict[str, float] = {}
        head = plain(self)
        head.pack(fill="x", padx=22, pady=(18, 10))
        button(head, "", self._quit, kind="ghost", icon="x", width=42, height=42).pack(side="left", padx=(0, 8))
        names = plain(head)
        names.pack(side="left")
        self._title = label(names, "", 21, bold=True)
        self._title.pack(anchor="w")
        self._note = label(names, "", 14, theme.MUTED)
        self._note.pack(anchor="w")
        self._timer = ExamTimer(head, 1, self._time_over, pausable=False)
        self._panel = card(self)
        self._panel.pack(side="bottom", fill="x", padx=28, pady=(8, 18))
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14))
        self._section_index = 0
        self._waiting = ""  # bo‘lim o‘zi boshlanishini kutayotgan hisob
        self._introduce()

    @property
    def _section(self) -> Section:
        return self.attempt.sections[self._section_index]

    @property
    def _parts(self) -> list[Part]:
        return self.attempt.variant.of(self._section.id)

    # --- bo‘lim boshi ------------------------------------------------------------------
    def _introduce(self) -> None:
        """Har bo‘limdan oldin tanaffus: vaqt “Boshlash” bosilgandan keyin ketadi."""
        section, total = self._section, len(self.attempt.sections)
        self._part_index = -1
        self._clean()
        self._timer.pause()
        self._timer.pack_forget()
        self._title.configure(text=f"{self.attempt.variant.title}: {section.title}")
        self._note.configure(text=f"{self._section_index + 1} / {total}-bo‘lim" if total > 1 else "Bitta bo‘lim")
        box = card(self._body)
        box.pack(fill="x", padx=6, pady=4)
        head = plain(box)
        head.pack(fill="x", padx=24, pady=(24, 10))
        ctk.CTkLabel(head, text="", image=theme.icon(section.icon, 40, theme.ACCENT)).pack(side="left", padx=(0, 18))
        texts = plain(head)
        texts.pack(side="left")
        label(texts, f"{section.title} ({section.uz})", 24, bold=True).pack(anchor="w")
        most = sum(unit.most for part in self._parts for unit in part.units)
        label(texts, f"{section.minutes} daqiqa, {len(section.teile)} ta Teil, {most:g} ball", 15, theme.MUTED).pack(anchor="w")
        for number, teil in enumerate(section.teile, 1):
            WrapLabel(box, f"Teil {number}. {teil.title}", 16, bold=True).pack(fill="x", padx=24, pady=(10, 0))
            WrapLabel(box, teil.note, 14, theme.MUTED).pack(fill="x", padx=24)
        plain(box, height=22).pack()
        self._buttons("Tayyor bo‘lsangiz, boshlang. Vaqt shundan keyin hisoblanadi.", "Boshlash", "play", self._begin)
        before = self.attempt.sections[self._section_index - 1].id if self._section_index else ""
        if {before, section.id} <= set(self.attempt.format.nonstop):
            self._count_down(NONSTOP_SECONDS)

    def _count_down(self, left: int) -> None:
        """Yozma bo‘limlar orasida tanaffus yo‘q: keyingisi topshiriqni o‘qib chiqishga yetadigan vaqtdan keyin o‘zi boshlanadi."""
        if left == 0:
            self._begin()
            return
        self._count.configure(text=f"Yozma qismda tanaffus yo‘q: {left} soniyadan keyin bu bo‘lim o‘zi boshlanadi.")
        self._waiting = self.after(1000, self._count_down, left - 1)

    def _stop_count(self) -> bool:
        waiting, self._waiting = self._waiting, ""
        if waiting:
            self.after_cancel(waiting)
        return bool(waiting)

    def _begin(self) -> None:
        self._stop_count()
        self._timer.reset(self._section.minutes)
        self._timer.pack(side="right")
        self._timer.start()
        self._open(0)

    # --- Teil ------------------------------------------------------------------------------
    def _open(self, index: int) -> None:
        self._part_index = index
        self._clean()
        part, teil, last = self._parts[index], self._section.teile[index], index == len(self._parts) - 1
        self._title.configure(text=f"{self._section.title}, Teil {part.number}")
        self._note.configure(text=teil.title)
        WrapLabel(self._body, teil.note, 14, theme.MUTED).pack(fill="x", padx=10, pady=(0, 6))
        VIEWS[teil.view](self._body, self, part, teil)
        following = "Keyingi Teil" if not last else "Bo‘limni tugatish"
        self._buttons("", following, "check" if last else "arrow-right", self._finish_section if last else lambda: self._open(index + 1), back=index > 0)
        self._show_count()
        scroll_to(self._body, 0)
        if teil.plays:
            phrases = [tts_stt.dialogue_phrases(list(passage.say), 1.0) for passage in part.passages]
            self.app.tasks.run(lambda: [tts_stt.prefetch(one) for one in phrases])

    def _clean(self) -> None:
        self.app.player.stop()
        self._playing = 0
        for voice in self.voices:
            voice.cancel()
        self.voices = []
        clear(self._body)

    def _buttons(self, note: str, text: str, icon_name: str, command, back: bool = False) -> None:
        clear(self._panel)
        button(self._panel, text, command, kind="primary", icon=icon_name, height=44, width=170).pack(side="right", padx=14, pady=10)
        if back:
            button(self._panel, "Oldingi Teil", lambda: self._open(self._part_index - 1), kind="ghost", icon="arrow-left", height=44).pack(side="right")
        self._count = WrapLabel(self._panel, note, 14, theme.MUTED)
        self._count.pack(side="left", fill="x", expand=True, padx=20)

    def _show_count(self) -> None:
        part = self._parts[self._part_index]
        self._count.configure(text=f"Javob berildi: {self.attempt.answered(part)} / {len(self.attempt.keys(part))}")

    def _finish_section(self) -> None:
        empty = sum(len(self.attempt.keys(part)) - self.attempt.answered(part) for part in self._parts)
        if empty and not self._confirmed("finish", f"{empty} ta topshiriq javobsiz qoldi. Baribir tugatish uchun yana bir marta bosing."):
            return
        self._next_section()

    def _next_section(self) -> None:
        self._timer.pause()
        if self._section_index + 1 < len(self.attempt.sections):
            self._section_index += 1
            self._introduce()
        else:
            self._clean()
            self._page.finish(self.attempt)

    def _time_over(self) -> None:
        self.app.toast(f"{self._section.title} bo‘limining vaqti tugadi. Javoblaringiz saqlandi.")
        self._next_section()

    def _quit(self) -> None:
        if not self.attempt.answers or self._confirmed("quit", "Imtihon to‘xtatilsa, javoblar o‘chadi. Chiqish uchun yana bir marta bosing."):
            self._page.show_hub()

    def _confirmed(self, action: str, question: str) -> bool:
        """Birinchi bosishda so‘raydi, 6 soniya ichida qayta bosilsa rozilik hisoblanadi."""
        if time.monotonic() - self._warned.get(action, -10) < 6:
            return True
        self._warned[action] = time.monotonic()
        self.app.toast(question)
        return False

    def page_left(self) -> None:
        for voice in self.voices:
            voice.cancel()
        if self._stop_count():
            self._count.configure(text="Tayyor bo‘lsangiz, boshlang.")

    # --- exam_parts.py uchun ---------------------------------------------------------------
    def answer(self, key: str, value: str) -> None:
        self.attempt.answers[key] = value
        self._show_count()

    def said(self, key: str, target: ctk.CTkTextbox, text: str, add: bool = False) -> None:
        """Ovozdan olingan matn. add: uzun nutq bo‘laklab aytiladi, yangisi eskisining davomiga yoziladi."""
        if target.winfo_exists():
            text = f"{text_value(target)} {text}".strip() if add else text
            set_text(target, text)
            self.answer(key, text)

    def voice_state(self, state: str) -> None:
        for voice in self.voices:
            voice.lock(state != "idle")

    def show_plays(self, listen: ctk.CTkButton, passage: Passage, plays: int) -> None:
        left = plays - self._heard.get(passage.key, 0)
        listen.configure(state="normal" if left > 0 else "disabled", text=f"Tinglash ({left})" if left > 0 else "Eshitildi",
                         image=theme.icon("play" if left > 0 else "check", 18, theme.TEXT if left > 0 else theme.FAINT))

    def listen(self, passage: Passage, plays: int, listen: ctk.CTkButton) -> None:
        """Yozuv faqat ijro boshlanganda sanaladi: internet uzilsa, urinish yo‘qolmaydi."""
        if self._playing:
            self.app.toast("Avval yangrayotgan yozuv tugasin.")
            return
        self._listens += 1
        token = self._playing = self._listens
        listen.configure(state="disabled", text="Yangramoqda…")

        def started(_data: bytes) -> None:
            if self._playing == token:
                self._heard[passage.key] = self._heard.get(passage.key, 0) + 1
            else:
                self.app.player.stop()

        def ended() -> None:
            if self._playing == token:
                self._playing = 0
            if listen.winfo_exists():
                self.show_plays(listen, passage, plays)

        self.app.speak(tts_stt.dialogue_phrases(list(passage.say), 1.0), started, ended)


# --- natija -----------------------------------------------------------------------------------
class ResultView(ctk.CTkFrame):
    """Avval aniq javoblar, keyin AI bahosi. AI ishlamasa, o‘quvchi namunaga qarab o‘zi baholaydi."""

    def __init__(self, page: ExamPage, attempt: Attempt) -> None:
        super().__init__(page, fg_color="transparent")
        self._page, self.app, self.db, self._attempt = page, page.app, page.db, attempt
        header(self, "Natija", self._heading())
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        attempt.check()
        self._notes: dict[str, dict] = dict.fromkeys(attempt.waiting(), {})  # {guruh: AI maslahati}
        self._grade()

    def _grade(self) -> None:
        """Hali baholanmagan yozma ishlar va gapirish AI ga yuboriladi."""
        attempt = self._attempt
        waiting = list(attempt.waiting())
        self._pending, self._error = len(waiting), ""
        if not waiting:
            self._finish()
            return
        clear(self._body)
        Busy(self._body, "Yozma va og‘zaki javoblar baholanmoqda…").pack()
        for group in waiting:
            self.app.tasks.run(lambda name=group: self.app.engine.grade_exam(attempt, name),
                               lambda notes, name=group: self._graded(name, notes), lambda error, name=group: self._graded(name, {}, error))

    def _heading(self) -> str:
        chosen = "to‘liq imtihon" if self._attempt.mode == FULL else self._attempt.sections[0].title
        return f"{self._attempt.variant.title}, {chosen}"

    def _graded(self, group: str, notes: dict, error: Exception | None = None) -> None:
        self._notes[group] = notes
        self._error = str(error) if error else self._error
        self._pending -= 1
        if self._pending == 0 and self.winfo_exists():
            self._ask_self() if self._attempt.waiting() else self._finish()

    # --- o‘zini baholash ---------------------------------------------------------------------
    def _ask_self(self) -> None:
        clear(self._body)
        callout(self._body, f"AI bahosi olinmadi: {self._error} Qayta so‘rang yoki namunaga qarab, javobingizni o‘zingiz baholang.", "Qayta so‘rash",
                self._grade, kind="warn").pack(fill="x", padx=6, pady=(0, 10))
        self._rates: dict[str, ctk.CTkSegmentedButton] = {}
        waiting = self._attempt.waiting()
        for group, units in waiting.items():
            letter = self._attempt.letter(group)
            if letter:
                box = card(self._body)
                box.pack(fill="x", padx=6, pady=5)
                label(box, self._attempt.group_name(group), 15, bold=True).pack(anchor="w", padx=22, pady=(14, 0))
                self._pair(box, self._attempt.answers[letter.key], letter.model)
                for unit in units:
                    self._rate_row(box, unit, unit.title)
                plain(box, height=12).pack()
                continue
            for unit in units:
                box = card(self._body)
                box.pack(fill="x", padx=6, pady=5)
                WrapLabel(box, f"{unit.title}: {unit.task.card}", 14, theme.MUTED).pack(fill="x", padx=22, pady=(14, 0))
                self._pair(box, self._attempt.answers[unit.key], unit.task.model)
                self._rate_row(box, unit, "Topshiriq bajarildimi?")
                plain(box, height=12).pack()
        units = [unit for group in waiting.values() for unit in group]
        button(self._body, "Natijani hisoblash", lambda: self._rate(units), kind="primary", icon="check", height=46).pack(anchor="w", padx=6, pady=(8, 16))

    def _pair(self, box, mine: str, model: str) -> None:
        for name, text, color in (("Sizning javobingiz", mine, theme.TEXT), ("Namuna", model, theme.GOOD)):
            label(box, name, 13, theme.MUTED).pack(anchor="w", padx=22, pady=(10, 0))
            WrapLabel(box, text, 15, color).pack(fill="x", padx=22)

    def _rate_row(self, box, unit: Unit, title: str) -> None:
        row = plain(box)
        row.pack(fill="x", padx=22, pady=(10, 0))
        rate = ctk.CTkSegmentedButton(row, values=[name for name, _share in RATES], height=36, font=theme.font(14))
        rate.pack(side="right")
        WrapLabel(row, title, 15, bold=True).pack(side="left", fill="x", expand=True)
        self._rates[unit.key] = rate

    def _rate(self, units: list[Unit]) -> None:
        shares = dict(RATES)
        if any(self._rates[unit.key].get() not in shares for unit in units):
            self.app.toast("Avval hamma javobni baholang.")
            return
        for unit in units:
            self._attempt.mark(unit, shares[self._rates[unit.key].get()], "O‘zingiz baholadingiz.", unit.task.model if unit.task else "")
        self._finish()

    # --- yakuniy ko‘rinish -------------------------------------------------------------------------
    def _finish(self) -> None:
        attempt = self._attempt
        name = attempt.variant.title if attempt.mode == FULL else self._heading()
        self.db.add_attempt("exam", attempt.variant.level, name, attempt.score(), attempt.payload())
        self.app.refresh_today()
        clear(self._body)
        self._show_score()
        self._show_advice()
        label(self._body, "Javoblar tahlili", 17, bold=True).pack(anchor="w", padx=8, pady=(20, 8))
        if len(attempt.sections) > 1:
            names = {section.title: section for section in attempt.sections}
            tabs = ctk.CTkSegmentedButton(self._body, values=list(names), height=38, font=theme.font(14), command=lambda name: self._review(names[name]))
            tabs.pack(anchor="w", padx=6, pady=(0, 8))
            tabs.set(attempt.weakest().title)
        self._review_box = plain(self._body)
        self._review_box.pack(fill="x")
        self._review(attempt.weakest())
        scroll_to(self._body, 0)

    def _show_score(self) -> None:
        attempt, score = self._attempt, self._attempt.score()
        color = theme.GOOD if attempt.passed else theme.BAD
        box = card(self._body)
        box.pack(fill="x", padx=6)
        head = plain(box)
        head.pack(fill="x", padx=24, pady=(22, 4))
        label(head, str(score), 52, color, bold=True).pack(side="left")
        label(head, " / 100 ball" if attempt.mode == FULL else " %", 18, theme.MUTED).pack(side="left", padx=(4, 24))
        texts = plain(head)
        texts.pack(side="left", fill="x", expand=True)
        german, uzbek = attempt.format.grade(score)
        label(texts, "O‘tdingiz!" if attempt.passed else "Hali o‘tmadi", 22, bold=True).pack(anchor="w")
        rule = attempt.format.rule if attempt.mode == FULL else f"O‘tish chegarasi {attempt.format.pass_score} %."
        WrapLabel(texts, f"{german} ({uzbek}). {rule}" if attempt.passed and attempt.mode == FULL else rule, 15, theme.MUTED).pack(fill="x")
        for section in attempt.sections:
            points, most = attempt.certificate([section.id]) if attempt.mode == FULL else attempt.points(section.id)
            row = plain(box)
            row.pack(fill="x", padx=24, pady=(10, 0))
            line = plain(row)
            line.pack(fill="x")
            label(line, f"{section.title} ({section.uz})", 15, bold=True).pack(side="left")
            label(line, f"{points:g} / {most:g} ball", 15, theme.MUTED).pack(side="right")
            bar = ctk.CTkProgressBar(row, height=8, progress_color=theme.score_color(round(100 * points / most)))
            bar.set(points / most)
            bar.pack(fill="x", pady=(3, 0))
        if attempt.mode == FULL and attempt.format.nonstop and len(attempt.format.groups) > 1:
            self._minimums(box)
        actions = plain(box)
        actions.pack(anchor="w", padx=20, pady=(20, 20))
        button(actions, "Boshqa bo‘limlar", self._page.show_hub, kind="primary", icon="arrow-left", height=44).pack(side="left", padx=4)
        again = "" if attempt.mode == FULL else attempt.mode
        button(actions, "Qayta topshirish", lambda: self._page.start(attempt.variant, again), icon="rotate-ccw", height=44).pack(side="left", padx=4)

    def _minimums(self, box) -> None:
        """A2: yozma va og‘zaki qismning har biridan alohida eng kam ball kerak."""
        attempt = self._attempt
        for group in attempt.format.groups:
            points, most = attempt.certificate(group)
            least, name = most * attempt.format.pass_score // 100, "Yozma qism" if len(group) > 1 else "Og‘zaki qism"
            row = plain(box)
            row.pack(fill="x", padx=24, pady=(12 if len(group) > 1 else 4, 0))
            enough = points >= least
            ctk.CTkLabel(row, text="", image=theme.icon("check" if enough else "x", 18, theme.GOOD if enough else theme.BAD)).pack(side="left", padx=(0, 8))
            WrapLabel(row, f"{name}: {points:g} / {most} ball, kamida {least} kerak", 15).pack(side="left", fill="x", expand=True)

    def _show_advice(self) -> None:
        section = self._attempt.weakest()
        points, most = self._attempt.points(section.id)
        for group, notes in self._notes.items():
            if notes.get("summary"):
                callout(self._body, f"{self._attempt.group_name(group)}: {notes['summary']}").pack(fill="x", padx=6, pady=(10, 0))
        if points < most * 0.9:
            callout(self._body, f"Eng ko‘p ball {section.title} bo‘limida yo‘qoldi. {section.uz} ko‘nikmasini mashq qiling.", "Mashqqa o‘tish",
                    lambda: self.app.open_page(section.page)).pack(fill="x", padx=6, pady=(10, 0))

    def _review(self, section: Section) -> None:
        """Bo‘limdagi xato va baholangan javoblar. To‘g‘ri topilgan test savollari ko‘rsatilmaydi."""
        clear(self._review_box)
        self._read = None
        shown = 0
        for part in self._attempt.variant.of(section.id):
            if self._attempt.is_letter(part):
                self._review_letter(part)
                shown += 1
                continue
            for number, unit in enumerate(part.units, 1):
                if unit.task or self._attempt.marks[unit.key].points < unit.most:
                    self._review_unit(part, number, unit)
                    shown += 1
        if not shown:
            callout(self._review_box, "Bu bo‘limda xato yo‘q. Ajoyib natija!").pack(fill="x", padx=6)

    def _review_unit(self, part: Part, number: int, unit: Unit) -> None:
        mark, given = self._attempt.marks[unit.key], self._attempt.answers.get(unit.key, "").strip()
        box = card(self._review_box)
        box.pack(fill="x", padx=6, pady=5)
        self._review_head(box, f"Teil {part.number}, {number}-topshiriq", mark.points, unit.most)
        if unit.task:
            speaking_card(box, self.app, unit)
            self._answer_line(box, "Sizning javobingiz", given or "—", theme.TEXT)
            self._answer_line(box, "Namuna", mark.better or unit.task.model, theme.GOOD)
        else:
            passage = next((one for one in part.passages if unit in one.units), None)
            if passage and passage is not self._read:  # uzun matn bir marta, shu matndagi birinchi xato ustida chiqadi
                self._read = passage
                self._show_passage(box, passage)
            WrapLabel(box, unit.title, 16, bold=True).pack(fill="x", padx=22, pady=(6, 0))
            names = self._attempt.teil(part).names
            for title, answer, color in (("Sizning javobingiz", given, theme.BAD), ("To‘g‘ri javob", unit.item.answers[0], theme.GOOD)):
                self._answer_line(box, title, names.get(answer) or part.named(answer) or "—", color)
        if mark.comment:
            WrapLabel(box, mark.comment, 14, theme.MUTED).pack(fill="x", padx=22, pady=(6, 0))
        plain(box, height=14).pack()

    def _show_passage(self, box, passage: Passage) -> None:
        if passage.text:
            reading(box, passage.text)
        if passage.say:
            for line in passage.say:
                WrapLabel(box, f"{line['speaker']}: {line['text']}", 14, theme.MUTED).pack(fill="x", padx=22, pady=1)
            button(box, "Tinglash", lambda: self.app.speak(tts_stt.dialogue_phrases(list(passage.say), 1.0)), kind="ghost", icon="volume-2",
                   height=34).pack(anchor="w", padx=14)

    def _review_letter(self, part: Part) -> None:
        box = card(self._review_box)
        box.pack(fill="x", padx=6, pady=5)
        marks = [(unit, self._attempt.marks[unit.key]) for unit in part.units]
        self._review_head(box, f"Teil {part.number}, yozma ish", sum(mark.points for _unit, mark in marks), sum(unit.most for unit in part.units))
        reading(box, part.text)
        for point in part.points:
            WrapLabel(box, f"•  {point}", 14, theme.MUTED).pack(fill="x", padx=24, pady=1)
        for unit, mark in marks:
            self._answer_line(box, f"{unit.title}  ({mark.points:g} / {unit.most:g} ball)", mark.comment, theme.TEXT)
        self._answer_line(box, "Sizning matningiz", self._attempt.answers.get(part.key, "").strip() or "—", theme.TEXT)
        corrected = self._notes.get(part.key, {}).get("corrected", "")
        if corrected:
            self._answer_line(box, "Tuzatilgan varianti", corrected, theme.GOOD)
        self._answer_line(box, "Namuna", part.model, theme.GOOD)
        plain(box, height=14).pack()

    @staticmethod
    def _review_head(box, title: str, points: float, most: float) -> None:
        row = plain(box)
        row.pack(fill="x", padx=22, pady=(14, 4))
        label(row, title, 14, theme.MUTED).pack(side="left")
        label(row, f"{points:g} / {most:g} ball", 14, theme.GOOD if points == most else theme.WARN if points else theme.BAD, bold=True).pack(side="right")

    @staticmethod
    def _answer_line(box, name: str, text: str, color: str) -> None:
        label(box, name, 13, theme.MUTED).pack(anchor="w", padx=22, pady=(8, 0))
        if text:
            WrapLabel(box, text, 15, color).pack(fill="x", padx=22)
