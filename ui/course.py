"""Kurs: yo‘l xaritasi va dars bosqichlari. Takrorlar repeat_view.py da, oraliq imtihon checkpoint_view.py da.

Darslar mazmuni data_seed/course/ da, tartib va ochilish qoidasi core/progress.py da.
Yangi bosqich qo‘shish: progress.steps() ga qator, shu fayldagi LessonView ga _step_<id> metodi.
"""
from __future__ import annotations

import webbrowser

import customtkinter as ctk

from core import checkpoint, cloze, content, course, dates, exam, exercises, own_words, progress, repeat, video_info, videos
from core.checkpoint import Checkpoint
from core.course import Lesson
from core.own_words import Spot
from core.progress import CLOZE, TEST, VIDEO, Progress
from ui import theme
from ui.checkpoint_view import CheckpointView
from ui.cloze_view import Actions, ClozeView
from ui.dialog_view import DialogView
from ui.exercise_view import ExerciseView, Results, result_card, score_of
from ui.own_words_view import WordAdder
from ui.repeat_view import ReviewView, TopicView
from ui.richtext import RichText
from ui.stage_view import StageView
from ui.steps_view import StepsView
from ui.video_card import NotesBox, VideoCard, video_row
from ui.widgets import StackPage, Tile, View, WrapLabel, bind_enter, button, callout, card, clear, header, label, plain, scroll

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
        self._levels = ctk.CTkSegmentedButton(side, values=list(content.ACTIVE_LEVELS), height=40, font=theme.font(15), fg_color=theme.CARD,
                                              unselected_color=theme.CARD, command=self._choose)
        self._levels.pack()
        self._levels.set(level)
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


def whats_next(page: CoursePage, level: str) -> tuple[str, str, list[tuple[str, str, object]]]:
    """Daraja tugaganda: (sarlavha, izoh, tugmalar). Keyingi daraja va shu darajaning imtihoni taklif qilinadi."""
    following, actions, notes = content.next_level(level), [], []
    if following:
        notes.append(f"{following} kursini boshlang")
        actions.append((f"{following} kursini boshlash", "arrow-right", lambda: page.choose_level(following)))
    if exam.level_for(level) == level:
        notes.append("bilimingizni Goethe imtihoni ko‘rinishida sinab ko‘ring")
        actions.append(("Imtihonga o‘tish", "trophy", lambda: page.app.open_page("exam")))
    return f"{level} kursi tugadi!", f"Endi {' yoki '.join(notes)}." if notes else "Barcha darslarni o‘tdingiz.", actions


