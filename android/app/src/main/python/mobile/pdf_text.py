"""PDF sahifasining matni: so‘zini bosib o‘qish uchun. Sahifaning rasmini Android o‘zi chizadi (PdfPages.java)."""
from __future__ import annotations

import logging
import re
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

log = logging.getLogger(__name__)
logging.getLogger("pypdf").setLevel(logging.CRITICAL)
FULL_LINE = 0.75  # eng uzun qatorning shuncha qismidan qisqa va nuqta bilan tugagan qator xatboshini tugatadi
TITLE_LINE = 0.5  # shundan qisqa qatordan keyin bosh harf kelsa, u sarlavha


@lru_cache(maxsize=1)
def _reader(file: Path) -> PdfReader:
    return PdfReader(file)


def pages(file: Path) -> int:
    """Sahifalar soni. Himoyalangan faylda 0: bunday kitobni Android chizib bera olishi mumkin, matni esa olinmaydi."""
    try:
        return len(_reader(file).pages)
    except Exception as error:  # noqa: BLE001 - buzuq PDF har xil xato beradi
        log.warning("PDF ochilmadi: %s", error)
        return 0


def paragraphs(file: Path, page: int) -> list[str]:
    """Skaner qilingan yoki himoyalangan sahifada bo‘sh ro‘yxat."""
    try:
        return join_lines(_reader(file).pages[page - 1].extract_text())
    except Exception as error:  # noqa: BLE001
        log.warning("PDF matni olinmadi, %s-sahifa: %s", page, error)
        return []


def join_lines(text: str) -> list[str]:
    """PDF da matn qatorlarga bo‘lingan bo‘ladi: ular xatboshilarga yig‘iladi, ko‘chirilgan so‘zlar ulanadi."""
    lines = [" ".join(line.replace("\u00ad", "-").replace("\u2010", "-").split()) for line in text.splitlines()]
    longest = max(map(len, lines), default=0)
    found, current = [], ""
    for line in lines:
        if not line:
            found.append(current)
            current = ""
            continue
        if current and len(current) < longest * TITLE_LINE and not re.search(r"[,;-]$", current) and line[0].isupper():
            found.append(current)
            current = ""
        if re.search(r"[^\W\d_]-$", current) and line[0].islower():
            current = current[:-1] + line
        else:
            current = f"{current} {line}".strip()
        if len(line) < longest * FULL_LINE and re.search(r"[.!?:…][“”\"»«]?$", line):
            found.append(current)
            current = ""
    return [one for one in [*found, current] if one]
