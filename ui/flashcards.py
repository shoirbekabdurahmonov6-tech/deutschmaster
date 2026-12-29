"""Faol kartochka: o‘zbekcha so‘z chiqadi, foydalanuvchi nemischasini artikli bilan yozadi."""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import content, dates, repeat, srs
from ui import theme
from ui.widgets import (TopicFilter, UmlautBar, WrapLabel, bind_enter, button, card, clear, focus_soon, label, menu, plain, scroll,
                        status_banner)

SESSION_SIZE = 15  # qo‘shimcha mashqda bir martadagi so‘zlar. Bugungi takror esa chegaralanmaydi: muddati kelgan hamma so‘z so‘raladi
TODAY = "due"
SOURCES = {"Bugungi takror": TODAY, "Xatolar banki": "mistakes", "Yangi so‘zlar": "new", "O‘tilgan so‘zlar": "learned"}


class CardTrainer(ctk.CTkFrame):
    """Bitta mashg‘ulot: start(so‘zlar) boshlaydi, on_finish({so‘z id: birinchi urinishda to‘g‘rimi}) oxirida chaqiriladi."""

    def __init__(self, parent, app, on_finish: Callable[[dict[int, bool]], None], ask_plural: Callable[[], bool] = lambda: False,
                 source: str = "cards") -> None:
        """source: “cards” — takrorlash, “lesson” — yangi so‘zlarni yodlash (kunlik takror hisobiga kirmaydi)."""
        super().__init__(parent, fg_color="transparent")
        self.app, self.db, self._on_finish, self._ask_plural, self._source = app, app.db, on_finish, ask_plural, source
        self._stage = scroll(self)
        self._stage.pack(fill="both", expand=True)
        self._queue: list[dict] = []
        self._results: dict[int, bool] = {}
        self._card: dict | None = None
        self._checked = self._hint_used = False

    @property
    def running(self) -> bool:
        return self._card is not None

    def start(self, words: list[dict]) -> None:
        self._queue, self._total, self._results = list(words), len(words), {}
        self._next()

    def _next(self) -> None:
        clear(self._stage)
        if not self._queue:
            self._card = None
            self._on_finish(dict(self._results))
            return
        word = self._card = self._queue.pop(0)
        self._checked = self._hint_used = False

        progress = plain(self._stage)
        progress.pack(fill="x", padx=4, pady=(4, 10))
        done = len(self._results)
        label(progress, f"{done} / {self._total}", 13, theme.MUTED).pack(side="right", padx=(12, 0))
        line = ctk.CTkProgressBar(progress, height=6)
        line.set(done / self._total)
        line.pack(side="left", fill="x", expand=True)

        box = card(self._stage)
        box.pack(fill="x", padx=4)
        place = f"{word['lesson']}-dars" if word["lesson"] else f"{word['unit']}-suhbat" if word["unit"] else content.TOPICS.get(word["topic"], "")
        note = f"{content.POS[word['pos']]}, {word['level']}, {place}"
        if word["in_mistakes"]:
            note += ", xatolar bankidan"
        label(box, note, 13, theme.MUTED, anchor="center").pack(pady=(26, 6))
        label(box, word["uz"], 32, bold=True, anchor="center", justify="center", wraplength=600).pack(padx=20)
        prompt = "Artikli bilan yozing" if word["pos"] == "n" else "Nemischasini yozing"
        if word["pos"] == "n" and self._ask_plural():
            prompt = "Artikl va ko‘pligi bilan yozing: der Tisch, die Tische"
        label(box, prompt, 14, theme.MUTED, anchor="center").pack(pady=(6, 16))
        self._entry = ctk.CTkEntry(box, height=50, width=420, font=theme.font(20), justify="center")
        self._entry.pack(padx=20)
        UmlautBar(box, self._entry).pack(pady=(10, 14))
        actions = plain(box)
        actions.pack(pady=(0, 26))
        self._hint_button = button(actions, "Yordam", self._hint, kind="ghost", icon="lightbulb", height=44)
        self._hint_button.pack(side="left", padx=4)
        self._main_button = button(actions, "Tekshirish", self._submit, kind="primary", height=44, width=170)
        self._main_button.pack(side="left", padx=4)
        self._answer_box = plain(self._stage)
        self._answer_box.pack(fill="x", padx=4, pady=12)
        bind_enter(self._entry, self._submit)
        focus_soon(self, self._entry)

    def _hint(self) -> None:
        lemma = self._card["lemma"]
        self._hint_used = True
        self._hint_button.configure(text=f"{lemma[0]}{' _' * (len(lemma) - 1)}", state="disabled")
        self._entry.focus_set()

    def _submit(self) -> None:
        if self._checked:
            self._next()
            return
        word, answer = self._card, self._entry.get()
        if not answer.strip():
            self.app.toast("Javobni yozing. Bilmasangiz, “Yordam” tugmasini bosing yoki “?” yozing.")
            return
        check = srs.check_answer(answer, word, self._hint_used, self._ask_plural())
        if check.status == "wrong":
            twin = next((other for other in self.db.synonyms(word) if srs.check_answer(answer, other).is_correct), None)
            if twin:
                self.app.toast(f"“{srs.headword(twin)}” ham to‘g‘ri tarjima, lekin bu kartochkada boshqa so‘z so‘ralgan. Yana urinib ko‘ring.")
                return
        self._checked = True
        first_try = word["id"] not in self._results
        if first_try:
            word = self.db.review_word(word["id"], check.quality, self._source, answer.strip(), check.error_type)
            self._results[word["id"]] = check.is_correct
        if not check.is_correct:
            self._queue.insert(min(4, len(self._queue)), word)  # xato so‘z shu mashqning o‘zida yana keladi
        self._reveal(word, check, first_try)

    def _reveal(self, word: dict, check: srs.AnswerCheck, first_try: bool) -> None:
        self._entry.configure(state="disabled")
        self._hint_button.configure(state="disabled")
        self._main_button.configure(text="Keyingisi")
        status_banner(self._answer_box, check.status, "" if check.message == "To‘g‘ri!" else check.message).pack(fill="x")
        box = card(self._answer_box)
        box.pack(fill="x", pady=(10, 0))
        row = plain(box)
        row.pack(fill="x", padx=18, pady=(14, 2))
        label(row, srs.full_form(word), 20, theme.ARTICLE_COLORS[word["article"]], bold=True).pack(side="left")
        speak = f"{srs.headword(word)}. {word['example_de']}"
        button(row, "Tinglash", lambda: self.app.speak_german(speak), icon="volume-2", height=34).pack(side="right")
        if word["example_de"]:
            WrapLabel(box, word["example_de"], 16).pack(fill="x", padx=18, pady=(4, 0))
            WrapLabel(box, word["example_uz"], 14, theme.MUTED).pack(fill="x", padx=18)
        label(box, self._when(word, check.is_correct, first_try), 13, theme.FAINT).pack(anchor="w", padx=18, pady=(8, 14))
        if self.db.setting("speak_cards") == "1":
            self.app.speak_german(srs.headword(word), quiet=True)
        self._entry.master.focus_set()
        self._main_button.focus_set()
        bind_enter(self._main_button, self._submit)


    def _when(self, word: dict, ok: bool, first_try: bool) -> str:
        """Kartochka tagidagi yozuv: so‘z keyingi safar qachon so‘raladi."""
        if not ok:
            return "Bu so‘z hozir yana bir marta chiqadi."
        if not first_try:
            return "Endi esda qoldi."
        if self._source == "lesson":
            return ""
        day = repeat.next_days(self.db, [word])[word["id"]]
        return f"Keyingi takror: {dates.uz_due(day)}." if day else "Hamma takrori tugadi, bu so‘z boshqa so‘ralmaydi."


