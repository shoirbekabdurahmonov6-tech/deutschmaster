"""Kutubxona: tayyor kitoblar, foydalanuvchining o‘z kitoblari va internetdagi bepul manbalar.

Kitoblar core/library.py, o‘z fayllari core/shelf.py, o‘qish oynasi ui/reader.py, PDF esa ui/pdf_view.py da.
"""
from __future__ import annotations

import csv
import webbrowser
from functools import lru_cache
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageDraw

from core import config, ebooks, glossary, library, shelf
from core.library import Book
from core.workbooks import Workbook
from ui import theme
from ui.reader import ReaderView
from ui.widgets import Busy, LevelMenu, Page, WrapLabel, button, callout, card, clear, header, label, plain, scroll
from ui.workbook_view import CheckView, Workbooks

NO_PDF = "PDF ochish uchun bitta kutubxona yetishmayapti. Ilova papkasidagi 1_ORNATISH.bat ni yana bir marta ishga tushiring."
TABS = {"ready": "Tayyor kitoblar", "tasks": "Mashqlar kitobi", "own": "Mening kitoblarim", "free": "Bepul manbalar"}
COVERS = ("#2F5D8C", "#8C4A5E", "#3D7A5F", "#7A5C2E", "#5E4B8C", "#2E7378")  # muqova ranglari, navbat bilan


