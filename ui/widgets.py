"""Barcha sahifalarda ishlatiladigan tayyor bo‘laklar."""
from __future__ import annotations

import time
import tkinter
from tkinter import ttk
from typing import Callable, Iterable

import customtkinter as ctk

from core import content
from ui import theme


class Page(ctk.CTkFrame):
    """Har bir bo‘limning asosi. Bo‘lim o‘z vidjetlarini build() da yaratadi."""

    def __init__(self, parent, app) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.app = app
        self.db = app.db
        self.engine = app.engine
        self.build()

    def build(self) -> None:
        raise NotImplementedError

    def open(self, **context) -> None:
        """Sahifa ochildi. context boshqa sahifa so‘ragan aniq joyni bildiradi, uni on_context() ochadi."""
        self.on_show()
        if context:
            self.on_context(**context)

    def on_show(self) -> None:
        """Sahifa ochilganda chaqiriladi (ma’lumotni yangilash uchun)."""

    def on_hide(self) -> None:
        """Boshqa sahifaga o‘tilganda chaqiriladi (ovozni to‘xtatish uchun)."""

    def alive(self) -> bool:
        return bool(self.winfo_exists())


class View(ctk.CTkFrame):
    """Sahifa ichidagi bitta oyna (StackPage) yoki shu oynaning bitta varag‘i (unda parent beriladi)."""

    def __init__(self, page: Page, parent=None) -> None:
        super().__init__(parent or page, fg_color="transparent", corner_radius=0)
        self._page, self.app, self.db = page, page.app, page.db

    def leave(self) -> None:
        """Boshqa oyna yoki sahifaga o‘tilganda chaqiriladi: yozilgan narsa saqlanadi."""


class StackPage(Page):
    """Bir nechta oynali sahifa: birdaniga bittasi ko‘rinadi, har biri birinchi marta kerak bo‘lganda yaratiladi."""

    def build(self) -> None:
        self._views: dict[object, View] = {}
        self._shown: View | None = None

    def open(self, **context) -> None:
        """Kerakli oyna ma’lum bo‘lsa, ro‘yxat behuda chizilmaydi."""
        self.on_context(**context) if context else self.on_show()

    def open_view(self, key: object, make: Callable[[], View]) -> View:
        self.app.player.stop()
        self.on_hide()
        if key not in self._views:
            self._views[key] = make()
        view = self._views[key]
        if self._shown is not view:
            if self._shown is not None:
                self._shown.pack_forget()
            view.pack(fill="both", expand=True)
            self._shown = view
        return view

    def on_hide(self) -> None:
        if self._shown is not None:
            self._shown.leave()


def button(parent, text: str, command: Callable | None = None, kind: str = "secondary", icon: str = "", **options) -> ctk.CTkButton:
    """kind: primary (asosiy amal) | secondary | ghost | danger."""
    looks = {
        "primary": (theme.ACCENT, theme.ACCENT_HOVER, theme.ON_ACCENT),
        "secondary": (theme.RAISED, theme.HOVER, theme.TEXT),
        "ghost": ("transparent", theme.RAISED, theme.MUTED),
        "danger": ("transparent", theme.BAD_BG, theme.BAD),
    }
    fill, hover, color = looks[kind]
    settings = {"height": 38, "width": 0, "font": theme.font(14, bold=kind == "primary"), "fg_color": fill, "hover_color": hover,
                "text_color": color, "corner_radius": 10}
    if icon:
        settings.update(image=theme.icon(icon, 18, color), compound="left")
    settings.update(options)
    return ctk.CTkButton(parent, text=text, command=command, **settings)


def label(parent, text: str = "", size: int = 14, color: str = theme.TEXT, bold: bool = False, **options) -> ctk.CTkLabel:
    settings = {"anchor": "w", "justify": "left", "height": round(size * 1.5), **options}
    return ctk.CTkLabel(parent, text=text, font=theme.font(size, bold), text_color=color, **settings)


