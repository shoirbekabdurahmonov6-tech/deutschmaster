"""Qayta so‘raladigan hamma savollar: darslar mashqlari, matnlar, tuziladigan gaplar, oraliq imtihonlar grammatikasi va yozish darslari.

Bazada savolning o‘zi emas, belgisi (Item.key) saqlanadi: xato qilingan savol keyin shu yerdan topiladi.
"""
from __future__ import annotations

from functools import lru_cache

from core import checkpoint, cloze, course, discovery, sentence_bank, workbooks, writing_guide
from core.items import Item


def by_key(level: str, key: str) -> Item | None:
    """Savol matni keyin tahrirlangan bo‘lsa, eski belgisi bilan topilmaydi."""
    return _items(level).get(key)


@lru_cache(maxsize=None)
def _items(level: str) -> dict[str, Item]:
    items = [item for one in course.lessons(level) for item in one.items]
    items += [item for one in cloze.texts(level).values() for item in one.gaps]
    items += [item for one in discovery.texts(level).values() for item in one.questions]
    items += [sentence_bank.as_exercise(item, level) for item in sentence_bank.bank(level)]
    items += [item for one in checkpoint.of_level(level) for item in one.grammar]
    items += [item for one in workbooks.shelf(level) for task in one.tasks for item in task.items if workbooks.repeatable(item)]
    items += [item for kind in writing_guide.KINDS for one in writing_guide.guides(level, kind) for item in one.items]
    return {item.key: item for item in reversed(items)}  # bir xil savol ikki joyda bo‘lsa, birinchisi qoladi