def missed_words(parent, db, results: dict[int, bool]) -> None:
    """Mashg‘ulotda xato qilingan so‘zlar ro‘yxati."""
    missed = [db.word(word_id) for word_id, ok in results.items() if not ok]
    if missed:
        WrapLabel(parent, "Xatolar bankiga tushganlar:", 14, theme.MUTED).pack(fill="x", padx=24, pady=(4, 4))
    for word in missed:
        line = plain(parent)
        line.pack(fill="x", padx=24)
        label(line, srs.headword(word), 15, theme.ARTICLE_COLORS[word["article"]], bold=True).pack(side="left")
        label(line, f"  {word['uz']}", 14, theme.MUTED).pack(side="left")


class FlashcardsView(ctk.CTkFrame):
    """Lug‘at bo‘limidagi kartochkalar. Bugungi takrorda tanlov yo‘q: muddati kelgan darslarning hamma so‘zi ketma-ket so‘raladi."""

    def __init__(self, page, app) -> None:
        super().__init__(page, fg_color="transparent")
        self.app, self.db = app, app.db
        bar = plain(self)
        bar.pack(fill="x", pady=(0, 10))
        self._source = menu(bar, list(SOURCES), command=lambda _value: self.start(), width=160)
        self._source.pack(side="left", padx=(0, 10))
        self._plural = ctk.CTkSwitch(bar, text="Ko‘plikni ham so‘rash", font=theme.font(14),
                                     command=lambda: self.db.set_setting("check_plural", self._plural.get()))
        if self.db.setting("check_plural") == "1":
            self._plural.select()
        self._plural.pack(side="right", padx=(10, 0))
        self._filter = TopicFilter(bar, self.start)
        self._rounds = WrapLabel(bar, "", 14, theme.MUTED)
        self.trainer = CardTrainer(self, app, self._summary, lambda: self._plural.get() == 1)
        self._result = scroll(self)

    def refresh(self) -> None:
        if not self.trainer.running:
            self.start()

    def start(self, only: str | None = None) -> None:
        if only is not None:
            self._source.set(next(name for name, code in SOURCES.items() if code == only))
            self._filter.set("", "")
        source = SOURCES[self._source.get()]
        for part in (self._filter, self._rounds):
            part.pack_forget()
        if source == TODAY:
            self._rounds.configure(text=self._today_text())
            self._rounds.pack(side="left", fill="x", expand=True)
        else:
            self._filter.pack(side="left")
        self._result.pack_forget()
        self.trainer.pack(fill="both", expand=True)
        self.trainer.start(self.db.card_session() if source == TODAY else
                           self.db.card_session(self._filter.level, self._filter.topic, source, SESSION_SIZE))

    def _today_text(self) -> str:
        """“Bugun: 3-dars (7-kun), 5-dars (1-kun)”: qaysi darslarning navbati kelgani."""
        rounds = [one for one in repeat.schedule(self.db) if one.is_due and one.kind != repeat.TOPIC]
        if rounds:
            return f"Bugun: {', '.join(f'{one.name} ({one.days[one.number - 1]}-kun)' for one in rounds)}"
        return "Xatolar banki va o‘zingiz qo‘shgan so‘zlar" if self.db.count_words(only=TODAY) else ""

    def _summary(self, results: dict[int, bool]) -> None:
        self.trainer.pack_forget()
        clear(self._result)
        self._result.pack(fill="both", expand=True)
        self.app.refresh_today()
        source = SOURCES[self._source.get()]
        if source == TODAY:
            self._rounds.configure(text=self._today_text())
        box = card(self._result)
        box.pack(fill="x", padx=4, pady=4)
        if results:
            title, note = f"{len(results)} ta so‘zdan {sum(results.values())} tasi birinchi urinishda to‘g‘ri", ""
        elif source == TODAY:
            title, note = "Bugun takrorlanadigan so‘z qolmadi", "Har dars so‘zlari o‘z kunida o‘zi qaytadi, eslab yurishingiz shart emas."
        else:
            title, note = "Bu tanlovda so‘z yo‘q", "Boshqa daraja yoki mavzuni tanlang."
        WrapLabel(box, title, 20, bold=True).pack(fill="x", padx=24, pady=(24, 4))
        if note:
            WrapLabel(box, note, 14, theme.MUTED).pack(fill="x", padx=24)
        missed_words(box, self.db, results)
        actions = plain(box)
        actions.pack(anchor="w", padx=20, pady=(18, 22))
        following = self.app.next_action()
        more = [("Yana 15 ta so‘z", "layers", self.start)] if results and source != TODAY else []
        talk = [("Shu so‘zlar bilan suhbat", "mic", lambda: self.app.open_page("speaking", words=list(results)))] if results else []
        for index, (text, icon_name, command) in enumerate((following, *more, *talk)):
            button(actions, text, command, kind="secondary" if index else "primary", icon=icon_name, height=42).pack(side="left", padx=4)
        if source == TODAY:
            self._coming()

    def _coming(self) -> None:
        """Yaqin kunlarda qaysi darslar qaytishi."""
        days = [(day, [one for one in found if one.kind != repeat.TOPIC]) for day, found in repeat.coming(self.db, 14).items()]
        days = [(day, found) for day, found in days if found][:5]
        if not days:
            return
        box = card(self._result)
        box.pack(fill="x", padx=4, pady=4)
        label(box, "Keyingi takrorlar", 16, bold=True).pack(anchor="w", padx=24, pady=(16, 6))
        for day, found in days:
            row = plain(box)
            row.pack(fill="x", padx=24, pady=2)
            label(row, dates.uz_due(day), 14, theme.ACCENT, width=110).pack(side="left", anchor="n")
            WrapLabel(row, ", ".join(f"{one.name} ({one.days[one.number - 1]}-kun)" for one in found), 14).pack(side="left", fill="x", expand=True)
        plain(box, height=14).pack()