class WrapLabel(ctk.CTkLabel):
    """Kengligi o‘zgarganda matnni o‘zi qayta qatorlaydi. pack(fill="x") bilan ishlating."""

    def __init__(self, parent, text: str = "", size: int = 14, color: str = theme.TEXT, bold: bool = False, **options) -> None:
        super().__init__(parent, text=text, font=theme.font(size, bold), text_color=color, anchor="w", justify="left",
                         wraplength=400, height=round(size * 1.5), **options)
        self._last_width = 0
        # CTkLabel.bind ichki matnga ham ulanadi va cheksiz aylanish beradi, shuning uchun faqat tashqi freym kuzatiladi.
        tkinter.Misc.bind(self, "<Configure>", self._rewrap, add="+")

    def _rewrap(self, event) -> None:
        width = int(event.width / self._get_widget_scaling()) - 4
        if width > 40 and abs(width - self._last_width) > 3:
            self._last_width = width
            self.configure(wraplength=width)


def plain(parent, **options) -> ctk.CTkFrame:
    """Ko‘rinmas konteyner. CTkFrame bo‘sh turganda 200x200 joy olmasligi uchun o‘lchami 0."""
    return ctk.CTkFrame(parent, **{"fg_color": "transparent", "width": 0, "height": 0, **options})


def card(parent, **options) -> ctk.CTkFrame:
    return ctk.CTkFrame(parent, **{"fg_color": theme.CARD, "corner_radius": theme.RADIUS, "width": 0, "height": 0, **options})


def auto_hide(bar: ctk.CTkScrollbar, background: str) -> Callable[[str, str], None]:
    """Hammasi ekranga sig‘sa, aylantirish chizig‘i ko‘rinmaydi.

    Sahifa qurilayotganda Tk bu funksiyani o‘nlab marta chaqiradi. Faqat oxirgi qiymat chiziladi, aks holda sahifa sekin ochiladi.
    """
    latest: dict = {"range": (0.0, 1.0), "job": None}

    def update(first: str, last: str) -> None:
        latest["range"] = (float(first), float(last))
        if latest["job"] is None:
            latest["job"] = bar.after(15, apply)

    def apply() -> None:
        latest["job"] = None
        if not bar.winfo_exists():
            return
        start, end = latest["range"]
        bar.set(start, end)
        needed = start > 0 or end < 1
        color, hover = (theme.BORDER, theme.FAINT) if needed else (background, background)
        if bar.cget("button_color") != color:
            bar.configure(button_color=color, button_hover_color=hover)

    return update


def scroll(parent, **options) -> ctk.CTkScrollableFrame:
    """Eni ma’lum bo‘lmaguncha ichidagilar yashirin turadi: aks holda har kartochka avval tor, keyin to‘liq holda ikki marta chiziladi."""
    frame = ctk.CTkScrollableFrame(parent, **{"fg_color": "transparent", "corner_radius": 0, **options})
    canvas, inside = frame._parent_canvas, frame._create_window_id
    canvas.configure(yscrollcommand=auto_hide(frame._scrollbar, options.get("fg_color", theme.BG)))
    canvas.itemconfigure(inside, state="hidden")
    canvas.bind("<Configure>", lambda _event: canvas.itemconfigure(inside, state="normal"), add="+")
    return frame


def scroll_to(frame: ctk.CTkScrollableFrame, share: float) -> None:
    """0 — tepaga, 1 — oxiriga."""
    frame._parent_canvas.yview_moveto(share)


