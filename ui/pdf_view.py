"""PDF kitob oynasi: sahifa rasm bo‘lib ko‘rinadi, ustidagi so‘z bosilsa, ma’nosi yon ustunda chiqadi.

Fayl bilan ishlash (ui/pdf_file.py) fon oqimida bajariladi: og‘ir sahifada ham oyna qotmaydi.
"""
from __future__ import annotations

import time
import tkinter
from collections import OrderedDict
from pathlib import Path
from typing import TYPE_CHECKING

import customtkinter as ctk
from PIL import Image, ImageChops, ImageTk

from core import library, shelf
from core.library import Book, BookError, Chapter
from core.workbooks import Workbook
from ui import theme
from ui.pdf_file import PdfFile, Word
from ui.widgets import Busy, auto_hide, bind_enter, button, card, label, plain
from ui.word_panel import WordPanel

if TYPE_CHECKING:
    from ui.library import LibraryPage

ZOOMS = (1.0, 1.25, 1.5, 2.0, 2.6)  # 1 — sahifa kengligi oynaga teng
KEEP_PAGES = 4  # rasmi xotirada turadigan sahifalar soni
MARKER = "#FFD766"
WHEEL_STEP = 110  # sichqoncha g‘ildiragining bir tishi necha piksel suradi
PAUSE = 0.25  # soniya: sahifa oxirida shuncha to‘xtab yana aylantirilsa, keyingisiga o‘tadi


