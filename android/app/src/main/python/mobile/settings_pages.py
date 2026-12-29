"""Sozlamalar: kalitlar, budilnik, Google akkaunt."""
from __future__ import annotations

import json
import logging
import threading
from datetime import datetime

from core import cloud_keys, config, content, dates, google_drive, plan, reminders, repeat, srs
from mobile import views
from mobile.state import State, api, level, notice, sync_now

log = logging.getLogger(__name__)
ALARM_TASKS = 5  # budilnik oynasida ko‘rinadigan vazifalar, qolganlari bir qatorda aytiladi
REPEATS = ("repeat_words", "repeat_topic")
EDITABLE = {"tutor", "target_lang", "explain_lang", "speech_lang", "speak_replies", "speak_cards", "check_plural", "ai_preference",
            "alarm_sound", "alarm_snooze", "alarm_skip_done", "cloud_auto", "reader_size", "reader_speed", "update_auto"}


@api
def settings() -> dict:
    providers = config.models()["providers"]
    tutors = config.tutors()
    return {
        "version": config.APP_VERSION, "values": {key: State.db.setting(key) for key in (*EDITABLE, *REPEATS)},
        "keys": [{"id": name, "title": one["title"], "url": one["key_url"], "saved": bool(config.api_key(one["env_key"]))} for name, one in providers.items()],
        "languages": {code: content.LANGUAGES[code] for code in ("uz", "ru", "en")}, "sounds": reminders.SOUNDS, "days": list(dates.UZ_DAYS_SHORT),
        "tutors": [{"id": one, "name": tutors["tutors"][one]["name"]} for one in tutors["order"]],
        "alarms": alarms(), "cloud": cloud(),
    }


@api
def setting_save(key: str, value: str) -> None:
    if key not in EDITABLE:
        raise ValueError(f"Noma’lum sozlama: {key}")
    State.db.set_setting(key, value)


@api
def repeat_save(setting: str, text: str) -> str:
    """Takrorlash kunlari, masalan “1, 3, 7”. Kutilayotgan takrorlar sanasi ham qayta hisoblanadi."""
    if setting not in REPEATS:
        raise ValueError(f"Noma’lum sozlama: {setting}")
    State.db.set_repeat_days(setting, text)
    return State.db.setting(setting)


@api
def key_save(provider: str, value: str) -> str:
    """Kalitni saqlaydi va tekshiradi. Qaytadi: ishlagan model nomi, kalit o‘chirilgan bo‘lsa bo‘sh."""
    value = "".join(value.split())
    cloud_keys.save(State.db, config.models()["providers"][provider]["env_key"], value)
    State.client.reset()
    return State.client.test_provider(provider) if value else ""


@api
def key_test(provider: str) -> str:
    State.client.reset()
    return State.client.test_provider(provider)


# --- budilnik ------------------------------------------------------------------------------
@api
def alarms() -> dict:
    rows = reminders.load(State.db)
    return {"rows": [{"time": one.time, "days": list(one.days), "on": one.on} for one in rows], "next": reminders.next_text(rows, datetime.now())}


@api
def alarms_save(rows: list[dict]) -> dict:
    reminders.save(State.db, [reminders.Alarm(reminders.clean_time(row["time"]), tuple(row["days"]), bool(row["on"])) for row in rows])
    return alarms()


@api
def alarm_state() -> str:
    """Budilnik ilova yopiq paytda ham ishlashi uchun Android tomoniga beriladigan ma’lumot (Alarms.java o‘qiydi)."""
    db = State.db
    tasks = plan.today(db)
    done, total = plan.progress(tasks)
    tutor = config.tutor(db.setting("tutor"))
    words, following = db.practice_words(level(), limit=1), plan.now(db, tasks)
    left = sorted((task for task in tasks if not task.finished), key=lambda task: task is not following)
    return json.dumps({
        "alarms": [{"time": one.time, "days": list(one.days), "on": one.on} for one in reminders.load(db)],
        "sound": db.setting("alarm_sound"), "snooze": int(db.setting("alarm_snooze")), "skip_done": db.setting("alarm_skip_done") == "1",
        "tutor": db.setting("tutor"), "text": tutor["alarm"], "day": dates.today().isoformat(), "done": done, "total": total,
        "tasks": [task.title for task in left[:ALARM_TASKS]] + ([f"va yana {len(left) - ALARM_TASKS} ta vazifa"] if len(left) > ALARM_TASKS else []),
        "all_tasks": _other_day(left), "left": [task.id for task in left],
        "word": f"{srs.headword(words[0])} — {words[0]['uz']}" if words else "",
    }, ensure_ascii=False)


