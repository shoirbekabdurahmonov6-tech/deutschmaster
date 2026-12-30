"""“Matnda ko‘rish” bosqichi: o‘quvchi yangi qoidani avval tanish so‘zli matnda ko‘radi va uni o‘zi topadi, keyin o‘qiydi.

Shu faylda darsning hayotiy natijasi va oxirgi bosqich (o‘z hayoti haqida gapirish yoki yozish) uchun savollar ham turadi.
Matnlar data_seed/input/<daraja>.md da:

    ## 9 | Das neue Zimmer
    @ Do‘konda kerakli mebelni so‘ray olaman.          darsdan keyin nima qila olish
    > Timur braucht **einen** Tisch.                   matn, qalin joylari shu darsning qoidasi
    = Timurga stol kerak.                              butun matnning tarjimasi
    ? Timurga nima kerak? = *Stol. / Stul. / Chiroq.   ma’no savollari
    ! Nega “einen Tisch”? = *… / …  # izoh             kashf savoli: qoidani o‘quvchining o‘zi topadi
    * Xonangizda nima bor?                             o‘z hayoti haqida savollar
    + In meinem Zimmer ist ein Bett.                   ularga namuna javob

Matni hali yozilmagan darsda bu bosqich bo‘lmaydi, qolgani odatdagidek ishlaydi.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

from core import cloze, config
from core.items import Item, plain_text, read_question

log = logging.getLogger(__name__)
MEANING, RULE = "Matnni o‘qib, javobni toping", "Qoidani o‘zingiz toping"


@dataclass(frozen=True)
class Discovery:
    level: str
    lesson: int
    title: str
    result: str
    text: str  # xatboshilari “\n” bilan, qoida shakllari **qalin**
    uz: str
    questions: tuple[Item, ...]  # avval ma’no, oxirida kashf savoli
    asks: tuple[str, ...]
    sample: str

    @property
    def plain(self) -> str:
        return plain_text(self.text)


@lru_cache(maxsize=None)
def texts(level: str) -> dict[int, Discovery]:
    """{dars raqami: matn}. Xato yozilgani tashlab ketiladi va logga tushadi."""
    path = config.SEED_DIR / "input" / f"{level.lower()}.md"
    found = {}
    for block in cloze.split(path.read_text(encoding="utf-8-sig")) if path.exists() else ():
        try:
            one = read(block, level)
            found[one.lesson] = one
        except ValueError as error:
            log.error("Matn o‘qilmadi: %s, %s: %s", path.name, block[0], error)
    return found


def of(level: str, lesson: int) -> Discovery | None:
    return texts(level).get(lesson)


def read(block: list[str], level: str) -> Discovery:
    number, _, title = (part.strip() for part in block[0].partition("|"))
    lines: dict[str, list[str]] = {}
    for line in block[1:]:
        lines.setdefault(line[:2], []).append(line[2:].strip())
    if strange := set(lines) - {"@ ", "> ", "= ", "? ", "! ", "* ", "+ "}:
        raise ValueError(f"notanish qator boshi: {', '.join(sorted(strange))}")
    if not number.isdigit() or not title or any(mark not in lines for mark in ("@ ", "> ", "= ", "? ", "! ", "* ", "+ ")):
        raise ValueError("“## dars | sarlavha” va @ > = ? ! * + qatorlarining hammasi kerak")
    text = "\n".join(lines["> "])
    base = {"level": level, "lesson": int(number), "text": text}
    questions = [read_question(f"? {line}", title=name, **base) for mark, name in (("? ", MEANING), ("! ", RULE)) for line in lines[mark]]
    return Discovery(level, int(number), title, " ".join(lines["@ "]), text, " ".join(lines["= "]), tuple(questions), tuple(lines["* "]), " ".join(lines["+ "]))
