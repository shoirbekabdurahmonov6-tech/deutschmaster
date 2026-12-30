"""Email va Esse sahifalarining umumiy asosi: “Qanday yoziladi” darslari va yozish (topshiriq, qolip, muharrir, taymer, 100 ballik natija).

Yangi yozma mashq (masalan, shikoyat xati) qo‘shish uchun WritingPage dan meros oling: namuna email_arena.py da. Darsning o‘zi ui/writing_guide_view.py da.
"""
from __future__ import annotations

import customtkinter as ctk

from core import content, writing_guide
from core.writing_guide import Guide
from ui import theme
from ui.widgets import (Busy, ExamTimer, LevelTabs, StackPage, UmlautBar, View, WordCounter, WrapLabel, button, callout, card, clear, field_label,
                        header, label, menu, plain, scroll, scroll_to, set_text, text_value)
from ui.writing_guide_view import GuideList, GuideView

MIN_WORDS = 10


class WritingPage(StackPage):
    """Email va Esse sahifasi: “Qanday yoziladi” darslari va yozish mashqi."""
    kind = ""
    title = ""
    subtitle = ""
    groups: dict[str, str] = {}
    phrases_title = "Redemittel (foydali iboralar)"
    checks_title = ""

    def limits(self, level: str) -> tuple[int, int]:
        """(so‘z soni, daqiqa)"""
        raise NotImplementedError

    def on_show(self) -> None:
        """Boshlangan ish joyida turadi."""
        if isinstance(self._shown, GuideView):
            self._shown.refresh_steps()
        else:
            self.show_home()

    def on_context(self, tab: str = "", guide: int = 0, level: str = "") -> None:
        if guide:
            self.show_guide(writing_guide.guide(level or self.db.level, self.kind, guide))
        else:
            self.show_home(tab)

    def show_home(self, tab: str = "") -> HomeView:
        home = self.open_view(HomeView, lambda: HomeView(self))
        home.show(tab)
        return home

    def show_guide(self, one: Guide, step: str = "") -> None:
        self.open_view(GuideView, lambda: GuideView(self, self.show_home)).open(one, step)

    def write(self, one: Guide) -> None:
        """Dars oxirida: shu darsga mos topshiriq yozish varag‘ida ochiladi."""
        self.show_home("write").sheets["write"].start(writing_guide.writing_task(self.db, one))


TABS = {"learn": "Qanday yoziladi", "write": "Yozish"}


class HomeView(View):
    """Ikki varaq: darslar va yozish. Daraja ikkalasiga umumiy."""

    def __init__(self, page: WritingPage) -> None:
        super().__init__(page)
        side = header(self, page.title, page.subtitle)
        self._level = LevelTabs(side, self.db.level, lambda _level: self._level_changed())
        self._level.pack(side="left", padx=(0, 12))
        self._tabs = ctk.CTkSegmentedButton(side, values=list(TABS.values()), height=36, font=theme.font(14), fg_color=theme.CARD, unselected_color=theme.CARD,
                                            command=lambda name: self.show(next(tab for tab, title in TABS.items() if title == name)))
        self._tabs.pack(side="left")
        self.sheets: dict[str, View] = {}
        self._active = ""

    @property
    def level(self) -> str:
        return self._level.get()

    def show(self, tab: str = "") -> None:
        """tab berilmasa, ochiq varaq qoladi. Birinchi safar: o‘tilmagan dars bo‘lsa, darslar, bo‘lmasa, yozish."""
        if self._level.follow(self.db.level):
            self._level_changed()
        tab = tab or self._active or ("learn" if writing_guide.suggestion(self.db, self.level, self._page.kind) else "write")
        if tab != self._active and self._active:
            self.sheets[self._active].pack_forget()
        if tab not in self.sheets:
            self.sheets[tab] = GuideList(self._page, self) if tab == "learn" else WritingArena(self._page, self)
        self._active = tab
        self._tabs.set(TABS[tab])
        if tab == "learn":
            self.sheets[tab].show(self.level)
        self.sheets[tab].pack(fill="both", expand=True)

    def _level_changed(self) -> None:
        if "learn" in self.sheets:
            self.sheets["learn"].show(self.level)
        if "write" in self.sheets:
            self.sheets["write"].ready_task()