@lru_cache(maxsize=None)
def cover(icon: str, color: str, width: int = 74, height: int = 100) -> ctk.CTkImage:
    """Kitob muqovasi: rangli varaq, chapida muqova buklami, o‘rtasida rasm."""
    big = 3
    sheet = Image.new("RGBA", (width * big, height * big))
    pen = ImageDraw.Draw(sheet)
    pen.rounded_rectangle((0, 0, width * big - 1, height * big - 1), 7 * big, fill=color)
    pen.rectangle((8 * big, 0, 10 * big, height * big), fill="#00000055")
    path = config.ICONS_DIR / f"{icon}.png"
    mask = Image.open(path if path.exists() else config.ICONS_DIR / "book-open.png").convert("RGBA").getchannel("A").resize((36 * big, 36 * big), Image.LANCZOS)
    sheet.paste(Image.new("RGBA", mask.size, "#FFFFFF"), ((width + 9) * big // 2 - 18 * big, (height // 2 - 18) * big), mask)
    return ctk.CTkImage(light_image=sheet, dark_image=sheet, size=(width, height))


@lru_cache(maxsize=None)
def free_sources() -> tuple[dict, ...]:
    """data_seed/library/manbalar.tsv: yangi manba qo‘shish uchun faylga qator yozing."""
    with (config.SEED_DIR / "library" / "manbalar.tsv").open(encoding="utf-8-sig", newline="") as file:
        return tuple(csv.DictReader(file, delimiter="\t"))


class LibraryPage(Page):
    def build(self) -> None:
        self._books = BooksView(self)
        self._shown: ctk.CTkFrame | None = None
        self.after(700, lambda: self.app.tasks.run(glossary.warm_up))  # avval sahifa chiziladi, keyin lug‘at jadvali tayyorlanadi

    def on_show(self) -> None:
        if self._shown is None or self._shown is self._books:
            self.show_books()

    def on_hide(self) -> None:
        if self._shown is not self._books:
            self._shown.page_left()

    def on_context(self, book: str = "", chapter: int = 1, own: str = "", tab: str = "") -> None:
        row = self.db.book(own) if own else None
        if tab:
            self.show_books(tab)
        elif book:
            self.open_book(library.book(book), chapter)
        elif row:
            self.open_own(row)

    def _swap(self, view: ctk.CTkFrame) -> None:
        self.app.player.stop()
        if self._shown is not None and self._shown is not view:
            self._shown.pack_forget()
            if self._shown is not self._books:
                self.after(50, self._shown.destroy)  # hali chizilayotgan oyna shu zahoti yo‘q qilinsa, CustomTkinter xato beradi
        self._shown = view
        view.pack(fill="both", expand=True)

    def show_books(self, tab: str = "") -> None:
        self._swap(self._books)
        self._books.show_tab(tab) if tab else self._books.refresh()

    def open_book(self, book: Book, chapter: int) -> None:
        self._swap(ReaderView(self, book, chapter))

    def open_workbook(self, book: Workbook) -> None:
        try:
            from ui.pdf_view import WorkbookPdf
        except ImportError:
            self.app.toast(NO_PDF, "bad")
            return
        self._swap(WorkbookPdf(self, book))

    def check_workbook(self, book: Workbook) -> None:
        self._swap(CheckView(self, book))

    def open_own(self, row: dict) -> None:
        """Katta EPUB ochilishi soniyalab cho‘zilishi mumkin, shuning uchun u fonda o‘qiladi."""
        if shelf.is_pdf(row):
            try:
                from ui.pdf_view import PdfView  # pypdfium2 faqat PDF ochilganda yuklanadi
            except ImportError:
                self.app.toast(NO_PDF, "bad")
                return
            self._swap(PdfView(self, row))
            return
        wait = plain(self)
        Busy(wait, "Kitob ochilmoqda…").pack(expand=True)
        wait.page_left = lambda: None
        self._swap(wait)

        def ready(book: Book) -> None:
            if self._shown is wait:
                self._swap(ReaderView(self, book, row["chapter"], row["place"]))

        def failed(error: Exception) -> None:
            if self._shown is wait:
                self.show_books()
            self.app.show_error(error)

        self.app.tasks.run(lambda: shelf.load(row, self.db.level), ready, failed)


class BooksView(ctk.CTkFrame):
    def __init__(self, page: LibraryPage) -> None:
        super().__init__(page, fg_color="transparent")
        self.page, self.app, self.db = page, page.app, page.db
        right = header(self, "Kutubxona")
        self._tabs = ctk.CTkSegmentedButton(right, values=list(TABS.values()), height=36, font=theme.font(14),
                                            command=lambda title: self.show_tab(next(key for key, name in TABS.items() if name == title)))
        self._tabs.pack()
        self._views: dict[str, ctk.CTkFrame] = {}
        self._tab = "ready"

    def show_tab(self, tab: str) -> None:
        if self._tab in self._views:
            self._views[self._tab].pack_forget()
        if tab not in self._views:
            self._views[tab] = {"ready": ReadyBooks, "tasks": Workbooks, "own": OwnBooks, "free": FreeSources}[tab](self)
        self._tab = tab
        self._tabs.set(TABS[tab])
        self._views[tab].pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        self._views[tab].refresh()

    def refresh(self) -> None:
        self.show_tab(self._tab)


# --- tayyor kitoblar ----------------------------------------------------------------------
class ReadyBooks(ctk.CTkFrame):
    def __init__(self, books: BooksView) -> None:
        super().__init__(books, fg_color="transparent")
        self._page, self.db = books.page, books.db
        row = plain(self)
        row.pack(fill="x", padx=6, pady=(0, 10))
        self._level = LevelMenu(row, self.db.level, lambda _level: self.refresh())
        self._level.pack(side="left", padx=(0, 14))
        WrapLabel(row, "Har kitob kursdagi so‘zlarga moslab yozilgan. Notanish so‘zni bossangiz, ma’nosi chiqadi.", 14, theme.MUTED).pack(
            side="left", fill="x", expand=True)
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True)

    def refresh(self) -> None:
        self._level.follow(self.db.level)
        clear(self._body)
        read, level = library.scores(self.db), self._level.get()
        following = library.suggestion(self.db)
        for number, book in enumerate(library.books(level)):
            self._row(book, COVERS[number % len(COVERS)], read.get(book.id, {}), bool(following) and following[0] is book)

    def _row(self, book: Book, color: str, read: dict[int, int], current: bool) -> None:
        box = card(self._body, border_width=2, border_color=theme.ACCENT if current else theme.CARD)
        box.pack(fill="x", padx=6, pady=5)
        ctk.CTkLabel(box, text="", image=cover(book.icon, color)).pack(side="left", padx=(16, 18), pady=14)
        chapter = library.next_chapter(book, read)
        text = "Yana o‘qish" if chapter is None else "Davom etish" if read else "O‘qish"
        button(box, text, lambda: self._page.open_book(book, chapter.number if chapter else 1), kind="primary" if current else "secondary",
               icon="rotate-ccw" if chapter is None else "book-open", height=42, width=130).pack(side="right", padx=18)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, pady=12)
        WrapLabel(texts, book.title, 18, bold=True).pack(fill="x")
        WrapLabel(texts, f"{book.title_uz}{'' if book.title_uz.endswith(('?', '!', '.')) else '.'} {book.about}", 14, theme.MUTED).pack(fill="x", pady=(2, 6))
        facts = f"{len(book.chapters)} bob, {book.size} so‘z"
        if read:
            facts += f"  ·  {len(read)} bob o‘qildi, savollar {round(sum(read.values()) / len(read))} %"
        elif not library.is_ready(book, self.db):
            facts += f"  ·  {book.lesson}-darsdan keyin osonroq bo‘ladi"
        label(texts, facts, 13, theme.GOOD if chapter is None else theme.FAINT).pack(anchor="w")


