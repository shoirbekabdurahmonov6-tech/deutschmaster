"""Gap tuzish uchun tayyor gaplar: data_seed/sentences/<daraja>.md va darslardagi tarjima mashqlari.

Gap qo‘shish uchun o‘sha faylga bitta qator yozing:

    ## 9                          shu dars va undan oldingilar so‘zlari ishlatiladi (tests/test_sentences.py tekshiradi)
    Menga stol kerak. = Ich brauche einen Tisch. / boshqa to‘g‘ri variant # maslahat

Gap tuzish arenasi core/sentences.py, darsdagi “Gap tuzish” bosqichi core/flow.py da.
"""
from __future__ import annotations

import logging
from dataclasses import replace
from functools import lru_cache

from core import config, course
from core.items import Item

log = logging.getLogger(__name__)
KIND = "sentence"  # attempts jadvalidagi turi
TITLE = "Gapni nemischada tuzing"


@lru_cache(maxsize=None)
def bank(level: str) -> tuple[Item, ...]:
    """Darajadagi barcha gaplar, dars tartibida. Item.lesson: gap qaysi darsdan keyin chiqadi."""
    items = [item for lesson in course.lessons(level) for exercise in lesson.exercises if exercise.kind == "translate" for item in exercise.items]
    path = config.SEED_DIR / "sentences" / f"{level.lower()}.md"
    if path.exists():
        items += read(path.read_text(encoding="utf-8-sig"))
    unique = {item.prompt: item for item in items}
    return tuple(sorted(unique.values(), key=lambda item: item.lesson))


def read(text: str) -> list[Item]:
    items, lesson = [], 0
    for line in map(str.strip, text.splitlines()):
        if line.startswith("## "):
            lesson = int(line[3:])
        elif line and not line.startswith("# "):
            body, _, hint = line.partition(" # ")
            uzbek, _, german = (part.strip() for part in body.partition(" = "))
            if not german:
                log.error("Gap “o‘zbekcha = nemischa” ko‘rinishida bo‘lsin: %s", line)
                continue
            items.append(Item(KIND, uzbek, tuple(part.strip() for part in german.split(" / ")), hint=hint.strip(), lesson=lesson))
    return items


def as_exercise(item: Item, level: str) -> Item:
    """Bazadagi gapning mashq ko‘rinishi: ui/exercise_view.py da yoziladi, xatosi esa takrorlash ro‘yxatiga tushadi. Belgisi (key) o‘zgarmaydi."""
    return replace(item, kind="translate", level=level, title=TITLE)
