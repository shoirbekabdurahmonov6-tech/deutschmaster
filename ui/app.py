"""Asosiy oyna: chap menyu, sahifalarni almashtirish va umumiy xizmatlar (baza, AI, ovoz, budilnik)."""
from __future__ import annotations

import logging
import sys
import tkinter
from datetime import datetime
from pathlib import Path
from typing import Callable

import customtkinter as ctk

from core import config, plan, reminders, tts_stt
from core.ai_client import AIClient, AIError
from core.ai_engine import AIEngine
from core.database import Database
from core.google_drive import GoogleAccount
from core.own_words import Maker
from core.single import Instance
from core.sync import CloudSync
from ui import theme
from ui.audio import Player, Recorder
from ui.background import TaskRunner
from ui.registry import PAGES
from ui.updater import Updater
from ui.widgets import Toast, label, plain, short

log = logging.getLogger(__name__)
NAV_HEIGHTS = (25, 36)  # menyu qatorining eng past va odatdagi balandligi
SIDEBAR_REST = 132  # ilova nomi va “Sozlamalar” egallaydigan balandlik
TODAY_HEIGHT = 112  # menyudagi bugungi reja: hisob va navbatdagi vazifa
LOW_WINDOW = 560  # bundan past oynada bugungi reja faqat bosh sahifada ko‘rinadi
TASK_NAME = 36  # tugmadagi vazifa nomining eng ko‘p harflari


