"""Qayta so‘raladigan hamma savollar: darslar mashqlari, to‘ldiriladigan matnlar va oraliq imtihonlar grammatikasi.

Bazada savolning o‘zi emas, belgisi (Item.key) saqlanadi: xato qilingan savol keyin shu yerdan topiladi.
"""
from __future__ import annotations

from functools import lru_cache

from core import checkpoint, cloze, course
from core.items import Item


def by_key(level: str, key: str) -> Item | None:
    """Savol matni keyin tahrirlangan bo‘lsa, eski belgisi bilan topilmaydi."""
    return _items(level).get(key)


@lru_cache(maxsize=None)
def _items(level: str) -> dict[str, Item]:
    items = [item for one in course.lessons(level) for item in one.items]
    items += [item for one in cloze.texts(level).values() for item in one.gaps]
    items += [item for one in checkpoint.of_level(level) for item in one.grammar]
    return {item.key: item for item in reversed(items)}  # bir xil savol ikki joyda bo‘lsa, birinchisi qoladi