class LessonView(StepsView):
    """Bitta dars. Bosqichlari progress.steps() da."""
    lesson: Lesson | None = None

    def __init__(self, page: CoursePage) -> None:
        super().__init__(page, page.show_path)
        self._video_url = self._video_title = ""
        self._adder: WordAdder | None = None

    def open(self, lesson: Lesson, step: str = "") -> None:
        self.leave()  # oldingi darsning konspekti
        self.lesson, state = lesson, Progress(self.db, lesson.level)
        self._begin(f"{lesson.number}-dars. {lesson.title}", f"{lesson.title_de}, {lesson.stage}",
                    step or (progress.steps(lesson)[0].id if state.finished(lesson) else state.next_step(lesson).id))

    def _state(self) -> Progress:
        return Progress(self.db, self.lesson.level)

    def _spot(self) -> Spot:
        return own_words.of_lesson(self.lesson.level, self.lesson.number)

    def _steps(self) -> list[progress.Step]:
        return progress.steps(self.lesson)

    def _done(self) -> set[str]:
        state = self._state()
        return {item.id for item in self._steps() if state.step_done(self.lesson, item.id)}

    def _save(self, score: int) -> None:
        self.db.finish_step(self.lesson.level, self.lesson.number, self._active, score)
        if self._active == VIDEO and self._video_url:
            self.db.watch_video(self._video_url, self._video_title, self.lesson.topic, self.lesson.level)

    def _repeats_note(self) -> str:
        return f"Bu so‘zlar o‘zi qaytadi: {_days(self.db, repeat.WORDS)}."

    def _show_step(self, step_id: str) -> None:
        if step_id.startswith("ex"):
            self._step_exercise(int(step_id.removeprefix("ex")))
        else:
            super()._show_step(step_id)

    # --- 1. video -------------------------------------------------------------------------
    def _step_video(self) -> None:
        """Videosi yo‘q darsda faqat maqsadlar chiqadi va o‘quvchi o‘zi topgan videoni biriktira oladi."""
        lesson = self.lesson
        found = videos.of_lesson(lesson.level, lesson.number)
        row = None if found else self.db.lesson_video(lesson.level, lesson.number)
        self._video_url = found[0].url if found else row["url"] if row else ""
        self._video_title = found[0].title if found else row["title"] if row else ""
        self._footer("Ko‘rib bo‘ldim" if self._video_url else "Boshlash")
        body = self._stage_body()
        if self._video_url:
            source = _source(found[0]) if found else "Bu videoni darsga o‘zingiz biriktirgansiz."
            VideoCard(body, self.app, self._video_url, self._video_title,
                      f"{source} YouTube’da ochiladi. Ko‘rib bo‘lgach, shu yerga qaytib davom eting.").pack(fill="x", padx=2)
        for video in found[1:]:
            video_row(body, video.url, video.title, _source(video)).pack(fill="x", padx=2, pady=(8, 0))
        if self._video_url:
            WordAdder(body, self.app, self._spot()).pack(fill="x", padx=2, pady=(12, 0))
        label(body, "Bu darsdan keyin", 15, bold=True).pack(anchor="w", padx=6, pady=(18 if self._video_url else 2, 4))
        for goal in lesson.goals:
            line = plain(body)
            line.pack(fill="x", padx=6, pady=2)
            ctk.CTkLabel(line, text="", image=theme.icon("target", 18, theme.ACCENT)).pack(side="left", padx=(0, 10))
            WrapLabel(line, goal, 15).pack(side="left", fill="x", expand=True)
        if self._video_url:
            self._notes = NotesBox(body, self.db, self._video_url, self._video_title, lesson.topic, lesson.level)
            self._notes.pack(fill="x")
        if not found:
            self._attach_card(body)

    def _attach_card(self, body) -> None:
        lesson = self.lesson
        box = card(body)
        box.pack(fill="x", padx=2, pady=(18, 4))
        label(box, "Boshqa video biriktirish" if self._video_url else "Mavzu bo‘yicha video", 15, bold=True).pack(anchor="w", padx=18, pady=(14, 0))
        WrapLabel(box, "YouTube’dan shu mavzudagi videoni toping, havolasini nusxalab, shu yerga qo‘ying. Video darsda va videolar bo‘limida saqlanadi.",
                  14, theme.MUTED).pack(fill="x", padx=18, pady=(0, 8))
        row = plain(box)
        row.pack(fill="x", padx=14, pady=(0, 14))
        query = f"Ibrat Farzandlari nemis tili {lesson.grammar}"
        button(row, "Qidirish", lambda: webbrowser.open(video_info.search_url(query)), icon="external-link").pack(side="left", padx=4)
        attach = button(row, "Biriktirish", lambda: self._attach(link, attach), icon="plus")
        attach.pack(side="right", padx=4)
        link = ctk.CTkEntry(row, height=38, font=theme.font(14), placeholder_text="https://www.youtube.com/watch?v=…")
        link.pack(side="left", fill="x", expand=True, padx=4)
        bind_enter(link, lambda: self._attach(link, attach))

    def _attach(self, link: ctk.CTkEntry, attach: ctk.CTkButton) -> None:
        lesson = self.lesson
        try:
            url = video_info.normalize_url(link.get())
            if not video_info.video_id(url):
                raise ValueError("Bu pleylist havolasi. Bitta videoni ochib, uning havolasini qo‘ying.")
        except ValueError as error:
            self.app.toast(str(error), "bad")
            return
        attach.configure(state="disabled", text="Qo‘shilmoqda…")

        def save() -> None:
            if not self.db.video_by_url(url):
                self.db.add_video(url, video_info.fetch_title(url) or f"{lesson.level}, {lesson.number}-dars. {lesson.title}", lesson.topic, lesson.level)
            self.db.attach_video(lesson.level, lesson.number, url)

        def saved(_result) -> None:
            if self.lesson is lesson and self._active == "video" and attach.winfo_exists():
                self.open_step("video")

        self.app.tasks.run(save, saved, self.app.show_error)

    # --- 2. grammatika -------------------------------------------------------------------------
    def _step_grammar(self) -> None:
        self._footer("Tushundim", [("Ustozdan so‘rash", "message-circle", self._ask_tutor), ("So‘z qo‘shish", "book-plus", lambda: self._toggle_adder(text))])
        self._adder = None
        text = RichText(self._stage, self.app.speak_german)
        text.pack(fill="both", expand=True)
        text.show(self.lesson.blocks)

    def _toggle_adder(self, text: RichText) -> None:
        """Qoida o‘qilayotganda ham so‘z qo‘shish mumkin: kartochka matn tagida ochiladi va yopiladi."""
        if self._adder is None:
            self._adder = WordAdder(self._stage, self.app, self._spot(), small=True)
            self._adder.pack(side="bottom", fill="x", pady=(10, 0), before=text)
            self._adder.focus_entry()
        else:
            self._adder.destroy()
            self._adder = None

    def _ask_tutor(self) -> None:
        self.app.open_page("speaking", lesson=self.lesson.number, level=self.lesson.level,
                           question=f"Menga “{self.lesson.title}” mavzusini sodda misollar bilan tushuntiring.")

    # --- 3. so‘zlar steps_view.py da, 4. mashqlar ---------------------------------------------------------
    def _step_exercise(self, number: int) -> None:
        view = ExerciseView(self._stage, self.app, self.lesson.level)
        view.pack(fill="both", expand=True)
        view.start(own_words.exercise_items(self.db, self.lesson, number), lambda results: self._exercise_done(results, number))

    def _exercise_done(self, results: Results, number: int) -> None:
        score = score_of(results)
        self._finish(score)
        self._result(f"{len(results)} tadan {sum(ok for _item, ok in results)} tasi birinchi urinishda to‘g‘ri",
                     "Xato qilingan savollar ertaga takrorlashga qaytadi." if score < 100 else "", score, results,
                     [(self._next_step().title, "arrow-right", self._go_on), ("Yana bir marta", "rotate-ccw", lambda: self.open_step(f"ex{number}"))])

    def _result(self, title: str, note: str, score: int, results: Results, actions: list) -> None:
        clear(self._stage)
        result_card(self._stage_body(), title, note, score, results, actions)

    # --- 5. matnni to‘ldirish ----------------------------------------------------------------------------
    def _step_cloze(self) -> None:
        view = ClozeView(self._stage, self.app)
        view.pack(fill="both", expand=True)
        view.start(cloze.of(self.lesson.level, self.lesson.number), lambda results: self._cloze_done(view, results))

    def _cloze_done(self, view: ClozeView, results: Results) -> Actions:
        """O‘tish balidan past bo‘lsa, matn yana to‘ldiriladi: shungacha dars sinovi yopiq."""
        self._finish(score_of(results))
        again = ("Yana bir marta", "rotate-ccw", view.restart)
        if score_of(results) < exercises.PASS_SCORE:
            return [("Qayta to‘ldirish", "rotate-ccw", view.restart)]
        following = self._next_step().title.partition(":")[0]
        return [(following, "arrow-right", self._go_on), again]

    # --- 6. eshitish va suhbat -------------------------------------------------------------------------
    def _step_listening(self) -> None:
        task = self.lesson.dialogue
        view = DialogView(self._stage_body(), self.app, task, lambda score, answers: self._listening_done(view, task, score, answers))
        view.pack(fill="x")

    def _listening_done(self, view: DialogView, task: dict, score: int, answers: list[int]) -> None:
        self.db.add_attempt("listening", self.lesson.level, task["title"], score, {"task_id": task["id"], "task": task, "answers": answers})
        self._finish(score)
        button(view.footer, self._next_step().title, self._go_on, kind="primary", icon="arrow-right", height=42).pack(side="right")

    def _step_talk(self) -> None:
        box = card(self._stage)
        box.pack(fill="x", padx=2)
        ctk.CTkLabel(box, text="", image=theme.icon("mic", 34, theme.ACCENT)).pack(anchor="w", padx=24, pady=(24, 8))
        label(box, "Mavzuni ustoz bilan gaplashing", 20, bold=True).pack(anchor="w", padx=24)
        WrapLabel(box, self.lesson.talk, 16).pack(fill="x", padx=24, pady=(6, 10))
        WrapLabel(box, "Ustoz shu dars grammatikasi va so‘zlarini biladi. Uchta javob bersangiz, bosqich bajarilgan hisoblanadi.", 14,
                  theme.MUTED).pack(fill="x", padx=24)
        row = plain(box)
        row.pack(anchor="w", padx=20, pady=(16, 22))
        button(row, "Suhbatni boshlash", lambda: self.app.open_page("speaking", lesson=self.lesson.number, level=self.lesson.level), kind="primary",
               icon="mic", height=46).pack(side="left", padx=4)
        button(row, self._next_step().title, self._go_on, icon="arrow-right", height=46).pack(side="left", padx=4)

    # --- 7. sinov ------------------------------------------------------------------------------------------
    def _step_test(self) -> None:
        state = self._state()
        best, is_open = state.done.get(self.lesson.number, {}).get(TEST, 0), state.test_open(self.lesson)
        box = card(self._stage)
        box.pack(fill="x", padx=2)
        ctk.CTkLabel(box, text="", image=theme.icon("trophy" if is_open else "lock", 34, theme.ACCENT)).pack(anchor="w", padx=24, pady=(24, 8))
        label(box, "Dars sinovi", 20, bold=True).pack(anchor="w", padx=24)
        text = (f"{exercises.TEST_SIZE} ta savol: grammatika va so‘zlar. {exercises.PASS_SCORE} % to‘plasangiz, keyingi dars ochiladi." if is_open else
                f"Sinov “Matnni to‘ldirish” bosqichidan keyin ochiladi: unda {exercises.PASS_SCORE} % kerak. Mavzuni oldindan bilsangiz, qolgan bosqichlarni "
                "o‘tkazib yuborib, matnni to‘ldiring va sinovni darhol topshiring.")
        WrapLabel(box, text, 15, theme.MUTED).pack(fill="x", padx=24, pady=(4, 4))
        if best:
            label(box, f"Eng yaxshi natijangiz: {best} %", 14, theme.score_color(best), bold=True).pack(anchor="w", padx=24)
        if is_open:
            button(box, "Sinovni boshlash", self._run_test, kind="primary", icon="play", height=46).pack(anchor="w", padx=24, pady=(14, 24))
        else:
            button(box, "Matnni to‘ldirish", lambda: self.open_step(CLOZE), kind="primary", icon="file-text", height=46).pack(anchor="w", padx=24, pady=(14, 24))

    def _run_test(self) -> None:
        clear(self._stage)
        view = ExerciseView(self._stage, self.app, self.lesson.level)
        view.pack(fill="both", expand=True)
        view.start(own_words.test_items(self.db, self.lesson), self._test_done, repeat=False)

    def _test_done(self, results: Results) -> None:
        score, lesson, was_finished = score_of(results), self.lesson, self._state().finished(self.lesson)
        self._finish(score)
        state, again = self._state(), ("Yana topshirish", "rotate-ccw", self._run_test)
        if score < exercises.PASS_SCORE:
            self._result(f"Hali {exercises.PASS_SCORE} % emas", "Grammatikani yana bir ko‘rib chiqing, keyin qayta topshiring. Savollar har safar yangilanadi.",
                         score, results, [("Grammatikaga qaytish", "book-open", lambda: self.open_step("grammar")), again])
            return
        note = f"Endi bu dars o‘zi qaytadi. Mavzusi: {_days(self.db, repeat.TOPIC)}, lug‘ati: {_days(self.db, repeat.WORDS)}."
        following, one = course.lesson(lesson.level, lesson.number + 1), state.checkpoint
        if one and not was_finished and (following is None or not state.is_open(following)):
            self._result(f"Dars o‘tildi! Endi {one.first}–{one.number}-darslar bo‘yicha oraliq imtihon", note, score, results,
                         [("Oraliq imtihon", "list-checks", lambda: self._page.show_checkpoint(one.level, one.number)), again])
        elif following:
            title = "Dars o‘tildi!" if was_finished else f"Dars o‘tildi, {following.number}-dars ochildi!"
            self._result(title, note, score, results, [(f"{following.number}. {following.title}", "arrow-right",
                                                        lambda: self._page.show_lesson(following.number, "", lesson.level)), again])
        else:
            title, advice, actions = whats_next(self._page, lesson.level)
            self._result(title, f"{note} {advice}", score, results, [*actions, again])


def _days(db, kind: str) -> str:
    """“1, 3, 7, 14, 30, 70-kun”"""
    return f"{', '.join(map(str, db.repeat_days(kind)))}-kun"


def _source(video: videos.LessonVideo) -> str:
    note = "" if video.exact else "Aynan shu mavzuga alohida video yo‘q, bu mavzusi yaqin video. "
    return f"{note}Ibrat Farzandlari, {video.number}-video, o‘qituvchi {videos.TEACHERS['grammar']}."
