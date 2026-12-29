"""Bosh sahifa: hozir nima qilish kerakligi, bugungi reja, yo‘l xaritasi, yaqin takrorlar va oxirgi natijalar.

Tanlovni ilova qiladi (core/plan.py): katta kartochkada bitta vazifa va bitta “Boshlash” tugmasi turadi, u tugagach o‘rniga keyingisi chiqadi.
"""
from __future__ import annotations

from datetime import datetime

import customtkinter as ctk

from core import checkpoint, dates, library, plan, reminders, repeat, shelf, translation, videos
from core.checkpoint import Checkpoint
from core.course import Lesson
from core.progress import Progress
from ui import theme
from ui.updater import UpdateCard
from ui.widgets import Page, Tile, WrapLabel, button, callout, card, clear, label, plain, scroll, short

KINDS = {"sentence": ("Gap tuzish", "pencil-line"), "email": ("Email", "mail"), "essay": ("Esse", "file-text"), "listening": ("Eshitish", "headphones"),
         "exam": ("Imtihon", "trophy"), library.KIND: ("Kutubxona", "library"), repeat.KIND: ("Mavzu takrori", "repeat-2"),
         checkpoint.KIND: ("Oraliq imtihon", "list-checks"), translation.KIND: ("Tarjima", "languages"),
         videos.KIND: ("Video savollari", "square-play")}
COMING_DAYS = 7


