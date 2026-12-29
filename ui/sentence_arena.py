"""Gap tuzish arenasi: o‘zbekcha gap -> nemischa tarjima -> Holat / Tahlil / Eng tabiiy variant.

Gap tayyor bazadan darhol chiqadi (core/sentences.py). AI faqat ikki joyda kerak: namunaga mos kelmagan javobni tahlil qilish va
tanlovdagi gaplar tugaganda yangisini tuzish. Yangi gapni AI fon rejimida, oldindan tayyorlab qo‘yadi.
"""
from __future__ import annotations

import customtkinter as ctk

from core import sentences, srs
from ui import theme
from ui.voice_input import VoiceInput
from ui.widgets import (Busy, Flow, Page, TopicFilter, UmlautBar, WrapLabel, bind_enter, button, card, clear, field_label, header,
                        label, menu, plain, scroll, scroll_to, set_text, status_banner, text_value)

AREAS = (("artikel", "Artikl"), ("wortstellung", "So‘z tartibi (Wortstellung)"), ("verb", "Fe’l tuslanishi"), ("kasus", "Kelishik"))
ANY_GRAMMAR = "O‘tilgan mavzular"


class SentencePage(Page):
    def build(self) -> None:
        header(self, "Gap tuzish", "O‘tgan darslaringizdan bitta hayotiy gap. Uni nemischaga o‘giring.")
        bar = plain(self)
        bar.pack(fill="x", padx=28, pady=(0, 12))
        self._filter = TopicFilter(bar, self._level_changed, level=self.db.level, any_level=False)
        self._filter.pack(side="left")
        self._grammar = menu(bar, [ANY_GRAMMAR], width=250)
        self._grammar.pack(side="left", padx=8)
        self._new = button(bar, "Yangi gap", self._make, kind="primary", icon="sparkles")
        self._new.pack(side="right")
        self._stage = scroll(self)
        self._stage.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        self._task: dict | None = None
        self._ready: dict[tuple, dict] = {}  # tanlov -> AI oldindan tayyorlagan gap
        self._from_mic = False
        self._mic: VoiceInput | None = None
        self._level_changed()
        self._intro()

    def _level_changed(self) -> None:
        """Menyuda faqat kursda o‘tilgan mavzular turadi, har yangi dars bilan bittaga ko‘payadi."""
        self._known = sentences.grammars(self.db, self._filter.level)
        self._grammar.configure(values=[ANY_GRAMMAR, *self._known])
        self._grammar.set(ANY_GRAMMAR)

    def on_show(self) -> None:
        if self._filter.follow(self.db.level) or self._known != sentences.grammars(self.db, self._filter.level):
            self._level_changed()

    def on_hide(self) -> None:
        if self._mic and self._mic.winfo_exists():
            self._mic.cancel()

    def _intro(self) -> None:
        clear(self._stage)
        box = card(self._stage)
        box.pack(fill="x", padx=6, pady=4)
        label(box, "Mavzuni tanlab, “Yangi gap” tugmasini bosing", 18, bold=True).pack(anchor="w", padx=22, pady=(22, 4))
        WrapLabel(box, "Gaplar faqat kursda o‘tgan darslaringizning so‘zlari va grammatikasidan tuzilgan. Har yangi dars bilan ular ko‘payadi. "
                       "Xato yozgan gapingiz keyinroq yana chiqadi.", 14, theme.MUTED).pack(fill="x", padx=22, pady=(0, 22))

    # --- topshiriq ----------------------------------------------------------------
    def _choice(self) -> tuple[str, str, str]:
        grammar = self._grammar.get()
        return self._filter.level, self._filter.topic, "" if grammar == ANY_GRAMMAR else grammar

    def _make(self) -> None:
        choice = self._choice()
        task = self._ready.pop(choice, None) or sentences.pick(self.db, *choice)
        if task:
            self._show_task(task, choice)
        elif len(self._ai_words(choice)) < 2 or not self.app.ai_client.has_any_key():
            self.app.toast("Bu tanlovda hali o‘tilgan gap yo‘q. Boshqa mavzuni tanlang.")
        else:
            clear(self._stage)
            Busy(self._stage, "Bu mavzu uchun gap tuzilmoqda…").pack()
            self._new.configure(state="disabled")
            self._ask_ai(choice, lambda made: self._show_task(made, choice), self._make_failed)

    def _make_failed(self, error: Exception) -> None:
        self._new.configure(state="normal")
        self._intro()
        self.app.show_error(error)

    def _ai_words(self, choice: tuple[str, str, str]) -> list[dict]:
        level, topic, _grammar = choice
        return self.db.arena_words(level, sentences.reached(self.db, level), topic)

    def _ask_ai(self, choice: tuple[str, str, str], on_done, on_error=None) -> None:
        level, _topic, grammar = choice
        words, lesson = self._ai_words(choice), sentences.reached(self.db, level)
        self.app.tasks.run(lambda: self.engine.make_sentence(level, lesson, words, grammar),
                           lambda task: on_done(sentences.with_words(self.db, task)), on_error)

    def _prepare_next(self, choice: tuple[str, str, str], task: dict) -> None:
        """Tayyor gaplar tugagan bo‘lsa, keyingisini AI shu gap yechilayotganda tuzib turadi. Ulgurmasa, eski gap takrorlanadi."""
        if not task["left"] and choice not in self._ready and self.app.ai_client.has_any_key() and len(self._ai_words(choice)) > 1:
            self._ask_ai(choice, lambda made: self._ready.__setitem__(choice, made))

    def _show_task(self, task: dict, choice: tuple[str, str, str]) -> None:
        self._new.configure(state="normal")
        self._task, self._task_level, self._from_mic = task, choice[0], False
        clear(self._stage)
        box = card(self._stage)
        box.pack(fill="x", padx=6, pady=4)
        field_label(box, "Nemischaga o‘giring").pack(anchor="w", padx=22, pady=(20, 2))
        WrapLabel(box, task["uz"], 22, bold=True).pack(fill="x", padx=22)
        self._word_chips(box, task["vocab"])

        self._answer = ctk.CTkTextbox(box, height=84, font=theme.font(17), wrap="word", undo=True)
        self._answer.pack(fill="x", padx=22, pady=(14, 8))
        self._answer.bind("<KeyRelease>", lambda _event: setattr(self, "_from_mic", False), add="+")
        bind_enter(self._answer, self._check)
        tools = plain(box)
        tools.pack(fill="x", padx=22, pady=(0, 20))
        self._mic = VoiceInput(tools, self.app, target_lang=lambda: "de", speech_lang=lambda: "de", on_text=self._heard,
                               on_state=lambda _state: None, hint_words=lambda: task["words"], text="Aytish", kind="secondary")
        self._mic.pack(side="left")
        UmlautBar(tools, self._answer).pack(side="left", padx=14)
        self._check_button = button(tools, "Tekshirish", self._check, kind="primary", icon="check", height=44)
        self._check_button.pack(side="right")
        self._skip = button(tools, "Bilmayman", self._give_up, kind="ghost", height=44)
        self._skip.pack(side="right", padx=(0, 6))
        if task["hint"]:
            hint = button(tools, "Maslahat", kind="ghost", icon="lightbulb", height=44)
            hint.configure(command=lambda: (hint_label.pack(fill="x", padx=22, pady=(0, 16)), hint.configure(state="disabled")))
            hint.pack(side="right")
            hint_label = WrapLabel(box, task["hint"], 14, theme.INFO)
        self._result = plain(self._stage)
        self._result.pack(fill="x", padx=6, pady=10)
        self._answer.focus_set()
        self._prepare_next(choice, task)

    def _word_chips(self, box, words: list[dict]) -> None:
        if not words:
            return
        chips = Flow(box, gap=6)
        chips.pack(fill="x", padx=22, pady=(12, 0))
        for word in words:
            chip = button(chips, srs.meanings(word["uz"])[0], height=30, font=theme.font(13))
            chip.configure(command=lambda target=chip, value=word: (target.configure(
                text=srs.headword(value), text_color=theme.ARTICLE_COLORS[value["article"]]), chips.arrange()))
        label(chips, "so‘zni bossangiz, nemischasi ochiladi", 13, theme.FAINT, height=30)
        chips.arrange()

    def _heard(self, text: str) -> None:
        set_text(self._answer, text)
        self._from_mic = True

    # --- tekshirish --------------------------------------------------------------------
    def _check(self) -> None:
        answer = text_value(self._answer)
        if not answer:
            self.app.toast("Avval tarjimangizni yozing yoki ayting. Bilmasangiz, “Bilmayman” tugmasini bosing.")
            return
        self._wait("Javobingiz tahlil qilinmoqda…")
        task, level, from_mic = self._task, self._task_level, self._from_mic
        self.app.tasks.run(lambda: self.engine.check_sentence(task, answer, level, from_mic),
                           lambda result: self._finish(result, task, answer, level), lambda error: self._check_failed(error, task))

    def _give_up(self) -> None:
        task = self._task
        self._finish({"status": "wrong", "message": "Namunani o‘qib chiqing. Bu gap keyinroq yana chiqadi.", "natural": task["de"], "wrong_words": []},
                     task, text_value(self._answer), self._task_level)

    def _finish(self, result: dict, task: dict, answer: str, level: str) -> None:
        sentences.save(self.db, level, task, answer, result)
        self._show_result(result, task, answer, level)

    def _wait(self, text: str) -> None:
        self._check_button.configure(state="disabled")
        self._skip.configure(state="disabled")
        clear(self._result)
        Busy(self._result, text).pack()

    def _check_failed(self, error: Exception, task: dict) -> None:
        if task is self._task and self._result.winfo_exists():
            clear(self._result)
            self._check_button.configure(state="normal")
            self._skip.configure(state="normal")
        self.app.show_error(error)

    def _show_result(self, result: dict, task: dict, answer: str, level: str) -> None:
        if task is not self._task or not self._result.winfo_exists():
            return
        clear(self._result)
        self._check_button.configure(state="normal", text="Qayta tekshirish")
        self._skip.pack_forget()
        head = plain(self._result)
        head.pack(fill="x", pady=(0, 6))
        field_label(head, "Holat").pack(side="left", padx=4)
        button(head, "Keyingi gap", self._make, kind="primary", icon="arrow-right", height=36).pack(side="right")
        status_banner(self._result, result["status"], result["message"]).pack(fill="x")
        if AREAS[0][0] in result:
            self._show_areas(result)
        elif self.app.ai_client.has_any_key() and answer:
            button(self._result, "Batafsil tahlil", lambda: self._analyse(result, task, answer, level), icon="sparkles", height=34).pack(
                anchor="w", pady=(12, 0))
        field_label(self._result, "Eng tabiiy variant").pack(anchor="w", padx=4, pady=(14, 4))
        natural = card(self._result)
        natural.pack(fill="x")
        button(natural, "Tinglash", lambda: self.app.speak_german(result["natural"]), icon="volume-2", height=34).pack(side="right", padx=16)
        note = result.get("natural_note") or task["note"]
        WrapLabel(natural, result["natural"], 18, bold=True).pack(fill="x", padx=18, pady=(14, 0 if note else 14))
        if note:
            WrapLabel(natural, note, 14, theme.MUTED).pack(fill="x", padx=18, pady=(2, 14))
        self.after(80, lambda: scroll_to(self._stage, 0.35))

    def _analyse(self, result: dict, task: dict, answer: str, level: str) -> None:
        """Qabul qilingan javobga ham AI izohi. Holat o‘zgarmaydi: to‘g‘ri deb aytilgan javob keyin “xato” bo‘lib qolmasin."""
        self._wait("Tahlil qilinmoqda…")
        from_mic = self._from_mic
        self.app.tasks.run(lambda: self.engine.analyse_sentence(task, answer, level, from_mic),
                           lambda detail: self._show_result({**detail, "status": result["status"], "message": result["message"]}, task, answer, level),
                           lambda error: (self._show_result(result, task, answer, level), self.app.show_error(error)))

    def _show_areas(self, result: dict) -> None:
        field_label(self._result, "Tahlil").pack(anchor="w", padx=4, pady=(14, 4))
        box = card(self._result)
        box.pack(fill="x")
        for index, (key, title) in enumerate(AREAS):
            area = result[key]
            row = plain(box)
            row.pack(fill="x", padx=18, pady=(14 if index == 0 else 4, 14 if index == len(AREAS) - 1 else 4))
            color = theme.GOOD if area["ok"] else theme.BAD
            ctk.CTkLabel(row, text="", image=theme.icon("check" if area["ok"] else "x", 18, color)).pack(side="left", anchor="n", padx=(0, 10), pady=2)
            texts = plain(row)
            texts.pack(side="left", fill="x", expand=True)
            label(texts, title, 14, bold=True).pack(anchor="w")
            if area["note"]:
                WrapLabel(texts, area["note"], 14, theme.MUTED).pack(fill="x")
