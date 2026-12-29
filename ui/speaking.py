"""Ovozli ustoz: STT -> LLM -> TTS suhbati, 6 ta ustoz (3 xarakter, erkak va ayol) va avatar.

Ustozning har bir gapi ikki tilda chiqadi va bitta savol bilan tugaydi (tuzilishi core/tutor.py da). Savol tagidagi tugma namuna javobni
AI ni kutmasdan ko‘rsatadi: qattiqqo‘l ustozlarda avval boshini, keyin to‘lig‘ini.
Nemischa suhbat lug‘at bilan birga boradi: ustoz oltita so‘zni navbat bilan so‘raydi. To‘g‘ri aytilgani takrorlangan hisoblanadi, xato
ishlatilgani Xatolar bankiga tushadi, yangi so‘z lug‘atga o‘zi yoziladi. Yordam so‘rash xato hisoblanmaydi.
"""
from __future__ import annotations

import customtkinter as ctk

from core import config, content, course, own_words, progress, srs, tts_stt, tutor, videos
from core.course import Lesson
from core.videos import Unit
from ui import theme
from ui.avatar import Avatar, picture
from ui.voice_input import VoiceInput
from ui.widgets import (Flow, LevelMenu, Page, WrapLabel, bind_enter, button, callout, card, clear, label, menu, plain, scroll, scroll_to)

LESSON_ANSWERS = 3  # kursdagi “suhbat” bosqichi shuncha javobdan keyin bajarilgan hisoblanadi
BATCH = 6  # suhbatda birdaniga mashq qilinadigan so‘zlar
TARGET_TRIES = 2  # ustoz bitta so‘zni ketma-ket shuncha marta so‘raydi, keyin keyingisiga o‘tadi
OPENING = "So‘zlarimni takrorlaymiz. Birinchi savolni bering."
MAX_BUBBLES = 40  # ekrandagi eng ko‘p xabar: eski vidjetlar o‘chirilib, xotira tejaladi
STATE_TEXT = {"idle": "Tayyor", "recording": "Tinglayapman…", "thinking": "O‘ylayapman…", "talking": "Gapiryapman…"}
SPOKEN = {"de": "Nemischa", "en": "Inglizcha", "ru": "Ruscha"}
STARTERS = {
    "de": (OPENING, "Kema nemischada nima deyiladi?", "Hallo! Ich heiße … Und wie heißt du?"),
    "en": ("Hello! How are you today?", "Kema inglizchada nima deyiladi?", "Mehmonxonada xona band qilishni mashq qilaylik."),
    "ru": ("Привет! Как дела?", "Kema ruschada nima deyiladi?", "Do‘konda gaplashishni mashq qilaylik."),
    "uz": ("Assalomu alaykum! Bugun nimalar haqida gaplashamiz?",),
}


