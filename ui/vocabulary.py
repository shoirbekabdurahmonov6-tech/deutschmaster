"""Lug‘at bo‘limi: takrorlash jadvali, ro‘yxat, xatolar banki va so‘z qo‘shish. Kartochkalar flashcards.py da."""
from __future__ import annotations

from datetime import date

import customtkinter as ctk

from core import content, dates, importer, repeat, srs
from ui import theme
from ui.flashcards import FlashcardsView
from ui.handout_view import HandoutView
from ui.widgets import Page, Table, TopicFilter, WrapLabel, button, card, field_label, header, label, plain, set_text, text_value

TABS = {"cards": "Takrorlash", "plan": "Jadval", "list": "Ro‘yxat", "mistakes": "Xatolar banki", "add": "So‘z qo‘shish", "pdf": "PDF"}


class VocabularyPage(Page):
    def build(self) -> None:
        right = header(self, "Lug‘at")
        self._tabs = ctk.CTkSegmentedButton(right, values=list(TABS.values()), height=36, font=theme.font(14),
                                            command=lambda title: self.show_tab(next(k for k, v in TABS.items() if v == title)))
        self._tabs.pack()
        self._views: dict[str, ctk.CTkFrame] = {}
        self._tab = ""
        self.show_tab("cards")

    def show_tab(self, tab: str) -> None:
        builders = {"cards": FlashcardsView, "plan": ScheduleView, "list": WordListView, "mistakes": MistakesView, "add": AddWordView, "pdf": HandoutView}
        if self._tab:
            self._views[self._tab].pack_forget()
        if tab not in self._views:
            self._views[tab] = builders[tab](self, self.app)
        self._tab = tab
        self._tabs.set(TABS[tab])
        self._views[tab].pack(fill="both", expand=True, padx=28, pady=(0, 22))
        self._views[tab].refresh()

    def on_show(self) -> None:
        self._views[self._tab].refresh()

    def on_context(self, tab: str, only: str = "") -> None:
        self.show_tab(tab)
        if tab == "cards" and only:
            self._views["cards"].start(only=only)


def review_state(word: dict, days: dict[int, date | None]) -> str:
    """days: repeat.next_days() natijasi."""
    if word["in_mistakes"]:
        return "Xatolar bankida"
    if word["id"] not in days:
        return "Yangi"
    day = days[word["id"]]
    return dates.uz_due(day).capitalize() if day else "Takrori tugagan"


class ScheduleView(ctk.CTkFrame):
    """Har bir o‘tilgan darsning lug‘ati jadvalda qayerda turgani: nechta takror bajarilgan, keyingisi qachon."""

    def __init__(self, page: VocabularyPage, app) -> None:
        super().__init__(page, fg_color="transparent")
        self.db = app.db
        row = plain(self)
        row.pack(fill="x", pady=(0, 10))
        button(row, "Kunlarni o‘zgartirish", lambda: app.open_page("settings", section="repeat"), icon="calendar-days").pack(side="right", padx=(12, 0))
        self._note = WrapLabel(row, "", 14, theme.MUTED)
        self._note.pack(side="left", fill="x", expand=True)
        self._table = Table(self, [("name", "Dars yoki suhbat mavzusi", 260, True), ("done", "Takrorlar", 100, False),
                                   ("start", "O‘tilgan kuni", 110, False), ("due", "Keyingi takror", 160, False)])
        self._table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        rows = [one for one in repeat.schedule(self.db) if one.kind != repeat.TOPIC]
        days = ", ".join(map(str, self.db.repeat_days(repeat.WORDS)))
        self._note.configure(text=f"Dars so‘zlari yodlangan kundan boshlab {days}-kunlari qaytadi. Bir kunga bir nechta dars to‘g‘ri kelsa, hammasi so‘raladi. "
                                  "Oxirgi takrordan keyin dars boshqa so‘ralmaydi.")
        self._table.fill([(f"{one.kind}-{one.level}-{one.lesson}", (
            f"{one.level}, {one.name}. {one.title}", "●" * one.done + "○" * (one.total - one.done), dates.uz_short(one.start),
            f"{dates.uz_due(one.due)} ({one.days[one.number - 1]}-kun)" if one.due else "tugagan"), "" if one.due else "muted") for one in rows])


