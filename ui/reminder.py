"""Budilnik sozlamasi: vaqt, hafta kunlari, ohang va sinab ko‘rish. Sozlamalar sahifasida turadi."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime

import customtkinter as ctk

from core import config, dates, reminders
from ui import theme
from ui.widgets import WrapLabel, bind_enter, button, clear, label, menu, plain

SNOOZES = {"5 daqiqa": "5", "10 daqiqa": "10", "15 daqiqa": "15", "30 daqiqa": "30"}


class ReminderSection(ctk.CTkFrame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, fg_color=theme.CARD, corner_radius=theme.RADIUS)
        self.app, self.db = app, app.db
        self._alarms = reminders.load(self.db)
        self._scheduled: bool | None = None
        head = plain(self)
        head.pack(fill="x", padx=20, pady=(16, 6))
        button(head, "Vaqt qo‘shish", self._add, icon="alarm-clock-plus", height=36).pack(side="right")
        self._status = WrapLabel(head, "", 14, theme.MUTED)
        self._status.pack(side="left", fill="x", expand=True)
        self._rows = plain(self)
        self._rows.pack(fill="x", padx=14)
        self._build_options()
        self._show_rows()

    # --- vaqtlar -------------------------------------------------------------------
    def _show_rows(self) -> None:
        clear(self._rows)
        for index, alarm in enumerate(self._alarms):
            self._alarm_row(index, alarm)
        self._show_status()

    def _alarm_row(self, index: int, alarm: reminders.Alarm) -> None:
        row = ctk.CTkFrame(self._rows, fg_color=theme.RAISED, corner_radius=10)
        row.pack(fill="x", pady=4)
        power = ctk.CTkSwitch(row, text="", width=46, command=lambda: self._change(index, on=power.get() == 1))
        if alarm.on:
            power.select()
        power.pack(side="left", padx=(14, 4), pady=12)
        button(row, "", lambda: self._shift(index, -5), kind="ghost", icon="minus", width=32, height=36).pack(side="left")
        time = ctk.CTkEntry(row, width=92, height=42, font=theme.font(20, bold=True), justify="center")
        time.insert(0, alarm.time)
        time.pack(side="left", padx=2)
        time.bind("<FocusOut>", lambda _event: self._typed(index, time))
        bind_enter(time, self.focus_set)
        button(row, "", lambda: self._shift(index, 5), kind="ghost", icon="plus", width=32, height=36).pack(side="left")
        days = plain(row)
        days.pack(side="left", padx=14)
        for number, name in enumerate(dates.UZ_DAYS_SHORT, 1):
            active = number in alarm.days
            button(days, name, lambda value=number: self._toggle_day(index, value), width=38, height=32, corner_radius=8,
                   fg_color=theme.ACCENT if active else theme.CARD, hover_color=theme.ACCENT_HOVER if active else theme.HOVER,
                   text_color=theme.ON_ACCENT if active else theme.MUTED, font=theme.font(13, bold=active)).pack(side="left", padx=2)
        button(row, "", lambda: self._remove(index), kind="danger", icon="trash-2", width=36, height=36).pack(side="right", padx=10)

    def _add(self) -> None:
        self._alarms.append(reminders.Alarm(reminders.shift_time(self._alarms[-1].time, 60) if self._alarms else "19:00"))
        self._store()

    def _remove(self, index: int) -> None:
        self._alarms.pop(index)
        self._store()

    def _change(self, index: int, **values) -> None:
        self._alarms[index] = replace(self._alarms[index], **values)
        self._store()

    def _shift(self, index: int, minutes: int) -> None:
        self._change(index, time=reminders.shift_time(self._alarms[index].time, minutes))

    def _typed(self, index: int, entry: ctk.CTkEntry) -> None:
        try:
            time = reminders.clean_time(entry.get())
        except ValueError as error:
            self.app.show_error(error)
            time = self._alarms[index].time
        if time != self._alarms[index].time:
            self._change(index, time=time)
        elif entry.get() != time:
            entry.delete(0, "end")
            entry.insert(0, time)

    def _toggle_day(self, index: int, day: int) -> None:
        days = set(self._alarms[index].days) ^ {day}
        if not days:
            self.app.toast("Kamida bitta kun qolsin. Kerak bo‘lmasa, chapdagi tugma bilan o‘chiring.")
            return
        self._change(index, days=tuple(sorted(days)))

    # --- qo‘shimcha sozlamalar ---------------------------------------------------------
    def _build_options(self) -> None:
        row = plain(self)
        row.pack(fill="x", padx=20, pady=(12, 4))
        sounds = {name: code for code, name in reminders.SOUNDS.items()}
        label(row, "Ohang", 15).pack(side="left")
        button(row, "", self._listen, kind="ghost", icon="volume-2", width=40).pack(side="right", padx=(6, 0))
        menu(row, list(sounds), reminders.SOUNDS.get(self.db.setting("alarm_sound"), ""),
             lambda name: (self.db.set_setting("alarm_sound", sounds[name]), self._listen()), width=184).pack(side="right")
        row = plain(self)
        row.pack(fill="x", padx=20, pady=4)
        label(row, "“Keyinroq” tugmasi necha daqiqaga suradi", 15).pack(side="left")
        saved = next((name for name, code in SNOOZES.items() if code == self.db.setting("alarm_snooze")), "10 daqiqa")
        menu(row, list(SNOOZES), saved, lambda name: self.db.set_setting("alarm_snooze", SNOOZES[name]), width=230).pack(side="right")
        self._switch("Bugungi vazifalar bajarilgan bo‘lsa, chalmasin", "alarm_skip_done")
        self._switch("Kompyuter uyqu rejimida bo‘lsa, uyg‘otib chalsin", "alarm_wake", after=self._schedule)
        row = plain(self)
        row.pack(fill="x", padx=16, pady=(8, 16))
        button(row, "Hozir sinab ko‘rish", lambda: reminders.start_process("--eslatma", "--sinov"), icon="alarm-clock", height=38).pack(side="left")

    def _switch(self, text: str, key: str, after=None) -> None:
        def changed() -> None:
            self.db.set_setting(key, switch.get())
            if after:
                after()

        switch = ctk.CTkSwitch(self, text=text, font=theme.font(15), command=changed)
        if self.db.setting(key) == "1":
            switch.select()
        switch.pack(anchor="w", padx=20, pady=6)

    def _listen(self) -> None:
        path = config.SOUNDS_DIR / f"{self.db.setting('alarm_sound')}.wav"
        self.app.play_file(path)

    # --- saqlash ----------------------------------------------------------------------------
    def _store(self) -> None:
        reminders.save(self.db, self._alarms)
        self._show_rows()
        self._schedule()

    def _schedule(self) -> None:
        self.app.tasks.run(lambda: reminders.schedule(self.db), self._registered)

    def _registered(self, done: bool) -> None:
        self._scheduled = done
        if self.winfo_exists():
            self._show_status()

    def _show_status(self) -> None:
        when = reminders.next_text(self._alarms, datetime.now())
        if when == "yoqilmagan":
            text = "Eslatma yoqilmagan."
        elif self._scheduled is False:
            text = f"Keyingi eslatma: {when}. Windows jadvaliga yozilmadi, shuning uchun faqat ilova ochiq paytda chaladi."
        else:
            text = f"Keyingi eslatma: {when}. Ilova yopiq bo‘lsa ham chaladi, kompyuter yoniq bo‘lsa bas."
        self._status.configure(text=text)
