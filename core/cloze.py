"""Matnni to‘ldirish: har darsning bitta kichik matni bor, undan 4–5 ta so‘z tushirib qoldiriladi.

Matnlar data_seed/cloze/<daraja>.md da:

    ## 7 | Die Fragen                       dars raqami va sarlavha
    > Anna fragt: „[Woher] kommst du?“      matn, tushiriladigan so‘z kvadrat qavsda ([wohne/lebe]: ikkalasi ham to‘g‘ri)
    + wer, nein                             ortiqcha so‘zlar: hech bir bo‘sh joyga mos kelmaydi
    = Anna so‘raydi: “Qayerdansan?”         butun matnning tarjimasi

Dars sinovi faqat matn to‘ldirilgandan keyin ochiladi (core/progress.py). Mavzu takrorlanganda matn yana keladi (core/repeat.py).
"""
from __future__ import annotations

import logging
import random
import re
from dataclasses import dataclass
from functools import lru_cache

from core import config, german
from core.items import GAP, Item

log = logging.getLogger(__name__)
GAPS = (4, 5)  # bitta matndagi bo‘sh joylar soni: eng kami va eng ko‘pi
WORD = re.compile(r"\[([^\[\]]+)\]")
SINGLE = 4  # bo‘sh joy keyin alohida savol bo‘lib qaytganda yonida kamida shuncha so‘z ko‘rinadi


@dataclass(frozen=True)
class Cloze:
    level: str
    lesson: int
    title: str
    parts: tuple[str, ...]  # bo‘sh joylar orasidagi matn, bo‘sh joylardan bitta ko‘p
    gaps: tuple[Item, ...]  # har bo‘sh joy alohida savol ham: xato qilingani keyin shu gapi bilan qaytadi
    extra: tuple[str, ...]
    uz: str

    @property
    def text(self) -> str:
        """Hamma so‘zi joyida turgan matn."""
        return _join(self.parts, [gap.answers[0] for gap in self.gaps])

    def bank(self, seed: int | None = None) -> list[str]:
        """Bo‘sh joylarga qo‘yiladigan so‘zlar, aralashtirilgan."""
        words = [*(gap.answers[0] for gap in self.gaps), *self.extra]
        random.Random(seed).shuffle(words)
        return words

    def check(self, answers: list[str]) -> list[tuple[Item, bool]]:
        return [(gap, answer in gap.answers) for gap, answer in zip(self.gaps, answers)]


@lru_cache(maxsize=None)
def texts(level: str) -> dict[int, Cloze]:
    """Darajadagi matnlar: {dars raqami: matn}. Xato yozilgani tashlab ketiladi va logga tushadi."""
    path = config.SEED_DIR / "cloze" / f"{level.lower()}.md"
    found = {}
    for block in split(path.read_text(encoding="utf-8-sig")) if path.exists() else ():
        try:
            one = read(block, level)
            found[one.lesson] = one
        except ValueError as error:
            log.error("Matn o‘qilmadi: %s, %s: %s", path.name, block[0], error)
    return found


def of(level: str, lesson: int) -> Cloze | None:
    return texts(level).get(lesson)


def split(text: str) -> list[list[str]]:
    """Fayl “## ” sarlavhalari bo‘yicha bo‘laklarga ajratiladi. “# ” qatorlari izoh."""
    blocks: list[list[str]] = []
    for line in filter(None, map(str.strip, text.splitlines())):
        if line.startswith("## "):
            blocks.append([line[3:]])
        elif not line.startswith("# ") and blocks:
            blocks[-1].append(line)
    return blocks


def read(block: list[str], level: str) -> Cloze:
    number, _, title = (part.strip() for part in block[0].partition("|"))
    text, extra, uz = (" ".join(line[2:].strip() for line in block[1:] if line.startswith(mark)) for mark in ("> ", "+ ", "= "))
    if not number.isdigit() or not title or not text or not uz:
        raise ValueError("“## dars | sarlavha”, “> ” matn va “= ” tarjima kerak")
    others = tuple(word.strip() for word in extra.split(",") if word.strip())
    parts, gaps = make_gaps(text, others, level, int(number))
    if not GAPS[0] <= len(gaps) <= GAPS[1]:
        raise ValueError(f"{GAPS[0]}–{GAPS[1]} ta bo‘sh joy bo‘lsin, bu yerda {len(gaps)}")
    return Cloze(level, int(number), title, parts, gaps, others, uz)


def make_gaps(text: str, extra: tuple[str, ...], level: str, lesson: int) -> tuple[tuple[str, ...], tuple[Item, ...]]:
    """Kvadrat qavsli matn → bo‘sh joylar orasidagi bo‘laklar va har bo‘sh joyning savoli. Uzun matnlar (core/longtext.py) ham ishlatadi."""
    pieces = WORD.split(text)
    parts, answers = tuple(pieces[::2]), [tuple(word.strip() for word in piece.split("/")) for piece in pieces[1::2]]
    bank = [*(words[0] for words in answers), *extra]
    if len(set(bank)) != len(bank) or any(" " in word for word in bank):
        raise ValueError("har bo‘sh joyga bitta so‘z, takrori bo‘lmasin")
    return parts, tuple(Item("choice", _question(parts, bank, place), words, (words[0], *extra), level=level, lesson=lesson,
                             title="Bo‘sh joyga mos so‘zni tanlang") for place, words in enumerate(answers))


def _join(parts: tuple[str, ...], words: list[str]) -> str:
    return "".join(piece for pair in zip(parts, [*words[:len(parts) - 1], ""]) for piece in pair)


def _question(parts: tuple[str, ...], words: list[str], place: int) -> str:
    """Bo‘sh joy turgan gap: qolgan bo‘sh joylar to‘ldirilgan. Juda qisqa gapga yonidagisi ham qo‘shiladi."""
    text = _join(parts, words)
    start = len(_join(parts[:place + 1], words))
    spans = german.spans(text)
    first = last = next(index for index, (begin, end) in enumerate(spans) if begin <= start < end)
    while len(text[spans[first][0]:spans[last][1]].split()) <= SINGLE and last - first + 1 < len(spans):
        first, last = (first - 1, last) if first else (first, last + 1)
    begin, end = spans[first][0], spans[last][1]
    question = text[begin:start] + GAP + text[start + len(words[place]):end]
    return question if question.count("„") == question.count("“") else re.sub("[„“]", "", question)  # yarim qolgan qo‘shtirnoq
