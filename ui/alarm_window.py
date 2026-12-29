"""Budilnik oynasi: barcha oynalar ustida ochiladi, chaladi va bugungi vazifalarni ko‘rsatadi.

“main.py --eslatma” alohida kichik jarayon sifatida ishga tushiradi, shuning uchun asosiy ilova yopiq bo‘lsa ham ishlaydi.
"""
from __future__ import annotations

from datetime import date, datetime

import customtkinter as ctk

from core import config, dates, plan, reminders, srs
from core.database import Database
from core.single import Instance
from ui import theme
from ui.audio import Player
from ui.avatar import picture
from ui.background import TaskRunner
from ui.widgets import WrapLabel, button, clear, label, plain, short

RING_SECONDS = 120  # javob bo‘lmasa, budilnik shuncha chaladi va o‘zi keyinga suriladi
MAX_SNOOZES = 3
MAX_TASKS = 5  # past ekranga ham sig‘sin, qolganlari bir qatorda aytiladi
WIDTH = 500


def run(test: bool = False) -> None:
    """Eslatma vaqti keldi. Ikkinchi budilnik jarayoni yoki bajarilgan kunlik reja bo‘lsa, oyna ochilmaydi."""
    guard = Instance("eslatma")
    if not guard.claim():
        return
    db = Database()
    try:
        if not test and _not_needed(db):
            return
        window = AlarmWindow(db)
        window.mainloop()
        if window.accepted and not Instance("ilova").call("open"):
            reminders.start_process()
    finally:
        db.close()
        guard.close()


def _not_needed(db: Database) -> bool:
    """“Bugun yetarli” bosilgan yoki kunlik reja bajarilgan (sozlamada shunday tanlangan bo‘lsa)."""
    if db.setting("alarm_quiet_day") == date.today().isoformat():
        return True
    done, total = plan.progress(plan.today(db))
    return done == total and db.setting("alarm_skip_done") == "1"