class SpeakingPage(Page):
    def build(self) -> None:
        self.history: list[dict] = []
        self.practice: list[dict] = []  # hali aytilmagan so‘zlar, birinchisini ustoz hozir so‘raydi
        self.tutor_id = self.db.setting("tutor")
        self._request = 0
        self._lesson: Lesson | None = None
        self._unit: Unit | None = None
        self._first: list[dict] = []  # kartochkalardan kelgan so‘zlar: avval shular mashq qilinadi
        self._batch: list[dict] = []
        self._results: dict[int, str] = {}  # {so‘z id: “used” yoki “missed”}, butun suhbat davomida
        self._seen: list[dict] = []
        self._tries = 0
        self._asked = 0  # ustoz hozir qaysi so‘zni so‘rayapti (id)
        self._build_left()
        right = plain(self)
        right.pack(side="left", fill="both", expand=True, padx=(8, 24), pady=(22, 20))
        self._build_composer(right)
        self._lesson_box = card(right)
        self._words = Flow(right, gap=6)
        self._chat = scroll(right)
        self._chat.pack(fill="both", expand=True, pady=(0, 10))
        self._load_practice()
        self._welcome()

    # --- chap panel ------------------------------------------------------------
    def _build_left(self) -> None:
        panel = scroll(self, width=292)
        panel.pack(side="left", fill="y", padx=(20, 4), pady=(14, 12))
        self._avatar = Avatar(panel, self.tutor_id, 176)
        self._avatar.pack(pady=(4, 2))
        self._tutor_name = label(panel, "", 18, bold=True, anchor="center")
        self._tutor_name.pack(fill="x")
        self._tagline = label(panel, "", 13, theme.MUTED, anchor="center")
        self._tagline.pack(fill="x")
        self._state = label(panel, STATE_TEXT["idle"], 14, theme.MUTED, anchor="center")
        self._state.pack(fill="x", pady=(4, 8))
        self._build_tutors(panel)

        self._lang_codes = {name: code for code, name in content.LANGUAGES.items()}
        row = plain(panel)
        row.pack(fill="x", padx=6)
        self._lang = menu(row, list(self._lang_codes), content.LANGUAGES[self.db.setting("target_lang")], self._change_lang, width=165)
        self._lang.pack(side="left")
        self._level = LevelMenu(row, self.db.level, lambda _level: self._load_practice())
        self._level.pack(side="right")
        self._voice = ctk.CTkSwitch(panel, text="Javobni ovozda o‘qish", font=theme.font(14),
                                    command=lambda: self.db.set_setting("speak_replies", self._voice.get()))
        if self.db.setting("speak_replies") == "1":
            self._voice.select()
        self._voice.pack(anchor="w", padx=8, pady=(14, 10))
        button(panel, "Yangi suhbat", self._new_chat, kind="ghost", icon="rotate-ccw", anchor="w").pack(fill="x", padx=2)

    def _build_tutors(self, panel) -> None:
        """6 ta ustoz rasmi: bosilsa, darhol almashadi."""
        grid = plain(panel)
        grid.pack(pady=(0, 12))
        self._faces: dict[str, ctk.CTkButton] = {}
        for index, tutor_id in enumerate(config.tutors()["order"]):
            cell = plain(grid)
            cell.grid(row=index // 3, column=index % 3, padx=3, pady=(0, 6))
            face = ctk.CTkButton(cell, text="", image=picture(tutor_id, 62), width=80, height=74, corner_radius=10, fg_color="transparent",
                                 hover_color=theme.RAISED, border_width=2, command=lambda value=tutor_id: self._change_tutor(value))
            face.pack()
            label(cell, config.tutor(tutor_id)["name"], 13, theme.MUTED, anchor="center").pack()
            self._faces[tutor_id] = face
        self._show_tutor()

    def _show_tutor(self) -> None:
        info = config.tutor(self.tutor_id)
        self._tutor_name.configure(text=f"{info['name']}, {info['title']}", text_color=info["color"])
        self._tagline.configure(text=info["tagline"])
        for tutor_id, face in self._faces.items():
            face.configure(border_color=info["color"] if tutor_id == self.tutor_id else theme.BG)

    def _set_state(self, state: str) -> None:
        colors = {"recording": theme.BAD, "thinking": theme.INFO, "talking": theme.GOOD}
        self._state.configure(text=STATE_TEXT[state], text_color=colors.get(state, theme.MUTED))
        self._avatar.set_state({"recording": "idle"}.get(state, state))
        for part, options, shown in ((self._spoken, {"side": "left", "padx": 12}, state == "idle"), (self._stop, {"side": "right"}, state == "talking")):
            part.pack(**options) if shown else part.pack_forget()  # tor oynada ham faqat hozir kerakli tugmalar tursin

    # --- pastki qator ------------------------------------------------------------
    def _build_composer(self, parent) -> None:
        box = card(parent)
        box.pack(side="bottom", fill="x")
        line = plain(box)
        line.pack(fill="x", padx=10, pady=(8, 0))
        button(line, "", self._send_typed, kind="ghost", icon="send", width=44, height=44).pack(side="right")
        self._entry = ctk.CTkEntry(line, height=44, font=theme.font(15), border_width=0, fg_color=theme.CARD,
                                   placeholder_text="Yozing yoki gapiring. O‘zbekcha ham bo‘ladi.")
        self._entry.pack(side="left", fill="x", expand=True)
        bind_enter(self._entry, self._send_typed)
        row = plain(box)
        row.pack(fill="x", padx=10, pady=(4, 10))
        self._mic = VoiceInput(row, self.app, target_lang=lambda: self.db.setting("target_lang"), on_text=self._send_heard,
                               on_state=self._set_state, speech_lang=self._speech_lang, hint_words=lambda: [word["lemma"] for word in self._batch])
        self._mic.pack(side="left")
        self._spoken = ctk.CTkSegmentedButton(row, height=34, font=theme.font(13), command=self._change_spoken)
        self._spoken.pack(side="left", padx=12)
        self._fill_spoken()
        self._stop = button(row, "To‘xtatish", self.app.player.stop, icon="square", height=44)

    def _fill_spoken(self) -> None:
        """Qaysi tilda gapirilishi: “Avto” aralash nutq uchun, qolgan ikkitasi modelni adashishdan saqlaydi."""
        target = self.db.setting("target_lang")
        self._spoken_codes = {"Avto": "auto", "O‘zbekcha": "uz"}
        if target in SPOKEN:
            self._spoken_codes[SPOKEN[target]] = "target"
        self._spoken.configure(values=list(self._spoken_codes))
        saved = self.db.setting("speech_lang")
        self._spoken.set(next((name for name, code in self._spoken_codes.items() if code == saved), "Avto"))

    def _speech_lang(self) -> str:
        code = self._spoken_codes[self._spoken.get()]
        return self.db.setting("target_lang") if code == "target" else code

    # --- sozlama o‘zgarishlari -------------------------------------------------------
    def _change_spoken(self, name: str) -> None:
        self.db.set_setting("speech_lang", self._spoken_codes[name])

    def _change_tutor(self, tutor_id: str) -> None:
        self.tutor_id = tutor_id
        self.db.set_setting("tutor", tutor_id)
        self._avatar.set_tutor(tutor_id)
        self._show_tutor()

    def _change_lang(self, name: str) -> None:
        self.db.set_setting("target_lang", self._lang_codes[name])
        self._fill_spoken()
        self._leave_topic()

    # --- suhbatdagi so‘zlar --------------------------------------------------------------
    def _load_practice(self) -> None:
        """Keyingi oltita so‘z, orasida o‘quvchining o‘zi qo‘shganlari ham bor (own_words.talk_words). Boshqa tillarda so‘z mashqi yo‘q."""
        self._batch, self._tries, self._asked = [], 0, 0
        if self.db.setting("target_lang") == "de":
            spot = own_words.of_lesson(self._lesson.level, self._lesson.number) if self._lesson else own_words.of_unit(self._unit.number) if self._unit else None
            self._batch = own_words.talk_words(self.db, self._level.get(), BATCH, [word["id"] for word in self._seen], spot, self._first)
        self._seen += self._batch
        self.practice = list(self._batch)
        self._draw_words()

    def _draw_words(self) -> None:
        """Suhbat tepasidagi qator. So‘z bosilsa, talaffuzi eshitiladi."""
        clear(self._words)
        if not self._batch:
            self._words.pack_forget()
            return
        used = sum(self._results.get(word["id"]) == "used" for word in self._batch)
        label(self._words, f"Suhbatda ishlating: {used} / {len(self._batch)}", 13, theme.MUTED, height=30)
        looks = {"used": ("circle-check", theme.GOOD, theme.GOOD_BG), "missed": ("bookmark-x", theme.BAD, theme.BAD_BG)}
        for word in self._batch:
            icon_name, color, fill = looks.get(self._results.get(word["id"], ""), ("", theme.ARTICLE_COLORS[word["article"]], theme.CARD))
            button(self._words, f"{srs.headword(word)}: {srs.meanings(word['uz'])[0]}", lambda text=srs.headword(word): self.app.speak_german(text),
                   icon=icon_name, height=30, font=theme.font(13), text_color=color, fg_color=fill)
        button(self._words, "Boshqalari", self._load_practice, kind="ghost", icon="shuffle", height=30, font=theme.font(13))
        self._words.pack(side="top", fill="x", pady=(0, 10), before=self._chat._parent_frame)
        self._words.arrange()

    def _mark_words(self, used: list[int], missed: list[int], tried: bool) -> None:
        """Ishlatilgan so‘z lug‘atda takrorlangan hisoblanadi, bilinmagani Xatolar bankiga tushadi. Hammasi tugasa, keyingi oltitasi keladi.

        tried: javob berildi. Yordam so‘ralganda False: so‘z almashmaydi, ustoz uni osonroq qilib yana so‘raydi.
        """
        names = {word["id"]: srs.headword(word) for word in self.practice}
        for word_id in used:
            self.db.review_word(word_id, 4, "speaking")
        for word_id in missed:
            self.db.review_word(word_id, 1, "speaking", error_type="so‘z")
        self._results |= {**dict.fromkeys(used, "used"), **dict.fromkeys(missed, "missed")}
        if used:
            self._remark(f"{', '.join(names[word_id] for word_id in used)}: takrorlandi", "circle-check", theme.GOOD, mine=True)
        if missed:
            self._remark(f"{', '.join(names[word_id] for word_id in missed)}: xatolar bankiga tushdi, ertaga so‘raladi", "bookmark-x", theme.BAD, mine=True)
        target = self._asked or (self.practice[0]["id"] if self.practice else 0)
        self.practice = [word for word in self.practice if word["id"] not in self._results]
        self._tries = 0 if target in self._results else self._tries + tried
        if self._tries >= TARGET_TRIES:  # suhbat bitta so‘zda qotib qolmasin
            self._tries, self.practice = 0, [*self.practice[1:], *self.practice[:1]]
        if self._batch and not self.practice:
            self._remark("Hamma so‘zni ishlatdingiz, endi keyingilari.", "sparkles", theme.ACCENT)
            self._load_practice()
        elif used or missed:
            self._draw_words()

    def _aim_at(self, word_id: int) -> None:
        """Ustoz shu so‘zni so‘radi: keyingi javobgacha u ro‘yxat boshida turadi."""
        if word_id != self._asked:
            self._asked, self._tries = word_id, 0
        self.practice.sort(key=lambda word: word["id"] != word_id)

    # --- suhbat ------------------------------------------------------------------------
    def on_show(self) -> None:
        moved = self._level.follow(self.db.level)
        if self.db.setting("tutor") != self.tutor_id:
            self._change_tutor(self.db.setting("tutor"))
        if moved and (self._lesson or self._unit):
            self._leave_topic()
        elif not self.history:
            self._new_chat()  # bo‘sh suhbatda so‘zlar har safar yangilanadi: orada kartochkalar takrorlangan bo‘lishi mumkin

    def on_hide(self) -> None:
        self._mic.cancel()

    def _new_chat(self) -> None:
        self.app.player.stop()
        self._request += 1
        self.history, self._seen, self._results = [], [], {}
        self._load_practice()
        self._set_state("idle")
        self._welcome()

    def _welcome(self) -> None:
        clear(self._chat)
        keys = self.app.ai_client.available()
        if not any(keys.values()):
            callout(self._chat, "Suhbat uchun bepul Gemini kaliti kerak. Uni olish 2 daqiqa vaqt oladi.", "Kalit kiritish",
                    lambda: self.app.open_page("settings"), "warn").pack(fill="x", pady=(0, 14))
        elif not keys["gemini"]:
            callout(self._chat, "O‘zbekcha gapni yaxshi tushunadigan yangi nutq modeli Gemini’da. Bepul Gemini kalitini ham kiriting.",
                    "Kalit kiritish", lambda: self.app.open_page("settings"), "warn").pack(fill="x", pady=(0, 14))
        label(self._chat, "Suhbatni boshlang", 20, bold=True).pack(anchor="w", pady=(6, 2))
        words = "Tepadagi so‘zlarni ustoz birma-bir so‘raydi, to‘g‘ri aytganingiz takrorlangan hisoblanadi. " if self._batch else ""
        WrapLabel(self._chat, f"{words}Har bir gap nemischa va o‘zbekcha chiqadi. Javobni bilmasangiz, savol tagidagi “Namuna” tugmasini bosing yoki "
                              "“bilmayman” deb yozing. O‘zbekcha savol bersangiz ham bo‘ladi.", 14, theme.MUTED).pack(fill="x", pady=(0, 12))
        starters = STARTERS[self.db.setting("target_lang")]
        if self._lesson:
            starters = ("Suhbatni boshlaymiz. Menga birinchi savolni bering.", "Shu darsning qoidasini bitta misol bilan eslating.")
        elif self._unit:
            starters = ("Shu mavzuda suhbatlashamiz. Birinchi savolni bering.", "Mavzudagi iboralardan birini misol bilan tushuntiring.")
        for text in starters:
            button(self._chat, text, lambda value=text: self._start_with(value), anchor="w", icon="message-circle").pack(anchor="w", pady=4)

    def _start_with(self, text: str) -> None:
        """Nuqtali namuna (“Ich heiße …”) to‘ldirish uchun maydonga tushadi, qolganlari darhol yuboriladi."""
        if "…" not in text:
            self._send(text, starter=True)
            return
        self._entry.delete(0, "end")
        self._entry.insert(0, text)
        self._entry.focus_set()

    def _send_typed(self) -> None:
        text = self._entry.get().strip()
        if text and self._mic.state == "idle":
            self._entry.delete(0, "end")
            self._send(text)

    def _send_heard(self, text: str) -> None:
        self._send(text, heard=True)

    def _send(self, text: str, heard: bool = False, starter: bool = False) -> None:
        """starter: tayyor boshlang‘ich gap. U o‘quvchining javobi emas, shuning uchun kunlik hisobga kirmaydi."""
        if not self.history:
            clear(self._chat)
        self.app.player.stop()
        self._request += 1
        request, position = self._request, len(self.history)
        lang = self.db.setting("target_lang")
        self.history.append({"role": "user", "text": text, "starter": starter})
        self._last_sent = self._bubble(text, fix=(lambda: self._fix_heard(position, text)) if heard else None)
        self._set_state("thinking")
        history, tutor_id, practice, lesson, unit = list(self.history), self.tutor_id, list(self.practice), self._lesson, self._unit
        level, explain = self._level.get(), self.db.setting("explain_lang")
        known, learned = (progress.grammar_known(self.db, level), self.db.learned_words()) if lang == "de" else ([], [])
        said = [word for word in self._seen if self._results.get(word["id"]) == "used"]
        self.app.tasks.run(
            lambda: self.engine.tutor_reply(history, tutor_id=tutor_id, level=level, target_lang=lang, explain_lang=explain, practice=practice, said=said,
                                            learned=learned, known_grammar=known, lesson=lesson, unit=unit),
            lambda reply: self._show_reply(reply, request, tutor_id, lang),
            lambda error: self._reply_failed(error, request, text),
        )

    def _fix_heard(self, position: int, text: str) -> None:
        """Nutq noto‘g‘ri yozilgan bo‘lsa: suhbat shu joygacha qaytadi va matn tahrirlash uchun maydonga tushadi."""
        self.app.player.stop()
        self._request += 1
        self.history = self.history[:position]
        self._set_state("idle")
        self._entry.delete(0, "end")
        self._entry.insert(0, text)
        self._entry.focus_set()

    def _reply_failed(self, error: Exception, request: int, text: str) -> None:
        if request != self._request:
            return
        self.history.pop()
        self._last_sent.destroy()
        self._set_state("idle")
        self._entry.delete(0, "end")
        self._entry.insert(0, text)
        if not self.history:
            self._welcome()
        self.app.show_error(error)

    def _show_reply(self, reply: dict, request: int, tutor_id: str, lang: str) -> None:
        if request != self._request:
            return
        said, typed = self.history[-1]["text"], not self.history[-1]["starter"]
        answered = typed and not reply["helped"]  # yordam so‘rash javob hisoblanmaydi
        if answered:
            self.db.add_message("user", lang, tutor_id, said)  # javobsiz qolgan gap kunlik hisobga kirmaydi
        self.db.add_message("assistant", lang, tutor_id, reply["text"], reply)
        self.history.append({"role": "assistant", "text": reply["text"], "example": reply["example"]})
        if reply["correction"]:
            self._correction(reply["correction"])
        if typed:
            self._mark_words(reply["used"], reply["missed"], answered)
        self._aim_at(reply["asked"])
        self._reply_bubble(reply, tutor_id)
        for word in reply["new_words"]:
            self._new_word(word)
        if answered:
            self._count_answer()
            self.app.refresh_today()
        if self._voice.get() == 1:
            self._speak(reply["segments"], tutor_id)
        else:
            self._set_state("idle")

    def _speak(self, segments: list[dict], tutor_id: str) -> None:
        request = self._request

        def finished() -> None:
            if request == self._request and self._mic.state == "idle":
                self._set_state("idle")

        self.app.speak(tts_stt.tutor_phrases(segments, tutor_id), on_start=lambda _data: self._set_state("talking"), on_end=finished)

    # --- xabar ko‘rinishlari ----------------------------------------------------------------
    def _row(self) -> ctk.CTkFrame:
        rows = self._chat.winfo_children()
        for old in rows[:max(0, len(rows) - MAX_BUBBLES)]:
            old.destroy()
        row = plain(self._chat)
        row.pack(fill="x", pady=5)
        self.after(60, lambda: scroll_to(self._chat, 1.0))
        return row

    def _wrap(self) -> int:
        return max(260, int(self._chat.winfo_width() / self._get_widget_scaling() * 0.72))

    def _bubble(self, text: str, fix=None) -> ctk.CTkFrame:
        """O‘quvchining xabari."""
        row = self._row()
        box = ctk.CTkFrame(row, fg_color=theme.RAISED, corner_radius=14)
        box.pack(side="right", anchor="n")
        label(box, text, 15, wraplength=self._wrap()).pack(padx=16, pady=(11, 4 if fix else 11), anchor="w")
        if fix:
            button(box, "Tuzatish", fix, kind="ghost", icon="pencil-line", height=28, font=theme.font(13)).pack(anchor="e", padx=8, pady=(0, 8))
        return row

    def _reply_bubble(self, reply: dict, tutor_id: str) -> None:
        """Ustozning javobi: har gapning tagida ma’nosi, savol qalin, tagida kerakli so‘z va namuna."""
        bubble = self._row()
        box = ctk.CTkFrame(bubble, fg_color=theme.CARD, corner_radius=14)
        box.pack(side="left", anchor="n")
        wrap = self._wrap()
        for index, part in enumerate(reply["parts"]):
            above = 11 if index == 0 else 6
            if part["kind"] == tutor.EXPLAIN:
                label(box, part["text"], 14, theme.INFO, wraplength=wrap).pack(padx=16, pady=(above, 0), anchor="w")
                continue
            label(box, part["text"], 16, bold=part["kind"] == tutor.QUESTION, wraplength=wrap).pack(padx=16, pady=(above, 0), anchor="w")
            if part["meaning"]:
                label(box, part["meaning"], 14, theme.MUTED, wraplength=wrap).pack(padx=16, anchor="w")
        asked = next((word for word in self.practice if word["id"] == reply["asked"]), None)
        if asked:
            label(box, f"Javobda ishlating: {srs.meanings(asked['uz'])[0]}", 13, theme.ACCENT, wraplength=wrap).pack(padx=16, pady=(6, 0), anchor="w")
        help_box = plain(box)
        help_box.pack(fill="x")
        row = plain(box)
        row.pack(anchor="w", padx=8, pady=(4, 8))
        button(row, "Qayta eshitish", lambda: self._speak(reply["segments"], tutor_id), kind="ghost", icon="volume-2", height=28,
               font=theme.font(13)).pack(side="left")
        if reply["example"]:
            self._example_button(bubble, row, help_box, reply["example"], config.tutor(tutor_id)["help"] == tutor.STEP)

    def _example_button(self, bubble, row, place, example: dict, in_steps: bool) -> None:
        """Savolning namuna javobi. in_steps: avval faqat boshi (“Ich fahre mit …”), ikkinchi bosishda to‘lig‘i."""
        stages = [("Ishora", tutor.hint(example)), ("To‘liq namuna", example)] if in_steps else [("Namuna", example)]

        def show() -> None:
            _name, found = stages.pop(0)
            clear(place)
            label(place, found["text"], 16, theme.GOOD, wraplength=self._wrap()).pack(padx=16, pady=(8, 0), anchor="w")
            if found["meaning"]:
                label(place, found["meaning"], 14, theme.MUTED, wraplength=self._wrap()).pack(padx=16, anchor="w")
            if stages:
                ask.configure(text=stages[0][0])
            else:
                ask.destroy()
                if self.db.setting("target_lang") == "de":
                    self.app.speak_german(found["text"], quiet=True)
            if self._chat.winfo_children()[-1] is bubble:
                self.after(60, lambda: scroll_to(self._chat, 1.0))

        ask = button(row, stages[0][0], show, kind="ghost", icon="lightbulb", height=28, font=theme.font(13))
        ask.pack(side="left", padx=4)

    def _correction(self, fix: dict) -> None:
        box = ctk.CTkFrame(self._row(), fg_color=theme.WARN_BG, corner_radius=12)
        box.pack(side="left")
        if fix["you_said"]:
            label(box, fix["you_said"], 14, theme.MUTED, wraplength=self._wrap()).pack(anchor="w", padx=14, pady=(10, 0))
        ctk.CTkLabel(box, text=f"  {fix['correct']}", image=theme.icon("check", 17, theme.GOOD), compound="left", anchor="w", justify="left",
                     font=theme.font(15, bold=True), text_color=theme.TEXT, wraplength=self._wrap()).pack(anchor="w", padx=14, pady=(4, 2))
        if fix["why"]:
            label(box, fix["why"], 14, theme.WARN, wraplength=self._wrap()).pack(anchor="w", padx=14, pady=(0, 10))

    def _remark(self, text: str, icon_name: str, color: str, mine: bool = False) -> ctk.CTkFrame:
        """Xabarlar orasidagi qisqa yozuv: so‘z takrorlandi, xatolar bankiga tushdi yoki lug‘atga yozildi."""
        row = self._row()
        side = "right" if mine else "left"
        parts = [ctk.CTkLabel(row, text="", image=theme.icon(icon_name, 16, color), height=20), label(row, text, 13, color, wraplength=self._wrap())]
        for part in reversed(parts) if mine else parts:
            part.pack(side=side, anchor="n", padx=4)
        return row

    def _new_word(self, word: dict) -> None:
        """Ustoz aytgan yangi so‘z lug‘atga o‘zi yoziladi va ertaga so‘raladi. Kerak bo‘lmasa, bitta tugma bilan qaytariladi."""
        word = {**word, "forms": ""}
        try:
            if self.db.collect_word(word, self._level.get(), source="speaking", topic="SU", days=1) == "known":
                return
        except ValueError:  # masalan, artikl yoki ko‘pligi noto‘g‘ri kelgan so‘z
            return
        text = f"{srs.full_form(word)}: {word['uz']}"
        row = self._remark(f"{text}. Lug‘atga yozildi, ertaga so‘raladi", "book-plus", theme.INFO)

        def undo() -> None:
            self.db.drop_word(word)
            clear(row)
            label(row, f"{text}. Lug‘atdan olib tashlandi", 13, theme.FAINT).pack(side="left", padx=4)

        button(row, "Kerak emas", undo, kind="ghost", height=26, font=theme.font(13)).pack(side="left", padx=4)

    # --- dars va suhbat mavzusi bilan bog‘lanish --------------------------------------------------
    def on_context(self, talk: bool = False, lesson: int = 0, level: str = "", unit: int = 0, words: list[int] | None = None, question: str = "") -> None:
        """talk: kunlik rejadagi suhbat, ustoz darhol birinchi savolni beradi. lesson, unit: dars yoki suhbat mavzusi. words: kartochkalarda so‘ralgan so‘zlar.
        question: darhol yuboriladigan savol."""
        if lesson:
            self._start_topic(lesson=course.lesson(level or self.db.level, lesson))
        elif unit:
            self._start_topic(unit=videos.unit(unit))
        elif words:
            self._start_topic(words=sorted(filter(None, map(self.db.word, words)), key=lambda word: not word["in_mistakes"]))
        elif talk and (self._lesson or self._unit):
            self._leave_topic()
        opening = question or (OPENING if (talk or words) and not self.history else "")
        if opening and any(self.app.ai_client.available().values()):
            self._send(opening, starter=True)

    def _start_topic(self, lesson: Lesson | None = None, unit: Unit | None = None, words: list[dict] | None = None) -> None:
        if self.db.setting("target_lang") != "de":
            self._lang.set(content.LANGUAGES["de"])
            self.db.set_setting("target_lang", "de")
            self._fill_spoken()
        self._lesson, self._unit, self._answers, self._first = lesson, unit, 0, words or []
        steps = self.db.lesson_steps(lesson.level if lesson else videos.STEPS).get((lesson or unit).number, {}) if lesson or unit else {}
        if "talk" in steps:
            self._answers = LESSON_ANSWERS
        self._show_topic()
        self._new_chat()

    def _show_topic(self) -> None:
        """Suhbat tepasidagi panel: dars yoki mavzu, nechta javob berilgani va qaytish tugmasi."""
        clear(self._lesson_box)
        lesson, unit = self._lesson, self._unit
        if not lesson and not unit:
            self._lesson_box.pack_forget()
            return
        done = self._answers >= LESSON_ANSWERS
        button(self._lesson_box, "", self._leave_topic, kind="ghost", icon="x", width=36, height=36).pack(side="right", padx=(0, 8))
        if lesson:
            name, text, back, icon_name = f"{lesson.number}-dars", lesson.talk, "Kursga qaytish", "graduation-cap"
        else:
            name, back, icon_name = f"{unit.number}-suhbat: {unit.title}", "Mavzuga qaytish", "square-play"
            text = "  ·  ".join(german for german, _uzbek in unit.phrases[:3])
        button(self._lesson_box, back, self._back, kind="primary" if done else "secondary", icon=icon_name, height=36).pack(side="right", padx=6, pady=10)
        texts = plain(self._lesson_box)
        texts.pack(side="left", fill="x", expand=True, padx=(16, 6), pady=8)
        note = "suhbat bajarildi" if done else f"{self._answers} / {LESSON_ANSWERS} javob"
        WrapLabel(texts, f"{name}. {note}", 14, theme.GOOD if done else theme.ACCENT, bold=True).pack(fill="x")
        if not self._answers:  # suhbat boshlangach joy xabarlarga kerak
            WrapLabel(texts, text, 13, theme.MUTED).pack(fill="x")
        above = self._words if self._words.winfo_manager() else self._chat._parent_frame
        self._lesson_box.pack(side="top", fill="x", pady=(0, 10), before=above)

    def _back(self) -> None:
        if self._lesson:
            step = progress.TEST if self._answers >= LESSON_ANSWERS else "talk"
            self.app.open_page("course", lesson=self._lesson.number, step=step, level=self._lesson.level)
        else:
            self.app.open_page("videos", unit=self._unit.number)

    def _leave_topic(self) -> None:
        self._lesson = self._unit = None
        self._first = []
        self._show_topic()
        self._new_chat()

    def _count_answer(self) -> None:
        if not self._lesson and not self._unit:
            return
        self._answers += 1
        self._show_topic()
        if self._answers == LESSON_ANSWERS:
            place = (self._lesson.level, self._lesson.number) if self._lesson else (videos.STEPS, self._unit.number)
            self.db.finish_step(*place, "talk")
