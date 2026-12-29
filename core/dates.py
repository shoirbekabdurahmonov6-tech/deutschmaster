"""Bugungi sana va uning so‘z bilan yozilishi. Takrorlash jadvali “bugun”ni faqat shu yerdan oladi (testlar vaqtni now() orqali suradi)."""
from __future__ import annotations

from datetime import date, datetime, timedelta

UZ_DAYS = ("Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba")
UZ_DAYS_SHORT = ("Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya")
UZ_MONTHS = ("yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr")
DE_DAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
DE_MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")


def now() -> datetime:
    return datetime.now()


def today() -> date:
    return now().date()


def uz_date(day: date) -> str:
    """Juma, 25-dekabr 2026-yil"""
    return f"{UZ_DAYS[day.weekday()]}, {day.day}-{UZ_MONTHS[day.month - 1]} {day.year}-yil"


def de_date(day: date) -> str:
    """Freitag, 25. Dezember 2026"""
    return f"{DE_DAYS[day.weekday()]}, {day.day}. {DE_MONTHS[day.month - 1]} {day.year}"


def uz_short(day: date) -> str:
    """29-dekabr"""
    return f"{day.day}-{UZ_MONTHS[day.month - 1]}"


def uz_due(day: date) -> str:
    """bugun | ertaga | 5-yanvar"""
    gap = (day - today()).days
    return "bugun" if gap <= 0 else "ertaga" if gap == 1 else uz_short(day)


def uz_moment(moment: datetime, now: datetime) -> str:
    """bugun 19:00 | ertaga 07:30 | seshanba kuni 19:00"""
    gap = (moment.date() - now.date()) // timedelta(days=1)
    name = "bugun" if gap == 0 else "ertaga" if gap == 1 else f"{UZ_DAYS[moment.weekday()].lower()} kuni"
    return f"{name} {moment:%H:%M}"