class HomePage(Page):
    def build(self) -> None:
        self._day = dates.today()
        self._build_clock()
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        self._tick()

    # --- soat va sana --------------------------------------------------------------
    def _build_clock(self) -> None:
        row = plain(self)
        row.pack(fill="x", padx=28, pady=(20, 14))
        self._clock = label(row, "", 46, bold=True)
        self._clock.pack(side="left")
        names = plain(row)
        names.pack(side="left", padx=14)
        self._date = label(names, "", 16, bold=True)
        self._date.pack(anchor="w")
        self._german_date = label(names, "", 14, theme.MUTED)
        self._german_date.pack(anchor="w")
        self._alarm = button(row, "", lambda: self.app.open_page("settings", section="alarm"), icon="alarm-clock", height=42)
        self._alarm.pack(side="right")
        self._google = button(row, "Google bilan kirish", lambda: self.app.open_page("settings", section="google"), icon="log-in", height=42)

    def _tick(self) -> None:
        """Soat har soniyada tekshiriladi, vidjet esa faqat daqiqa almashganda qayta chiziladi. Yarim tunda yangi kunning rejasi chiqadi."""
        now = datetime.now()
        text = f"{now:%H:%M}"
        if self._clock.cget("text") != text:
            self._clock.configure(text=text)
            self._date.configure(text=dates.uz_date(now.date()))
            self._german_date.configure(text=dates.de_date(now.date()))
            self._show_alarm()
            if dates.today() != self._day and self.winfo_ismapped():
                self.on_show()
        self.after(1000, self._tick)

    def _show_alarm(self) -> None:
        now = datetime.now()
        moment = reminders.next_ring(reminders.load(self.db), now)
        self._alarm.configure(text=dates.uz_moment(moment, now).capitalize() if moment else "Eslatma yo‘q")  # oldida budilnik belgisi turadi

    # --- sahifa ----------------------------------------------------------------------
    def on_show(self) -> None:
        clear(self._body)
        self._day = dates.today()
        self._show_alarm()
        stats, tasks, progress = self.db.summary(), plan.today(self.db), Progress(self.db, self.db.level)
        if self.app.updater.visible:
            UpdateCard(self._body, self.app.updater).pack(fill="x", padx=6, pady=(0, 12))
        self._now(tasks, progress)
        self._notices(stats)
        self._plan(tasks)
        self._road(progress)
        self._coming()
        self._facts(stats)
        self._results()

    def _notices(self, stats: dict) -> None:
        if not self.app.ai_client.has_any_key():
            callout(self._body, "AI bo‘limlari ishlashi uchun bepul kalit kiriting. Kartochkalar va tayyor topshiriqlar kalitsiz ham ochiladi.",
                    "Kalit kiritish", lambda: self.app.open_page("settings"), "warn").pack(fill="x", padx=6, pady=(12, 0))
        self._google.pack_forget()
        if self.app.sync.account.signed_in:
            return
        if stats["learned"] or stats["streak"]:
            self._google.pack(side="right", padx=(0, 10))
        else:  # ilova bu kompyuterda birinchi marta ochilgan
            callout(self._body, "Telefonda yoki boshqa kompyuterda ham o‘qiganmisiz? Google bilan kiring, natijalaringiz shu yerga keladi.", "Google bilan kirish",
                    lambda: self.app.open_page("settings", section="google")).pack(fill="x", padx=6, pady=(12, 0))

    # --- hozirgi vazifa ----------------------------------------------------------------
    def _now(self, tasks: list[plan.DailyTask], progress: Progress) -> None:
        """Bitta vazifa, uning sababi va bitta tugma."""
        task = plan.now(self.db, tasks)
        done, total = plan.progress(tasks)
        box = card(self._body, border_width=2, border_color=theme.ACCENT if task else theme.GOOD)
        box.pack(fill="x", padx=6)
        side = plain(box)
        side.pack(side="right", padx=(8, 22), pady=18)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, padx=(22, 8), pady=18)
        if task is None:
            self._all_done(texts, side, progress)
            return
        row = plain(texts)
        row.pack(fill="x")
        ctk.CTkLabel(row, text="", image=theme.icon(task.icon, 18, theme.ACCENT)).pack(side="left", padx=(0, 8))
        label(row, f"Hozir: {plan.GROUPS[task.group].lower()}", 14, theme.ACCENT, bold=True).pack(side="left")
        label(row, f"taxminan {task.minutes} daqiqa", 13, theme.MUTED).pack(side="left", padx=12)
        WrapLabel(texts, task.title, 22, bold=True).pack(fill="x", pady=(6, 2))
        WrapLabel(texts, task.note, 14, theme.MUTED).pack(fill="x")
        started = task.done and task.group != plan.REPEAT
        button(side, "Davom etish" if started else "Boshlash", lambda: self.app.start_task(task), kind="primary", icon="arrow-right", height=50, width=170,
               font=theme.font(16, bold=True)).pack()
        if task.group == plan.PRACTICE_GROUP and total - done > 1:
            button(side, "Keyinroq", lambda: self._later(task), kind="ghost", height=30, font=theme.font(13)).pack(pady=(6, 0))

    def _all_done(self, texts, side, progress: Progress) -> None:
        label(texts, "Bugungi reja bajarildi!", 22, theme.GOOD, bold=True).pack(anchor="w")
        tomorrow = [_named(one) for found in repeat.coming(self.db, 1).values() for one in found]
        note = f"Ertaga takrorlanadi: {', '.join(tomorrow)}." if tomorrow else "Dam oling, ertaga davom etamiz."
        WrapLabel(texts, note, 14, theme.MUTED).pack(fill="x", pady=(2, 0))
        lesson = progress.current
        if lesson and progress.is_open(lesson) and not progress.complete:
            button(side, "Yana o‘rganish", lambda: self.app.open_page("course", lesson=lesson.number), icon="arrow-right", height=46, width=170).pack()

    def _later(self, task: plan.DailyTask) -> None:
        plan.postpone(self.db, task)
        self.app.refresh_today()
        self.on_show()

    # --- bugungi reja ----------------------------------------------------------------------
    def _plan(self, tasks: list[plan.DailyTask]) -> None:
        """Butun kunning ishi bir ko‘rinishda. Tugmalar yo‘q: navbatdagi vazifa tepada, ro‘yxatdagisi esa bosilsa ochiladi."""
        done, total = plan.progress(tasks)
        following = plan.now(self.db, tasks)
        head = plain(self._body)
        head.pack(fill="x", padx=8, pady=(20, 0))
        label(head, "Bugungi reja", 17, bold=True).pack(side="left")
        label(head, f"{done} / {total}", 15, theme.GOOD if done == total else theme.ACCENT, bold=True).pack(side="right")
        bar = ctk.CTkProgressBar(self._body, height=6, progress_color=theme.GOOD if done == total else theme.ACCENT)
        bar.set(done / total)
        bar.pack(fill="x", padx=8, pady=(6, 2))
        for group, name in plan.GROUPS.items():
            chosen = [task for task in tasks if task.group == group]
            if chosen:
                label(self._body, name, 13, theme.MUTED).pack(anchor="w", padx=8, pady=(10, 3))
            for task in chosen:
                tile = Tile(self._body, lambda task=task: self.app.start_task(task), height=56)
                tile.pack(fill="x", padx=6, pady=3)
                icon_name, color = ("circle-check", theme.GOOD) if task.finished else (task.icon, theme.ACCENT if task is following else theme.MUTED)
                tail = f"{task.done} / {task.goal}" if task.goal > 1 and not task.finished else ""
                tile.show(task.title, task.note, icon_name, color, current=task is following, quiet=task.finished, tail=tail)

    # --- yo‘l xaritasi --------------------------------------------------------------------------
    def _road(self, progress: Progress) -> None:
        """Hozirgi bo‘lak: oldingi oraliq imtihondan keyingisigacha bo‘lgan darslar."""
        if progress.current is None:
            return
        one = next((one for one in progress.checkpoints if not progress.passed(one)), None)
        lessons = one.lessons if one else progress.lessons[-6:]
        head = plain(self._body)
        head.pack(fill="x", padx=8, pady=(20, 6))
        label(head, "Yo‘l xaritasi", 17, bold=True).pack(side="left")
        button(head, "Hammasini ko‘rish", lambda: self.app.open_page("course"), kind="ghost", icon="route", height=30).pack(side="right")
        box = card(self._body)
        box.pack(fill="x", padx=6)
        row = plain(box)
        row.pack(fill="x", padx=16, pady=(16, 6))
        for column, lesson in enumerate(lessons):
            self._stop(row, column, str(lesson.number), self._lesson_state(progress, lesson),
                       lambda lesson=lesson: self.app.open_page("course", lesson=lesson.number))
        if one:
            self._stop(row, len(lessons), "Oraliq imtihon", "now" if progress.is_ready(one) else "locked",
                       lambda: self.app.open_page("course", checkpoint=one.number, level=one.level), weight=3)
        WrapLabel(box, self._road_text(progress, one), 14, theme.MUTED).pack(fill="x", padx=20, pady=(2, 16))

    @staticmethod
    def _lesson_state(progress: Progress, lesson: Lesson) -> str:
        return "done" if progress.finished(lesson) else "now" if lesson is progress.current and progress.is_open(lesson) else "locked"

    @staticmethod
    def _stop(row, column: int, text: str, state: str, command, weight: int = 1) -> None:
        """Yo‘ldagi bitta bekat: o‘tilgan (yashil), hozirgi (sariq) yoki hali yopiq."""
        fill, color = {"done": (theme.GOOD_BG, theme.GOOD), "now": (theme.ACCENT, theme.ON_ACCENT), "locked": (theme.BG, theme.FAINT)}[state]
        row.grid_columnconfigure(column, weight=weight)
        stop = button(row, text, None if state == "locked" else command, height=40, fg_color=fill, text_color=color, font=theme.font(14, bold=True),
                      hover=state != "locked")
        stop.grid(row=0, column=column, sticky="ew", padx=3)

    @staticmethod
    def _road_text(progress: Progress, one: Checkpoint | None) -> str:
        done = f"{progress.level} kursi: {progress.finished_count} / {len(progress.lessons)} dars."
        if one is None:
            return f"{done} Oraliq imtihonlarning hammasi o‘tilgan." if progress.checkpoints else done
        left = sum(not progress.finished(lesson) for lesson in progress.lessons if lesson.number <= one.number)
        return f"{done} Oraliq imtihongacha yana {left} ta dars bor." if left else f"{done} Oraliq imtihon vaqti keldi. {progress.promise(one)}".strip()

    # --- yaqin takrorlar ---------------------------------------------------------------------------
    def _coming(self) -> None:
        """Keyingi kunlarda nimalar qaytishini ilovaning o‘zi hisoblaydi."""
        days = repeat.coming(self.db, COMING_DAYS)
        if not days:
            return
        head = plain(self._body)
        head.pack(fill="x", padx=8, pady=(20, 6))
        label(head, "Yaqin kunlarda takrorlanadi", 17, bold=True).pack(side="left")
        button(head, "To‘liq jadval", lambda: self.app.open_page("vocabulary", tab="plan"), kind="ghost", icon="calendar-days", height=30).pack(side="right")
        box = card(self._body)
        box.pack(fill="x", padx=6)
        plain(box, height=10).pack()
        for day, found in sorted(days.items()):
            row = plain(box)
            row.pack(fill="x", padx=20, pady=3)
            label(row, dates.uz_due(day).capitalize(), 14, theme.ACCENT, bold=True, width=112).pack(side="left", anchor="n")
            WrapLabel(row, ", ".join(map(_named, found)), 14).pack(side="left", fill="x", expand=True)
        plain(box, height=10).pack()

    # --- natijalar --------------------------------------------------------------------------------------
    def _facts(self, stats: dict) -> None:
        row = plain(self._body)
        row.pack(fill="x", pady=(20, 0))
        row.grid_columnconfigure((0, 1, 2), weight=1, uniform="facts")
        streak = f"{stats['streak']} kun" if stats["streak"] else "Bugun boshlang"
        facts = (
            ("flame", theme.ACCENT, streak, "Ketma-ket mashq", None),
            ("book-open", theme.INFO, f"{stats['learned']} / {stats['total']}", "O‘tilgan so‘zlar", lambda: self.app.open_page("vocabulary", tab="list")),
            ("bookmark-x", theme.BAD, f"{stats['mistakes']} ta so‘z", "Xatolar banki", lambda: self.app.open_page("vocabulary", tab="mistakes")),
        )
        for column, (icon_name, color, value, name, command) in enumerate(facts):
            box = card(row)
            box.grid(row=0, column=column, sticky="nsew", padx=6)
            ctk.CTkLabel(box, text="", image=theme.icon(icon_name, 24, color)).pack(side="left", padx=(18, 12), pady=16)
            texts = plain(box)
            texts.pack(side="left", pady=10)
            label(texts, value, 17, bold=True).pack(anchor="w")
            label(texts, name, 13, theme.MUTED).pack(anchor="w")
            if command:
                button(box, "", command, kind="ghost", icon="arrow-right", width=36, height=36).pack(side="right", padx=10)

    def _results(self) -> None:
        rows = [row for row in self.db.attempts(limit=20) if row["kind"] in KINDS][:5]
        if not rows:
            return
        label(self._body, "Oxirgi natijalar", 17, bold=True).pack(anchor="w", padx=8, pady=(22, 8))
        box = card(self._body)
        box.pack(fill="x", padx=6)
        for index, row in enumerate(rows):
            name, icon_name = KINDS[row["kind"]]
            line = plain(box)
            line.pack(fill="x", padx=18, pady=(12 if index == 0 else 5, 12 if index == len(rows) - 1 else 5))
            ctk.CTkLabel(line, text="", image=theme.icon(icon_name, 18, theme.MUTED)).pack(side="left", padx=(0, 12))
            own = row["payload"].get("book", "").startswith(shelf.ID)  # o‘z kitobida savollar yo‘q, ball ham qo‘yilmaydi
            label(line, "O‘qildi" if own else f"{row['score']} ball", 14, theme.score_color(row["score"]), bold=True).pack(side="right")
            label(line, datetime.fromisoformat(row["created_at"]).strftime("%d.%m  %H:%M"), 13, theme.FAINT).pack(side="right", padx=18)
            label(line, f"{name}, {row['level']}: {short(row['title'], 60)}", 14).pack(side="left")


def _named(one: repeat.Repeat) -> str:
    """“3-dars lug‘ati (7-kun)” yoki “3-dars mavzusi (2-kun)”"""
    return f"{one.name} {'mavzusi' if one.kind == repeat.TOPIC else 'lug‘ati'} ({one.days[one.number - 1]}-kun)"
