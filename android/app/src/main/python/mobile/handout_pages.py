"""Lug‘at PDF: qaysi so‘zlar olinishi va tayyor fayl. Mazmuni core/handout.py da, faylni ochish va ulashish MainActivity.java (pdfSend) da."""
from __future__ import annotations

from dataclasses import asdict

from core import config, content, handout
from mobile.state import State, api, level as now_level

FOLDER = config.DATA_DIR / "pdf"  # SharedFiles.java shu papkadagi faylni boshqa ilovaga beradi


@api
def pdf_choices(level: str = "") -> dict:
    chosen = level or now_level()
    return {"level": chosen, "levels": list(content.LEVELS), "choices": [asdict(one) for one in handout.choices(State.db, chosen)]}


@api
def pdf_make(scope: str, level: str = "") -> str:
    """Faylni yozadi va nomini qaytaradi. Oldingisi o‘chiriladi: u qayta yasaladi."""
    data, name = handout.make(State.db, scope, level), handout.file_name(scope, level)
    FOLDER.mkdir(parents=True, exist_ok=True)
    for old in FOLDER.glob("*.pdf"):
        if old.name != name:
            old.unlink(missing_ok=True)
    (FOLDER / name).write_bytes(data)
    return name