def reveal(widget: tkinter.Misc) -> None:
    """Pastda ochilgan qism ko‘rinib turishi uchun aylantiriladigan sahifa keragicha suriladi. Ko‘rinib turgan bo‘lsa, joyida qoladi."""
    def move() -> None:
        if not widget.winfo_exists():
            return
        canvas = widget.master
        while canvas is not None and not isinstance(canvas, tkinter.Canvas):
            canvas = canvas.master
        if canvas is None:
            return
        whole = canvas.bbox("all")
        hidden = widget.winfo_rooty() + widget.winfo_height() + 12 - canvas.winfo_rooty() - canvas.winfo_height()
        if whole and hidden > 0:
            canvas.yview_moveto((canvas.canvasy(0) - whole[1] + hidden) / max(1, whole[3] - whole[1]))

    widget.after(40, move)  # yangi qismning o‘lchami chizilgandan keyin ma’lum bo‘ladi


class Tile(ctk.CTkFrame):
    """Bosiladigan kartochka: ikonka, sarlavha, izoh va o‘ng chetda yulduzlar yoki qisqa yozuv.

    Foni ham, yozuvlari ham bitta Canvas da: bitta kartochka bitta vidjet, shuning uchun yuzta kartochka ham tez ochiladi.
    """

    def __init__(self, parent, command: Callable[[], None], height: int = 64) -> None:
        super().__init__(parent, fg_color="transparent", corner_radius=0, width=240, height=height)
        self._look = {"title": "", "note": "", "icon": "", "color": theme.MUTED, "earned": 0, "current": False, "locked": False, "tail": "", "quiet": False}
        self._items = {"plate": self._canvas.create_image(0, 0, anchor="nw")}
        self._items.update({name: self._canvas.create_text(0, 0, anchor=anchor) for name, anchor in (("title", "w"), ("note", "w"), ("tail", "e"))})
        self._items.update({name: self._canvas.create_image(0, 0, anchor=anchor) for name, anchor in (("icon", "center"), ("stars", "e"))})
        self._canvas.configure(cursor="hand2")
        self._canvas.bind("<Button-1>", lambda _event: command())
        self._canvas.bind("<Enter>", lambda _event: self._hover(True))
        self._canvas.bind("<Leave>", lambda _event: self._hover(False))
        self._laid, self._inside = (), False  # yozuvlar qaysi o‘lcham (eni, bo‘yi, masshtab) uchun terilgan, sichqoncha ustidami
        tkinter.Misc.bind(self, "<Configure>", lambda _event: self._resized(), add="+")

    def show(self, title: str, note: str, icon: str, color: str = theme.MUTED, earned: int = 0, *, current: bool = False, locked: bool = False,
             quiet: bool = False, tail: str = "") -> None:
        """locked: fonsiz va xira, bosilganda sababi aytiladi. quiet: bajarilgan ish, faqat sarlavhasi xira. tail: o‘ng chetdagi yozuv."""
        self._look = {"title": title, "note": note, "icon": icon, "color": color, "earned": earned, "current": current, "locked": locked, "tail": tail,
                      "quiet": quiet}
        self._arrange()

    def _hover(self, inside: bool) -> None:
        self._inside = inside
        self._paint()

    def _paint(self) -> None:
        if self._laid:
            width, height, zoom = self._laid
            fill = theme.BG if self._look["locked"] else theme.RAISED if self._inside else theme.CARD
            self._plate = theme.plate(width, height, round(theme.RADIUS * zoom), round(2 * zoom), fill, theme.ACCENT if self._look["current"] else theme.CARD)
            self._canvas.itemconfigure(self._items["plate"], image=self._plate.create_scaled_photo_image(1, "dark"))

    def _resized(self) -> None:
        """Tk bitta o‘zgarish haqida bir necha marta xabar beradi, yozuvlar esa faqat o‘lcham haqiqatan o‘zgarganda qayta teriladi."""
        if self._laid != (self.winfo_width(), self.winfo_height(), self._get_widget_scaling()):
            self._arrange()

    def _arrange(self) -> None:
        zoom, look, canvas = self._get_widget_scaling(), self._look, self._canvas
        width, height = self.winfo_width(), self.winfo_height()
        if width < 60:
            return
        self._laid = (width, height, zoom)
        self._paint()
        picture = theme.icon(look["icon"], 24, look["color"])
        stars = theme.stars(look["earned"], 16) if look["earned"] else None
        self._pictures = [image.create_scaled_photo_image(zoom, "dark") if image else "" for image in (picture, stars)]
        canvas.itemconfigure(self._items["icon"], image=self._pictures[0])
        canvas.coords(self._items["icon"], 32 * zoom, height / 2)
        canvas.itemconfigure(self._items["stars"], image=self._pictures[1])
        canvas.coords(self._items["stars"], width - 18 * zoom, height / 2)
        tail = theme.pixel_font(round(13 * zoom), True)
        canvas.itemconfigure(self._items["tail"], text=look["tail"], font=tail, fill=look["color"])
        canvas.coords(self._items["tail"], width - 18 * zoom, height / 2)
        room = width - (62 + (90 if stars else 20)) * zoom - (tail.measure(look["tail"]) + 14 * zoom if look["tail"] else 0)
        for name, size, color, middle in (("title", 15, theme.FAINT if look["locked"] else theme.MUTED if look["quiet"] else theme.TEXT, height / 2 - 10 * zoom),
                                          ("note", 13, theme.FAINT if look["locked"] else theme.MUTED, height / 2 + 11 * zoom)):
            font, text = theme.pixel_font(round(size * zoom), name == "title"), look[name]
            while text and font.measure(text) > room:
                text = text.rstrip("…")[:-1] + "…" if len(text) > 2 else ""
            canvas.itemconfigure(self._items[name], text=text, font=font, fill=color)
            canvas.coords(self._items[name], 62 * zoom, middle)
        for item in self._items.values():
            canvas.tag_raise(item)


