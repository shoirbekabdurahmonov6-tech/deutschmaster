"""PDF uchun shrift: assets/fonts/ dagi TrueType fayldan harflarning belgisi va kengligi, matnni qatorlarga bo‘lish.

Fayllar Inter shriftining lotin va kirill harflari qoldirilgan nusxasi (litsenziyasi: assets/fonts/Inter-OFL.txt).
"""
from __future__ import annotations

import struct
from functools import lru_cache
from pathlib import Path

from core import config

REGULAR, BOLD = "Inter-Regular", "Inter-Bold"


class Font:
    """TrueType fayldan kerakli qismi. O‘lchovlar harf balandligining mingdan bir ulushida."""

    def __init__(self, path: Path) -> None:
        self.name, self.data = path.stem, path.read_bytes()
        count = struct.unpack_from(">H", self.data, 4)[0]
        tables = {}
        for place in range(count):
            tag, _sum, start, _size = struct.unpack_from(">4sLLL", self.data, 12 + 16 * place)
            tables[tag.decode()] = start
        self.units = struct.unpack_from(">H", self.data, tables["head"] + 18)[0]
        self.box = [self.scaled(one) for one in struct.unpack_from(">4h", self.data, tables["head"] + 36)]
        self.ascent, self.descent = (self.scaled(one) for one in struct.unpack_from(">2h", self.data, tables["hhea"] + 4))
        measured = struct.unpack_from(">H", self.data, tables["hhea"] + 34)[0]
        glyphs = struct.unpack_from(">H", self.data, tables["maxp"] + 4)[0]
        widths = struct.unpack_from(">" + "Hh" * measured, self.data, tables["hmtx"])[::2]
        self.widths = [self.scaled(one) for one in widths] + [self.scaled(widths[-1])] * (glyphs - measured)
        self.glyphs = self._letters(tables["cmap"])

    def scaled(self, value: int) -> int:
        return round(value * 1000 / self.units)

    def _letters(self, start: int) -> dict[int, int]:
        """cmap jadvalining 4-turi: Unicode belgilari kesimlarga bo‘lingan."""
        for place in range(struct.unpack_from(">H", self.data, start + 2)[0]):
            table = start + struct.unpack_from(">L", self.data, start + 8 + 8 * place)[0]
            if struct.unpack_from(">H", self.data, table)[0] == 4:
                break
        else:
            raise ValueError(f"{self.name}: cmap 4-turi yo‘q")
        size = struct.unpack_from(">H", self.data, table + 6)[0] // 2
        ends, starts, deltas, offsets = (struct.unpack_from(f">{size}H", self.data, table + at) for at in (14, 16 + 2 * size, 16 + 4 * size, 16 + 6 * size))
        found = {}
        for part in range(size):
            for code in range(starts[part], min(ends[part], 0xFFFE) + 1):
                glyph = code
                if offsets[part]:
                    glyph = struct.unpack_from(">H", self.data, table + 16 + 6 * size + 2 * part + offsets[part] + 2 * (code - starts[part]))[0]
                    if not glyph:
                        continue
                glyph = (glyph + deltas[part]) & 0xFFFF
                if glyph:
                    found[code] = glyph
        return found

    def glyph(self, letter: str) -> int:
        return self.glyphs.get(ord(letter)) or self.glyphs[ord("?")]

    def width(self, text: str, size: float) -> float:
        return sum(self.widths[self.glyph(letter)] for letter in text) * size / 1000


@lru_cache(maxsize=None)
def font(name: str) -> Font:
    return Font(config.ASSETS_DIR / "fonts" / f"{name}.ttf")


def wrap(text: str, width: float, size: float, face: str = REGULAR) -> list[str]:
    """Matnni kenglikka sig‘adigan qatorlarga bo‘ladi. Qatordan uzun so‘z harflarining orasidan bo‘linadi."""
    letters, lines, line = font(face), [], ""
    for word in text.split():
        longer = f"{line} {word}" if line else word
        if letters.width(longer, size) <= width:
            line = longer
            continue
        if line:
            lines.append(line)
        while letters.width(word, size) > width and len(word) > 1:
            cut = next(end for end in range(len(word) - 1, 0, -1) if end == 1 or letters.width(word[:end], size) <= width)
            lines.append(word[:cut])
            word = word[cut:]
        line = word
    return [*lines, line] if line else lines
