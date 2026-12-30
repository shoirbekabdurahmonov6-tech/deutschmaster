"""“Kamchiliklarim”: qaysi mavzu va ko‘nikmada ko‘p xato bo‘layotgani, nimani takrorlash kerakligi va shu xatolardan tuzilgan mashq.

Hisobi core/weakness.py da. Har 10 darsdan keyingi xulosa shu sahifa ochilganda tarixga yoziladi.
"""
from __future__ import annotations

from datetime import date

import customtkinter as ctk

from core import content, course, dates, exercises, srs, weakness
from core.weakness import Report, Skill, Topic
from ui import theme
from ui.exercise_view import Results, result_card, score_of
from ui.stage_view import StageView
from ui.widgets import LevelTabs, StackPage, View, WrapLabel, button, callout, card, clear, header, label, plain, scroll, scroll_to

SHOWN = 6  # birdaniga ko‘rinadigan mavzular


class WeaknessPage(StackPage):
    def on_show(self) -> None:
        if not (isinstance(self._shown, PracticeView) and self._shown.running):
            self.show_report()

    def on_context(self, level: str = "") -> None:
        self.show_report(level)

    def show_report(self, level: str = "") -> None:
        self.open_view(ReportView, lambda: ReportView(self)).show(level or self.db.level)

    def practise(self, one: Report) -> None:
        self.open_view(PracticeView, lambda: PracticeView(self, self.show_report)).start(one)


class ReportView(View):
    def __init__(self, page: WeaknessPage) -> None:
        super().__init__(page)
        side = header(self, "Kamchiliklarim", "Ilova xatolaringizni o‘zi yig‘adi va nimani takrorlash kerakligini aytadi.")
        self._levels = LevelTabs(side, self.db.level, self.show)
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))

    def show(self, level: str) -> None:
        self._level = level
        known = content.levels_up_to(self.db.level)
        self._levels.offer(known)
        self._levels.set(level)
        self._levels.pack() if len(known) > 1 else self._levels.pack_forget()
        clear(self._body)
        scroll_to(self._body, 0)
        one = weakness.report(self.db, level)
        count = weakness.due(self.db, level)
        change = weakness.save(self.db, one) if count else None
        if change:
            self.app.refresh_today()
        self._summary(one, change)
        self._skills(one)
        self._topics(one, SHOWN)
        self._history()

    # --- xulosa -------------------------------------------------------------------------------
    def _summary(self, one: Report, change: dict | None) -> None:
        box = card(self._body)
        box.pack(fill="x", padx=6)
        title = f"{one.lessons} ta dars bo‘yicha xulosa" if one.lessons else "Hali xulosa uchun ma’lumot kam"
        label(box, title, 20, bold=True).pack(anchor="w", padx=22, pady=(18, 0))
        text = one.text
        if change and change["before"]:
            text += f" Oldingi xulosadagi {change['before']} ta zaif mavzudan {change['closed']} tasi yopildi."
        WrapLabel(box, text, 16).pack(fill="x", padx=22, pady=(4, 0))
        row = plain(box)
        row.pack(fill="x", padx=18, pady=(12, 18))
        if one.topics:
            button(row, "Xatolarim ustida ishlash", lambda: self._page.practise(one), kind="primary", icon="target", height=46).pack(side="left", padx=4)
        else:
            following = self.app.next_action()
            button(row, following[0], following[2], kind="primary", icon=following[1], height=46).pack(side="left", padx=4)
        left = weakness.EVERY - one.lessons % weakness.EVERY
        WrapLabel(row, f"Keyingi xulosa yana {left} ta darsdan keyin chiqadi." if one.lessons < len(course.lessons(one.level)) else "", 13, theme.MUTED).pack(
            side="left", fill="x", expand=True, padx=8)

    # --- ko‘nikmalar -----------------------------------------------------------------------------
    def _skills(self, one: Report) -> None:
        self._section("Ko‘nikmalar")
        box = card(self._body)
        box.pack(fill="x", padx=6)
        for index, skill in enumerate(one.skills):
            self._skill(box, skill).pack(fill="x", padx=18, pady=(14 if index == 0 else 4, 14 if index == len(one.skills) - 1 else 4))

    def _skill(self, parent, skill: Skill) -> ctk.CTkFrame:
        row = plain(parent)
        button(row, "Mashq", lambda: self.app.open_page(skill.page), kind="ghost", height=34, width=76).pack(side="right")
        color = theme.MUTED if skill.score is None else theme.score_color(skill.score)
        label(row, "—" if skill.score is None else f"{skill.score} %", 16, color, bold=True, width=62).pack(side="right", padx=(8, 0))
        label(row, skill.title, 15, bold=True, width=104).pack(side="left")
        middle = plain(row)
        middle.pack(side="left", fill="x", expand=True, padx=(4, 8))
        bar = ctk.CTkProgressBar(middle, height=8, progress_color=theme.RAISED if skill.score is None else color)
        bar.set((skill.score or 0) / 100)
        bar.pack(fill="x", pady=(6, 0))
        label(middle, skill.note or "Hali ma’lumot yo‘q", 12, theme.MUTED).pack(anchor="w")
        return row

    # --- mavzular ---------------------------------------------------------------------------------
    def _topics(self, one: Report, count: int) -> None:
        self._section(f"Xato ko‘p bo‘lgan mavzular: {len(one.weak)} ta" if one.weak else "Mavzular")
        self._list = plain(self._body)
        self._list.pack(fill="x")
        self._fill_topics(one, count)

    def _fill_topics(self, one: Report, count: int) -> None:
        clear(self._list)
        if not one.topics:
            callout(self._list, "Hozircha tuzatilmagan xato yo‘q.").pack(fill="x", padx=6)
        for topic in one.topics[:count]:
            self._topic(self._list, topic).pack(fill="x", padx=6, pady=(0, 8))
        if len(one.topics) > count:
            button(self._list, f"Yana {len(one.topics) - count} ta mavzu", lambda: self._fill_topics(one, len(one.topics)), kind="ghost", height=38).pack(padx=6)

    def _topic(self, parent, topic: Topic) -> ctk.CTkFrame:
        box = card(parent)
        head = plain(box)
        head.pack(fill="x", padx=20, pady=(14, 0))
        color, text = (theme.BAD, "Zaif") if topic.weak else (theme.WARN, "E’tibor bering")
        label(head, text, 13, color, bold=True).pack(side="right", padx=(10, 0))
        WrapLabel(head, f"{topic.lesson}-dars. {topic.title}", 17, bold=True).pack(side="left", fill="x", expand=True)
        WrapLabel(box, topic.note, 14, theme.MUTED).pack(fill="x", padx=20)
        if topic.samples:
            label(box, "Shu savollarda adashgansiz, to‘g‘risi:", 13, theme.FAINT).pack(anchor="w", padx=20, pady=(8, 0))
        for item in topic.samples:
            line = plain(box)
            line.pack(fill="x", padx=20, pady=(2, 0))
            ctk.CTkLabel(line, text="", height=22, image=theme.icon("check", 16, theme.GOOD)).pack(side="left", anchor="n", padx=(0, 8))
            WrapLabel(line, _right(item), 15).pack(side="left", fill="x", expand=True)
        if topic.words:
            WrapLabel(box, "So‘zlar: " + ", ".join(srs.full_form(word) for word in topic.words[:6]), 14).pack(fill="x", padx=20, pady=(6, 0))
        row = plain(box)
        row.pack(anchor="w", padx=16, pady=(10, 14))
        button(row, "Takrorlash", lambda: self.app.open_page(topic.page, **topic.context), kind="primary" if topic.weak else "secondary", icon="repeat-2",
               height=40).pack(side="left", padx=4)
        button(row, "Qoidani o‘qish", lambda: self.app.open_page("course", lesson=topic.lesson, step="grammar", level=topic.level), icon="book-open",
               height=40).pack(side="left", padx=4)
        return box

    # --- oldingi xulosalar --------------------------------------------------------------------------
    def _history(self) -> None:
        past = weakness.summaries(self.db, self._level)
        if not past:
            return
        self._section("Oldingi xulosalar")
        box = card(self._body)
        box.pack(fill="x", padx=6)
        for index, row in enumerate(past):
            line = plain(box)
            line.pack(fill="x", padx=20, pady=(12 if index == 0 else 2, 12 if index == len(past) - 1 else 2))
            count = len(row["payload"]["weak"])
            label(line, row["title"], 14, bold=True).pack(side="left")
            label(line, f"{dates.uz_date(date.fromisoformat(row['created_at'][:10]))}, {f'{count} ta zaif mavzu' if count else 'zaif mavzu yo‘q'}", 14, theme.MUTED).pack(side="right")

    def _section(self, title: str) -> None:
        label(self._body, title, 15, bold=True).pack(anchor="w", padx=10, pady=(20, 6))


