"""Varaq surati: fayldan yoki buferdan ochish, AI uchun kichraytirish, yaqinlashtirib ko‘rish oynasi."""
from __future__ import annotations

import io
import tkinter
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageGrab, ImageOps, ImageTk, UnidentifiedImageError

from ui import theme

MAX_SIDE = 2200  # piksel: qo‘lyozma o‘qiladigan, so‘rov esa yengil bo‘ladigan o‘lcham
QUALITY = 88
PATTERNS = "*.jpg *.jpeg *.png *.webp *.bmp"
UNREADABLE = "Bu surat ochilmadi. JPG yoki PNG surat tanlang. iPhone surati (HEIC) bo‘lsa, avval uni JPG qilib saqlang."


def load(path: Path) -> Image.Image:
    """Suratni to‘g‘ri tomoni bilan ochadi. Fon oqimida chaqiring."""
    try:
        with Image.open(path) as picture:
            return _ready(picture)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise ValueError(UNREADABLE) from error


def from_clipboard() -> Image.Image:
    """Ctrl+C qilingan surat yoki surat fayli."""
    try:
        found = ImageGrab.grabclipboard()
    except (OSError, NotImplementedError) as error:
        raise ValueError("Buferni o‘qib bo‘lmadi. Suratni fayldan tanlang.") from error
    if isinstance(found, Image.Image):
        return _ready(found)
    files = [Path(name) for name in found or [] if Path(name).is_file()]
    if not files:
        raise ValueError("Buferda surat yo‘q. Suratni nusxalang (Ctrl+C) yoki fayldan tanlang.")
    return load(files[0])


def _ready(picture: Image.Image) -> Image.Image:
    picture.draft("RGB", (MAX_SIDE, MAX_SIDE))  # katta JPEG xotirani to‘ldirmaydi
    picture = ImageOps.exif_transpose(picture)
    if picture.mode in ("RGBA", "LA", "P"):
        clear = picture.convert("RGBA")
        picture = Image.alpha_composite(Image.new("RGBA", clear.size, "white"), clear)
    picture = picture.convert("RGB")
    picture.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    return picture


def to_jpeg(picture: Image.Image) -> bytes:
    data = io.BytesIO()
    picture.save(data, "JPEG", quality=QUALITY)
    return data.getvalue()


class PhotoPane(ctk.CTkFrame):
    """Surat: butun holda ko‘rinadi, bosilsa shu joyi yaqinlashadi, bosib surilsa siljiydi, yana bosilsa kichrayadi."""
    ZOOM = 2.6

    def __init__(self, parent, picture: Image.Image, **options) -> None:
        super().__init__(parent, fg_color=theme.CARD, corner_radius=12, **options)
        self._picture, self._near, self._photo = picture, False, None
        self._start = (0, 0)
        self._canvas = tkinter.Canvas(self, bg=theme.CARD, bd=0, highlightthickness=0, cursor="hand2", width=10, height=10)
        self._canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self._canvas.bind("<Configure>", lambda _event: self._show())
        self._canvas.bind("<ButtonPress-1>", self._press)
        self._canvas.bind("<B1-Motion>", lambda event: self._canvas.scan_dragto(event.x, event.y, gain=1) if self._near else None)
        self._canvas.bind("<ButtonRelease-1>", self._release)

    def _size(self) -> tuple[int, int]:
        wide, high = max(1, self._canvas.winfo_width()), max(1, self._canvas.winfo_height())
        scale = min(wide / self._picture.width, high / self._picture.height) * (self.ZOOM if self._near else 1)
        return max(1, round(self._picture.width * scale)), max(1, round(self._picture.height * scale))

    def _show(self, x: float = 0.5, y: float = 0.5) -> None:
        """x, y: ekran o‘rtasiga keladigan joy, surat o‘lchamiga nisbatan (0..1)."""
        size = self._size()
        wide, high = self._canvas.winfo_width(), self._canvas.winfo_height()
        self._photo = ImageTk.PhotoImage(self._picture.resize(size, Image.BILINEAR))
        self._canvas.delete("all")
        self._canvas.scan_mark(0, 0)
        self._canvas.xview_moveto(0)
        self._canvas.yview_moveto(0)
        self._canvas.configure(scrollregion=(0, 0, wide, high))
        left = (wide - size[0]) / 2 if size[0] <= wide else min(0, max(wide - size[0], wide / 2 - x * size[0]))
        top = (high - size[1]) / 2 if size[1] <= high else min(0, max(high - size[1], high / 2 - y * size[1]))
        self._item = self._canvas.create_image(left, top, anchor="nw", image=self._photo)

    def _press(self, event) -> None:
        self._start = (event.x, event.y)
        self._canvas.scan_mark(event.x, event.y)

    def _release(self, event) -> None:
        if abs(event.x - self._start[0]) + abs(event.y - self._start[1]) > 6:
            return  # surildi
        left, top = self._canvas.coords(self._item)
        size = self._size()
        x, y = (self._canvas.canvasx(event.x) - left) / size[0], (self._canvas.canvasy(event.y) - top) / size[1]
        self._near = not self._near
        self._show(min(1, max(0, x)), min(1, max(0, y)))