class WordListView(ctk.CTkFrame):
    def __init__(self, page: VocabularyPage, app) -> None:
        super().__init__(page, fg_color="transparent")
        self.app, self.db = app, app.db
        row = plain(self)
        row.pack(fill="x", pady=(0, 10))
        self._filter = TopicFilter(row, self.refresh)
        self._filter.pack(side="left")
        self._search = ctk.CTkEntry(row, placeholder_text="Qidirish: nemischa yoki o‘zbekcha", height=36, width=250, font=theme.font(14))
        self._search.pack(side="left", padx=8)
        self._search.bind("<KeyRelease>", lambda _event: self.refresh())
        self._count = label(row, "", 13, theme.MUTED)
        self._count.pack(side="right")

        self._details = card(self)
        self._details.pack(side="bottom", fill="x", pady=(10, 0))
        self._title = label(self._details, "So‘zni tanlang", 16, bold=True)
        self._title.pack(side="left", padx=(16, 14), pady=14)
        self._delete = button(self._details, "O‘chirish", self._remove, kind="danger", icon="trash-2", state="disabled")
        self._delete.pack(side="right", padx=(4, 12))
        self._listen = button(self._details, "Tinglash", self._speak, icon="volume-2", state="disabled")
        self._listen.pack(side="right", padx=4)
        self._example = WrapLabel(self._details, "", 14, theme.MUTED)
        self._example.pack(side="left", fill="x", expand=True, pady=14)

        self._table = Table(self, [("word", "Nemischa", 330, True), ("uz", "O‘zbekcha", 230, True), ("level", "Daraja", 70, False),
                                   ("topic", "Mavzu", 180, False), ("state", "Takror", 130, False)], self._select, lambda _id: self._speak())
        self._table.pack(fill="both", expand=True)
        self._word: dict | None = None

    def refresh(self) -> None:
        words = self.db.words(self._filter.level, self._filter.topic, self._search.get().strip())
        days = repeat.next_days(self.db, words)
        self._table.fill([
            (str(w["id"]), (srs.full_form(w), w["uz"], w["level"], content.TOPICS.get(w["topic"], w["topic"]), review_state(w, days)), w["article"])
            for w in words
        ])
        self._count.configure(text=f"{len(words)} ta so‘z")

    def _select(self, word_id: str) -> None:
        self._word = self.db.word(int(word_id))
        self._title.configure(text=srs.headword(self._word), text_color=theme.ARTICLE_COLORS[self._word["article"]])
        example = f"{self._word['example_de']}  {self._word['example_uz']}" if self._word["example_de"] else ""
        self._example.configure(text=example)
        self._listen.configure(state="normal")
        self._delete.configure(state="normal")

    def _speak(self) -> None:
        if self._word:
            self.app.speak_german(f"{srs.headword(self._word)}. {self._word['example_de']}")

    def _remove(self) -> None:
        if not self._word:
            return
        self.db.delete_word(self._word["id"])
        self.app.toast(f"O‘chirildi: {srs.headword(self._word)}")
        self._word = None
        self._title.configure(text="So‘zni tanlang", text_color=theme.TEXT)
        self._example.configure(text="")
        self._listen.configure(state="disabled")
        self._delete.configure(state="disabled")
        self.refresh()


class MistakesView(ctk.CTkFrame):
    def __init__(self, page: VocabularyPage, app) -> None:
        super().__init__(page, fg_color="transparent")
        self.db = app.db
        row = plain(self)
        row.pack(fill="x", pady=(0, 10))
        self._practice = button(row, "Xatolarni mashq qilish", lambda: page.on_context("cards", "mistakes"), kind="primary", icon="layers")
        self._practice.pack(side="right", padx=(12, 0))
        self._note = WrapLabel(row, "", 14, theme.MUTED)
        self._note.pack(side="left", fill="x", expand=True)
        self._table = Table(self, [("word", "To‘g‘risi", 300, True), ("uz", "O‘zbekcha", 210, True), ("type", "Xato turi", 100, False),
                                   ("answer", "Siz yozgansiz", 200, True), ("times", "Necha marta", 100, False)])
        self._table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        rows = self.db.recent_mistakes()
        self._note.configure(text=(
            f"{len(rows)} ta so‘z. Ketma-ket {srs.MISTAKE_EXIT_STREAK} marta to‘g‘ri yozsangiz, so‘z bankdan chiqadi." if rows else
            "Hozircha xato yo‘q. Kartochkada yoki gap tuzishda xato qilingan so‘zlar shu yerga o‘zi tushadi."))
        self._practice.configure(state="normal" if rows else "disabled")
        self._table.fill([(str(w["id"]), (srs.full_form(w), w["uz"], w["last_type"] or "", w["last_answer"] or "", w["times"]), w["article"])
                          for w in rows])


