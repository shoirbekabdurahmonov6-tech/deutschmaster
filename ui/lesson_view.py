"""Bitta dars oynasi. Bosqichlari, tartibi va talabi core/progress.py dagi steps() da, savollari core/flow.py da.

Yangi bosqich qo‘shish: progress.steps() ga qator, shu fayldagi LessonView ga _step_<id> metodi.
"""
from __future__ import annotations

import webbrowser

import customtkinter as ctk

from core import cloze, content, course, discovery, exam, exercises, flow, own_words, progress, repeat, video_info, videos
from core.course import Lesson
from core.items import Item
from core.own_words import Spot
from core.progress import TEST, VIDEO, Progress
from ui import theme
from ui.cloze_view import Actions, ClozeView
from ui.dialog_view import DialogView
from ui.exercise_view import ExerciseView, Results, result_card, score_of
from ui.own_text import OwnText
from ui.own_words_view import WordAdder
from ui.richtext import RichText
from ui.steps_view import StepsView
from ui.video_card import NotesBox, VideoCard, video_row
from ui.widgets import WrapLabel, bind_enter, button, card, clear, label, plain
from ui.word_text import WordHint, WordText


def whats_next(page, level: str) -> tuple[str, str, list[tuple[str, str, object]]]:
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

    def __init__(self, page) -> None:
        super().__init__(page, page.show_path)
        self._video_url = self._video_title = ""
        self._adder: WordAdder | None = None

    def open(self, lesson: Lesson, step: str = "") -> None:
        self.leave()  # oldingi darsning konspekti
        self.lesson, state = lesson, Progress(self.db, lesson.level)
        if step and (reason := state.why_closed(lesson, step)):
            self.app.toast(reason)
            step = ""
        self._begin(f"{lesson.number}-dars. {lesson.title}", self._goal() or f"{lesson.title_de}, {lesson.stage}",
                    step or (progress.steps(lesson)[0].id if state.finished(lesson) else state.next_step(lesson).id))

    def _goal(self) -> str:
        """Darsning hayotiy natijasi: “Do‘konda kerakli mebelni so‘ray olaman.”"""
        found = discovery.of(self.lesson.level, self.lesson.number)
        return found.result if found else ""

    def _state(self) -> Progress:
        return Progress(self.db, self.lesson.level)

    def _spot(self) -> Spot:
        return own_words.of_lesson(self.lesson.level, self.lesson.number)

    def _steps(self) -> list[progress.Step]:
        return progress.steps(self.lesson)

    def _done(self) -> set[str]:
        state = self._state()
        return {item.id for item in self._steps() if state.step_done(self.lesson, item.id)}

    def _closed(self) -> set[str]:
        return self._state().closed(self.lesson)

    def _why_closed(self, step_id: str) -> str:
        return self._state().why_closed(self.lesson, step_id)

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

    # --- savollar: hamma bosqichda bir xil -----------------------------------------------------
    def _ask(self, items: list[Item], on_done, advice: str = "", repeat: bool = True) -> None:
        clear(self._stage)
        if advice:
            WrapLabel(self._stage, advice, 14, theme.MUTED).pack(fill="x", padx=8, pady=(0, 6))
        view = ExerciseView(self._stage, self.app, self.lesson.level)
        view.pack(fill="both", expand=True)
        view.start(items, on_done, repeat=repeat)

    def _answered(self, results: Results, again=None) -> None:
        """Bosqich natijasi: ball yoziladi, talabi bajarilmagan bo‘lsa, faqat qayta ishlash taklif qilinadi."""
        step, score = self._active, score_of(results)
        self._finish(score)
        need = next(one.need for one in self._steps() if one.id == step)
        note = (f"Keyingi bosqich {need} % dan ochiladi. Savollar yana bir marta so‘raladi, endi osonroq bo‘ladi." if score < need else
                "Xato qilingan savollar ertaga takrorlashga qaytadi." if score < 100 else "")
        self._result(f"{len(results)} tadan {sum(ok for _item, ok in results)} tasi birinchi urinishda to‘g‘ri", note, score, results,
                     self._onward(again or (lambda: self.open_step(step))))

    # --- eslash va so‘zlar -----------------------------------------------------------------------
    def _step_recall(self) -> None:
        self._ask(flow.recall_items(self.db, self.lesson), self._answered,
                  "Oldingi darslardan savollar. Qoidaga qaramay, xotirangizdan toping: eslashga urinishning o‘zi bilimni mustahkamlaydi.")

    def _skip_words(self) -> None:
        self._ask(flow.known_items(self.lesson), self._words_checked, f"Bilsangiz, qisqa tekshiruvdan o‘ting: {exercises.PASS_SCORE} % kerak.", repeat=False)

    def _words_checked(self, results: Results) -> None:
        if score_of(results) >= exercises.PASS_SCORE:
            self._answered(results)
        else:
            self._result("Bu so‘zlarni yodlab olish kerak", "Kartochkalar bilan bir marta ko‘rib chiqing, keyin dars osonroq boradi.", score_of(results), results,
                         [("Kartochka bilan yodlash", "layers", self._learn_all)])

    # --- matnda ko‘rish ------------------------------------------------------------------------------
    def _step_see(self) -> None:
        """Yangi qoida avval tanish so‘zli matnda ko‘rinadi, o‘quvchi uni o‘zi topadi. Tushuntirishi keyingi bosqichda."""
        found = discovery.of(self.lesson.level, self.lesson.number)
        self._footer("Savollarga o‘tish", [("Tinglash", "volume-2", lambda: self.app.speak_german(found.plain)),
                                           ("Tarjimasi", "languages", lambda: translation.configure(text="" if translation.cget("text") else found.uz))],
                     lambda: self._ask(list(found.questions), self._answered))
        box = card(self._stage_body())
        box.pack(fill="x", padx=2)
        label(box, found.title, 20, bold=True).pack(anchor="w", padx=24, pady=(18, 2))
        WrapLabel(box, "O‘qing va rangli joylarga e’tibor bering: yangi qoida shu yerda. So‘zni bossangiz, ma’nosi chiqadi.", 14, theme.MUTED).pack(fill="x", padx=24)
        hint = WordHint(box, self.app, self.lesson.level)
        sheet = WordText(box, hint.look)
        sheet.pack(fill="x", padx=24, pady=(10, 6))
        sheet.show(found.text)
        hint.pack(fill="x", padx=24, pady=(0, 6))
        translation = WrapLabel(box, "", 15, theme.MUTED)
        translation.pack(fill="x", padx=24, pady=(0, 14))

    # --- video -------------------------------------------------------------------------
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

    # --- mashqlar -------------------------------------------------------------------------------------
    def _step_exercise(self, number: int) -> None:
        self._ask(own_words.exercise_items(self.db, self.lesson, number), self._answered)

    def _step_mixed(self) -> None:
        self._ask(flow.mixed_items(self.db, self.lesson), self._answered, "Eski va yangi qoidalar aralash. Qaysi biri kerakligini o‘zingiz toping.")

    def _step_sentences(self) -> None:
        self._ask(flow.sentence_items(self.db, self.lesson), self._sentences_done, "Gapni nemischada o‘zingiz tuzing. Xato bo‘lsa, avval maslahat chiqadi.")

    def _sentences_done(self, results: Results) -> None:
        flow.save_sentences(self.db, self.lesson, results)
        self._answered(results)

    def _result(self, title: str, note: str, score: int, results: Results, actions: list) -> None:
        clear(self._stage)
        result_card(self._stage_body(), title, note, score, results, actions)

    # --- matnni to‘ldirish ----------------------------------------------------------------------------
    def _step_cloze(self) -> None:
        view = ClozeView(self._stage, self.app)
        view.pack(fill="both", expand=True)
        view.start(cloze.of(self.lesson.level, self.lesson.number), lambda results: self._cloze_done(view, results))

    def _cloze_done(self, view: ClozeView, results: Results) -> Actions:
        """O‘tish balidan past bo‘lsa, matn yana to‘ldiriladi: shungacha keyingi bosqich yopiq."""
        self._finish(score_of(results))
        return self._onward(view.restart)

    # --- eshitish va suhbat -------------------------------------------------------------------------
    def _step_listening(self) -> None:
        task = self.lesson.dialogue
        view = DialogView(self._stage_body(), self.app, task, lambda score, answers: self._listening_done(view, task, score, answers))
        view.pack(fill="x")

    def _listening_done(self, view: DialogView, task: dict, score: int, answers: list[int]) -> None:
        self.db.add_attempt("listening", self.lesson.level, task["title"], score, {"task_id": task["id"], "task": task, "answers": answers})
        self._finish(score)
        text, icon_name, command = self._onward(lambda: self.open_step("listening"))[0]
        button(view.footer, text, command, kind="primary", icon=icon_name, height=42).pack(side="right")

    def _step_talk(self) -> None:
        """O‘z hayoti haqida: ustoz bilan gaplashadi yoki yozadi, bittasi yetadi."""
        self._notes = OwnText(self._stage_body(), self.app, self.lesson, lambda: self._finish(), self._go_on)  # yozilayotgan matn konspekt kabi o‘zi saqlanadi
        self._notes.pack(fill="x", padx=2)

    # --- sinov ------------------------------------------------------------------------------------------
    def _step_test(self) -> None:
        state = self._state()
        best, is_open = state.done.get(self.lesson.number, {}).get(TEST, 0), state.test_open(self.lesson)
        box = card(self._stage)
        box.pack(fill="x", padx=2)
        ctk.CTkLabel(box, text="", image=theme.icon("trophy" if is_open else "lock", 34, theme.ACCENT)).pack(anchor="w", padx=24, pady=(24, 8))
        label(box, "Dars sinovi", 20, bold=True).pack(anchor="w", padx=24)
        text = (f"{exercises.TEST_SIZE} ta savol: grammatika va so‘zlar. {exercises.PASS_SCORE} % to‘plasangiz, keyingi dars ochiladi. "
                "Bu yerda maslahat chiqmaydi." if is_open else state.why_closed(self.lesson, TEST))
        WrapLabel(box, text, 15, theme.MUTED).pack(fill="x", padx=24, pady=(4, 4))
        if best:
            label(box, f"Eng yaxshi natijangiz: {best} %", 14, theme.score_color(best), bold=True).pack(anchor="w", padx=24)
        following = state.next_step(self.lesson)
        text, icon_name, command = ("Sinovni boshlash", "play", self._run_test) if is_open else (following.name, following.icon, lambda: self.open_step(following.id))
        button(box, text, command, kind="primary", icon=icon_name, height=46).pack(anchor="w", padx=24, pady=(14, 24))

    def _run_test(self) -> None:
        self._ask(own_words.test_items(self.db, self.lesson), self._test_done, repeat=False)

    def _test_done(self, results: Results) -> None:
        score, lesson, was_finished = score_of(results), self.lesson, self._state().finished(self.lesson)
        self._finish(score)
        state, again = self._state(), ("Yana topshirish", "rotate-ccw", self._run_test)
        if score < exercises.PASS_SCORE:
            self._result(f"Hali {exercises.PASS_SCORE} % emas", "Grammatikani yana bir ko‘rib chiqing, keyin qayta topshiring. Savollar har safar yangilanadi.",
                         score, results, [("Grammatikaga qaytish", "book-open", lambda: self.open_step("grammar")), again])
            return
        goal = f"Endi siz ayta olasiz: “{self._goal()}” " if self._goal() else ""
        note = f"{goal}Bu dars o‘zi qaytadi. Mavzusi: {_days(self.db, repeat.TOPIC)}, lug‘ati: {_days(self.db, repeat.WORDS)}."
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