class Flow(ctk.CTkFrame):
    """Bolalarini chapdan o‘ngga teradi, sig‘maganini keyingi qatorga o‘tkazadi. Bola qo‘shilgach arrange() chaqiring."""

    def __init__(self, parent, gap: int = 8, **options) -> None:
        super().__init__(parent, **{"fg_color": "transparent", "width": 0, "height": 0, **options})
        self._gap, self._last_width = gap, 0
        tkinter.Misc.bind(self, "<Configure>", self._resized, add="+")

    def _resized(self, event) -> None:
        if abs(event.width - self._last_width) > 2:
            self._last_width = event.width
            self.arrange()

    def arrange(self) -> None:
        self.update_idletasks()  # yangi tugmalarning o‘lchami shundan keyin ma’lum bo‘ladi
        scale = self._get_widget_scaling()
        limit = max(self.winfo_width() / scale, 60)
        x = y = line = 0.0
        for child in self.winfo_children():
            width, height = child.winfo_reqwidth() / scale, child.winfo_reqheight() / scale
            if x and x + width > limit:
                x, y, line = 0.0, y + line + self._gap, 0.0
            child.place(x=x, y=y)
            x, line = x + width + self._gap, max(line, height)
        self.configure(height=round(y + line) or 1)


def clear(frame) -> None:
    """Freymni bo‘shatadi. Aylantirilgan sahifa tepasiga qaytadi: pastda turib qisqarsa, Tk uni ekrandan tashqarida deb qayta o‘lchamaydi va bo‘sh ko‘rinadi."""
    if isinstance(frame, ctk.CTkScrollableFrame):
        scroll_to(frame, 0)
    for child in frame.winfo_children():
        child.destroy()


def short(text: str, size: int) -> str:
    """Uzun matn “…” bilan qisqaradi."""
    return text if len(text) <= size else text[:size - 1].rstrip(" .,:") + "…"


def header(page, title: str, subtitle: str = "") -> ctk.CTkFrame:
    """Sahifa sarlavhasi. O‘ng tomoniga tugma qo‘yish uchun freym qaytaradi."""
    row = plain(page)
    row.pack(fill="x", padx=28, pady=(22, 14))
    right = plain(row)
    right.pack(side="right", anchor="e", padx=(16, 0))
    left = plain(row)
    left.pack(side="left", fill="x", expand=True)
    label(left, title, 24, bold=True).pack(anchor="w")
    if subtitle:
        WrapLabel(left, subtitle, 14, theme.MUTED).pack(fill="x")
    return right


