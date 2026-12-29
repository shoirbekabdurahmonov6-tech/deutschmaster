"""Ranglar, shriftlar va ikonkalar. Butun ilova ko‘rinishi shu faylda boshqariladi."""
from __future__ import annotations

import io
import sys
import tkinter
from functools import lru_cache
from tkinter import font as tkfont
from tkinter import ttk

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageOps

from core import config
from ui import tkfix

BG = "#0F1319"
SIDEBAR = "#131821"
CARD = "#1A202B"
RAISED = "#232B38"
HOVER = "#2C3646"
BORDER = "#303B4C"
TEXT = "#E9EDF3"
MUTED = "#9BA7B8"
FAINT = "#6F7C8F"

ACCENT = "#F4B740"
ACCENT_HOVER = "#FFC95C"
ON_ACCENT = "#1B1405"

GOOD = "#3CCB87"
WARN = "#FF9F55"
BAD = "#F26D78"
INFO = "#5AA9FF"
GOOD_BG = "#17302A"
WARN_BG = "#33271E"
BAD_BG = "#35212A"
INFO_BG = "#1A2A40"

# Artikl ranglari: der ko‘k, die qizil, das yashil. Butun ilovada bir xil.
ARTICLE_COLORS = {"der": "#6DB3FF", "die": "#FF8896", "das": "#5DD6A0", "": TEXT}
STATUS = {
    "correct": ("To‘g‘ri", "circle-check", GOOD, GOOD_BG),
    "minor": ("Deyarli to‘g‘ri", "circle-check", WARN, WARN_BG),
    "wrong": ("Xato", "circle-x", BAD, BAD_BG),
}

RADIUS = 12
PAD = 16


def score_color(score: int) -> str:
    """100 ballik natija rangi: butun ilovada bir xil chegara."""
    return GOOD if score >= 75 else WARN if score >= 50 else BAD


def _pair(color: str) -> list[str]:
    return [color, color]


def setup() -> None:
    """CustomTkinter standart ranglarini shu fayldagi ranglarga almashtiradi."""
    tkfix.apply()
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    theme = ctk.ThemeManager.theme
    accent_button = {"fg_color": _pair(ACCENT), "hover_color": _pair(ACCENT_HOVER), "text_color": _pair(ON_ACCENT),
                     "text_color_disabled": _pair(FAINT), "corner_radius": 10}
    field = {"fg_color": _pair(BG), "border_color": _pair(BORDER), "border_width": 1, "text_color": _pair(TEXT), "corner_radius": 10}
    overrides = {
        "CTk": {"fg_color": _pair(BG)},
        "CTkToplevel": {"fg_color": _pair(BG)},
        "CTkFrame": {"fg_color": _pair(CARD), "top_fg_color": _pair(CARD), "border_color": _pair(BORDER), "corner_radius": RADIUS},
        "CTkButton": accent_button,
        "CTkLabel": {"text_color": _pair(TEXT)},
        "CTkEntry": {**field, "placeholder_text_color": _pair(FAINT)},
        "CTkTextbox": {**field, "scrollbar_button_color": _pair(BORDER), "scrollbar_button_hover_color": _pair(FAINT)},
        "CTkSwitch": {"fg_color": _pair(BORDER), "progress_color": _pair(ACCENT), "button_color": _pair(TEXT),
                      "button_hover_color": _pair("#FFFFFF"), "text_color": _pair(TEXT)},
        "CTkRadioButton": {"fg_color": _pair(ACCENT), "hover_color": _pair(ACCENT_HOVER), "border_color": _pair(FAINT), "text_color": _pair(TEXT)},
        "CTkProgressBar": {"fg_color": _pair(RAISED), "progress_color": _pair(ACCENT)},
        "CTkOptionMenu": {"fg_color": _pair(RAISED), "button_color": _pair(RAISED), "button_hover_color": _pair(HOVER),
                          "text_color": _pair(TEXT), "corner_radius": 10},
        "CTkSegmentedButton": {"fg_color": _pair(BG), "selected_color": _pair(RAISED), "selected_hover_color": _pair(HOVER),
                               "unselected_color": _pair(BG), "unselected_hover_color": _pair(CARD), "text_color": _pair(TEXT),
                               "text_color_disabled": _pair(FAINT), "corner_radius": 10},
        "CTkScrollbar": {"button_color": _pair(BORDER), "button_hover_color": _pair(FAINT)},
        "DropdownMenu": {"fg_color": _pair(RAISED), "hover_color": _pair(HOVER), "text_color": _pair(TEXT)},
        "CTkFont": {"family": font_family(), "size": 14, "weight": "normal"},
    }
    for widget, values in overrides.items():
        theme[widget].update(values)