class WritingArena(View):
    """Yozish varag‘i: chapda topshiriq, qolip va iboralar, o‘ngda muharrir yoki natija."""

    def __init__(self, page: WritingPage, home: HomeView) -> None:
        super().__init__(page, home)
        self.kind, self._home = page.kind, home
        bar = plain(self)
        bar.pack(fill="x", padx=28, pady=(0, 12))
        self._group = menu(bar, list(page.groups.values()), command=lambda _value: self.ready_task(), width=250)
        self._group.pack(side="left")
        self._ai_button = button(bar, "AI yangi topshiriq", self._ai_task, icon="sparkles")
        self._ai_button.pack(side="right")

        body = plain(self)
        body.pack(fill="both", expand=True, padx=28, pady=(0, 20))
        body.grid_columnconfigure(0, weight=4, uniform="writing")
        body.grid_columnconfigure(1, weight=6, uniform="writing")
        body.grid_rowconfigure(0, weight=1)
        self._left = scroll(body)
        self._left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self._right = plain(body)
        self._right.grid(row=0, column=1, sticky="nsew")
        self._build_editor()
        self._result = scroll(self._right)
        self._task: dict = {}
        self._result_shown = False
        self.ready_task()

    def _build_editor(self) -> None:
        self._editor = card(self._right)
        self._editor.pack(fill="both", expand=True)
        top = plain(self._editor)
        top.pack(fill="x", padx=14, pady=(12, 8))
        self._timer = ExamTimer(top, 1, self._time_over)
        self._timer.pack(side="left")
        self._text = ctk.CTkTextbox(self._editor, font=theme.font(16), wrap="word", undo=True, spacing3=4)
        self._counter = WordCounter(top, self._text, 1)
        self._counter.pack(side="right")
        bottom = plain(self._editor)
        bottom.pack(side="bottom", fill="x", padx=14, pady=(8, 14))
        button(bottom, "Tekshirish", self._grade, kind="primary", icon="check", height=42).pack(side="right")
        UmlautBar(bottom, self._text).pack(side="left")
        self._text.pack(fill="both", expand=True, padx=14)
        self._text.bind("<KeyRelease>", lambda _event: self._timer.start_once() if self._counter.count else None, add="+")

    # --- topshiriq -------------------------------------------------------------------
    def _group_id(self) -> str:
        return next(code for code, name in self._page.groups.items() if name == self._group.get())

    def ready_task(self) -> None:
        self.start(content.ready_task(self.kind, self._home.level, self._group_id(), self.db.seen_task_ids(self.kind)))

    def start(self, task: dict | None) -> None:
        if task:
            self._show_task(task)

    def _limits(self) -> tuple[int, int]:
        words, minutes = self._page.limits(self._task["level"])
        return self._task.get("words", words), minutes  # dars oxiridagi topshiriqning hajmi shu darsniki

    def _ai_task(self) -> None:
        level, group = self._home.level, self._group_id()
        avoid = [row["title"] for row in self.db.attempts(self.kind, 8)] + [self._task.get("title", "")]
        self._ai_button.configure(state="disabled", text="Tayyorlanmoqda…")

        def restore() -> None:
            self._ai_button.configure(state="normal", text="AI yangi topshiriq")

        self.app.tasks.run(lambda: self.app.engine.make_writing_task(self.kind, level, group, avoid),
                           lambda task: (restore(), self._show_task(task)), lambda error: (restore(), self.app.show_error(error)))

    def _show_task(self, task: dict) -> None:
        self._task = task
        words, minutes = self._limits()
        self._show_editor()
        set_text(self._text, "")
        self._counter.set_target(words)
        self._timer.reset(minutes)
        clear(self._left)
        box = card(self._left)
        box.pack(fill="x", padx=(0, 6))
        label(box, task["title"], 18, bold=True, wraplength=330).pack(anchor="w", padx=18, pady=(16, 6))
        WrapLabel(box, task["situation_de"], 15).pack(fill="x", padx=18)
        WrapLabel(box, task["situation_uz"], 13, theme.MUTED).pack(fill="x", padx=18, pady=(6, 0))
        style = {"formell": "Uslub: rasmiy (Sie)", "informell": "Uslub: do‘stona (du)"}.get(task["register"], "")
        WrapLabel(box, f"Hajmi: taxminan {words} so‘z. {style}", 13, theme.ACCENT).pack(fill="x", padx=18, pady=(10, 16))
        self._pairs("Leitpunkte (tayanch punktlar)", task["points"], numbered=True)
        self._frame(writing_guide.for_task(task, self.kind))
        self._pairs(self._page.phrases_title, task["phrases"], numbered=False)

    def _frame(self, guide: Guide | None) -> None:
        """Shu topshiriqqa mos qolip: bir bosishda matn maydoniga tushadi."""
        if guide is None:
            return
        head = plain(self._left)
        head.pack(fill="x", padx=(4, 6), pady=(16, 2))
        label(head, "Qolip", 14, bold=True).pack(side="left")
        button(head, "Qoidasi", lambda: self._page.show_guide(guide, writing_guide.RULES), kind="ghost", icon="book-open", height=32).pack(side="right")
        box = card(self._left)
        box.pack(fill="x", padx=(0, 6))
        for index, line in enumerate(guide.frame):
            WrapLabel(box, line.de, 14).pack(fill="x", padx=16, pady=(12 if index == 0 else 2, 0))
        button(box, "Matnga qo‘yish", lambda: self._put_outline(guide), icon="plus", height=34).pack(anchor="w", padx=14, pady=(10, 14))

    def _put_outline(self, guide: Guide) -> None:
        if self._result_shown:
            return
        if text_value(self._text):
            self.app.toast("Matn maydoni bo‘sh bo‘lganda qolipni qo‘yish mumkin.")
            return
        self._insert(guide.outline)

    def _pairs(self, title: str, pairs: list[dict], numbered: bool) -> None:
        label(self._left, title, 14, bold=True).pack(anchor="w", padx=4, pady=(16, 6))
        for index, pair in enumerate(pairs, 1):
            row = plain(self._left)
            row.pack(fill="x", padx=(4, 6), pady=3)
            if numbered:
                label(row, f"{index}.", 15, theme.ACCENT, bold=True, width=22).pack(side="left", anchor="n")
            else:
                button(row, "", lambda text=pair["de"]: self._insert(text), kind="ghost", icon="plus", width=30, height=30).pack(
                    side="left", anchor="n", padx=(0, 4))
            texts = plain(row)
            texts.pack(side="left", fill="x", expand=True)
            WrapLabel(texts, pair["de"], 14).pack(fill="x")
            WrapLabel(texts, pair["uz"], 13, theme.MUTED).pack(fill="x")

    def _insert(self, text: str) -> None:
        """Iborani kursor turgan joyga qo‘yadi."""
        if self._result_shown:
            return
        self._text.insert("insert", text + " ")
        self._text.focus_set()
        self._text.event_generate("<KeyRelease>")

    def _time_over(self) -> None:
        self.app.toast("Vaqt tugadi. Matningiz saqlangan, uni hozir tekshirishingiz mumkin.")

    # --- tekshirish ----------------------------------------------------------------------
    def _grade(self) -> None:
        text, count = text_value(self._text), self._counter.count
        if writing_guide.GAP in text:
            self.app.toast("Qolipdagi “…” joylarini o‘z so‘zlaringiz bilan to‘ldiring.", "bad")
            return
        if count < MIN_WORDS:
            self.app.toast(f"Matn juda qisqa. Kamida {MIN_WORDS} ta so‘z yozing.", "bad")
            return
        self._timer.pause()
        task, minutes_used = self._task, self._timer.elapsed() // 60
        words, _ = self._limits()
        self._show_result_area()
        Busy(self._result, "Matn 100 ballik mezon bo‘yicha tekshirilmoqda…").pack()

        def done(grade: dict) -> None:
            self.db.add_attempt(self.kind, task["level"], task["title"], grade["total"],
                                {"task_id": task["id"], "task": task, "text": text, "grade": grade, "minutes": minutes_used})
            guide = writing_guide.guide(task["level"], self.kind, task.get("guide", 0))
            if guide:
                writing_guide.save(self.db, guide, writing_guide.WRITE, grade["total"])
            self.app.refresh_today()
            if task is self._task and self._result_shown:
                self._show_grade(grade, count, words)

        def failed(error: Exception) -> None:
            if task is self._task:
                self._show_editor()
            self.app.show_error(error)

        self.app.tasks.run(lambda: self.app.engine.grade_writing(self.kind, task, text, task["level"], words, count), done, failed)

    def _show_editor(self) -> None:
        self._result_shown = False
        self._result.pack_forget() if hasattr(self, "_result") else None
        self._editor.pack(fill="both", expand=True)

    def _show_result_area(self) -> None:
        self._result_shown = True
        self._editor.pack_forget()
        clear(self._result)
        self._result.pack(fill="both", expand=True)
        scroll_to(self._result, 0)

    def _show_grade(self, grade: dict, count: int, words: int) -> None:
        clear(self._result)
        total = grade["total"]
        color = theme.GOOD if total >= 75 else theme.WARN if total >= 60 else theme.BAD
        box = card(self._result)
        box.pack(fill="x", padx=(0, 6))
        head = plain(box)
        head.pack(fill="x", padx=20, pady=(16, 4))
        label(head, str(total), 44, color, bold=True).pack(side="left")
        label(head, f" / 100 ball\n {count} so‘z, maqsad {words}", 14, theme.MUTED).pack(side="left", padx=4)
        button(head, "Matnga qaytish", self._show_editor, icon="pencil-line").pack(side="right")
        if grade["summary"]:
            WrapLabel(box, grade["summary"], 14).pack(fill="x", padx=20, pady=(2, 10))
        for item in grade["scores"]:
            self._score_row(box, item)
        following = plain(box)
        following.pack(anchor="w", padx=16, pady=(12, 14))
        text, icon_name, command = self.app.next_action()
        button(following, text, command, kind="primary", icon=icon_name, height=40).pack(side="left", padx=4)
        button(following, "Boshqa topshiriq", self.ready_task, icon="rotate-ccw", height=40).pack(side="left", padx=4)

        if grade["checks"]:
            self._section(self._page.checks_title)
            checks = card(self._result)
            checks.pack(fill="x", padx=(0, 6))
            for index, check in enumerate(grade["checks"]):
                mark, tint = ("check", theme.GOOD) if check["ok"] else ("x", theme.BAD)
                row = plain(checks)
                row.pack(fill="x", padx=18, pady=(12 if index == 0 else 3, 12 if index == len(grade["checks"]) - 1 else 3))
                ctk.CTkLabel(row, text="", image=theme.icon(mark, 18, tint)).pack(side="left", anchor="n", padx=(0, 10))
                WrapLabel(row, f"{check['label']}: {check['comment']}", 14).pack(side="left", fill="x", expand=True)

        self._section(f"Qatorma-qator tuzatish: {len(grade['corrections'])} ta" if grade["corrections"] else "Qatorma-qator tuzatish")
        if not grade["corrections"]:
            callout(self._result, "Matnda xato topilmadi. Ajoyib natija!").pack(fill="x", padx=(0, 6))
        for fix in grade["corrections"]:
            self._correction(fix)

        self._section("Namunaviy matn")
        sample = card(self._result)
        sample.pack(fill="x", padx=(0, 6), pady=(0, 10))
        WrapLabel(sample, grade["model_text"], 15).pack(fill="x", padx=18, pady=(16, 6))
        actions = plain(sample)
        actions.pack(anchor="w", padx=12, pady=(0, 12))
        button(actions, "Tinglash", lambda: self.app.speak_german(grade["model_text"]), icon="volume-2", height=34).pack(side="left", padx=4)
        button(actions, "To‘xtatish", self.app.player.stop, kind="ghost", icon="square", height=34).pack(side="left", padx=4)

    def _section(self, title: str) -> None:
        label(self._result, title, 15, bold=True).pack(anchor="w", padx=4, pady=(18, 6))

    def _score_row(self, parent, item: dict) -> None:
        share = item["score"] / item["max"]
        row = plain(parent)
        row.pack(fill="x", padx=20, pady=(8, 0))
        line = plain(row)
        line.pack(fill="x")
        label(line, item["title"], 14, bold=True).pack(side="left")
        label(line, f"{item['score']} / {item['max']}", 14, theme.MUTED).pack(side="right")
        bar = ctk.CTkProgressBar(row, height=6, progress_color=theme.GOOD if share >= 0.75 else theme.WARN if share >= 0.5 else theme.BAD)
        bar.set(share)
        bar.pack(fill="x", pady=(2, 4))
        if item["comment"]:
            WrapLabel(row, item["comment"], 13, theme.MUTED).pack(fill="x")

    def _correction(self, fix: dict) -> None:
        box = card(self._result)
        box.pack(fill="x", padx=(0, 6), pady=(0, 8))
        field_label(box, fix["type"]).pack(anchor="w", padx=18, pady=(12, 0))
        for text, icon_name, color, tone in ((fix["original"], "x", theme.BAD, theme.MUTED), (fix["corrected"], "check", theme.GOOD, theme.TEXT)):
            row = plain(box)
            row.pack(fill="x", padx=18, pady=1)
            ctk.CTkLabel(row, text="", image=theme.icon(icon_name, 16, color)).pack(side="left", anchor="n", padx=(0, 8), pady=2)
            WrapLabel(row, text, 15, tone).pack(side="left", fill="x", expand=True)
        WrapLabel(box, fix["why"], 13, theme.WARN).pack(fill="x", padx=18, pady=(4, 12))