class App(ctk.CTk):
    """Sahifalar shu obyektdan foydalanadi: app.db, app.engine, app.tasks, app.player, app.recorder, app.sync, app.updater."""

    def __init__(self, instance: Instance | None = None) -> None:
        super().__init__()
        theme.setup()
        self._instance = instance
        self.configure(fg_color=theme.BG)
        self.title(config.APP_NAME)
        self._set_icon()
        self._set_size()

        self.db = Database()
        self.ai_client = AIClient(preference=lambda: self.db.setting("ai_preference"))
        self.engine = AIEngine(self.ai_client)
        self.tasks = TaskRunner(self)
        self.player = Player()
        self.recorder = Recorder()
        self.sync = CloudSync(self.db, GoogleAccount())
        self.maker = Maker(self.db, self.engine)
        self.updater = Updater(self)

        self._pages: dict[str, ctk.CTkFrame] = {}
        self._nav: dict[str, ctk.CTkButton] = {}
        self._left: set[str] = set()  # bugun hali bajarilmagan vazifalar: bittasi tugaganda xabar chiqadi
        self._current = ""
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self._area = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self._area.grid(row=0, column=1, sticky="nsew")
        self._toast = Toast(self)

        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.tasks.run(tts_stt.prune_cache)
        self.open_page("home")
        self.updater.started()
        self._alarm_scheduled = True
        self.tasks.run(lambda: reminders.schedule(self.db), lambda done: setattr(self, "_alarm_scheduled", done))
        self._next_alarm = reminders.next_ring(reminders.load(self.db), datetime.now())
        self.after(5000, self._every_few_seconds)

    # --- oyna ------------------------------------------------------------------
    def _set_icon(self) -> None:
        icon_path = config.ASSETS_DIR / "app.ico"
        if sys.platform.startswith("win") and icon_path.exists():
            self.iconbitmap(str(icon_path))

    def _set_size(self) -> None:
        """Ekranga sig‘adigan o‘lcham: 125–150% masshtabli noutbukda ham chetidan chiqib ketmaydi."""
        scale = ctk.ScalingTracker.get_window_scaling(self)
        screen_w, screen_h = self.winfo_screenwidth() / scale, self.winfo_screenheight() / scale
        width, height = int(min(1240, screen_w * 0.94)), int(min(800, screen_h * 0.86))
        x, y = int((screen_w - width) / 2 * scale), int((screen_h - height) / 3 * scale)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.minsize(min(980, width), min(600, height))

    def _build_sidebar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color=theme.SIDEBAR, corner_radius=0, width=212)
        bar.grid(row=0, column=0, sticky="nsew")
        bar.pack_propagate(False)
        tkinter.Misc.bind(bar, "<Configure>", lambda event: self._fit_sidebar(event.height), add="+")
        self._brand = brand = plain(bar)
        brand.pack(fill="x", padx=(18, 6), pady=(24, 20))
        label(brand, "DeutschMaster", 19, bold=True).pack(side="left")
        ctk.CTkLabel(brand, text="AI", font=theme.font(12, bold=True), text_color=theme.ON_ACCENT, fg_color=theme.ACCENT,
                     corner_radius=6, width=32, height=20).pack(side="left", padx=(8, 0))
        self._build_today(bar)
        for spec in PAGES:
            item = ctk.CTkButton(bar, text=f"  {spec.title}", image=theme.icon(spec.icon, 19, theme.MUTED), compound="left", anchor="w",
                                 height=NAV_HEIGHTS[1], corner_radius=10, fg_color="transparent", hover_color=theme.RAISED, text_color=theme.MUTED,
                                 font=theme.font(15), command=lambda page_id=spec.id: self.open_page(page_id))
            if spec.id == "settings":
                item.pack(side="bottom", fill="x", padx=10, pady=(4, 14))
            else:
                item.pack(fill="x", padx=10, pady=1)
            self._nav[spec.id] = item

    def _fit_sidebar(self, height: int) -> None:
        """Past oynada menyu qatorlari torayadi: bo‘limlarning hammasi doim ko‘rinib turadi."""
        height /= ctk.ScalingTracker.get_widget_scaling(self)
        if height < LOW_WINDOW:
            self._today.pack_forget()
        elif not self._today.winfo_manager():
            self._today.pack(fill="x", padx=12, pady=(0, 10), after=self._brand)
        spare = height - SIDEBAR_REST - (TODAY_HEIGHT if height >= LOW_WINDOW else 0)
        size = max(NAV_HEIGHTS[0], min(NAV_HEIGHTS[1], int(spare / (len(PAGES) - 1)) - 2))
        for item in self._nav.values():
            if item.cget("height") != size:
                item.configure(height=size)

    def _build_today(self, bar) -> None:
        """Bugungi reja har bir sahifada ko‘rinib turadi: tepasi bosh sahifani ochadi, pastki qatori navbatdagi vazifani darhol boshlaydi."""
        self._today = box = ctk.CTkFrame(bar, fg_color=theme.CARD, corner_radius=10, cursor="hand2")
        box.pack(fill="x", padx=12, pady=(0, 10))
        self._today_text = label(box, "", 13, theme.MUTED)
        self._today_text.pack(anchor="w", padx=12, pady=(7, 3))
        self._today_bar = ctk.CTkProgressBar(box, height=6)
        self._today_bar.pack(fill="x", padx=12, pady=(0, 6))
        for widget in (box, self._today_text, self._today_bar):
            widget.bind("<Button-1>", lambda _event: self.open_page("home"))
        row = plain(box)
        row.pack(fill="x", padx=12, pady=(0, 8))
        self._next_icon = ctk.CTkLabel(row, text="", width=18, height=38, cursor="hand2")
        self._next_icon.pack(side="left")
        self._next = label(row, "", 13, bold=True, height=38, wraplength=136, cursor="hand2")
        self._next.pack(side="left", padx=(8, 0))
        for widget in (self._next_icon, self._next):
            widget.bind("<Button-1>", lambda _event: self.next_action()[2]())

    def set_level(self, level: str) -> None:
        """Butun ilova shu darajaga o‘tadi: kurs, kunlik vazifalar, eshitish, gap tuzish va lug‘at."""
        if level != self.db.level:
            self.db.set_setting("level", level)
            self.refresh_today()
            self.toast(f"Endi hamma bo‘lim {level} darajasida. Oldingi natijalaringiz saqlanadi.")

    # --- kunlik reja ------------------------------------------------------------------
    def next_action(self) -> tuple[str, str, Callable[[], None]]:
        """Natija oynalaridagi tugma: (matn, ikonka, buyruq). Rejadagi navbatdagi vazifani boshlaydi, hammasi tugagan bo‘lsa, bosh sahifani ochadi."""
        task = plan.now(self.db, plan.today(self.db))
        if task is None:
            return "Bosh sahifa", "house", lambda: self.open_page("home")
        return f"Keyingisi: {short(task.title, TASK_NAME)}", "arrow-right", lambda: self.start_task(task)

    def start_task(self, task: plan.DailyTask) -> None:
        self.open_page(task.page, **task.context)

    def refresh_today(self) -> None:
        """Chap menyudagi reja. Vazifa shu orada tugagan bo‘lsa, qisqa xabar ham chiqadi."""
        tasks = plan.today(self.db)
        (done, total), following = plan.progress(tasks), plan.now(self.db, tasks)
        self._today_text.configure(text=f"Bugungi reja: {done} / {total}")
        self._today_bar.set(done / total)
        self._today_bar.configure(progress_color=theme.ACCENT if following else theme.GOOD)
        self._next.configure(text=short(following.title, TASK_NAME) if following else "Hammasi bajarildi")
        self._next_icon.configure(image=theme.icon("play" if following else "circle-check", 16, theme.ACCENT if following else theme.GOOD))
        ready = any(task.finished and task.id in self._left for task in tasks)
        self._left = {task.id for task in tasks if not task.finished}
        if ready:
            self.toast(f"Vazifa bajarildi. Bugungi reja: {done} / {total}." if following else "Bugungi rejaning hammasi bajarildi!", "good")

    def _every_few_seconds(self) -> None:
        """Bugungi rejani yangilaydi. Windows jadvali ishlamasa, budilnikni ilovaning o‘zi chaladi."""
        self.refresh_today()
        now = datetime.now()
        if self._next_alarm and now >= self._next_alarm and not self._alarm_scheduled:
            reminders.start_process("--eslatma")
        self._next_alarm = reminders.next_ring(reminders.load(self.db), now)
        if self.sync.due():
            self.save_to_cloud()
        if self.maker.due():  # foydalanuvchining o‘z so‘zlari bilan mashqlar oldindan tayyorlanadi
            self.tasks.run(self.maker.run)
        self.updater.check_when_due()
        self.after(5000, self._every_few_seconds)

    def save_to_cloud(self, on_done=None, on_error=None) -> None:
        """Bulut bilan birlashtiradi. Avtomatik saqlashda (on_error yo‘q) faqat akkaunt uzilgani haqida xabar chiqadi."""
        def done(updated: bool) -> None:
            if self.sync.keys_arrived:
                self.sync.keys_arrived = False
                self.ai_client.reset()
                if "settings" in self._pages:
                    self._pages["settings"].show_keys()
                self.toast("AI kaliti Google Drive’dan keldi, qayta kiritish shart emas.", "good")
            if updated:  # boshqa qurilmadan yangi natijalar keldi
                self.refresh_today()
                self.refresh_home()
            if on_done:
                on_done()

        def failed(error: Exception) -> None:
            if on_error:
                on_error(error)
            elif getattr(error, "kind", "") == "signed_out":
                self.show_error(error)

        self.tasks.run(self.sync.run, done, failed)

    @property
    def current_page(self) -> str:
        return self._current

    def refresh_home(self) -> None:
        """Bosh sahifa ochiq turgan bo‘lsa qayta chiziladi, aks holda keyingi ochilishda o‘zi yangilanadi."""
        if self._current == "home":
            self._pages["home"].on_show()

    def come_forward(self, page_id: str = "home") -> None:
        """Budilnikdan “Boshlash” bosilganda, ilova ikkinchi marta ochilganda yoki brauzerdan qaytilganda."""
        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)
        self.after(400, lambda: self.attributes("-topmost", False))
        self.focus_force()
        self.open_page(page_id)

    # --- sahifalar -----------------------------------------------------------------
    def open_page(self, page_id: str, **context) -> None:
        """Sahifa birinchi ochilganda yaratiladi. context sahifaning on_context(...) metodiga uzatiladi."""
        if self._current and self._current != page_id:
            self._pages[self._current].on_hide()
            self._pages[self._current].pack_forget()
            self.player.stop()
            self._toast.hide()
        spec = next(spec for spec in PAGES if spec.id == page_id)
        if page_id not in self._pages:
            self._pages[page_id] = spec.load()(self._area, self)
        self._current = page_id
        for other in PAGES:
            active = other.id == page_id
            self._nav[other.id].configure(fg_color=theme.RAISED if active else "transparent", text_color=theme.TEXT if active else theme.MUTED,
                                          image=theme.icon(other.icon, 19, theme.ACCENT if active else theme.MUTED))
        page = self._pages[page_id]
        page.pack(fill="both", expand=True)
        page.open(**context)
        self.refresh_today()

    # --- umumiy yordamchilar -----------------------------------------------------------
    def toast(self, text: str, kind: str = "info") -> None:
        self._toast.show(text, kind)

    def show_error(self, error: Exception) -> None:
        """Kutilgan xatolar tushunarli matn bilan, kutilmaganlari umumiy xabar bilan chiqadi (tafsiloti log faylda)."""
        known = isinstance(error, (AIError, tts_stt.AudioError, ValueError))
        self.toast(str(error) if known else "Kutilmagan xato yuz berdi. Tafsiloti data/xatolar.log faylida.", "bad")

    def speak(self, phrases: list[tts_stt.Phrase], on_start=None, on_end=None, quiet: bool = False) -> None:
        """Fon oqimida ovoz yaratadi, keyin ijro etadi. on_end ijro tugaganda yoki xato bo‘lganda chaqiriladi.

        quiet: ovoz qo‘shimcha qulaylik bo‘lgan joyda (kartochka) internet yo‘qligi haqida xabar chiqmaydi.
        """
        def finished() -> None:
            if on_end:
                on_end()

        def play(data: bytes) -> None:
            try:
                token = self.player.play(data)
            except tts_stt.AudioError as error:
                failed(error)
                return
            if on_start:
                on_start(data)
            watch(token)

        def watch(token: int) -> None:
            if self.player.active(token):
                self.after(60, watch, token)
            else:
                finished()

        def failed(error: Exception) -> None:
            if not quiet:
                self.show_error(error)
            finished()

        self.tasks.run(lambda: self.player.prepare(phrases), play, failed)

    def play_file(self, path: Path) -> None:
        """Dastur bilan keladigan tovush (budilnik ohangi)."""
        def load() -> bytes:
            self.player.open()
            return path.read_bytes()

        self.tasks.run(load, self.player.play, self.show_error)

    def speak_german(self, text: str, quiet: bool = False) -> None:
        self.speak([tts_stt.german_phrase(text)], quiet=quiet)

    def quit_app(self, restarting: bool = False) -> None:
        """restarting: o‘rnatgich ilova fayllari bo‘shashini kutyapti, bulutga saqlashni qayta ochilgan yangi versiya qiladi."""
        if self._current:
            self._pages[self._current].on_hide()
        self.player.stop()
        self.tasks.close()
        if self._instance:
            self._instance.close()
        if self.sync.wanted and not restarting:
            reminders.start_process("--saqlash")  # oyna darhol yopiladi, saqlash alohida jarayonda tugaydi
        self.db.close()
        self.destroy()
