"""Kurs sahifasi: yo‘l xaritasi. Bitta dars lesson_view.py da, takrorlar repeat_view.py da, oraliq imtihon checkpoint_view.py da.

Darslar mazmuni data_seed/course/ da, tartib va ochilish qoidasi core/progress.py da.
"""
from __future__ import annotations

import customtkinter as ctk

from core import checkpoint, course, dates, progress, repeat
from core.checkpoint import Checkpoint
from core.course import Lesson
from core.progress import Progress
from ui import theme
from ui.checkpoint_view import CheckpointView
from ui.lesson_view import LessonView, whats_next
from ui.repeat_view import ReviewView, TopicView
from ui.stage_view import StageView
from ui.widgets import LevelTabs, StackPage, Tile, View, WrapLabel, button, callout, card, clear, header, label, plain, scroll

STAGES = {
    "A1.1": "Birinchi qadamlar", "A1.2": "Kundalik hayot", "A1.3": "Erkin suhbat sari",
    "A2.1": "Hikoya va sabablar", "A2.2": "Taqqoslash va tasvirlash", "A2.3": "Rejalar va muloyim nutq",
    "B1.1": "Hikoya qilish", "B1.2": "Shart va jarayonlar", "B1.3": "Fikr bildirish va rasmiy xat",
    "B2.1": "Taxmin va birovning gapi", "B2.2": "Yozma va rasmiy uslub", "B2.3": "Ravon nutq va insho",
}


class CoursePage(StackPage):
    """Tanlangan darajaning yo‘l xaritasi (PathView), bitta dars (LessonView), takrorlar va oraliq imtihon shu sahifada almashadi."""

    def on_show(self) -> None:
        """Boshlangan ish joyida turadi. Daraja boshqa sahifada almashtirilgan bo‘lsa, ochiq dars o‘rniga yangi darajaning yo‘li chiqadi."""
        if isinstance(self._shown, LessonView) and self._shown.lesson.level == self.db.level:
            self._shown.refresh_steps()
        elif not (isinstance(self._shown, StageView) and self._shown.running):
            self.show_path()

    def on_context(self, lesson: int = 0, step: str = "", review: bool = False, topic: int = 0, checkpoint: int = 0, level: str = "") -> None:
        """topic va checkpoint boshqa darajaniki bo‘lishi ham mumkin, joriy daraja almashmaydi. Yakka level butun ilovani shu darajaga o‘tkazadi."""
        if topic:
            self.show_topic(course.lesson(level, topic))
        elif checkpoint:
            self.show_checkpoint(level, checkpoint)
        elif review:
            self.show_review()
        elif lesson:
            self.show_lesson(lesson, step, level)
        else:
            if level:
                self.app.set_level(level)
            self.show_path()

    def show_path(self) -> None:
        level = self.db.level
        self.open_view(level, lambda: PathView(self, level)).refresh()

    def choose_level(self, level: str) -> None:
        self.app.set_level(level)
        self.show_path()

    def show_lesson(self, number: int, step: str = "", level: str = "") -> None:
        self.open_view(LessonView, lambda: LessonView(self)).open(course.lesson(level or self.db.level, number), step)

    def show_review(self) -> None:
        self.open_view(ReviewView, lambda: ReviewView(self, self.show_path)).start()

    def show_topic(self, lesson: Lesson) -> None:
        self.open_view(TopicView, lambda: TopicView(self, self.show_path)).start(lesson)

    def show_checkpoint(self, level: str, number: int) -> None:
        self.open_view(CheckpointView, lambda: CheckpointView(self, self.show_path)).start(checkpoint.of_number(level, number))


