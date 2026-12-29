"""Bazaning bulut nusxasi: dump() o‘rganish tarixini oladi, merge() boshqa nusxani bazaga qo‘shadi.

Qoidalar: bir xil yozuvning yangisi ustun turadi, natijaning yaxshisi qoladi, takrori qo‘shilmaydi. Shuning uchun ikki qurilmada
o‘qigan odam hech narsa yo‘qotmaydi va merge() ni istalgancha qayta chaqirish mumkin.
Budilnik va mikrofon sozlamasi nusxaga kirmaydi, AI kalitlarini core/cloud_keys.py alohida qo‘shadi.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from core.database import IN_ROUNDS, IS_OWN, SAME_WORD, Database

FORMAT = 1
SETTINGS = ("level", "tutor", "explain_lang", "speech_lang", "speak_replies", "speak_cards", "check_plural", "repeat_words", "repeat_topic",
            "ai_preference")
WORD = ("pos", "article", "lemma")
PROGRESS = ("reps", "interval_days", "ease", "due_date", "last_review", "correct_count", "wrong_count", "in_mistakes", "mistake_streak")
VIDEO = ("title", "topic", "level", "notes", "watched", "updated_at")


@dataclass(frozen=True)
class Table:
    """columns: nusxaga kiradigan ustunlar. keys: yozuvni ikkala nusxada bir xil taniydigan ustunlar.

    update: kalit bir xil bo‘lganda bajariladigan SQL (jadvalda shu kalit yagona bo‘lishi shart), bo‘sh bo‘lsa mavjud yozuv o‘zgarmaydi.
    log: tarix jadvali, yozuvlari hech qachon o‘zgarmaydi. of_word: yozuv lug‘atdagi so‘zga bog‘langan (word_id o‘rniga so‘zning o‘zi yoziladi).
    """
    columns: tuple[str, ...]
    keys: tuple[str, ...]
    where: str = ""
    update: str = ""
    log: bool = False
    of_word: bool = False


def _newer(columns: tuple[str, ...], table: str, moment: str) -> str:
    changes = ", ".join(f"{column} = excluded.{column}" for column in columns)
    return f"UPDATE SET {changes} WHERE COALESCE(excluded.{moment}, '') > COALESCE({table}.{moment}, '')"


TABLES = {
    "words": Table((*WORD, "level", "topic", "lesson", "plural", "forms", "uz", "example_de", "example_uz", "source", "created_at", *PROGRESS), WORD,
                   "last_review IS NOT NULL OR source <> 'seed'", _newer(PROGRESS, "words", "last_review")),
    "reviews": Table((*WORD, "quality", "source", "created_at"), (*WORD, "source", "created_at"), log=True, of_word=True),
    "mistakes": Table((*WORD, "source", "error_type", "user_answer", "correct_answer", "created_at"), (*WORD, "source", "created_at"), log=True, of_word=True),
    "videos": Table(("url", "created_at", *VIDEO), ("url",), "updated_at <> '' OR lesson = 0", _newer(VIDEO, "videos", "updated_at")),
    "lesson_videos": Table(("level", "lesson", "url", "updated_at"), ("level", "lesson"), update=_newer(("url", "updated_at"), "lesson_videos", "updated_at")),
    "attempts": Table(("kind", "level", "title", "score", "payload", "created_at"), ("kind", "title", "created_at"), log=True),
    "chat_messages": Table(("role", "lang", "mode", "text", "created_at"), ("role", "text", "created_at"), log=True),
    "lesson_steps": Table(("level", "lesson", "step", "score", "done_at"), ("level", "lesson", "step"),
                          update="UPDATE SET score = MAX(score, excluded.score), done_at = MAX(done_at, excluded.done_at)"),
    "weak_items": Table(("level", "key", "streak", "due_date", "updated_at"), ("level", "key"),
                        update=_newer(("streak", "due_date", "updated_at"), "weak_items", "updated_at")),
    "repeats": Table(("level", "lesson", "kind", "done", "due_date", "started_at", "last_at"), ("level", "lesson", "kind"),
                     update=_newer(("done", "due_date", "started_at", "last_at"), "repeats", "last_at")),
    "own_words": Table(("level", "lesson", *WORD, "added_at"), ("level", "lesson", *WORD), update="UPDATE SET added_at = MAX(added_at, excluded.added_at)"),
    "own_items": Table(("key", "level", "lesson", "exercise", *WORD, "item", "used", "updated_at"), ("key",),
                       update=_newer(("used", "updated_at"), "own_items", "updated_at")),
    "accepted_answers": Table(("key", "answer", "created_at"), ("key", "answer")),
    "game_scores": Table(("game", "plays", "best", "played_at"), ("game",), update="UPDATE SET plays = MAX(plays, excluded.plays), "
                         "best = MAX(best, excluded.best), played_at = MAX(played_at, excluded.played_at)"),
    "removed": Table(("kind", "key", "removed_at"), ("kind", "key"), update="UPDATE SET removed_at = MAX(removed_at, excluded.removed_at)"),
    "settings": Table(("key", "value"), ("key",), f"key IN ({', '.join(repr(name) for name in SETTINGS)})"),
}
# O‘chirilgan yozuv boshqa nusxadan qaytib kelmaydi. Keyin yana qo‘shilgan bo‘lsa, qoladi.
FORGET = (
    """DELETE FROM words WHERE EXISTS (SELECT 1 FROM removed WHERE kind = 'word' AND key = words.pos || '|' || words.article || '|' || words.lemma
       AND (words.source = 'seed' OR removed_at >= words.created_at))""",
    """DELETE FROM videos WHERE EXISTS (SELECT 1 FROM removed WHERE kind = 'video' AND key = videos.url
       AND (videos.lesson > 0 OR removed_at >= videos.created_at))""",
    """DELETE FROM own_words WHERE EXISTS (SELECT 1 FROM removed WHERE kind = 'own' AND removed_at >= own_words.added_at
       AND key = own_words.level || '|' || own_words.lesson || '|' || own_words.pos || '|' || own_words.article || '|' || own_words.lemma)""",
    *(f"DELETE FROM {table} WHERE NOT EXISTS (SELECT 1 FROM words WHERE words.lemma = {table}.lemma AND words.pos = {table}.pos "
      f"AND words.article = {table}.article)" for table in ("own_words", "own_items")),
    # Boshqa qurilmada mavzuga ulangan kurs so‘zi bu yerda ham ertasidan so‘raladi
    f"""UPDATE words SET reps = 1, due_date = (SELECT date(MAX(added_at), '+1 day') FROM own_words WHERE {SAME_WORD})
        WHERE due_date IS NULL AND last_review IS NULL AND {IS_OWN} AND NOT {IN_ROUNDS}""",
)


def dump(db: Database) -> dict:
    """{"format": 1, "tables": {jadval: {"columns": [...], "rows": [[...], ...]}}}. Bir xil bazadan doim bir xil nusxa chiqadi."""
    with db.transaction() as connection:
        return {"format": FORMAT, "tables": {name: {"columns": list(table.columns), "rows": _rows(connection, name, table)}
                                             for name, table in TABLES.items()}}


def merge(db: Database, data: dict) -> None:
    """Nusxadagi yozuvlarni qo‘shadi. Xato chiqsa, bazada hech narsa o‘zgarmaydi."""
    with db.transaction() as connection:
        for name, table in TABLES.items():
            part = data["tables"].get(name)
            if part and part["rows"]:
                _add(connection, name, table, part["columns"], part["rows"])
        for sql in FORGET:
            connection.execute(sql)
    db.fill_repeats()  # boshqa qurilmada, balki eski versiyada o‘tilgan darslar ham jadvalga tushadi


def _rows(connection: sqlite3.Connection, name: str, table: Table) -> list[list]:
    source = f"{name} JOIN words ON words.id = {name}.word_id" if table.of_word else name
    names = ", ".join(f"words.{column}" if table.of_word and column in WORD else f"{name}.{column}" for column in table.columns)
    where = f"WHERE {table.where}" if table.where else ""
    order = ", ".join(str(1 + table.columns.index(key)) for key in reversed(table.keys))
    return [list(row) for row in connection.execute(f"SELECT {names} FROM {source} {where} ORDER BY {order}")]


def _add(connection: sqlite3.Connection, name: str, table: Table, columns: list[str], rows: list[list]) -> None:
    """Yangiroq ilova qo‘shgan notanish ustunlar tashlab ketiladi."""
    known = [column for column in columns if column in table.columns]
    values = [{column: value for column, value in zip(columns, row) if column in known} for row in rows]
    if table.log:
        present = {tuple(row[table.columns.index(key)] for key in table.keys) for row in _rows(connection, name, table)}
        values = [row for row in values if tuple(row[key] for key in table.keys) not in present]
    if table.of_word:
        own = [column for column in known if column not in WORD]
        connection.executemany(
            f"""INSERT INTO {name} (word_id, {', '.join(own)}) SELECT id, {', '.join(f':{column}' for column in own)} FROM words
                WHERE pos = :pos AND article = :article AND lemma = :lemma""", values)
        return
    conflict = "" if table.log else f"ON CONFLICT ({', '.join(table.keys)}) DO {table.update or 'NOTHING'}"
    connection.executemany(f"INSERT INTO {name} ({', '.join(known)}) VALUES ({', '.join(f':{column}' for column in known)}) {conflict}", values)