def menu(parent, values: list[str], value: str = "", command: Callable | None = None, width: int = 150) -> ctk.CTkOptionMenu:
    option = ctk.CTkOptionMenu(parent, values=values, command=command, width=width, height=36, font=theme.font(14),
                               dropdown_font=theme.font(14), dynamic_resizing=False)
    option.set(value or values[0])
    return option


def field_label(parent, text: str) -> ctk.CTkLabel:
    return label(parent, text, 13, theme.MUTED)


def status_banner(parent, status: str, extra: str = "") -> ctk.CTkFrame:
    """Holat: To‘g‘ri / Deyarli to‘g‘ri / Xato."""
    title, icon_name, color, background = theme.STATUS[status]
    box = ctk.CTkFrame(parent, fg_color=background, corner_radius=10)
    ctk.CTkLabel(box, text=f"  {title}", image=theme.icon(icon_name, 22, color), compound="left",
                 font=theme.font(17, bold=True), text_color=color).pack(side="left", padx=(14, 10), pady=10)
    if extra:
        WrapLabel(box, extra, 14, theme.TEXT).pack(side="left", fill="x", expand=True, padx=(0, 14), pady=10)
    return box


def callout(parent, text: str, action: str = "", command: Callable | None = None, kind: str = "info") -> ctk.CTkFrame:
    color, background, icon_name = {
        "info": (theme.INFO, theme.INFO_BG, "lightbulb"),
        "warn": (theme.WARN, theme.WARN_BG, "triangle-alert"),
        "bad": (theme.BAD, theme.BAD_BG, "circle-x"),
    }[kind]
    box = ctk.CTkFrame(parent, fg_color=background, corner_radius=10)
    ctk.CTkLabel(box, text="", image=theme.icon(icon_name, 20, color)).pack(side="left", padx=(14, 10), pady=12)
    if action:
        button(box, action, command, height=32).pack(side="right", padx=12, pady=10)
    WrapLabel(box, text, 14).pack(side="left", fill="x", expand=True, padx=(0, 12), pady=12)
    return box


class UmlautBar(ctk.CTkFrame):
    """ä ö ü ß tugmalari. Harfni ko‘rsatilgan maydonning kursor turgan joyiga yozadi."""

    def __init__(self, parent, target) -> None:
        super().__init__(parent, fg_color="transparent")
        for letter in "äöüßÄÖÜ":
            button(self, letter, lambda char=letter: self._insert(target, char), width=34, height=30, corner_radius=8).pack(side="left", padx=(0, 5))

    @staticmethod
    def _insert(target, char: str) -> None:
        target.insert("insert", char)
        target.focus_set()
        target.event_generate("<KeyRelease>")


class WordCounter(ctk.CTkFrame):
    """Jonli so‘z hisoblagich: matn maydonini kuzatadi va maqsadga yaqinligini ko‘rsatadi."""

    def __init__(self, parent, textbox: ctk.CTkTextbox, target: int) -> None:
        super().__init__(parent, fg_color="transparent")
        self._textbox, self._target = textbox, target
        self._text = label(self, "", 14, theme.MUTED)
        self._text.pack(side="left", padx=(0, 10))
        self._bar = ctk.CTkProgressBar(self, width=130, height=8)
        self._bar.pack(side="left")
        for event in ("<KeyRelease>", "<<Paste>>", "<<Cut>>"):
            textbox.bind(event, lambda _event: self.after_idle(self.refresh), add="+")
        self.refresh()

    @property
    def count(self) -> int:
        return len(self._textbox.get("1.0", "end").split())

    def set_target(self, target: int) -> None:
        self._target = target
        self.refresh()

    def refresh(self) -> None:
        share = self.count / self._target
        color = theme.GOOD if 0.9 <= share <= 1.3 else theme.WARN if share > 1.3 else theme.ACCENT
        self._text.configure(text=f"{self.count} / {self._target} so‘z", text_color=color if share >= 0.9 else theme.MUTED)
        self._bar.set(min(1.0, share))
        self._bar.configure(progress_color=color)