# --- o‘z kitoblari ---------------------------------------------------------------------------
class OwnBooks(ctk.CTkFrame):
    def __init__(self, books: BooksView) -> None:
        super().__init__(books, fg_color="transparent")
        self._page, self.app, self.db = books.page, books.app, books.db
        row = plain(self)
        row.pack(fill="x", padx=(6, 22), pady=(0, 10))
        self._add = button(row, "Kitob qo‘shish", self._choose, kind="primary", icon="book-plus", height=42)
        self._add.pack(side="right", padx=(14, 0))
        WrapLabel(row, f"{ebooks.FILE_KINDS} fayllar. Ular shu kompyuterda qoladi, bulutga yuborilmaydi.", 14, theme.MUTED).pack(
            side="left", fill="x", expand=True)
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True)

    def refresh(self) -> None:
        clear(self._body)
        rows = shelf.books(self.db)
        if not rows:
            callout(self._body, "Hali kitob qo‘shilmagan. Kompyuteringizdagi nemischa kitob yoki darslikni qo‘shing: istalgan so‘zini bosib ma’nosini "
                    "ko‘rasiz va kartochkaga olasiz.").pack(fill="x", padx=6, pady=4)
        for row in rows:
            self._row(row)

    def _row(self, row: dict) -> None:
        box = card(self._body)
        box.pack(fill="x", padx=6, pady=5)
        kind = Path(row["file"]).suffix.lstrip(".").upper()
        color = COVERS[sum(map(ord, row["title"])) % len(COVERS)]
        ctk.CTkLabel(box, text="", image=cover("file-text" if shelf.is_pdf(row) else "book-open", color, 52, 70)).pack(side="left", padx=(16, 16), pady=12)
        remove = button(box, "", kind="ghost", icon="trash-2", width=40, height=40)
        remove.configure(command=lambda: self._ask_remove(row, remove))
        remove.pack(side="right", padx=(0, 12))
        button(box, "Davom etish" if row["opened_at"] else "Ochish", lambda: self._page.open_own(row), icon="book-open", height=42, width=130).pack(
            side="right", padx=6)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, pady=12)
        WrapLabel(texts, row["title"], 17, bold=True).pack(fill="x")
        share = shelf.share(row)
        place = f"  ·  {row['chapter']} / {row['total']} {shelf.unit(row)}" if row["opened_at"] else ""
        label(texts, f"{row['author'] + '  ·  ' if row['author'] else ''}{kind}{place}", 13, theme.MUTED).pack(anchor="w", pady=(2, 6))
        bar = ctk.CTkProgressBar(texts, height=5, progress_color=theme.GOOD if share >= 0.99 else theme.ACCENT)
        bar.set(share if row["opened_at"] else 0)
        bar.pack(fill="x", padx=(0, 20))

    def _ask_remove(self, row: dict, asked: ctk.CTkButton) -> None:
        """Birinchi bosishda so‘raydi, ikkinchisida javondan oladi. Asl fayl foydalanuvchida qoladi."""
        def remove() -> None:
            shelf.remove(self.db, row["file"])
            self.refresh()

        asked.configure(text="O‘chirilsinmi?", image=None, text_color=theme.BAD, command=remove)
        self.after(4000, lambda: asked.winfo_exists() and asked.configure(
            text="", image=theme.icon("trash-2", 18, theme.MUTED), command=lambda: self._ask_remove(row, asked)))

    def _choose(self) -> None:
        patterns = " ".join(f"*{suffix}" for suffix in shelf.SUFFIXES)
        paths = filedialog.askopenfilenames(parent=self, title="Nemischa kitob faylini tanlang", filetypes=[("Kitoblar", patterns), ("Hamma fayllar", "*.*")])
        if paths:
            self.add([Path(path) for path in paths])

    def add(self, paths: list[Path]) -> None:
        self._add.configure(state="disabled", text="Qo‘shilmoqda…")

        def work() -> tuple[int, list[str]]:
            added, problems = 0, []
            for path in paths:
                try:
                    shelf.add(self.db, path)
                    added += 1
                except (ValueError, OSError) as error:
                    problems.append(f"{path.name}: {error}")
            return added, problems

        def ready(result: tuple[int, list[str]]) -> None:
            added, problems = result
            self._add.configure(state="normal", text="Kitob qo‘shish")
            self.refresh()
            if problems:
                self.app.toast(problems[0], "bad")
            elif added:
                self.app.toast("Kitob javonga qo‘yildi." if added == 1 else f"{added} ta kitob javonga qo‘yildi.", "good")

        self.app.tasks.run(work, ready, self.app.show_error)


# --- bepul manbalar -----------------------------------------------------------------------------
class FreeSources(ctk.CTkFrame):
    def __init__(self, books: BooksView) -> None:
        super().__init__(books, fg_color="transparent")
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True)
        callout(self._body, "Bu saytlar bepul va qonuniy. Yuklab olingan EPUB yoki TXT kitobni “Mening kitoblarim” ga qo‘shsangiz, so‘zlarini bosib o‘qiysiz.").pack(
            fill="x", padx=6, pady=(0, 8))
        for source in free_sources():
            self._row(source)

    def refresh(self) -> None:
        """Ro‘yxat o‘zgarmaydi."""

    def _row(self, source: dict) -> None:
        box = card(self._body)
        box.pack(fill="x", padx=6, pady=5)
        ctk.CTkLabel(box, text=source["level"], font=theme.font(14, bold=True), text_color=theme.ON_ACCENT, fg_color=theme.ACCENT, corner_radius=8,
                     width=64, height=30).pack(side="left", padx=(16, 16), pady=16)
        button(box, "Ochish", lambda: webbrowser.open(source["url"]), icon="external-link", height=40).pack(side="right", padx=16)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, pady=12)
        WrapLabel(texts, source["title"], 16, bold=True).pack(fill="x")
        WrapLabel(texts, source["about"], 14, theme.MUTED).pack(fill="x", pady=(2, 0))