def _other_day(left: list[plan.DailyTask]) -> list[str]:
    """Ilova keyingi kunlarda ochilmagan bo‘lsa, budilnikda ko‘rinadigan vazifalar: bugun qolgan va ertaga qaytadigan takrorlar, keyin yangi mavzu."""
    repeats = [task.title for task in left if task.group == plan.REPEAT]
    repeats += [f"Takrorlash: {views.repeat_name(one)}" for rows in repeat.coming(State.db, 1).values() for one in rows]
    return [*repeats[:ALARM_TASKS - 2], "Kursdagi navbatdagi dars", "Kunlik ikki mashq"]


# --- Google -----------------------------------------------------------------------------------
# Bildirishnomada turadigan yo‘riqnoma: brauzer ochilganda ilova ko‘rinmaydi
NOTES = {"file": "Ulanish faylini tanlash uchun ilovaga qayting.", "sign_in": "Brauzerda akkauntingizni tanlab ruxsat bering, keyin ilovaga qayting.",
         "drive": "Brauzerda “Enable” tugmasini bosing, keyin ilovaga qayting."}


class _Link:
    """Ulash jarayoni. Fon oqimida boradi: sahifa almashsa ham to‘xtamaydi."""
    step = ""  # "" | start | file | sign_in | drive | save
    page = ""  # shu qadamda brauzerda ochiladigan sahifa
    outcome: dict = {}  # oxirgi ulash natijasi, sahifaga bir marta beriladi


@api
def cloud() -> dict:
    account = State.sync.account
    saved, outcome, _Link.outcome = account.saved_at, _Link.outcome, {}
    return {"has_client": account.has_client, "signed_in": account.signed_in, "email": account.email, "one_step": account.one_step, "outdated": account.outdated, "step": _Link.step, "outcome": outcome, "notice": notice() if not _Link.step else "", "keys": cloud_keys.enabled(State.db),
            "setup": google_drive.SETUP_PAGE, "saved": f"{datetime.fromisoformat(saved):%d.%m.%Y %H:%M}" if saved else ""}


@api
def cloud_connect(afresh: bool = False) -> dict:
    if not _Link.step:
        _Link.step, _Link.page, _Link.outcome = "start", "", {}
        threading.Thread(target=_connect, args=(afresh,), daemon=True).start()
    return cloud()


def _connect(afresh: bool) -> None:
    outcome = {}
    try:
        email = State.sync.account.connect(_show, afresh)
        State.host.signedIn()
        _Link.step = "save"
        sync_now()
        outcome = {"text": f"Google akkaunt ulandi: {email}", "ok": True}
    except google_drive.GoogleError as error:
        if error.kind != "cancelled":
            outcome = {"text": str(error), "ok": False}
    except Exception as error:  # noqa: BLE001 - sahifa kutib qolmasin
        log.exception("Google ulanmadi")
        outcome = {"text": f"Kutilmagan xato: {error}", "ok": False}
    finally:
        _Link.outcome = outcome  # avval natija: sahifa bo‘sh qadamni ko‘rsa, so‘rashdan to‘xtaydi
        _Link.step = ""
        State.host.connecting("")


def _show(step: str, page: str) -> None:
    """Fayl qadamida brauzer o‘zi ochilmaydi: fayl ko‘pincha kompyuterdan keladi."""
    _Link.step, _Link.page = step, page
    State.host.connecting(NOTES[step])
    if step != "file":
        State.host.openUrl(page)


@api
def cloud_page() -> None:
    """Shu qadamning sahifasini (qayta) ochadi."""
    if _Link.page:
        State.host.openUrl(_Link.page)


@api
def cloud_client(text: str) -> dict:
    """Foydalanuvchi tanlagan client_secret….json fayli. Qabul qilingach, ulash o‘zi davom etadi."""
    path = config.DATA_DIR / "mijoz.json"
    path.write_text(text, encoding="utf-8")
    try:
        State.sync.account.use_client_file(path)
    finally:
        path.unlink(missing_ok=True)
    return cloud()


@api
def cloud_cancel() -> None:
    State.sync.account.cancel()


@api
def cloud_save() -> dict:
    sync_now()
    return cloud()


@api
def cloud_keys_switch(on: bool) -> dict:
    """AI kalitlari Drive’dan darhol o‘chsin yoki darhol saqlansin."""
    cloud_keys.switch(State.db, on)
    sync_now()
    return cloud()


@api
def cloud_sign_out() -> dict:
    State.sync.account.sign_out()
    return cloud()