class ExamTimer(ctk.CTkFrame):
    """Imtihon taymeri: boshlash, pauza va qayta boshlash. Vaqt tugasa on_end chaqiriladi.

    pausable=False bo‘lsa, tugma ko‘rinmaydi: vaqt haqiqiy imtihondagidek to‘xtamaydi.
    """

    def __init__(self, parent, minutes: int, on_end: Callable[[], None], pausable: bool = True) -> None:
        super().__init__(parent, fg_color="transparent")
        self._on_end = on_end
        self._total = self._left = minutes * 60
        self._running_since: float | None = None
        self._label = ctk.CTkLabel(self, text="", font=theme.font(20, bold=True), image=theme.icon("timer", 20, theme.MUTED),
                                   compound="left", padx=6)
        self._label.pack(side="left", padx=(0, 6))
        self._toggle = button(self, "Boshlash", self.toggle, height=32)
        if pausable:
            self._toggle.pack(side="left")
        self._show_time()

    def reset(self, minutes: int) -> None:
        self._total = self._left = minutes * 60
        self._running_since = None
        self._toggle.configure(text="Boshlash", state="normal")
        self._show_time()

    def start_once(self) -> None:
        """Birinchi harf yozilganda o‘zi boshlanadi. Pauza qilingan taymerga tegmaydi."""
        if self._left == self._total:
            self.start()

    def start(self) -> None:
        if self._running_since is None and self._left > 0:
            self._running_since = time.monotonic()
            self._toggle.configure(text="Pauza")
            self._tick()

    def pause(self) -> None:
        if self._running_since is not None:
            self._left = self.remaining()
            self._running_since = None
            self._toggle.configure(text="Davom")
            self._show_time()

    def toggle(self) -> None:
        self.start() if self._running_since is None else self.pause()

    def remaining(self) -> int:
        passed = time.monotonic() - self._running_since if self._running_since is not None else 0
        return max(0, round(self._left - passed))

    def elapsed(self) -> int:
        return self._total - self.remaining()

    def _show_time(self) -> None:
        left = self.remaining()
        self._label.configure(text=f" {left // 60:02d}:{left % 60:02d}",
                              text_color=theme.BAD if left <= 60 else theme.WARN if left <= 300 else theme.TEXT)

    def _tick(self) -> None:
        if self._running_since is None or not self.winfo_exists():
            return
        self._show_time()
        if self.remaining() <= 0:
            self._left, self._running_since = 0, None
            self._toggle.configure(text="Vaqt tugadi", state="disabled")
            self._on_end()
            return
        self.after(500, self._tick)


