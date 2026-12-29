import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime

import pytest

from core import config, dates, reminders
from core.reminders import Alarm
from core.single import Instance

FRIDAY = datetime(2026, 12, 25, 18, 0)


@pytest.mark.parametrize("text, time_", [("7:5", "07:05"), ("19.30", "19:30"), ("0705", "07:05"), ("7", "07:00"), (" 23:59 ", "23:59")])
def test_time_is_understood(text, time_):
    assert reminders.clean_time(text) == time_


@pytest.mark.parametrize("text", ["", "25:00", "12:60", "kech", "1:2:3"])
def test_wrong_time_is_explained(text):
    with pytest.raises(ValueError, match="19:30"):
        reminders.clean_time(text)


def test_next_ring():
    every_day, monday = Alarm("19:00"), Alarm("07:30", (1,))
    assert reminders.next_ring([every_day, monday], FRIDAY) == datetime(2026, 12, 25, 19, 0)
    assert reminders.next_text([monday], FRIDAY) == "dushanba kuni 07:30"
    assert reminders.next_text([Alarm("17:00")], FRIDAY) == "ertaga 17:00"
    assert reminders.next_text([Alarm(on=False)], FRIDAY) == "yoqilmagan"
    assert reminders.shift_time("23:58", 5) == "00:03" and reminders.shift_time("00:00", -5) == "23:55"


def test_alarms_are_saved_and_broken_settings_do_not_crash(db):
    assert reminders.load(db) == [Alarm("19:00")]
    alarms = [Alarm("06:45", (1, 3, 5)), Alarm("21:00", on=False)]
    reminders.save(db, alarms)
    assert reminders.load(db) == alarms
    db.set_setting("alarms", "buzuq")
    assert reminders.load(db) == [Alarm()]


def test_windows_task_file(monkeypatch):
    monkeypatch.setenv("USERDOMAIN", "LENOVO")
    monkeypatch.setenv("USERNAME", "Ali & Vali")
    root = ET.fromstring(reminders.task_xml([Alarm("06:45", (1, 7)), Alarm("21:00")], wake=True).split("\n", 1)[1])
    space = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
    triggers = root.findall("t:Triggers/t:CalendarTrigger", space)
    assert [trigger.find("t:StartBoundary", space).text for trigger in triggers] == ["2026-01-01T06:45:00", "2026-01-01T21:00:00"]
    days = [day.tag.split("}")[1] for day in triggers[0].find("t:ScheduleByWeek/t:DaysOfWeek", space)]
    assert days == ["Monday", "Sunday"]
    assert root.find("t:Principals/t:Principal/t:UserId", space).text == "LENOVO\\Ali & Vali"
    assert root.find("t:Settings/t:WakeToRun", space).text == "true"
    assert root.find("t:Actions/t:Exec/t:Arguments", space).text.endswith("--eslatma")


def test_schedule_is_written_once(db, monkeypatch):
    calls = []

    def fake(command, **_options):
        calls.append(command[1])
        return subprocess.CompletedProcess(command, 0, b"", b"")

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(subprocess, "run", fake)
    config.ensure_dirs()
    assert reminders.schedule(db) and reminders.schedule(db)
    assert calls == ["/Create", "/Query"]  # o‘zgarish bo‘lmasa, jadval qayta yozilmaydi
    reminders.save(db, [Alarm(on=False)])
    assert reminders.schedule(db) and calls[-1] == "/Delete"


def test_dates_in_two_languages():
    assert dates.uz_date(FRIDAY.date()) == "Juma, 25-dekabr 2026-yil"
    assert dates.de_date(FRIDAY.date()) == "Freitag, 25. Dezember 2026"


def test_second_copy_calls_the_first():
    messages = []
    first, second = Instance("sinov"), Instance("sinov")
    assert first.claim(messages.append) and not second.claim() and second.call("open")
    deadline = time.time() + 2
    while not messages and time.time() < deadline:
        time.sleep(0.01)
    assert messages == ["open"]
    first.close()
    assert not second.call("open")
