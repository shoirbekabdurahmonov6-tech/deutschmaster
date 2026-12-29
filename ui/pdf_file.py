"""PDF fayl: sahifani rasmga aylantirish va bosilgan joydagi so‘zni gapi bilan topish. Oynasi ui/pdf_view.py da.

PDFium (pypdfium2) bir vaqtda faqat bitta oqimda ishlaydi, shuning uchun unga murojaatlar PdfFile ichidagi qulf bilan navbatga qo‘yiladi.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

from core import german, glossary
from core.library import BookError

GRID = 20_000  # sahifadagi joy shuncha bo‘lakka bo‘lib hisoblanadi
KEEP_TEXTS = 4  # matni xotirada turadigan sahifalar soni
MAX_PIXELS = 12_000_000
HYPHENS = "\u0002\ufffe\u00ad"  # PDFium satr oxirida bo‘lingan so‘zning chizig‘i o‘rniga beradigan belgilar


@dataclass(frozen=True)
class Word:
    """Sahifadagi bosilgan so‘z: matni, gapi, gapdagi o‘rni va rasmdagi to‘rtburchaklari (0..1 ulushlarda)."""
    raw: str
    sentence: str
    start: int
    boxes: tuple[tuple[float, float, float, float], ...]


class PageText:
    """Sahifa matni: satrlar gaplarga ulanadi, har harfning PDF dagi raqami esa saqlanadi."""

    def __init__(self, chars: list[str], rights: list[float]) -> None:
        """chars: PDFium bergan belgilar, rights: har birining o‘ng chekkasi (qisqa satr — xatboshi oxiri)."""
        self.text, self.origin = self._flatten(chars, rights)

    @staticmethod
    def _flatten(chars: list[str], rights: list[float]) -> tuple[str, list[int]]:
        text: list[str] = []
        origin: list[int] = []
        widest = max(rights, default=0.0)
        index = 0
        while index < len(chars):
            if chars[index] in HYPHENS or chars[index] == "-" and chars[index + 1:index + 2] in (["\r"], ["\n"]):
                following = next((place for place in range(index + 1, len(chars)) if not chars[place].isspace()), len(chars))
                upcoming = "".join(chars[following:following + 5])
                if upcoming.startswith(("und ", "oder ")):  # Haus- und Gartenarbeit
                    text += "- "
                    origin += [index, index]
                elif not upcoming[:1].islower():  # U-Bahn
                    text.append("-")
                    origin.append(index)
                index = following
            elif chars[index] not in "\r\n":
                if not (chars[index].isspace() and (not text or text[-1].isspace())):
                    text.append(" " if chars[index].isspace() else chars[index])
                    origin.append(index)
                index += 1
            else:
                following = next((place for place in range(index, len(chars)) if not chars[place].isspace()), len(chars))
                while text and text[-1] == " ":
                    text.pop()
                    origin.pop()
                if text:
                    ended = not "".join(chars[following:following + 1]).islower() and rights[origin[-1]] < widest * 0.8
                    text.append("\n" if ended else " ")
                    origin.append(index)
                index = following
        return "".join(text), origin

    def word_at(self, char: int) -> tuple[str, str, int, list[int]] | None:
        """(so‘z, gap, gapdagi o‘rni, harflarining raqamlari)"""
        place = next((number for number, index in enumerate(self.origin) if index == char), None)
        if place is None:
            return None
        first = self.text.rfind("\n", 0, place) + 1
        last = self.text.find("\n", place)
        block = self.text[first:last if last >= 0 else None]
        word = next((match for match in glossary.WORD.finditer(block) if match.start() <= place - first < match.end()), None)
        if word is None:
            return None
        start, end = next(((start, end) for start, end in german.spans(block) if start <= word.start() < end), (0, len(block)))
        return word.group(), block[start:end], word.start() - start, self.origin[first + word.start():first + word.end()]


class PdfFile:
    """Bitta ochiq PDF. Metodlari fon oqimida chaqiriladi."""

    def __init__(self, path: Path) -> None:
        self._lock = threading.Lock()
        self._texts: OrderedDict[int, PageText] = OrderedDict()
        with self._lock:
            try:
                self._pdf = pdfium.PdfDocument(path)
            except pdfium.PdfiumError as error:
                locked = "password" in str(error).lower()
                raise BookError("Bu PDF parol bilan himoyalangan." if locked else "PDF fayl buzilgan, ochib bo‘lmadi.") from error
            self.pages = len(self._pdf)

    def close(self) -> None:
        with self._lock:
            self._pdf.close()

    def render(self, number: int, width: int) -> Image.Image:
        """Sahifa rasmi, kengligi width piksel. number 0 dan boshlanadi."""
        with self._lock:
            page = self._pdf[number]
            wide, high = page.get_size()
            scale = min(width / wide, (MAX_PIXELS / (wide * high)) ** 0.5)
            return page.render(scale=scale).to_pil().convert("RGB")

    def word_at(self, number: int, x: float, y: float) -> Word | None:
        """x, y: bosilgan joy, sahifa kengligi va balandligiga nisbatan (0..1). Bo‘sh joyda None."""
        with self._lock:
            page = self._pdf[number]
            places = pdfium.PdfPosConv(page, (0, 0, GRID, GRID, 0))  # sahifa burilgan yoki qirqilgan bo‘lsa ham to‘g‘ri hisoblaydi
            textpage = page.get_textpage()
            char = textpage.get_index(*places.to_page(round(x * GRID), round(y * GRID)), 4, 4)
            found = None if char is None else self._text(number, textpage).word_at(char)
            if found is None:
                return None
            raw, sentence, start, chars = found
            return Word(raw, sentence, start, _boxes([textpage.get_charbox(one, loose=True) for one in chars], places))

    def has_text(self, number: int) -> bool:
        """False — sahifa skaner qilingan rasm."""
        with self._lock:
            return self._pdf[number].get_textpage().count_chars() > 0

    def _text(self, number: int, textpage: pdfium.PdfTextPage) -> PageText:
        if number not in self._texts:
            count = textpage.count_chars()
            chars = [chr(pdfium.raw.FPDFText_GetUnicode(textpage, index) or 32) for index in range(count)]
            self._texts[number] = PageText(chars, [0.0 if char.isspace() else textpage.get_charbox(index)[2] for index, char in enumerate(chars)])
            if len(self._texts) > KEEP_TEXTS:
                self._texts.popitem(last=False)
        return self._texts[number]


def _boxes(chars: list[tuple[float, float, float, float]], places: pdfium.PdfPosConv) -> tuple[tuple[float, float, float, float], ...]:
    """Harflarning to‘rtburchaklari satrlar bo‘yicha birlashtiriladi: bo‘lingan so‘z ikki joyda belgilanadi."""
    lines: list[list[float]] = []
    for left, bottom, right, top in chars:
        x1, y1, x2, y2 = (value / GRID for value in (*places.to_bitmap(left, top), *places.to_bitmap(right, bottom)))
        x1, x2, y1, y2 = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
        if lines and y1 < lines[-1][3] and lines[-1][1] < y2:
            box = lines[-1]
            box[:] = min(box[0], x1), min(box[1], y1), max(box[2], x2), max(box[3], y2)
        else:
            lines.append([x1, y1, x2, y2])
    return tuple(tuple(box) for box in lines)
