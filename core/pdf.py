"""Kutubxonasiz PDF yozuvchi: sarlavha, matn va jadval ketma-ket joylanadi, sahifa to‘lsa, keyingisi o‘zi ochiladi.

    page = Pdf("Lug‘at")
    page.heading("1-dars", "12 ta so‘z", url="https://…")      # url bo‘lsa, bosiladigan havola
    page.table([("Nemischa", 0.36), ("O‘zbekcha", 0.28), ("Misol", 0.36)], [[Cell("der Tisch", bold=True), "stol", Cell("Der Tisch ist neu.", note="Stol yangi.")]])
    data = page.bytes()

Shrift faylning ichiga joylanadi: ä, ß, ‘ va kirill harflari har qanday telefon va kompyuterda bir xil ko‘rinadi, matnni qidirsa va nusxalasa ham bo‘ladi.
O‘lchov birligi punkt (1/72 dyuym), y sahifaning tepasidan pastga o‘sadi.
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass
from typing import Iterable, Sequence
from urllib.parse import quote

from core import config
from core.fonts import BOLD, REGULAR, Font, font, wrap

Color = tuple[int, int, int]
BLACK: Color = (0, 0, 0)
GREY: Color = (105, 111, 123)
PALE: Color = (222, 225, 230)
LINK: Color = (26, 86, 190)
ACCENT: Color = (160, 100, 0)
ARTICLE: dict[str, Color] = {"der": (30, 90, 200), "die": (196, 40, 52), "das": (16, 124, 72)}  # Cell(color=ARTICLE[…])

WIDTH, HEIGHT = 595, 842  # A4
LEFT, TOP, BOTTOM = 40, 44, 800
INNER = WIDTH - 2 * LEFT
SIZE, SMALL, GAP = 10, 8.5, 12  # GAP: jadval ustunlari orasi


@dataclass(frozen=True)
class Cell:
    """Jadval katagi. note: tagidagi kichik kulrang izoh, url: bosiladigan havola."""
    text: str
    note: str = ""
    bold: bool = False
    color: Color = BLACK
    url: str = ""


@dataclass(frozen=True)
class _Line:
    text: str
    size: float
    face: str
    color: Color
    url: str

    @property
    def height(self) -> float:
        return self.size * 1.32


def _lines(text: str, width: float, size: float, bold: bool = False, color: Color = BLACK, url: str = "") -> list[_Line]:
    face = BOLD if bold else REGULAR
    return [_Line(line, size, face, LINK if url and color == BLACK else color, url) for part in text.splitlines() for line in wrap(part, width, size, face)]


def _height(lines: Iterable[_Line]) -> float:
    return sum(line.height for line in lines)


class Pdf:
    def __init__(self, title: str) -> None:
        self.title = title
        self._pages: list[list[str]] = []
        self._links: list[list[str]] = []
        self._used: dict[str, dict[int, str]] = {}  # {shrift: {belgi: harf}}
        self._y = 0.0
        self._new_page()
        self._flow(_lines(title, INNER, 20, bold=True))
        self._y += 6

    # --- mazmun -----------------------------------------------------------------------
    def heading(self, text: str, note: str = "", url: str = "") -> None:
        """Bo‘lim sarlavhasi. Sahifa tagida yolg‘iz qolmasligi uchun ostida 60 punkt joy bo‘lishi kerak."""
        lines = _lines(text, INNER, 13, bold=True, color=LINK if url else ACCENT, url=url) + _lines(note, INNER, SMALL, color=GREY)
        if self._y + _height(lines) + 72 > BOTTOM:
            self._new_page()
        elif self._y > TOP:
            self._y += 12
        self._flow(lines)
        self._y += 6

    def text(self, text: str, url: str = "") -> None:
        self._flow(_lines(text, INNER, SIZE, url=url))
        self._y += 4

    def table(self, columns: Sequence[tuple[str, float]], rows: Iterable[Sequence[str | Cell]]) -> None:
        """columns: (sarlavha, kenglik ulushi). Hamma sarlavha bo‘sh bo‘lsa, sarlavha qatori chizilmaydi. Qator ikki sahifaga bo‘linmaydi."""
        whole = sum(share for _title, share in columns)
        places, x = [], float(LEFT)
        for _title, share in columns:
            places.append((x, INNER * share / whole - GAP))
            x += INNER * share / whole
        head = [_lines(title, width, SMALL, bold=True, color=GREY) for (title, _share), (_x, width) in zip(columns, places)]
        started = False
        for row in rows:
            cells = [self._cell(cell if isinstance(cell, Cell) else Cell(cell), width) for cell, (_x, width) in zip(row, places)]
            height = max(map(_height, cells)) + 7
            if not started or self._y + height > BOTTOM:
                if self._y + height + (0 if started else 20) > BOTTOM:
                    self._new_page()
                if any(head):
                    self._row(head, places)
                started = True
            self._box(LEFT, self._y, INNER, 0.5, PALE)
            self._y += 2
            self._row(cells, places)
        self._y += 6

    def bytes(self) -> bytes:
        """Tayyor fayl. Bet raqamlari shu yerda, hammasi nechta ekani ma’lum bo‘lganda yoziladi."""
        for number, page in enumerate(self._pages, 1):
            count = f"{number} / {len(self._pages)}"
            page.append(self._draw(LEFT, 822, _Line(config.APP_NAME, SMALL, REGULAR, GREY, "")))
            page.append(self._draw(WIDTH - LEFT - font(REGULAR).width(count, SMALL), 822, _Line(count, SMALL, REGULAR, GREY, "")))
        return _file(self.title, self._pages, self._links, self._used)

    # --- joylash ------------------------------------------------------------------------
    def _new_page(self) -> None:
        self._pages.append([])
        self._links.append([])
        self._y = TOP

    def _flow(self, lines: list[_Line]) -> None:
        for line in lines:
            if self._y + line.height > BOTTOM:
                self._new_page()
            self._put(LEFT, self._y, [line])
            self._y += line.height

    def _row(self, cells: list[list[_Line]], places: list[tuple[float, float]]) -> None:
        for lines, (x, _width) in zip(cells, places):
            self._put(x, self._y, lines)
        self._y += max(map(_height, cells)) + 5

    @staticmethod
    def _cell(cell: Cell, width: float) -> list[_Line]:
        return _lines(cell.text, width, SIZE, cell.bold, cell.color, cell.url) + _lines(cell.note, width, SMALL, color=GREY)

    def _put(self, x: float, y: float, lines: list[_Line]) -> None:
        for line in lines:
            self._pages[-1].append(self._draw(x, y + line.size, line))
            if line.url:
                right = x + font(line.face).width(line.text, line.size)
                self._links[-1].append(f"<< /Type /Annot /Subtype /Link /Border [0 0 0] /Rect [{x:.1f} {HEIGHT - y - line.height:.1f} {right:.1f} {HEIGHT - y:.1f}] "
                                       f"/A << /S /URI /URI {_address(line.url)} >> >>")
            y += line.height

    def _draw(self, x: float, base: float, line: _Line) -> str:
        letters, used = font(line.face), self._used.setdefault(line.face, {})
        text = "".join(letter if ord(letter) in letters.glyphs else "?" for letter in line.text)
        glyphs = [letters.glyph(letter) for letter in text]
        used.update(zip(glyphs, text))
        return f"BT {_color(line.color)} rg /{line.face} {line.size:g} Tf {x:.2f} {HEIGHT - base:.2f} Td <{''.join(f'{one:04X}' for one in glyphs)}> Tj ET"

    def _box(self, x: float, y: float, width: float, height: float, color: Color) -> None:
        self._pages[-1].append(f"{_color(color)} rg {x:.2f} {HEIGHT - y - height:.2f} {width:.2f} {height:.2f} re f")


# --- fayl tuzilishi ----------------------------------------------------------------------------
def _file(title: str, pages: list[list[str]], links: list[list[str]], used: dict[str, dict[int, str]]) -> bytes:
    objects: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", f"<< /Title {_text(title)} /Producer {_text(config.APP_NAME)} >>".encode()]

    def add(body: str, stream: bytes | None = None) -> int:
        if stream is None:
            objects.append(f"<< {body} >>".encode())
        else:
            packed = zlib.compress(stream)
            objects.append(f"<< {body} /Filter /FlateDecode /Length {len(packed)} >>\nstream\n".encode() + packed + b"\nendstream")
        return len(objects)

    fonts = " ".join(f"/{name} {_font(font(name), letters, add)} 0 R" for name, letters in used.items())
    kids = []
    for page, notes in zip(pages, links):
        content = add("", "\n".join(page).encode())
        kids.append(add(f"/Type /Page /Parent 2 0 R /MediaBox [0 0 {WIDTH} {HEIGHT}] /Resources << /Font << {fonts} >> >> /Contents {content} 0 R /Annots [{' '.join(notes)}]"))
    objects[1] = f"<< /Type /Pages /Count {len(kids)} /Kids [{' '.join(f'{one} 0 R' for one in kids)}] >>".encode()

    result, places = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"), []
    for number, body in enumerate(objects, 1):
        places.append(len(result))
        result += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    table = "".join(f"{place:010d} 00000 n \n" for place in places)
    result += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 3 0 R >>\nstartxref\n{len(result)}\n%%EOF\n".encode()
    return bytes(result)


def _font(face: Font, used: dict[int, str], add) -> int:
    data = add(f"/Length1 {len(face.data)}", face.data)
    about = add(f"/Type /FontDescriptor /FontName /{face.name} /Flags 4 /FontBBox [{' '.join(map(str, face.box))}] /ItalicAngle 0 "
                f"/Ascent {face.ascent} /Descent {face.descent} /CapHeight {face.ascent} /StemV 80 /FontFile2 {data} 0 R")
    widths = " ".join(f"{glyph} [{face.widths[glyph]}]" for glyph in sorted(used))
    inner = add(f"/Type /Font /Subtype /CIDFontType2 /BaseFont /{face.name} /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
                f"/FontDescriptor {about} 0 R /DW 1000 /W [{widths}] /CIDToGIDMap /Identity")
    letters = add("", _letters_map(used))
    return add(f"/Type /Font /Subtype /Type0 /BaseFont /{face.name} /Encoding /Identity-H /DescendantFonts [{inner} 0 R] /ToUnicode {letters} 0 R")


def _letters_map(used: dict[int, str]) -> bytes:
    """Belgidan harfga jadval: nusxa olish va qidirish shu orqali ishlaydi."""
    rows = [f"<{glyph:04X}> <{letter.encode('utf-16-be').hex().upper()}>" for glyph, letter in sorted(used.items())]
    blocks = "\n".join(f"{len(rows[at:at + 100])} beginbfchar\n" + "\n".join(rows[at:at + 100]) + "\nendbfchar" for at in range(0, len(rows), 100))
    return ("/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        "/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        f"{blocks}\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend").encode()


def _color(color: Color) -> str:
    return " ".join(f"{one / 255:.3f}" for one in color)


def _text(text: str) -> str:
    return f"<FEFF{text.encode('utf-16-be').hex().upper()}>"


def _address(url: str) -> str:
    """PDF dagi havola faqat ASCII harflardan iborat bo‘ladi."""
    return "(" + quote(url, safe="%/:?#[]@!$&'*+,;=~").replace("\\", "%5C") + ")"
