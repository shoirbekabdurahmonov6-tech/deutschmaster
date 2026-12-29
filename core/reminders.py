"""Budilnik: vaqtlar ro‘yxati, keyingi jiringlash va Windows vazifalar jadvali (Task Scheduler).

Ilova yopiq bo‘lsa ham vaqti kelganda Windows “main.py --eslatma” buyrug‘ini ishga tushiradi,
u esa ui/alarm_window.py oynasini ochadi. Fonda doimiy ishlab turadigan dastur kerak emas.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape, unescape

from core import config, dates

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
TASK_NAME = "DeutschMasterAI_Eslatma"
ALL_DAYS = (1, 2, 3, 4, 5, 6, 7)
XML_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
SOUNDS = {"budilnik": "Budilnik", "qongiroq": "Qo‘ng‘iroq", "marimba": "Yumshoq ohang"}


@dataclass(frozen=True)
class Alarm:
    time: str = "19:00"
    days: tuple[int, ...] = ALL_DAYS  # 1 — dushanba, 7 — yakshanba
    on: bool = True


# --- sozlama -------------------------------------------------------------------
def load(db: Database) -> list[Alarm]:
    try:
        rows = json.loads(db.setting("alarms"))
        return [Alarm(clean_time(row["time"]), tuple(sorted(set(row["days"]) & set(ALL_DAYS))), bool(row["on"])) for row in rows]
    except (ValueError, TypeError, KeyError):
        log.warning("Budilnik sozlamasi buzilgan, boshlang‘ich vaqt qaytarildi")
        return [Alarm()]


def save(db: Database, alarms: list[Alarm]) -> None:
    db.set_setting("alarms", json.dumps([asdict(alarm) for alarm in alarms]))


def clean_time(text: str) -> str:
    """“7:5”, “7.05”, “0705” -> “07:05”. Bunday vaqt bo‘lmasa ValueError."""
    match = re.fullmatch(r"(\d{1,2})\s*[:.,\-\s]\s*(\d{1,2})", text.strip()) or re.fullmatch(r"(\d{1,2})(\d{2})?", text.strip())
    if match:
        hour, minute = int(match.group(1)), int(match.group(2) or 0)
        if hour < 24 and minute < 60:
            return f"{hour:02d}:{minute:02d}"
    raise ValueError("Vaqtni 19:30 ko‘rinishida yozing.")


def shift_time(time: str, minutes: int) -> str:
    moment = datetime.strptime(time, "%H:%M") + timedelta(minutes=minutes)
    return moment.strftime("%H:%M")


def next_ring(alarms: list[Alarm], now: datetime) -> datetime | None:
    moments = []
    for alarm in alarms:
        if not alarm.on:
            continue
        hour, minute = map(int, alarm.time.split(":"))
        for gap in range(8):
            moment = (now + timedelta(days=gap)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            if moment > now and moment.isoweekday() in alarm.days:
                moments.append(moment)
                break
    return min(moments, default=None)


def next_text(alarms: list[Alarm], now: datetime) -> str:
    moment = next_ring(alarms, now)
    return dates.uz_moment(moment, now) if moment else "yoqilmagan"


# --- ishga tushirish buyrug‘i ------------------------------------------------------
def launch_command(*arguments: str) -> list[str]:
    """Ilovani konsol oynasisiz ochadigan buyruq."""
    if config.FROZEN:
        return [sys.executable, *arguments]
    python = Path(sys.executable)
    windowless = python.with_name("pythonw.exe")
    return [str(windowless if windowless.exists() else python), str(config.PROJECT_DIR / "main.py"), *arguments]


def start_process(*arguments: str) -> None:
    subprocess.Popen(launch_command(*arguments), cwd=str(config.PROJECT_DIR), close_fds=True)


# --- Windows vazifalar jadvali -------------------------------------------------------
def schedule(db: Database) -> bool:
    """Budilniklarni Windows jadvaliga yozadi. Fon oqimida chaqiring. True — ilova yopiq bo‘lsa ham chaladi."""
    if not sys.platform.startswith("win"):
        return False
    alarms = [alarm for alarm in load(db) if alarm.on and alarm.days]
    if not alarms:
        if _schtasks("/Query", "/TN", TASK_NAME):
            _schtasks("/Delete", "/TN", TASK_NAME, "/F")
        db.set_setting("alarm_signature", "")
        return True
    text = task_xml(alarms, wake=db.setting("alarm_wake") == "1")
    signature = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if db.setting("alarm_signature") == signature and _schtasks("/Query", "/TN", TASK_NAME):
        return True
    path = config.DATA_DIR / "eslatma.xml"
    path.write_text(text, encoding="utf-16")
    done = _schtasks("/Create", "/TN", TASK_NAME, "/XML", str(path), "/F")
    path.unlink(missing_ok=True)
    db.set_setting("alarm_signature", signature if done else "")
    return done


def scheduled_folder() -> Path | None:
    """Jadvaldagi eslatma qaysi papkadagi ilovani ochadi: o‘rnatilgan versiya eski papkani shu yerdan topadi."""
    if not sys.platform.startswith("win"):
        return None
    found = re.search(r"<WorkingDirectory>(.+?)</WorkingDirectory>", _run_schtasks("/Query", "/TN", TASK_NAME, "/XML")[1])
    return Path(unescape(found.group(1))) if found else None


def _schtasks(*arguments: str) -> bool:
    code, text = _run_schtasks(*arguments)
    if code and arguments[0] != "/Query":
        log.warning("schtasks %s: %s", arguments[0], text.strip())
    return code == 0


def _run_schtasks(*arguments: str) -> tuple[int, str]:
    try:
        result = subprocess.run(["schtasks", *arguments], capture_output=True, timeout=30, encoding="oem", errors="replace",
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        log.exception("schtasks ishga tushmadi")
        return 1, ""
    return result.returncode, result.stdout or result.stderr


def task_xml(alarms: list[Alarm], wake: bool) -> str:
    """Kompyuter o‘chiq paytda o‘tib ketgan eslatma yoqilgach chaladi (StartWhenAvailable), batareyada ham ishlaydi."""
    triggers = "".join(
        f"""
    <CalendarTrigger>
      <StartBoundary>2026-01-01T{alarm.time}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByWeek>
        <DaysOfWeek>{''.join(f'<{XML_DAYS[day - 1]} />' for day in alarm.days)}</DaysOfWeek>
        <WeeksInterval>1</WeeksInterval>
      </ScheduleByWeek>
    </CalendarTrigger>""" for alarm in alarms)
    program, *arguments = launch_command("--eslatma")
    user = "\\".join(filter(None, (os.environ.get("USERDOMAIN", ""), os.environ.get("USERNAME", ""))))
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>DeutschMaster AI: nemis tili mashqlari vaqti haqida eslatma</Description>
  </RegistrationInfo>
  <Triggers>{triggers}
  </Triggers>
  <Principals>
    <Principal id="Author">
      {f'<UserId>{escape(user)}</UserId>' if user else ''}
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <Enabled>true</Enabled>
    <WakeToRun>{'true' if wake else 'false'}</WakeToRun>
    <ExecutionTimeLimit>PT2H</ExecutionTimeLimit>
    <Priority>5</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{escape(program)}</Command>
      <Arguments>{escape(subprocess.list2cmdline(arguments))}</Arguments>
      <WorkingDirectory>{escape(str(config.PROJECT_DIR))}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""
