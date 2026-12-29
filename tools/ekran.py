"""Oynani suratga olish: o‘zgargan sahifa qanday ko‘rinishini tekshirish uchun. Foydalanuvchining bazasiga tegmaydi, vaqtinchalik papkada ochiladi.

    python tools/ekran.py home course settings            suratlar dist/ekran/<sahifa>.png ga tushadi
    python tools/ekran.py --size 980x600 home             eng kichik oyna: matnlar shu o‘lchamga ham sig‘ishi kerak

Sahifa nomlari: ui/registry.py. Linux’da ekran bo‘lmasa: xvfb-run -a -s "-screen 0 1536x864x24" python tools/ekran.py home
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["DEUTSCHMASTER_HOME"] = tempfile.mkdtemp(prefix="deutschmaster_ekran_")
if not sys.platform.startswith("win"):
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description="Sahifalarni suratga oladi")
    parser.add_argument("pages", nargs="+", help="ui/registry.py dagi sahifa nomlari")
    parser.add_argument("--size", default="1240x743", help="oyna o‘lchami, masalan 980x600")
    options = parser.parse_args()

    from PIL import ImageGrab

    from core import config
    from ui.app import App

    config.ensure_dirs()
    folder = ROOT / "dist" / "ekran"
    folder.mkdir(parents=True, exist_ok=True)
    app, errors = App(), []
    app.db.set_setting("update_auto", "0")
    app.geometry(options.size)
    app.report_callback_exception = lambda _kind, error, _trace: errors.append(repr(error))

    def wait(seconds: float) -> None:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.update()
            time.sleep(0.005)

    wait(0.5)
    for page in options.pages:
        app.open_page(page)
        wait(0.8)
        x, y = app.winfo_rootx(), app.winfo_rooty()
        path = folder / f"{page}.png"
        ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height())).save(path)
        print(path.relative_to(ROOT))
    app.quit_app()
    print("\n".join(errors) if errors else "xato yo‘q")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