class PdfView(ctk.CTkFrame):
    """O‘quvchining PDF kitobi. Mashqlar kitobi shundan hosil qilinadi (ui/workbook_view.py): faylining joyi, betini eslash va pastki tugma boshqacha."""
    ACTION = ("Shu yergacha o‘qidim", "check")

    def __init__(self, page: LibraryPage, row: dict) -> None:
        super().__init__(page, fg_color="transparent")
        self._page, self.app, self.db, self._row = page, page.app, page.db, row
        self._file: PdfFile | None = None
        self._number, self._zoom, self._at_end = row["chapter"] - 1, 0, False
        self._images: OrderedDict[tuple[int, int], Image.Image] = OrderedDict()
        self._wanted: tuple[int, int] | None = None  # so‘ralgan (sahifa, kengligi)
        self._shown: tuple[int, int] | None = None  # hozir ekrandagisi
        self._pressed: tuple[int, int] | None = None
        self._wheeled = 0.0
        self._jobs: set[tuple[int, int]] = set()
        self._build_head()
        self._build_foot()
        middle = plain(self)
        middle.pack(fill="both", expand=True, padx=(22, 24))
        self._panel = WordPanel(middle, self.app)
        self._panel.pack(side="right", fill="y", padx=(14, 0))
        self._build_canvas(middle)
        self.app.tasks.run(lambda: PdfFile(self._source()), self._opened, self._failed)

    # --- oyna ---------------------------------------------------------------------------
    def _build_head(self) -> None:
        head = plain(self)
        head.pack(fill="x", padx=22, pady=(18, 10))
        button(head, "", self._page.show_books, kind="ghost", icon="arrow-left", width=42, height=42).pack(side="left", padx=(0, 8))
        for name, step in (("zoom-in", 1), ("zoom-out", -1)):
            button(head, "", lambda change=step: self._change_zoom(change), kind="ghost", icon=name, width=38, height=38).pack(side="right")
        title = self._row["title"]
        label(head, title if len(title) <= 60 else title[:58] + "…", 20, bold=True).pack(side="left")

    def _build_foot(self) -> None:
        foot = plain(self)
        foot.pack(side="bottom", fill="x", padx=22, pady=(10, 16))
        button(foot, "", lambda: self.go(self._number - 1), kind="ghost", icon="chevron-left", width=40).pack(side="left")
        self._entry = ctk.CTkEntry(foot, width=62, height=36, font=theme.font(14), justify="center")
        self._entry.pack(side="left", padx=(4, 6))
        bind_enter(self._entry, self._typed)
        self._total = label(foot, "", 14, theme.MUTED)
        self._total.pack(side="left", padx=(0, 4))
        button(foot, "", lambda: self.go(self._number + 1), kind="ghost", icon="chevron-right", width=40).pack(side="left")
        button(foot, self.ACTION[0], self._act, kind="primary", icon=self.ACTION[1], height=42).pack(side="right")

    def _build_canvas(self, middle) -> None:
        sheet = card(middle)
        sheet.pack(side="left", fill="both", expand=True)
        self._canvas = tkinter.Canvas(sheet, bg=theme.CARD, bd=0, highlightthickness=0, cursor="hand2", takefocus=1, yscrollincrement=1)
        bar = ctk.CTkScrollbar(sheet, command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=auto_hide(bar, theme.CARD))
        bar.pack(side="right", fill="y", padx=(0, 4), pady=8)
        self._canvas.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        self._busy = Busy(sheet, "PDF ochilmoqda…")
        self._busy.place(relx=0.5, rely=0.4, anchor="center")
        self._canvas.bind("<Configure>", lambda _event: self._resized())
        self._canvas.bind("<ButtonPress-1>", self._press)
        self._canvas.bind("<B1-Motion>", self._drag)
        self._canvas.bind("<ButtonRelease-1>", self._release)
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self._canvas.bind(event, self._wheel)
        for key, step in (("<Next>", 1), ("<Right>", 1), ("<Prior>", -1), ("<Left>", -1)):
            self._canvas.bind(key, lambda _event, change=step: self.go(self._number + change))
        for key, step in (("<Down>", 1), ("<Up>", -1)):
            self._canvas.bind(key, lambda _event, change=step: self._canvas.yview_scroll(change * WHEEL_STEP, "units"))

    def _opened(self, file: PdfFile) -> None:
        if not self.winfo_exists():
            self.app.tasks.run(file.close)
            return
        self._file = file
        self._total.configure(text=f"/ {file.pages}")
        self._busy.destroy()
        self._canvas.focus_set()
        self.go(min(self._number, file.pages - 1))

    def _source(self) -> Path:
        return shelf.path(self._row["file"])

    def _keep_place(self, number: int) -> None:
        self.db.save_place(self._row["file"], number, 1.0, self._file.pages)

    def _failed(self, error: Exception) -> None:
        self.app.show_error(error)
        if self.winfo_exists():
            self._page.show_books()

    def page_left(self) -> None:
        """O‘qilgan joy har varaqlashda saqlangan, bu yerda qiladigan ish yo‘q."""

    def destroy(self) -> None:
        file, self._file = self._file, None
        super().destroy()
        if file:
            self.app.tasks.run(file.close)

    # --- sahifa ------------------------------------------------------------------------------
    @property
    def _page_width(self) -> int:
        return round(max(200, self._canvas.winfo_width() - 4) * ZOOMS[self._zoom])

    def go(self, number: int, at_end: bool = False) -> None:
        """at_end: orqaga varaqlanganda oldingi sahifaning oxiri ko‘rinadi."""
        if self._file is None or not 0 <= number < self._file.pages:
            return
        self._number, self._at_end = number, at_end
        self._entry.delete(0, "end")
        self._entry.insert(0, str(number + 1))
        self._keep_place(number + 1)
        self._paint()

    def _typed(self) -> None:
        text = self._entry.get().strip()
        if text.isdigit() and self._file:
            self._canvas.focus_set()
            self.go(max(0, min(self._file.pages, int(text)) - 1))

    def _change_zoom(self, step: int) -> None:
        zoom = max(0, min(len(ZOOMS) - 1, self._zoom + step))
        if zoom != self._zoom:
            self._zoom, self._at_end = zoom, False
            self._paint()

    def _resized(self) -> None:
        if self._wanted and self._wanted[1] != self._page_width:
            self._at_end = False
            self._paint()

    def _paint(self) -> None:
        """Tayyor bo‘lsa darhol, bo‘lmasa fonda chizib ko‘rsatadi. Keyingi sahifa oldindan tayyorlanadi."""
        self._wanted = spot = (self._number, self._page_width)
        if spot in self._images:
            self._show(spot)
        else:
            self._prepare(spot)

    def _prepare(self, spot: tuple[int, int]) -> None:
        if spot in self._jobs or spot in self._images or self._file is None or spot[0] >= self._file.pages:
            return
        self._jobs.add(spot)
        file = self._file

        def ready(image: Image.Image) -> None:
            self._jobs.discard(spot)
            self._images[spot] = image
            while len(self._images) > KEEP_PAGES:
                self._images.popitem(last=False)
            if self.winfo_exists() and spot == self._wanted:
                self._show(spot)

        def failed(error: Exception) -> None:
            self._jobs.discard(spot)
            if self.winfo_exists() and spot[0] == self._number:
                self.app.show_error(BookError("Bu sahifani chizib bo‘lmadi. Keyingisiga o‘tib ko‘ring."))

        self.app.tasks.run(lambda: file.render(*spot), ready, failed)

    def _show(self, spot: tuple[int, int]) -> None:
        self._images.move_to_end(spot)
        self._shown, self._image = spot, self._images[spot]
        self._photo, self._marks = ImageTk.PhotoImage(self._image), []
        canvas = self._canvas
        canvas.delete("all")
        canvas.create_image(0, 0, anchor="nw", image=self._photo)
        canvas.configure(scrollregion=(0, 0, self._image.width, self._image.height))
        canvas.xview_moveto(0 if self._zoom == 0 else (1 - 1 / ZOOMS[self._zoom]) / 2)
        canvas.yview_moveto(1 if self._at_end else 0)
        self._prepare((spot[0] + 1, spot[1]))

    # --- sichqoncha --------------------------------------------------------------------------------
    def _wheel(self, event) -> None:
        """Sahifa oxirida biroz to‘xtab yana aylantirilsa, keyingisiga o‘tadi: sensorli panelda bir siltash bir necha sahifani varaqlab yubormaydi."""
        rested, self._wheeled = time.monotonic() - self._wheeled > PAUSE, time.monotonic()
        shift = round(-event.delta / 120 * WHEEL_STEP) if event.delta else WHEEL_STEP if event.num == 5 else -WHEEL_STEP
        first, last = self._canvas.yview()
        if shift > 0 and last >= 0.999:
            if rested:
                self.go(self._number + 1)
        elif shift < 0 and first <= 0.001:
            if rested:
                self.go(self._number - 1, at_end=True)
        else:
            self._canvas.yview_scroll(shift, "units")

    def _press(self, event) -> None:
        self._canvas.focus_set()
        self._canvas.scan_mark(event.x, event.y)
        self._pressed = (event.x, event.y)

    def _drag(self, event) -> None:
        if self._pressed and abs(event.x - self._pressed[0]) + abs(event.y - self._pressed[1]) > 6:
            self._pressed = None
        if self._pressed is None:
            self._canvas.scan_dragto(event.x, event.y, gain=1)

    def _release(self, event) -> None:
        """Joyidan surilmagan bosish — so‘z tanlash."""
        if self._pressed and self._shown and self._file:
            self.pick(self._canvas.canvasx(event.x) / self._image.width, self._canvas.canvasy(event.y) / self._image.height)
        self._pressed = None

    def pick(self, x: float, y: float) -> None:
        file, number = self._file, self._shown[0]

        def find() -> tuple[Word | None, bool]:
            word = file.word_at(number, x, y)
            return word, word is not None or file.has_text(number)

        def ready(found: tuple[Word | None, bool]) -> None:
            word, readable = found
            if not self.winfo_exists() or self._shown is None or number != self._shown[0]:
                return
            if word:
                self._mark(word)
                self._panel.look(word.raw, word.sentence, word.start, None, self.db.level)
            elif not readable:
                self.app.toast("Bu sahifa skaner qilingan rasm: ichida matn yo‘q, shuning uchun so‘zini bosib bo‘lmaydi.")

        self.app.tasks.run(find, ready, self.app.show_error)

    def _mark(self, word: Word) -> None:
        """So‘z ustidan marker yurgizilgandek belgilanadi: sahifaning shu bo‘lagi sariqqa bo‘yaladi."""
        for item, _photo in self._marks:
            self._canvas.delete(item)
        self._marks = []
        for x1, y1, x2, y2 in word.boxes:
            area = (int(x1 * self._image.width) - 1, int(y1 * self._image.height) - 1, int(x2 * self._image.width) + 2, int(y2 * self._image.height) + 2)
            piece = self._image.crop(area)
            photo = ImageTk.PhotoImage(ImageChops.multiply(piece, Image.new("RGB", piece.size, MARKER)))
            self._marks.append((self._canvas.create_image(area[0], area[1], anchor="nw", image=photo), photo))

    # --- kunlik vazifa ----------------------------------------------------------------------------------
    def _act(self) -> None:
        book = Book(shelf.ID + self._row["file"], self.db.level, self._row["title"], "", 0, self._row["author"], "", "file-text", (), ())
        library.finish_chapter(self.db, book, Chapter(self._number + 1, "", ()), 100, shelf.unit(self._row))
        self.app.refresh_today()
        self.app.toast(f"Belgilandi: {self._number + 1}-sahifagacha o‘qidingiz. Keyingi safar shu yerdan ochiladi.", "good")
        self._page.show_books()


class WorkbookPdf(PdfView):
    """Mashqlar kitobining o‘zi: so‘zi bosilsa ma’nosi chiqadi, pastdagi tugma javoblarni tekshirishga olib boradi."""
    ACTION = ("Javoblarni tekshirish", "list-checks")
    PLACE = "workbook_page:"  # sozlama: kitob qaysi betda qolgan

    def __init__(self, page: LibraryPage, book: Workbook) -> None:
        self._book = book
        place = page.db.setting(self.PLACE + book.id)
        super().__init__(page, {"file": "", "title": book.title, "author": "", "chapter": int(place) if place.isdigit() else 1})

    def _source(self) -> Path:
        return self._book.color

    def _keep_place(self, number: int) -> None:
        self.db.set_setting(self.PLACE + self._book.id, str(number))

    def _act(self) -> None:
        self._page.check_workbook(self._book)
