"""Yo‘llar, .env kalitlari va JSON sozlama fayllari.

Boshqa modullar fayl yo‘lini yoki API kalitini faqat shu yerdan oladi.
"""
from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values, set_key

APP_NAME = "DeutschMaster AI"
APP_VERSION = "3.0.0"

FROZEN = bool(getattr(sys, "frozen", False))
PROJECT_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
# Dastur bilan keladigan o‘zgarmas fayllar (rasmlar, promptlar, lug‘at).
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", PROJECT_DIR))
# Windows shu foydalanuvchining ilovalari uchun ajratgan joy: C:\Users\<ism>\AppData\Local\DeutschMaster AI
USER_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config") / "DeutschMaster AI"
# Foydalanuvchi fayllari (.env, baza, audio kesh). ZIP versiyada ilova papkasining o‘zida, o‘rnatilgan .exe da esa USER_DIR ichida turadi:
# dastur yangilansa ham, o‘chirib qayta o‘rnatilsa ham natijalar qoladi.
HOME_DIR = Path(os.environ.get("DEUTSCHMASTER_HOME") or (USER_DIR if FROZEN else PROJECT_DIR))

DATA_DIR = HOME_DIR / "data"
AUDIO_CACHE_DIR = DATA_DIR / "audio_cache"
PICTURES_DIR = DATA_DIR / "rasmlar"
DB_PATH = DATA_DIR / "deutschmaster.db"
LOG_PATH = DATA_DIR / "xatolar.log"
ENV_PATH = HOME_DIR / ".env"
# Google kirish ma’lumoti ilova papkasidan tashqarida turadi: papkani birovga bersangiz ham, akkauntingiz ketmaydi.
ACCOUNT_DIR = DATA_DIR if "DEUTSCHMASTER_HOME" in os.environ else USER_DIR
ACCOUNT_PATH = ACCOUNT_DIR / "google.json"

ASSETS_DIR = RESOURCE_DIR / "assets"
AVATARS_DIR = ASSETS_DIR / "avatars"
ICONS_DIR = ASSETS_DIR / "icons"
SOUNDS_DIR = ASSETS_DIR / "sounds"
PROMPTS_DIR = RESOURCE_DIR / "prompts"
SEED_DIR = RESOURCE_DIR / "data_seed"
# Ilovaning Google’dagi mijozi (Google Cloud → Clients → Desktop app → Download JSON). Fayl bo‘lsa, kirish bitta tugma: core/google_drive.py
GOOGLE_CLIENT_PATH = RESOURCE_DIR / "google_client.json"
# Yangi versiyalar shu ochiq sahifadan keladi: core/updates.py
UPDATE_PAGE = "https://github.com/shoirbekabdurahmonov6-tech/deutschmaster/releases"
UPDATES_DIR = DATA_DIR / "yangilanish"

# Bazadagi "settings" jadvali bo‘sh bo‘lganda ishlatiladigan qiymatlar.
DEFAULT_SETTINGS = {
    "level": "A1",
    "tutor": "teacher_m",
    "target_lang": "de",
    "explain_lang": "uz",
    "speech_lang": "auto",
    "speak_replies": "1",
    "speak_cards": "1",
    "reader_size": "17",
    "reader_speed": "1.0",
    "check_plural": "0",
    "repeat_words": "1, 3, 7, 14, 30, 70",  # dars lug‘ati necha kunda qaytadi, oxirgisidan keyin so‘ralmaydi (core/repeat.py)
    "repeat_topic": "1, 2, 7",  # darsning mavzusi
    "ai_preference": "auto",
    "mic_device": "",
    "alarms": '[{"time": "19:00", "days": [1, 2, 3, 4, 5, 6, 7], "on": true}]',
    "alarm_sound": "budilnik",
    "alarm_snooze": "10",
    "alarm_skip_done": "1",
    "alarm_wake": "0",
    "cloud_auto": "1",
    "cloud_keys": "1",  # AI kalitlari ham o‘z Drive’iga saqlanadi (core/cloud_keys.py)
    "update_auto": "1",  # yangi versiyani o‘zi tekshiradi
    "update_later": "",  # “Keyinroq” bosilgan kun: o‘sha kuni xabar qayta chiqmaydi
}


def ensure_dirs() -> None:
    for folder in (DATA_DIR, AUDIO_CACHE_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def api_key(name: str) -> str:
    """Kalitni har safar .env dan o‘qiydi, shuning uchun qayta ishga tushirish shart emas."""
    from_file = dotenv_values(ENV_PATH).get(name) if ENV_PATH.exists() else None
    return (from_file or os.environ.get(name) or "").strip()


def save_api_key(name: str, value: str) -> None:
    if not ENV_PATH.exists():
        ENV_PATH.write_text("", encoding="utf-8")
    set_key(str(ENV_PATH), name, value.strip(), quote_mode="never", encoding="utf-8")


def user_folder(name: str) -> Path:
    """Foydalanuvchining “Downloads” yoki “Desktop” papkasi. Windows’da u boshqa diskka yoki OneDrive’ga ko‘chirilgan bo‘lishi mumkin."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as folders:
            return Path(os.path.expandvars(winreg.QueryValueEx(folders, {"Downloads": "{374DE290-123F-4565-9164-39C4925E467B}"}.get(name, name))[0]))
    except (ImportError, OSError):
        return Path.home() / name


def _user_or_bundled(name: str) -> Path:
    """HOME_DIR ichida shu nomli fayl bo‘lsa, o‘sha ustun turadi (.exe uchun ham tahrirlash mumkin)."""
    override = HOME_DIR / name
    return override if override.exists() else RESOURCE_DIR / name


@lru_cache(maxsize=None)
def models() -> dict:
    return json.loads(_user_or_bundled("models.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def tutors() -> dict:
    """tutors.json: 6 ta ustoz (xarakter, ovoz, tembr) va dialog o‘quvchi ovozlar."""
    return json.loads(_user_or_bundled("tutors.json").read_text(encoding="utf-8"))


def tutor(tutor_id: str) -> dict:
    """Noma’lum id kelsa, ro‘yxatdagi birinchi ustoz qaytadi (masalan, ustoz fayldan olib tashlangan bo‘lsa)."""
    data = tutors()
    return data["tutors"].get(tutor_id) or data["tutors"][data["order"][0]]