class PracticeView(StageView):
    """Zaif mavzulardan 12 ta savol: avval xato qilinganlari."""

    def start(self, one: Report) -> None:
        self._report = one
        names = ", ".join(topic.title for topic in (one.weak or one.topics)[:3])
        self._show_head("Xatolar ustida ishlash", names)
        items = weakness.practice(self.db, one)
        self.running = bool(items)
        self._ask(items, one.level, self._done)

    def _done(self, results: Results) -> None:
        self.running, score = False, score_of(results)
        self.db.add_attempt("review", self._report.level, "Xatolar ustida ishlash", score, {"items": [item.key for item, _ok in results]})
        self.app.refresh_today()
        note = ("Shu mavzular ro‘yxatdan asta chiqib boradi: har savol ikki marta to‘g‘ri topilsa, u o‘zlashtirilgan hisoblanadi." if score >= exercises.PASS_SCORE else
                "Avval qoidasini qayta o‘qib chiqing, keyin mashq osonroq ketadi.")
        result_card(self._page_body(), f"{len(results)} ta savoldan {sum(ok for _item, ok in results)} tasi to‘g‘ri", note, score, results,
                    [("Kamchiliklarim", "target", self._page.show_report), ("Yana bir marta", "rotate-ccw", lambda: self.start(weakness.report(self.db, self._report.level)))])


def _right(item) -> str:
    """Xato qilingan savolning to‘g‘ri ko‘rinishi: to‘liq gap yoki “savol: javob”."""
    return exercises.spoken(item) or f"{srs.clean(item.prompt)}: {item.answers[0]}"