class AddWordView(ctk.CTkFrame):
    POS = {"Ot": "n", "Fe’l": "v", "Sifat": "a", "Ravish": "d", "Ibora": "x"}
    LIST_HINT = "Har qatorda bitta so‘z: der Tisch, die Tische = stol. Excel’dan nusxa ham bo‘ladi. Daraja va mavzu yuqoridan olinadi."

    def __init__(self, page: VocabularyPage, app) -> None:
        super().__init__(page, fg_color="transparent")
        self.app, self.db = app, app.db
        box = card(self)
        box.pack(anchor="nw", fill="x")
        box.grid_columnconfigure((0, 1), weight=1, uniform="half")

        self._pos = self._cell(box, 0, 0, "So‘z turkumi", lambda parent: ctk.CTkSegmentedButton(
            parent, values=list(self.POS), command=lambda _value: self._toggle_noun(), height=36, font=theme.font(14)))
        self._pos.set("Ot")
        self._article = self._cell(box, 0, 1, "Artikl (ot uchun shart)", lambda parent: ctk.CTkSegmentedButton(
            parent, values=list(srs.ARTICLES), height=36, font=theme.font(14)))
        self._lemma = self._entry(box, 1, 0, "Nemischa so‘z", "Tisch")
        self._plural = self._entry(box, 1, 1, "Ko‘plik shakli (yo‘q bo‘lsa — belgisi)", "Tische")
        self._uz = self._entry(box, 2, 0, "O‘zbekcha tarjima", "stol")
        self._example = self._entry(box, 2, 1, "Misol gap (ixtiyoriy)", "Der Tisch ist neu.")
        self._topic = self._cell(box, 3, 0, "Daraja va mavzu", lambda parent: TopicFilter(
            parent, level=self.db.level, topic="KH", any_level=False, any_topic=False))
        actions = plain(box)
        actions.grid(row=3, column=1, sticky="e", padx=20, pady=(0, 20))
        button(actions, "Lug‘atga qo‘shish", self._save, kind="primary", icon="plus", height=42).pack(side="bottom")
        self._focused = self._lemma
        for entry in (self._lemma, self._plural, self._example):
            entry.bind("<FocusIn>", lambda _event, target=entry: setattr(self, "_focused", target))
        umlauts = plain(self)
        umlauts.pack(anchor="w", pady=12)
        for letter in "äöüßÄÖÜ—":
            button(umlauts, letter, lambda char=letter: self._insert(char), width=34, height=30, corner_radius=8).pack(side="left", padx=(0, 5))
        self._build_list()

    def _build_list(self) -> None:
        box = card(self)
        box.pack(fill="both", expand=True)
        row = plain(box)
        row.pack(fill="x", padx=20, pady=(14, 8))
        self._list_button = button(row, "Ro‘yxatni qo‘shish", self._save_list, icon="plus")
        self._list_button.pack(side="right", padx=(12, 0))
        label(row, "Tayyor ro‘yxatni joylash", 15, bold=True).pack(anchor="w")
        self._list_note = WrapLabel(row, self.LIST_HINT, 13, theme.MUTED)
        self._list_note.pack(fill="x")
        self._list = ctk.CTkTextbox(box, height=60, font=theme.font(14), wrap="none", undo=True)
        self._list.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        self._list.bind("<FocusIn>", lambda _event: setattr(self, "_focused", self._list))

    def _save_list(self) -> None:
        parsed = importer.parse_word_list(text_value(self._list), self._topic.level, self._topic.topic)
        if not parsed.words and not parsed.bad_lines:
            self.app.toast("Avval ro‘yxatni joylang.", "bad")
            return
        added = self.db.add_words(parsed.words)
        known = len(parsed.words) - added
        parts = [f"{added} ta so‘z qo‘shildi"] + ([f"{known} tasi lug‘atda bor edi"] if known else [])
        set_text(self._list, "\n".join(parsed.bad_lines))  # xato qatorlar tuzatish uchun qoladi
        if parsed.bad_lines:
            parts.append(f"{len(parsed.bad_lines)} qatorni tuzatish kerak")
        self._list_note.configure(text=parsed.first_error or self.LIST_HINT, text_color=theme.BAD if parsed.first_error else theme.MUTED)
        self.app.toast(", ".join(parts) + ".", "bad" if parsed.bad_lines else "good")

    @staticmethod
    def _cell(parent, row: int, column: int, title: str, make):
        cell = plain(parent)
        cell.grid(row=row, column=column, sticky="ew", padx=20, pady=(18 if row == 0 else 0, 14))
        field_label(cell, title).pack(anchor="w", pady=(0, 4))
        widget = make(cell)
        widget.pack(anchor="w", fill="x" if isinstance(widget, ctk.CTkEntry) else "none")
        return widget

    def _entry(self, parent, row: int, column: int, title: str, example: str) -> ctk.CTkEntry:
        return self._cell(parent, row, column, title, lambda cell: ctk.CTkEntry(cell, height=40, font=theme.font(15),
                                                                                placeholder_text=f"Masalan: {example}"))

    def _insert(self, char: str) -> None:
        self._focused.insert("insert", char)
        self._focused.focus_set()

    def _toggle_noun(self) -> None:
        state = "normal" if self._pos.get() == "Ot" else "disabled"
        self._article.configure(state=state)
        self._plural.configure(state=state)

    def _save(self) -> None:
        try:
            self.db.add_word(level=self._topic.level, topic=self._topic.topic, pos=self.POS[self._pos.get()], article=self._article.get(),
                             lemma=self._lemma.get(), plural=self._plural.get(), uz=self._uz.get(), example_de=self._example.get())
        except ValueError as error:
            self.app.toast(str(error), "bad")
            return
        self.app.toast(f"Qo‘shildi: {self._lemma.get()}", "good")
        for entry in (self._lemma, self._plural, self._uz, self._example):
            entry.delete(0, "end")
        self._lemma.focus_set()

    def refresh(self) -> None:
        self._lemma.focus_set()
