"""Versiya chiqarishga tayyorlash: dist/ dagi EXE va APK uchun yangilanish.json yozadi.

    python tools/nashr.py            dist/yangilanish.json va dist/izoh.md (Releases sahifasidagi matn) yoziladi

Versiya raqami core/config.py dan, “nima yangi” matni docs/yangiliklar.md dagi shu versiya bo‘limidan olinadi. APK yoki EXE dan bittasi bo‘lmasa,
o‘sha platformada xabar chiqmaydi. Ilova bu faylni qanday o‘qishi: core/updates.py. Butun tartib: docs/versiya_chiqarish.md.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config, updates

NEWS_PATH = ROOT / "docs" / "yangiliklar.md"
FILES = {"windows": "DeutschMaster_AI_{version}_ornatish.exe", "android": "DeutschMaster_AI_{version}.apk"}


def notes(version: str, text: str) -> list[str]:
    """“## 2.9.0” sarlavhasi ostidagi “- ” bilan boshlangan qatorlar."""
    found = re.search(rf"^## {re.escape(version)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return [line[2:].strip() for line in found.group(1).splitlines() if line.startswith("- ")] if found else []


def write_list(version: str, files: list[Path], news: list[str], folder: Path) -> Path:
    """Yozilgan ro‘yxat ilovaning o‘z o‘quvchisidan o‘tkaziladi: xato versiya chiqib ketmasin."""
    if not 1 <= len(news) <= updates.NOTES or any(len(note) > updates.NOTE_LENGTH for note in news):
        sys.exit(f"docs/yangiliklar.md: {version} uchun 1–{updates.NOTES} ta qator kerak, har biri {updates.NOTE_LENGTH} harfgacha.")
    listed = {}
    for platform, pattern in FILES.items():
        path = next((path for path in files if path.name == pattern.format(version=version)), None)
        if path:
            listed[platform] = {"name": path.name, "size": path.stat().st_size, "sha256": updates.digest(path)}
    if len(listed) != len(files):
        sys.exit(f"Fayl nomlari {version} versiyasiga mos emas: {', '.join(path.name for path in files)}")
    target = folder / updates.LIST_NAME
    target.write_text(json.dumps({"version": version, "notes": news, "files": listed}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for platform in listed:
        updates.read_list(target.read_bytes(), platform, "0.0.1")
    return target


def main() -> None:
    version, folder = config.APP_VERSION, ROOT / "dist"
    files = [path for path in (folder / pattern.format(version=version) for pattern in FILES.values()) if path.exists()]
    if not files:
        sys.exit(f"dist/ papkasida {version} versiyasining EXE yoki APK fayli yo‘q.")
    news = notes(version, NEWS_PATH.read_text(encoding="utf-8"))
    path = write_list(version, files, news, folder)
    (folder / "izoh.md").write_text("\n".join(f"- {note}" for note in news) + "\n", encoding="utf-8")
    print(f"{path.name}: {version}, {', '.join(file.name for file in files)}")


if __name__ == "__main__":
    main()