@lru_cache(maxsize=None)
def font_family() -> str:
    if sys.platform.startswith("win"):
        return "Segoe UI"
    root = tkinter._get_default_root() if tkinter._default_root else None
    installed = set(tkfont.families(root)) if root else set()
    for name in ("Selawik", "Noto Sans", "Open Sans"):
        if name in installed:
            return name
    return "DejaVu Sans"


@lru_cache(maxsize=None)
def font(size: int = 14, bold: bool = False) -> ctk.CTkFont:
    return ctk.CTkFont(family=font_family(), size=size, weight="bold" if bold else "normal")


@lru_cache(maxsize=None)
def pixel_font(pixels: int, bold: bool = False) -> tkfont.Font:
    """Canvas’ga chizish va matn kengligini o‘lchash uchun. Shrift yaratish sekin, shuning uchun har o‘lchami bir marta yaratiladi."""
    return tkfont.Font(family=font_family(), size=-pixels, weight="bold" if bold else "normal")


@lru_cache(maxsize=None)
def icon(name: str, size: int = 18, color: str = TEXT) -> ctk.CTkImage | None:
    """assets/icons dagi oq ikonkani kerakli rangga bo‘yaydi. Fayl bo‘lmasa None (tugma matn bilan qoladi)."""
    path = config.ICONS_DIR / f"{name}.png"
    if not path.exists():
        return None
    mask = Image.open(path).convert("RGBA").getchannel("A")
    tinted = Image.new("RGBA", mask.size, color)
    tinted.putalpha(mask)
    return ctk.CTkImage(light_image=tinted, dark_image=tinted, size=(size, size))


@lru_cache(maxsize=64)
def plate(width: int, height: int, radius: int, line: int, fill: str, edge: str) -> ctk.CTkImage:
    """Burchagi yumaloq kartochka foni, o‘lchamlari ekran piksellarida. Bir xil kartochkalar bitta rasmdan foydalanadi, shuning uchun tez chiziladi."""
    fine = 4  # to‘rt baravar katta chizilib kichraytiriladi: burchaklari silliq chiqadi
    image = Image.new("RGB", (width * fine, height * fine), BG)
    ImageDraw.Draw(image).rounded_rectangle((0, 0, width * fine - 1, height * fine - 1), radius * fine, fill, edge, line * fine)
    return ctk.CTkImage(image.resize((width, height), Image.Resampling.BOX), size=(width, height))


@lru_cache(maxsize=None)
def stars(earned: int, size: int = 16) -> ctk.CTkImage | None:
    """Uchta yulduz bitta rasmda: ro‘yxatda har dars uchun uchta alohida vidjet kerak bo‘lmaydi."""
    path = config.ICONS_DIR / "star-full.png"
    if not path.exists():
        return None
    mask = Image.open(path).convert("RGBA").getchannel("A")
    side = mask.width
    row = Image.new("RGBA", (side * 3, side))
    for number in range(3):
        star = Image.new("RGBA", mask.size, ACCENT if number < earned else BORDER)
        star.putalpha(mask)
        row.paste(star, (number * side, 0))
    return ctk.CTkImage(light_image=row, dark_image=row, size=(size * 3, size))


def photo(data: bytes, width: int, height: int) -> ctk.CTkImage:
    """Internetdan yuklangan rasm (masalan, video muqovasi)."""
    picture = ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), (width * 2, height * 2))
    return ctk.CTkImage(light_image=picture, dark_image=picture, size=(width, height))


def style_tree(widget: tkinter.Misc) -> None:
    """ttk.Treeview uchun tungi ko‘rinish (minglab qatorda ham tez ishlaydi)."""
    scale = ctk.ScalingTracker.get_widget_scaling(widget)
    style = ttk.Style(widget)
    style.theme_use("clam")
    style.configure("Dark.Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, borderwidth=0, relief="flat",
                    rowheight=int(34 * scale), font=(font_family(), -int(14 * scale)))
    style.configure("Dark.Treeview.Heading", background=CARD, foreground=MUTED, borderwidth=0, relief="flat",
                    padding=(int(8 * scale), int(8 * scale)), font=(font_family(), -int(13 * scale)))
    style.map("Dark.Treeview", background=[("selected", HOVER)], foreground=[("selected", TEXT)])
    style.map("Dark.Treeview.Heading", background=[("active", CARD)])
    style.layout("Dark.Treeview", [("Dark.Treeview.treearea", {"sticky": "nswe"})])