class AlarmWindow(ctk.CTk):
    def __init__(self, db: Database) -> None:
        super().__init__()
        theme.setup()
        self.db, self.accepted = db, False
        self._player, self._tasks = Player(), TaskRunner(self)
        self._snoozes, self._job, self._ringing = 0, None, False
        self.title(config.APP_NAME)
        self.configure(fg_color=theme.BG)
        icon = config.ASSETS_DIR / "app.ico"
        if icon.exists() and self._windowingsystem == "win32":
            self.iconbitmap(str(icon))
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self._finish)
        self.bind("<Escape>", lambda _event: self._snooze())
        self._body = plain(self)
        self._body.pack(fill="both", expand=True, padx=26, pady=22)
        self._ring()

    # --- ko‘rinish -------------------------------------------------------------------
    def _build_content(self) -> None:
        clear(self._body)
        now = datetime.now()
        tutor_id = self.db.setting("tutor")
        tutor = config.tutor(tutor_id)
        head = plain(self._body)
        head.pack(fill="x")
        ctk.CTkLabel(head, text="", image=picture(tutor_id, 108)).pack(side="left", padx=(0, 18))
        texts = plain(head)
        texts.pack(side="left", fill="x", expand=True)
        self._clock = label(texts, f"{now:%H:%M}", 46, theme.ACCENT, bold=True)
        self._clock.pack(anchor="w")
        label(texts, dates.uz_date(now.date()), 15, theme.MUTED).pack(anchor="w")
        WrapLabel(self._body, tutor["alarm"], 17, bold=True).pack(fill="x", pady=(16, 10))
        box = ctk.CTkFrame(self._body, fg_color=theme.CARD, corner_radius=theme.RADIUS)
        box.pack(fill="x")
        tasks = plan.today(self.db)
        left = [task for task in tasks if not task.finished] or tasks
        plain(box, height=8).pack()
        for index, task in enumerate(left[:MAX_TASKS]):
            row = plain(box)
            row.pack(fill="x", padx=16, pady=4)
            name, color = ("circle-check", theme.GOOD) if task.finished else (task.icon, theme.MUTED if index else theme.ACCENT)
            ctk.CTkLabel(row, text="", image=theme.icon(name, 20, color)).pack(side="left", padx=(0, 12))
            label(row, short(task.title, 48), 15, theme.MUTED if index or task.finished else theme.TEXT, bold=index == 0).pack(side="left")
        if len(left) > MAX_TASKS:
            label(box, f"va yana {len(left) - MAX_TASKS} ta vazifa", 13, theme.FAINT).pack(anchor="w", padx=48, pady=(2, 0))
        plain(box, height=10).pack()
        self._word_of_the_day()
        button(self._body, "Boshlash", self._start, kind="primary", icon="play", height=50, font=theme.font(17, bold=True)).pack(fill="x", pady=(16, 8))
        row = plain(self._body)
        row.pack(fill="x")
        row.grid_columnconfigure((0, 1), weight=1, uniform="later")
        button(row, f"{self._snooze_minutes()} daqiqadan keyin", self._snooze, icon="alarm-clock", height=42).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        button(row, "Bugun yetarli", self._quiet_day, icon="bell-off", height=42).grid(row=0, column=1, sticky="ew", padx=(4, 0))

    def _word_of_the_day(self) -> None:
        """Eslatmaning o‘zi ham bitta so‘zni takrorlatadi."""
        words = self.db.practice_words(self.db.level, limit=1)
        if words:
            word = words[0]
            row = plain(self._body)
            row.pack(fill="x", pady=(12, 0))
            label(row, srs.headword(word), 17, theme.ARTICLE_COLORS[word["article"]], bold=True).pack(side="left")
            label(row, f"  {word['uz']}", 15, theme.MUTED).pack(side="left")

    def _place(self) -> None:
        """Ekran markazi, barcha oynalar ustida."""
        self.update_idletasks()
        scale = self._get_window_scaling()
        height = int(self._body.winfo_reqheight() / scale) + 44
        x = (self.winfo_screenwidth() - int(WIDTH * scale)) // 2
        y = max(0, (self.winfo_screenheight() - int(height * scale)) // 3)
        self.geometry(f"{WIDTH}x{height}+{x}+{y}")
        self.deiconify()
        self.attributes("-topmost", True)
        self.lift()

    # --- jiringlash ----------------------------------------------------------------------
    def _ring(self) -> None:
        self._build_content()
        self._place()
        self._ringing = True
        self.after(400, self._start_sound)
        self._job = self.after(RING_SECONDS * 1000, self._timeout)

    def _start_sound(self) -> None:
        """Ovoz qurilmasi ochilayotgan paytda Windows oynani chizmay kuttirib qo‘yadi, shuning uchun avval oyna to‘liq chiziladi."""
        self.update()
        if self._ringing:
            self._tasks.run(self._load_sound, self._play, lambda _error: self.bell())

    def _load_sound(self) -> bytes:
        """Fon oqimida: oyna darhol ko‘rinadi, ovoz qurilmasi sekin ochilsa ham tugmalar ishlaydi."""
        self._player.open()
        return (config.SOUNDS_DIR / f"{self.db.setting('alarm_sound')}.wav").read_bytes()

    def _play(self, sound: bytes) -> None:
        if self._ringing:
            self._player.play(sound, repeat=True, fade_ms=2500)

    def _quiet(self) -> None:
        self._ringing = False
        self._player.stop()
        if self._job:
            self.after_cancel(self._job)
            self._job = None

    def _snooze_minutes(self) -> int:
        return int(self.db.setting("alarm_snooze"))

    def _snooze(self) -> None:
        self._quiet()
        self.withdraw()
        self._job = self.after(self._snooze_minutes() * 60_000, self._ring)

    def _timeout(self) -> None:
        self._snoozes += 1
        if self._snoozes > MAX_SNOOZES:
            self._finish()
        else:
            self._snooze()

    def _start(self) -> None:
        self.accepted = True
        self._finish()

    def _quiet_day(self) -> None:
        self.db.set_setting("alarm_quiet_day", date.today().isoformat())
        self._finish()

    def _finish(self) -> None:
        self._quiet()
        self._tasks.close()
        self.destroy()