class Table(ctk.CTkFrame):
    """Tez jadval (ttk.Treeview). columns: [(kalit, sarlavha, kenglik, cho‘ziladimi)]."""

    def __init__(self, parent, columns: list[tuple[str, str, int, bool]], on_select: Callable[[str], None] | None = None,
                 on_open: Callable[[str], None] | None = None) -> None:
        super().__init__(parent, fg_color=theme.CARD)
        theme.style_tree(self)
        scale = self._get_widget_scaling()
        self.tree = ttk.Treeview(self, columns=[c[0] for c in columns], show="headings", style="Dark.Treeview", selectmode="browse")
        for key, title, width, stretch in columns:
            self.tree.heading(key, text=title, anchor="w")
            self.tree.column(key, width=int(width * scale), minwidth=int(min(width, 60) * scale), stretch=stretch, anchor="w")
        bar = ctk.CTkScrollbar(self, command=self.tree.yview)
        self.tree.configure(yscrollcommand=auto_hide(bar, theme.CARD))
        bar.pack(side="right", fill="y", padx=(0, 4), pady=8)
        self.tree.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=8)
        for article in ("der", "die", "das"):
            self.tree.tag_configure(article, foreground=theme.ARTICLE_COLORS[article])
        self.tree.tag_configure("muted", foreground=theme.FAINT)
        if on_select:
            self.tree.bind("<<TreeviewSelect>>", lambda _event: self.selected() and on_select(self.selected()))
        if on_open:
            self.tree.bind("<Double-1>", lambda _event: self.selected() and on_open(self.selected()))

    def selected(self) -> str:
        chosen = self.tree.selection()
        return chosen[0] if chosen else ""

    def fill(self, rows: list[tuple[str, tuple, str]]) -> None:
        """rows: [(qator id, ustun qiymatlari, teg)]"""
        self.tree.delete(*self.tree.get_children())
        for row_id, values, tag in rows:
            self.tree.insert("", "end", iid=row_id, values=values, tags=(tag,) if tag else ())


class LevelMenu(ctk.CTkFrame):
    """Sahifadagi daraja tanlagichi. get() daraja kodini, any_level rejimida “Barcha darajalar” uchun bo‘sh matn qaytaradi."""
    ANY = "Barcha darajalar"

    def __init__(self, parent, value: str = "", command: Callable[[str], None] | None = None, any_level: bool = False) -> None:
        super().__init__(parent, fg_color="transparent", width=0, height=0)
        self._course_level = value
        names = ([self.ANY] if any_level else []) + list(content.ACTIVE_LEVELS)
        self._menu = menu(self, names, value, lambda _name: command and command(self.get()), width=150 if any_level else 84)
        self._menu.pack()

    def get(self) -> str:
        return "" if self._menu.get() == self.ANY else self._menu.get()

    def set(self, level: str) -> None:
        self._menu.set(level or self.ANY)

    def follow(self, level: str) -> bool:
        """Kursdagi daraja almashgan bo‘lsa, tanlagich ham unga o‘tadi (True). Shu sahifaning o‘zida tanlangani esa saqlanadi."""
        changed = level != self._course_level
        if changed:
            self._course_level = level
            self.set(level)
        return changed


class LevelTabs(LevelMenu):
    """Hamma daraja yonma-yon ko‘rinib turadigan tanlagich, tanlangani sariq. Ishlatilishi LevelMenu bilan bir xil."""

    def __init__(self, parent, value: str = "", command: Callable[[str], None] | None = None) -> None:
        ctk.CTkFrame.__init__(self, parent, fg_color=theme.CARD, corner_radius=10, width=0, height=0)
        self._course_level, self._command, self._tabs = value, command, {}
        self.offer(content.ACTIVE_LEVELS)
        self.set(value)

    def offer(self, levels: Iterable[str]) -> None:
        """Faqat shu darajalar ko‘rinadi."""
        for level in levels:
            if level not in self._tabs:
                self._tabs[level] = button(self, level, lambda value=level: self._pick(value), kind="ghost", width=52, height=34, font=theme.font(15, bold=True))
        for level, tab in self._tabs.items():
            tab.pack_forget()
            if level in levels:
                tab.pack(side="left", padx=3, pady=3)

    def _pick(self, level: str) -> None:
        self.set(level)
        if self._command:
            self._command(level)

    def get(self) -> str:
        return self._level

    def set(self, level: str) -> None:
        self._level = level
        for name, tab in self._tabs.items():
            chosen = name == level
            tab.configure(fg_color=theme.ACCENT if chosen else "transparent", hover_color=theme.ACCENT if chosen else theme.HOVER,
                          text_color=theme.ON_ACCENT if chosen else theme.MUTED)


