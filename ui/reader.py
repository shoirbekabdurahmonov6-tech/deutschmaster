"""Kitob o‘qish oynasi: matn, so‘zga bosish, ovozda o‘qish va bob oxiridagi savollar.

Tayyor kitob ham, foydalanuvchining EPUB, FB2 yoki TXT fayli ham shu oynada ochiladi: ikkalasi core/library.py dagi Book ko‘rinishida keladi.
"""
from __future__ import annotations

import tkinter
from typing import TYPE_CHECKING

import customtkinter as ctk

from core import german, library, shelf, tts_stt
from core.library import Book
from ui import theme
from ui.exercise_view import ExerciseView, Results, result_card, score_of
from ui.widgets import auto_hide, button, card, clear, label, menu, plain, scroll
from ui.word_panel import WordPanel
from ui.word_text import word_under

if TYPE_CHECKING:
    from ui.library import LibraryPage

SIZES = (14, 26)  # harf o‘lchami chegarasi
SPEEDS = {"Sekin": 0.75, "Oddiy": 1.0}
LINE_WIDTH = 41  # qatorning eng katta uzunligi, harf o‘lchamiga nisbatan: juda uzun qatorda ko‘z adashadi
FINISHED = 0.985


class ReaderView(ctk.CTkFrame):
    def __init__(self, page: LibraryPage, book: Book, chapter: int = 1, place: float = 0.0) -> None:
        super().__init__(page, fg_color="transparent")
        self._page, self.app, self.db, self.book = page, page.app, page.db, book
        self._own = book.id.startswith(shelf.ID)
        self._zoom = self._get_widget_scaling()
        self._size = int(self.db.setting("reader_size"))
        self._reading = 0  # ovozda o‘qish raqami: 0 — o‘qilmayapti
        self._turn = 0
        self._build_head()
        self._build_foot()
        self._questions = plain(self)
        self._middle = plain(self)
        self._middle.pack(fill="both", expand=True, padx=(22, 24))
        self._panel = WordPanel(self._middle, self.app, before_sound=self.stop_reading)
        self._panel.pack(side="right", fill="y", padx=(14, 0))
        self._build_text()
        self.show_chapter(min(chapter, len(book.chapters)), place)

    # --- oyna -----------------------------------------------------------------------
    def _build_head(self) -> None:
        head = plain(self)
        head.pack(fill="x", padx=22, pady=(18, 10))
        button(head, "", self._back, kind="ghost", icon="arrow-left", width=42, height=42).pack(side="left", padx=(0, 8))
        self._tools = plain(head)
        self._listen = button(self._tools, "Tinglash", self._toggle_reading, icon="headphones", height=38, width=128)
        self._listen.pack(side="left")
        self._speed = ctk.CTkSegmentedButton(self._tools, values=list(SPEEDS), height=34, font=theme.font(13), command=lambda _name: self._speed_changed())
        self._speed.set(next((name for name, speed in SPEEDS.items() if str(speed) == self.db.setting("reader_speed")), "Oddiy"))
        self._speed.pack(side="left", padx=8)
        button(self._tools, "", lambda: self._resize(-1), kind="ghost", icon="zoom-out", width=36, height=36).pack(side="left")
        button(self._tools, "", lambda: self._resize(1), kind="ghost", icon="zoom-in", width=36, height=36).pack(side="left")
        self._names_box = names = plain(head)
        names.pack(side="left", fill="x", expand=True)
        self._tools.pack(side="right", before=names)
        self._title = label(names, self._short(self.book.title, 44), 20, bold=True)
        self._title.pack(anchor="w")
        self._note = label(names, "", 13, theme.MUTED)
        self._note.pack(anchor="w")

    @staticmethod
    def _short(text: str, limit: int) -> str:
        return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"

    def _build_foot(self) -> None:
        self._foot = plain(self)
        self._foot.pack(side="bottom", fill="x", padx=22, pady=(10, 16))
        self._before = button(self._foot, "", lambda: self.show_chapter(self._chapter.number - 1), kind="ghost", icon="chevron-left", width=40)
        self._before.pack(side="left")
        self._names = {f"{one.number}. {self._short(one.title, 34)}": one.number for one in self.book.chapters}
        self._menu = menu(self._foot, list(self._names), command=lambda name: self.show_chapter(self._names[name]), width=290)
        self._menu.pack(side="left", padx=4)
        self._after = button(self._foot, "", lambda: self.show_chapter(self._chapter.number + 1), kind="ghost", icon="chevron-right", width=40)
        self._after.pack(side="left")
        self._finish = button(self._foot, "", self._chapter_read, kind="primary", height=42)
        self._finish.pack(side="right")

    def _build_text(self) -> None:
        sheet = card(self._middle)
        sheet.pack(side="left", fill="both", expand=True)
        self._text = tkinter.Text(sheet, wrap="word", bg=theme.CARD, fg=theme.TEXT, bd=0, highlightthickness=0, cursor="arrow", state="disabled",
                                  width=20, height=6, insertwidth=0, selectbackground=theme.HOVER, selectforeground=theme.TEXT,
                                  inactiveselectbackground=theme.HOVER)
        bar = ctk.CTkScrollbar(sheet, command=self._text.yview)
        self._text.configure(yscrollcommand=auto_hide(bar, theme.CARD))
        bar.pack(side="right", fill="y", padx=(0, 4), pady=8)
        self._text.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=6)
        self._text.tag_configure("title", foreground=theme.ACCENT)
        self._text.tag_configure("now", background=theme.INFO_BG)
        self._text.tag_configure("seen", underline=True, underlinefg=theme.FAINT)
        self._text.tag_configure("over", background=theme.RAISED)
        self._text.tag_configure("picked", background=theme.ACCENT, foreground=theme.ON_ACCENT)
        self._text.bind("<Configure>", lambda _event: self._fit_margins())
        self._text.bind("<Button-1>", self._click)
        self._text.bind("<Motion>", self._hover)
        self._text.bind("<Leave>", lambda _event: self._text.tag_remove("over", "1.0", "end"))
        self._set_fonts()

    def _set_fonts(self) -> None:
        size = round(self._size * self._zoom)
        self._text.configure(font=theme.pixel_font(size), spacing2=round(size * 0.35))
        self._text.tag_configure("body", spacing1=round(size * 0.35), spacing3=round(size * 0.5))
        self._text.tag_configure("title", font=theme.pixel_font(round(size * 1.35), True), spacing1=round(size * 0.6), spacing3=round(size * 0.7))

    def _fit_margins(self) -> None:
        """Keng oynada matn o‘rtada turadi, qatorlar juda uzun bo‘lib ketmaydi."""
        size = self._size * self._zoom
        spare = max(0, self._text.winfo_width() - size * LINE_WIDTH)
        side = round(max(size * 0.9, spare / 2))
        if int(self._text.cget("padx")) != side:
            self._text.configure(padx=side)

    def _resize(self, step: int) -> None:
        size = max(SIZES[0], min(SIZES[1], self._size + step))
        if size != self._size:
            top = self._text.index("@0,0")
            self._size = size
            self.db.set_setting("reader_size", str(size))
            self._set_fonts()
            self._fit_margins()
            self._text.yview(top)

    # --- bob --------------------------------------------------------------------------
    def show_chapter(self, number: int, place: float = 0.0) -> None:
        """place: bobning qaysi qismidan davom etiladi (0 — boshidan)."""
        self.stop_reading()
        self._chapter = self.book.chapter(number)
        self._show_middle()
        paragraphs = self._chapter.paragraphs
        self._sentences = [(line, start, end) for line, text in enumerate(paragraphs, 2) for start, end in german.spans(text)]
        self._picked: tuple[int, int, int] | None = None  # (qator, boshi, oxiri)
        self._over: tuple[int, int, int] | None = None
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.insert("end", f"{self._chapter.title}\n", "title")
        for paragraph in paragraphs:
            self._text.insert("end", f"{paragraph}\n", "body")
        self._text.configure(state="disabled")
        line = 2 + min(len(paragraphs) - 1, int(place * len(paragraphs)))
        self._text.yview(f"{line}.0" if place else "1.0")
        self._show_position()
        if self._own:
            self.db.save_place(self.book.id.removeprefix(shelf.ID), number, place, len(self.book.chapters))

    def _show_position(self) -> None:
        number, total = self._chapter.number, len(self.book.chapters)
        self._menu.set(next(name for name, chapter in self._names.items() if chapter == number))
        self._before.configure(state="normal" if number > 1 else "disabled")
        self._after.configure(state="normal" if number < total else "disabled")
        facts = [self.book.author or "Mening kitobim"] if self._own else [self.book.level, self.book.title_uz]
        self._note.configure(text="  ·  ".join([*facts, f"{self._chapter.size} so‘z"]))
        if self._chapter.questions:
            self._finish.configure(text=f"O‘qib bo‘ldim: {len(self._chapter.questions)} ta savol", image=theme.icon("list-checks", 18, theme.ON_ACCENT))
        else:
            self._finish.configure(text="Bobni o‘qib bo‘ldim", image=theme.icon("check", 18, theme.ON_ACCENT))

    def save_place(self) -> None:
        """Faqat foydalanuvchi kitobi uchun: tayyor kitob boblari qisqa, ularda o‘qilgan boblar soni yetarli."""
        if self._own:
            first, last = self._text.yview()
            top = max(0, int(self._text.index("@0,0").partition(".")[0]) - 2)
            place = 1.0 if last >= FINISHED and first > 0 else top / len(self._chapter.paragraphs)
            self.db.save_place(self.book.id.removeprefix(shelf.ID), self._chapter.number, place, len(self.book.chapters))

    def page_left(self) -> None:
        self.stop_reading()
        self.save_place()

    def _back(self) -> None:
        if self._middle.winfo_manager():
            self.page_left()
            self._page.show_books()
        else:
            self._show_middle()

    def _show_middle(self) -> None:
        if not self._middle.winfo_manager():
            clear(self._questions)
            self._questions.pack_forget()
            self._foot.pack(side="bottom", fill="x", padx=22, pady=(10, 16))
            self._middle.pack(fill="both", expand=True, padx=(22, 24))
            self._tools.pack(side="right", before=self._names_box)

    # --- so‘zga bosish -------------------------------------------------------------------
    def _word_at(self, x: int, y: int) -> tuple[int, int, int] | None:
        """Sichqoncha ostidagi so‘z: (qator, boshi, oxiri). Bo‘sh joy va sarlavhada None."""
        paragraphs = self._chapter.paragraphs
        return word_under(self._text, x, y, lambda line: paragraphs[line - 2] if 2 <= line < len(paragraphs) + 2 else "")

    def _hover(self, event) -> None:
        spot = self._word_at(event.x, event.y)
        if spot != self._over:
            self._over = spot
            self._text.tag_remove("over", "1.0", "end")
            self._text.configure(cursor="hand2" if spot else "arrow")
            if spot:
                self._text.tag_add("over", f"{spot[0]}.{spot[1]}", f"{spot[0]}.{spot[2]}")

    def _click(self, event) -> None:
        spot = self._word_at(event.x, event.y)
        if spot:
            self.pick(*spot)

    def pick(self, line: int, start: int, end: int) -> None:
        """So‘zni belgilaydi va ma’nosini yon ustunda ko‘rsatadi."""
        if self._picked:
            self._text.tag_add("seen", f"{self._picked[0]}.{self._picked[1]}", f"{self._picked[0]}.{self._picked[2]}")
        self._picked = (line, start, end)
        self._text.tag_remove("picked", "1.0", "end")
        self._text.tag_add("picked", f"{line}.{start}", f"{line}.{end}")
        text = self._chapter.paragraphs[line - 2]
        first, last = next((left, right) for left, right in german.spans(text) if left <= start < right)
        self._panel.look(text[start:end], text[first:last], start - first, self.book.words, self.book.level)

    # --- ovozda o‘qish ----------------------------------------------------------------------
    def _toggle_reading(self) -> None:
        if self._reading:
            self.stop_reading()
            return
        self._turn += 1
        self._reading = self._turn
        self._listen.configure(text="To‘xtatish", image=theme.icon("square", 16))
        self._read(self._first_sentence())

    def stop_reading(self) -> None:
        if self._reading:
            self._reading = 0
            self.app.player.stop()
            self._text.tag_remove("now", "1.0", "end")
            self._listen.configure(text="Tinglash", image=theme.icon("headphones", 18))

    def _speed_changed(self) -> None:
        self.db.set_setting("reader_speed", str(SPEEDS[self._speed.get()]))
        if self._reading:
            number = self._now
            self.stop_reading()
            self._turn += 1
            self._reading = self._turn
            self._listen.configure(text="To‘xtatish", image=theme.icon("square", 16))
            self._read(number)

    def _first_sentence(self) -> int:
        """Bosilgan so‘z ko‘rinib turgan bo‘lsa, o‘sha gapdan, bo‘lmasa ekrandagi birinchi gapdan o‘qiladi."""
        top, bottom = (tuple(map(int, self._text.index(spot).split("."))) for spot in ("@0,0", f"@0,{self._text.winfo_height()}"))
        if self._picked and top <= self._picked[:2] <= bottom:
            return next(number for number, (line, start, end) in enumerate(self._sentences) if line == self._picked[0] and start <= self._picked[1] < end)
        return next((number for number, (line, start, _end) in enumerate(self._sentences) if (line, start) >= top), 0)

    def _read(self, number: int) -> None:
        """Gapni o‘qiydi va belgilaydi. Keyingi ikkitasining ovozi oldindan yuklanadi, shunda orada kutish bo‘lmaydi."""
        if number >= len(self._sentences):
            self.stop_reading()
            return
        self._now, reading, started = number, self._reading, []
        phrases = [self._phrase(spot) for spot in self._sentences[number:number + 3]]

        def begun(_data: bytes) -> None:
            started.append(True)
            if reading == self._reading:
                line, start, end = self._sentences[number]
                self._text.tag_remove("now", "1.0", "end")
                self._text.tag_add("now", f"{line}.{start}", f"{line}.{end}")
                self._text.see(f"{line}.{end}")
                self._text.see(f"{line}.{start}")
                self.app.tasks.run(lambda: tts_stt.prefetch(phrases[1:]))

        def ended() -> None:
            if reading == self._reading and self.winfo_exists():
                self._read(number + 1) if started else self.stop_reading()  # ovoz chiqmadi: sababi xabarda aytilgan

        self.app.speak(phrases[:1], begun, ended)

    def _phrase(self, spot: tuple[int, int, int]) -> tts_stt.Phrase:
        line, start, end = spot
        return tts_stt.german_phrase(self._chapter.paragraphs[line - 2][start:end], SPEEDS[self._speed.get()])

    # --- bob oxiri --------------------------------------------------------------------------------
    def _chapter_read(self) -> None:
        self.stop_reading()
        if self._chapter.questions:
            self._show_questions()
            return
        library.finish_chapter(self.db, self.book, self._chapter, 100)
        self.app.refresh_today()
        if self._chapter.number < len(self.book.chapters):
            self.show_chapter(self._chapter.number + 1)
        else:
            self.db.save_place(self.book.id.removeprefix(shelf.ID), self._chapter.number, 1.0, len(self.book.chapters))
            self.app.toast(f"“{self.book.title}” tugadi. Tabriklaymiz!", "good")
            self._page.show_books()

    def _show_questions(self) -> None:
        for part in (self._middle, self._foot, self._tools):
            part.pack_forget()
        clear(self._questions)
        self._questions.pack(fill="both", expand=True, padx=(22, 24), pady=(0, 18))
        view = ExerciseView(self._questions, self.app, self.book.level)
        view.pack(fill="both", expand=True)
        view.start(list(self._chapter.questions), self._answered)

    def _answered(self, results: Results) -> None:
        score, number = score_of(results), self._chapter.number
        library.finish_chapter(self.db, self.book, self._chapter, score)
        self.app.refresh_today()
        clear(self._questions)
        body = scroll(self._questions)
        body.pack(fill="both", expand=True)
        actions = [("Matnga qaytish", "book-open", self._show_middle), ("Kutubxona", "library", self._page.show_books)]
        if number < len(self.book.chapters):
            actions.insert(0, (f"{number + 1}-bobga o‘tish", "arrow-right", lambda: self.show_chapter(number + 1)))
            title = f"{number}-bob tugadi"
        else:
            title = f"“{self.book.title}” kitobini o‘qib bo‘ldingiz!"
        result_card(body, title, f"{len(results)} ta savoldan {sum(ok for _item, ok in results)} tasiga birinchi urinishda to‘g‘ri javob berdingiz.",
                    score, results, actions, earned=round(score * 3 / 100))  # savollar atigi 3–4 ta: bitta xato yulduzlarning hammasini olib qo‘ymasin
