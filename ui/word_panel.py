"""Kitobda bosilgan so‘zning ma’nosi: o‘ng tomondagi ustun. O‘qish oynasi (reader.py) va PDF (pdf_view.py) ishlatadi.

Ma’no avval ilova lug‘atidan olinadi (internetsiz, darhol). U yerda bo‘lmasa va kalit kiritilgan bo‘lsa, AI so‘raladi.
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import glossary, srs, tts_stt
from core.glossary import Glossary, Meaning
from ui import theme
from ui.widgets import WrapLabel, button, card, clear, label, plain, scroll

WIDTH = 304
EXAMPLE_LIMIT = 140  # bundan uzun gap kartochkaga misol qilib yozilmaydi


class WordPanel(ctk.CTkFrame):
    def __init__(self, parent, app, before_sound: Callable[[], None] = lambda: None) -> None:
        """before_sound: so‘z yoki gap ovozda aytilishidan oldin chaqiriladi (kitob o‘qilayotgan bo‘lsa, to‘xtaydi)."""
        super().__init__(parent, fg_color=theme.CARD, corner_radius=theme.RADIUS, width=WIDTH)
        self.pack_propagate(False)
        self.app, self.db, self._before_sound = app, app.db, before_sound
        self._body = scroll(self, fg_color=theme.CARD, width=WIDTH - 40)
        self._body.pack(fill="both", expand=True, padx=(6, 2), pady=8)
        self._word_box, self._sentence_box, self._list_box = plain(self._body), plain(self._body), plain(self._body)
        for box in (self._word_box, self._sentence_box, self._list_box):
            box.pack(fill="x", padx=(8, 4))
        self._explained: dict[tuple[str, str], Meaning] = {}
        self._translated: dict[str, dict] = {}
        self.reset()

    def reset(self) -> None:
        """Yangi kitob ochildi: ko‘rilgan so‘zlar ro‘yxati bo‘shaydi."""
        self._request = 0
        self._sentence, self._level = "", self.db.level
        self._seen: dict[tuple[str, str], tuple[dict, str]] = {}  # {(artikl, so‘z): (so‘z, kitobdagi gap)}
        for box in (self._word_box, self._sentence_box, self._list_box):
            clear(box)
        ctk.CTkLabel(self._word_box, text="", image=theme.icon("book-open-text", 30, theme.FAINT)).pack(anchor="w", pady=(10, 8))
        WrapLabel(self._word_box, "Notanish so‘zni bosing: ma’nosi, artikli va shakllari shu yerda chiqadi.", 15, theme.MUTED).pack(fill="x")

    def look(self, raw: str, sentence: str, start: int, own: Glossary | None, level: str) -> None:
        """raw — kitobdagi ko‘rinishi, start — uning gapdagi o‘rni."""
        self._request += 1
        self._raw, self._sentence, self._level = raw, sentence, level
        self._found = glossary.find(sentence, start, own)
        self._show()
        self._show_sentence()

    # --- so‘z --------------------------------------------------------------------------
    def _show(self) -> None:
        """AI shu gapga qarab tushuntirgan bo‘lsa, o‘sha ma’no, bo‘lmasa lug‘atda topilganlari chiqadi."""
        clear(self._word_box)
        explained = self._explained.get((self._raw, self._sentence))
        meanings = [explained] if explained else self._found
        if not meanings:
            self._missing()
            return
        first = meanings[0]
        self._headline(first)
        WrapLabel(self._word_box, first.word["uz"], 18, bold=True).pack(fill="x", pady=(8, 2))
        if first.note:
            WrapLabel(self._word_box, first.note, 13, theme.INFO).pack(fill="x", pady=(2, 0))
        for part in first.parts:
            WrapLabel(self._word_box, f"{srs.headword(part)} — {part['uz']}", 14, theme.MUTED).pack(fill="x", pady=(4, 0))
        for other in meanings[1:]:
            WrapLabel(self._word_box, f"yoki {srs.headword(other.word)} — {other.word['uz']}", 14, theme.MUTED).pack(fill="x", pady=(6, 0))
        if first.is_word:
            self._remember(first.word)
            self._card_button(first.word)
        if self.app.ai_client.has_any_key() and not explained:
            more = button(self._word_box, "Shu gapdagi ma’nosi", kind="ghost", icon="sparkles", height=32)
            more.configure(command=lambda: self._explain(more))
            more.pack(anchor="w", pady=(6, 0))

    def _headline(self, meaning: Meaning) -> None:
        word = meaning.word
        row = plain(self._word_box)
        row.pack(fill="x", pady=(4, 0))
        spoken = srs.headword(word) if word.get("pos") else self._raw
        button(row, "", lambda: self._say(spoken), icon="volume-2", width=38, height=38).pack(side="right", anchor="n")
        WrapLabel(row, srs.headword(word), 21, theme.ARTICLE_COLORS[word["article"]], bold=True).pack(side="left", fill="x", expand=True)
        shapes = f"die {word['plural']}" if word["pos"] == "n" and word["plural"] not in ("", srs.NO_PLURAL) else word["forms"] if word["pos"] == "v" else ""
        if shapes:
            WrapLabel(self._word_box, shapes, 14, theme.MUTED).pack(fill="x")

    def _missing(self) -> None:
        WrapLabel(self._word_box, self._raw, 21, bold=True).pack(fill="x", pady=(4, 6))
        if self.app.ai_client.has_any_key():
            self._explain()
            return
        WrapLabel(self._word_box, "Lug‘atda topilmadi. Ism yoki joy nomi bo‘lishi mumkin. Bunday so‘zlarni AI tushuntiradi: buning uchun bepul kalit kerak.",
                  14, theme.MUTED).pack(fill="x")
        button(self._word_box, "Kalit kiritish", lambda: self.app.open_page("settings"), icon="key-round", height=34).pack(anchor="w", pady=(10, 0))

    def _explain(self, asked: ctk.CTkButton | None = None) -> None:
        """AI so‘zni shu gapga qarab tushuntiradi. Kutilayotganda boshqa so‘z bosilsa, javob tashlab yuboriladi."""
        if asked:
            asked.destroy()
        request, raw, sentence, level = self._request, self._raw, self._sentence, self._level
        wait = WrapLabel(self._word_box, "AI tushuntirmoqda…", 14, theme.MUTED)
        wait.pack(fill="x", pady=(8, 0))

        def ready(found: dict) -> None:
            note = found.pop("note")
            self._explained[raw, sentence] = Meaning({"level": level, **found}, note)
            if self.winfo_exists() and request == self._request:
                self._show()

        def failed(error: Exception) -> None:
            if self.winfo_exists() and request == self._request:
                wait.configure(text=str(error), text_color=theme.WARN)

        self.app.tasks.run(lambda: self.app.engine.explain_word(raw, sentence, level), ready, failed)

    # --- kartochka -----------------------------------------------------------------------
    def _card_button(self, word: dict) -> None:
        known = self.db.is_card(word)
        add = button(self._word_box, "Kartochkalarda bor" if known else "Kartochkaga qo‘shish", icon="check" if known else "plus", height=36,
                     state="disabled" if known else "normal")

        def save() -> None:
            self._collect([(word, self._sentence)])
            add.configure(text="Kartochkalarda bor", image=theme.icon("check", 18, theme.GOOD), state="disabled")

        add.configure(command=save)
        add.pack(anchor="w", pady=(12, 0))

    def _collect(self, chosen: list[tuple[dict, str]]) -> None:
        try:
            for word, sentence in chosen:
                self.db.collect_word(word, word.get("level") or self._level, sentence if len(sentence) <= EXAMPLE_LIMIT else "")
        except ValueError as error:
            self.app.show_error(error)
            return
        self.app.toast("Bugungi kartochkalarga qo‘shildi: " + (srs.headword(chosen[0][0]) if len(chosen) == 1 else f"{len(chosen)} ta so‘z"), "good")
        self._show_seen()

    def _remember(self, word: dict) -> None:
        key = (word["article"], word["lemma"])
        self._seen = {key: (word, self._sentence), **{other: row for other, row in self._seen.items() if other != key}}
        self._show_seen()

    def _show_seen(self) -> None:
        clear(self._list_box)
        if len(self._seen) < 2:
            return
        fresh = [row for row in self._seen.values() if not self.db.is_card(row[0])]
        label(self._list_box, f"Qaragan so‘zlaringiz: {len(self._seen)}", 14, theme.MUTED).pack(anchor="w", pady=(18, 4))
        for word, _sentence in list(self._seen.values())[:12]:
            WrapLabel(self._list_box, f"{srs.headword(word)} — {word['uz']}", 14, theme.ARTICLE_COLORS[word["article"]]).pack(fill="x", pady=1)
        if len(fresh) > 1:
            button(self._list_box, f"{len(fresh)} tasini kartochkaga qo‘shish", lambda: self._collect(fresh), icon="layers", height=34).pack(anchor="w", pady=(10, 6))

    # --- gap -------------------------------------------------------------------------------
    def _show_sentence(self) -> None:
        clear(self._sentence_box)
        box = card(self._sentence_box, fg_color=theme.BG)
        box.pack(fill="x", pady=(16, 0))
        WrapLabel(box, self._sentence, 14).pack(fill="x", padx=12, pady=(10, 4))
        row = plain(box)
        row.pack(fill="x", padx=6, pady=(0, 8))
        button(row, "", lambda sentence=self._sentence: self._say(sentence), kind="ghost", icon="volume-2", width=36, height=32).pack(side="left")
        if self._sentence in self._translated:
            self._show_translation(box, self._translated[self._sentence])
        elif self.app.ai_client.has_any_key():
            translate = button(row, "Tarjimasi", kind="ghost", icon="languages", height=32)
            translate.configure(command=lambda: self._translate(box, translate))
            translate.pack(side="left")

    def _translate(self, box, asked) -> None:
        sentence, level = self._sentence, self._level
        asked.configure(state="disabled", text="Tarjima qilinmoqda…")

        def ready(found: dict) -> None:
            self._translated[sentence] = found
            if box.winfo_exists():
                asked.destroy()
                self._show_translation(box, found)

        def failed(error: Exception) -> None:
            if box.winfo_exists():
                asked.configure(state="normal", text="Tarjimasi")
                self.app.show_error(error)

        self.app.tasks.run(lambda: self.app.engine.translate(sentence, level), ready, failed)

    @staticmethod
    def _show_translation(box, found: dict) -> None:
        WrapLabel(box, found["uz"], 14, theme.ACCENT).pack(fill="x", padx=12, pady=(0, 4 if found["note"] else 10))
        if found["note"]:
            WrapLabel(box, found["note"], 13, theme.MUTED).pack(fill="x", padx=12, pady=(0, 10))

    def _say(self, text: str) -> None:
        self._before_sound()
        self.app.speak([tts_stt.german_phrase(text)])