class TopicFilter(ctk.CTkFrame):
    """Daraja va mavzu tanlagichi. level va topic: kod yoki bo‘sh matn (“Hammasi”)."""

    def __init__(self, parent, on_change: Callable[[], None] | None = None, *, level: str = "", topic: str = "", any_level: bool = True,
                 any_topic: bool = True) -> None:
        super().__init__(parent, fg_color="transparent")
        changed = (lambda _value: on_change()) if on_change else None
        self._level = LevelMenu(self, level, changed, any_level)
        self._level.pack(side="left", padx=(0, 8))
        self.follow = self._level.follow
        topics = (["Barcha mavzular"] if any_topic else []) + list(content.TOPICS.values())
        self._topic = menu(self, topics, content.TOPICS.get(topic, ""), changed, width=215)
        self._topic.pack(side="left")

    @property
    def level(self) -> str:
        return self._level.get()

    @property
    def topic(self) -> str:
        return content.TOPIC_BY_NAME.get(self._topic.get(), "")

    def set(self, level: str, topic: str) -> None:
        self._level.set(level)
        self._topic.set(content.TOPICS.get(topic, "Barcha mavzular"))


class Toast(ctk.CTkFrame):
    """Tepada chiqib, o‘zi yo‘qoladigan qisqa xabar."""

    def __init__(self, root) -> None:
        super().__init__(root, fg_color=theme.RAISED, border_width=1, border_color=theme.BORDER, corner_radius=12)
        self._icon = ctk.CTkLabel(self, text="")
        self._icon.pack(side="left", padx=(16, 8), pady=12)
        self._label = label(self, "", 14, wraplength=560)
        self._label.pack(side="left", padx=(0, 18), pady=12)
        self._job: str | None = None

    def show(self, text: str, kind: str = "info") -> None:
        name, color = {"info": ("lightbulb", theme.INFO), "good": ("circle-check", theme.GOOD), "bad": ("triangle-alert", theme.BAD)}[kind]
        self._icon.configure(image=theme.icon(name, 20, color))
        self._label.configure(text=text)
        self.place(relx=0.58, rely=0, y=16, anchor="n")
        self.lift()
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(3500 if kind != "bad" else 7000, self.hide)

    def hide(self) -> None:
        self._job = None
        self.place_forget()


class Busy(ctk.CTkFrame):
    """AI javobini kutish ko‘rsatkichi. Uzoq kutishda sekundlarni ham ko‘rsatadi."""

    def __init__(self, parent, text: str) -> None:
        super().__init__(parent, fg_color="transparent")
        self._text, self._since = text, time.monotonic()
        self._bar = ctk.CTkProgressBar(self, mode="indeterminate", width=220, height=6)
        self._bar.pack(pady=(24, 10))
        self._label = label(self, text, 14, theme.MUTED, anchor="center")
        self._label.pack(pady=(0, 24))
        self._bar.start()
        self.after(1000, self._tick)

    def _tick(self) -> None:
        if not self.winfo_exists():
            return
        seconds = int(time.monotonic() - self._since)
        self._label.configure(text=f"{self._text} {seconds} s" if seconds >= 3 else self._text)
        self.after(1000, self._tick)


def text_value(box: ctk.CTkTextbox) -> str:
    return box.get("1.0", "end").strip()


def set_text(box: ctk.CTkTextbox, value: str) -> None:
    box.delete("1.0", "end")
    box.insert("1.0", value)


def focus_soon(view: tkinter.Misc, field: tkinter.Misc) -> None:
    """Yangi maydon chizib bo‘lingach kursor unga o‘tadi. Tez bosilib, maydon shu orada almashgan bo‘lsa, hech narsa qilinmaydi."""
    view.after(50, lambda: field.winfo_exists() and field.focus_set())


def bind_enter(widget: tkinter.Misc, command: Callable[[], None]) -> None:
    """Enter yuboradi, Shift+Enter yangi qatorga o‘tadi."""
    def handle(event) -> str | None:
        if event.state & 0x1:
            return None
        command()
        return "break"

    widget.bind("<Return>", handle)
