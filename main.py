"""DeutschMaster AI: ishga tushirish nuqtasi.

--eslatma  budilnik oynasi (Windows vazifalar jadvali chaqiradi). --sinov bilan birga: sozlamadan sinab ko‘rish.
--saqlash  natijalarni Google Drive’ga oynasiz saqlaydi (ilova yopilayotganda o‘zi chaqiradi).
"""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler


def setup_logging() -> None:
    from core import config

    config.ensure_dirs()
    handler = RotatingFileHandler(config.LOG_PATH, maxBytes=500_000, backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.WARNING, handlers=[handler], format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def show_startup_error(error: Exception) -> None:
    """Ilova pythonw bilan konsolsiz ochiladi, shuning uchun xato oynada ko‘rsatiladi."""
    import tkinter
    from tkinter import messagebox

    if isinstance(error, ModuleNotFoundError):
        text = f"“{error.name}” kutubxonasi topilmadi. Avval 1_ORNATISH.bat faylini ishga tushiring."
    else:
        text = f"Ilova ochilmadi: {error}\n\nTafsilot: data papkasidagi xatolar.log fayli."
    root = tkinter.Tk()
    root.withdraw()
    messagebox.showerror("DeutschMaster AI", text)
    root.destroy()


def bring_old_results() -> None:
    """ZIP yangi papkaga ochilgan bo‘lsa, natijalar va kalitlar eski papkada qolib ketmasin."""
    from core import upgrade

    folder = upgrade.previous()
    if folder is None:
        return
    import tkinter
    from tkinter import messagebox

    root = tkinter.Tk()
    root.withdraw()
    if messagebox.askyesno("DeutschMaster AI", f"Oldingi natijalaringiz topildi:\n{folder}\n\nDarslar, so‘zlar va kalitlar shu yangi versiyaga ko‘chirilsinmi?"):
        upgrade.adopt(folder)
    root.destroy()


def open_app() -> int:
    from core import upgrade
    from core.single import Instance

    upgrade.tidy()
    instance, waiting = Instance("ilova"), []
    if not instance.claim(waiting.append):
        instance.call("open")
        return 0
    bring_old_results()
    from ui.app import App

    app = App(instance)

    def check_calls() -> None:
        """Boshqa nusxa xabari fon oqimida keladi, oynani esa faqat shu oqim o‘zgartiradi."""
        if waiting:
            waiting.clear()
            app.come_forward()
        app.after(400, check_calls)

    app.after(400, check_calls)
    app.report_callback_exception = lambda *info: (logging.getLogger("ui").error("UI xatosi", exc_info=info), app.show_error(info[1]))
    app.mainloop()
    return 0


def save_to_cloud() -> int:
    """Xato foydalanuvchiga ko‘rsatilmaydi: ilova keyingi ochilishda qayta saqlaydi."""
    from core.database import Database
    from core.google_drive import GoogleAccount, GoogleError
    from core.sync import CloudSync

    db = Database()
    try:
        CloudSync(db, GoogleAccount()).run()
    except GoogleError as error:
        logging.getLogger("main").warning("Bulutga saqlanmadi: %s", error)
        return 1
    finally:
        db.close()
    return 0


def main() -> int:
    try:
        setup_logging()
        if "--saqlash" in sys.argv:
            return save_to_cloud()
        if "--eslatma" in sys.argv:
            from ui import alarm_window

            alarm_window.run(test="--sinov" in sys.argv)
            return 0
        return open_app()
    except Exception as error:  # noqa: BLE001 - foydalanuvchi sababni ko‘rishi kerak
        logging.getLogger("main").exception("Ilova ochilmadi")
        show_startup_error(error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