class PathView(View):
    """Bitta darajaning yo‘l xaritasi: o‘tilgan darsda keyingi takror sanasi, navbatdagisi ajralib, keyingilari qulf bilan ko‘rinadi."""

    def __init__(self, page: CoursePage, level: str) -> None:
        super().__init__(page)
        self._level = level
        lessons, exams = course.lessons(level), checkpoint.of_level(level)
        note = f"{len(lessons)} ta dars" + (f" va {len(exams)} ta oraliq imtihon" if exams else "")
        side = header(self, f"{level} yo‘l xaritasi", f"{note}. O‘tilgan dars qachon qaytishini ilovaning o‘zi hisoblaydi.")
        self._levels = LevelTabs(side, level, self._choose)
        self._levels.pack()
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        self._top = plain(self._body)
        self._top.pack(fill="x")
        self._tiles: dict[int, Tile] = {}
        self._exams: dict[int, Tile] = {}  # {oxirgi dars raqami: oraliq imtihon}
        self._counts: dict[str, ctk.CTkLabel] = {}
        self._build_tiles({one.number for one in exams})

    def _build_tiles(self, exams: set[int]) -> None:
        stages: dict[str, list[Lesson]] = {}
        for lesson in course.lessons(self._level):
            stages.setdefault(lesson.stage, []).append(lesson)
        for stage, lessons in stages.items():
            head = plain(self._body)
            head.pack(fill="x", padx=8, pady=(22, 6))
            label(head, f"{stage}  {STAGES.get(stage, '')}", 17, bold=True).pack(side="left")
            self._counts[stage] = label(head, "", 13, theme.MUTED)
            self._counts[stage].pack(side="right")
            grid = plain(self._body)
            grid.pack(fill="x")
            grid.grid_columnconfigure((0, 1), weight=1, uniform="lessons")
            place = 0  # kataklar chapdan o‘ngga, oraliq imtihon butun qatorni egallaydi
            for lesson in lessons:
                self._tiles[lesson.number] = Tile(grid, lambda number=lesson.number: self._open(number))
                self._tiles[lesson.number].grid(row=place // 2, column=place % 2, sticky="ew", padx=6, pady=5)
                place += 1
                if lesson.number in exams:
                    place += place % 2
                    self._exams[lesson.number] = Tile(grid, lambda number=lesson.number: self._open_exam(number), height=58)
                    self._exams[lesson.number].grid(row=place // 2, column=0, columnspan=2, sticky="ew", padx=6, pady=5)
                    place += 2

    def _choose(self, level: str) -> None:
        self._levels.set(self._level)  # har darajaning o‘z ko‘rinishi bor, bu tanlagich keyingi ochilishda ham o‘z darajasini ko‘rsatsin
        self._page.choose_level(level)

    def refresh(self) -> None:
        state = Progress(self.db, self._level)
        self._show_top(state)
        for stage, note in self._counts.items():
            lessons = [lesson for lesson in state.lessons if lesson.stage == stage]
            note.configure(text=f"{sum(state.finished(lesson) for lesson in lessons)} / {len(lessons)} dars")
        repeats = {(one.kind, one.lesson): one for one in repeat.schedule(self.db) if one.level == self._level and one.kind != repeat.TALK}
        for lesson in state.lessons:
            self._show_tile(state, lesson, repeats)
        for one in state.checkpoints:
            self._show_exam(state, one)

    def _show_tile(self, state: Progress, lesson: Lesson, repeats: dict) -> None:
        is_open = state.is_open(lesson)
        finished, current = state.finished(lesson), lesson is state.current and is_open and not state.complete
        icon_name, color = ("circle-check", theme.GOOD) if finished else ("play", theme.ACCENT) if current else ("lock", theme.FAINT)
        note = _repeat_note(repeats.get((repeat.TOPIC, lesson.number)), repeats.get((repeat.WORDS, lesson.number))) if finished else ""
        self._tiles[lesson.number].show(f"{lesson.number}. {lesson.title}", note or lesson.title_de, icon_name, color, state.stars(lesson), current=current,
                                        locked=not is_open)

    def _show_exam(self, state: Progress, one: Checkpoint) -> None:
        passed, ready = state.passed(one), state.is_ready(one)
        note = (f"O‘tilgan, eng yaxshi natija {state.score(one)} %" if passed else "Topshirish vaqti keldi" if ready else f"{one.number}-darsdan keyin ochiladi")
        self._exams[one.number].show(one.title, note, "circle-check" if passed else "list-checks", theme.GOOD if passed else theme.ACCENT if ready else theme.FAINT,
                                     current=ready and not passed, locked=not ready and not passed)

    def _show_top(self, state: Progress) -> None:
        clear(self._top)
        weak, due = len(progress.weak_items(self.db)), repeat.due(self.db, repeat.TOPIC)
        if due:
            first, more = due[0], f" va yana {len(due) - 1} ta mavzuni" if len(due) > 1 else " mavzusini"
            callout(self._top, f"“{first.lesson}-dars. {first.title}”{more} takrorlash vaqti keldi.", "Takrorlash",
                    lambda: self._page.show_topic(course.lesson(first.level, first.lesson))).pack(fill="x", padx=6, pady=(0, 12))
        elif weak:
            callout(self._top, f"Oldin xato qilgan {weak} ta savolni takrorlash vaqti keldi.", "Takrorlash", self._page.show_review).pack(
                fill="x", padx=6, pady=(0, 12))
        lesson = state.current
        if lesson is None:
            callout(self._top, "Kurs fayllari topilmadi. Dasturni qayta yuklab oling.", kind="bad").pack(fill="x", padx=6)
            return
        box = card(self._top)
        box.pack(fill="x", padx=6)
        if state.complete:
            self._level_done(box)
        elif state.checkpoint and not state.is_open(lesson) or state.checkpoint and state.finished(lesson):
            one = state.checkpoint
            self._next_card(box, one.title, f"{len(one.lessons)} ta mavzuni o‘tdingiz. {state.promise(one)}".strip(), "Topshirish",
                            lambda: self._page.show_checkpoint(one.level, one.number))
        else:
            texts = self._next_card(box, f"{lesson.number}-dars. {lesson.title}", f"Keyingi qadam: {state.next_step(lesson).title}", "Davom etish",
                                    lambda: self._page.show_lesson(lesson.number))
            line = ctk.CTkProgressBar(texts, height=8)
            line.set(state.share(lesson))
            line.pack(fill="x", pady=(8, 0))

    def _level_done(self, box) -> None:
        title, note, actions = whats_next(self._page, self._level)
        label(box, title, 20, bold=True).pack(anchor="w", padx=22, pady=(18, 0))
        WrapLabel(box, note, 14, theme.MUTED).pack(fill="x", padx=22)
        row = plain(box)
        row.pack(anchor="w", padx=18, pady=(12, 20))
        for index, (text, icon_name, command) in enumerate(actions):
            button(row, text, command, kind="secondary" if index else "primary", icon=icon_name, height=46).pack(side="left", padx=4)

    @staticmethod
    def _next_card(box, title: str, note: str, action: str, command) -> ctk.CTkFrame:
        button(box, action, command, kind="primary", icon="arrow-right", height=48, width=170).pack(side="right", padx=22, pady=22)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, padx=22, pady=18)
        WrapLabel(texts, title, 20, bold=True).pack(fill="x")
        WrapLabel(texts, note, 14, theme.MUTED).pack(fill="x")
        return texts

    def _open(self, number: int) -> None:
        state = Progress(self.db, self._level)
        lesson = course.lesson(self._level, number)
        if state.is_open(lesson):
            self._page.show_lesson(number)
            return
        one = state.checkpoint_after(course.lesson(self._level, number - 1))
        waiting = one and state.is_ready(one)
        self.app.toast(f"Avval “{one.title}”dan o‘ting." if waiting else "Avval oldingi darslarni o‘ting: har dars sinovdan keyin navbatdagisini ochadi.")

    def _open_exam(self, number: int) -> None:
        state = Progress(self.db, self._level)
        one = checkpoint.of_number(self._level, number)
        if state.is_ready(one) or state.passed(one):
            self._page.show_checkpoint(self._level, number)
        else:
            self.app.toast(f"Bu imtihon {one.first}–{one.number}-darslar o‘tilgandan keyin ochiladi.")


def _repeat_note(topic: repeat.Repeat | None, words: repeat.Repeat | None) -> str:
    """O‘tilgan darsning yozuvi: “Mavzu ertaga, lug‘at 29-dekabr” yoki ikkalasi bir kunda bo‘lsa, “Takror: ertaga”."""
    days = {name: dates.uz_due(one.due) for name, one in (("mavzu", topic), ("lug‘at", words)) if one and one.due}
    if len(days) == 2 and len(set(days.values())) == 1:
        return f"Takror: {days['mavzu']}"
    return ", ".join(f"{name} {day}" for name, day in days.items()).capitalize() if days else "To‘liq mustahkamlangan" if topic and words else ""
