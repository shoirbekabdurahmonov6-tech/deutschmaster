"""SQLite: barcha ma’lumot shu yerda. UI va AI modullari SQL yozmaydi.

Jadvalni o‘zgartirish: MIGRATIONS ro‘yxatining OXIRIGA yangi SQL qo‘shing, eskilariga tegmang.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Iterable, Iterator

from core import config, content, course, dates, importer, questions, repeat, srs, videos
from core.exercises import PASS_SCORE

MIGRATIONS = [
    """
    CREATE TABLE words (
        id INTEGER PRIMARY KEY,
        level TEXT NOT NULL,
        topic TEXT NOT NULL,
        pos TEXT NOT NULL,
        article TEXT NOT NULL DEFAULT '',
        lemma TEXT NOT NULL,
        plural TEXT NOT NULL DEFAULT '',
        forms TEXT NOT NULL DEFAULT '',
        uz TEXT NOT NULL,
        example_de TEXT NOT NULL DEFAULT '',
        example_uz TEXT NOT NULL DEFAULT '',
        source TEXT NOT NULL DEFAULT 'seed',
        created_at TEXT NOT NULL,
        reps INTEGER NOT NULL DEFAULT 0,
        interval_days INTEGER NOT NULL DEFAULT 0,
        ease REAL NOT NULL DEFAULT 2.5,
        due_date TEXT,
        last_review TEXT,
        correct_count INTEGER NOT NULL DEFAULT 0,
        wrong_count INTEGER NOT NULL DEFAULT 0,
        in_mistakes INTEGER NOT NULL DEFAULT 0,
        mistake_streak INTEGER NOT NULL DEFAULT 0,
        UNIQUE (lemma, pos, article),
        CHECK (pos <> 'n' OR (article IN ('der', 'die', 'das') AND plural <> ''))
    );
    CREATE INDEX idx_words_filter ON words (level, topic);
    CREATE INDEX idx_words_due ON words (due_date);

    CREATE TABLE mistakes (
        id INTEGER PRIMARY KEY,
        word_id INTEGER REFERENCES words (id) ON DELETE CASCADE,
        source TEXT NOT NULL,
        error_type TEXT NOT NULL DEFAULT '',
        user_answer TEXT NOT NULL DEFAULT '',
        correct_answer TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );
    CREATE INDEX idx_mistakes_word ON mistakes (word_id);

    CREATE TABLE reviews (
        id INTEGER PRIMARY KEY,
        word_id INTEGER NOT NULL REFERENCES words (id) ON DELETE CASCADE,
        quality INTEGER NOT NULL,
        source TEXT NOT NULL,
        created_at TEXT NOT NULL
    );

    CREATE TABLE videos (
        id INTEGER PRIMARY KEY,
        url TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL,
        topic TEXT NOT NULL,
        level TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        watched INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );

    CREATE TABLE attempts (
        id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL,
        level TEXT NOT NULL,
        title TEXT NOT NULL DEFAULT '',
        score INTEGER NOT NULL,
        payload TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
    );

    CREATE TABLE chat_messages (
        id INTEGER PRIMARY KEY,
        role TEXT NOT NULL,
        lang TEXT NOT NULL,
        mode TEXT NOT NULL,
        text TEXT NOT NULL,
        payload TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
    );

    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

    CREATE TABLE removed (kind TEXT NOT NULL, key TEXT NOT NULL, PRIMARY KEY (kind, key));
    """,
    # 2.0: xarakter va ovoz jinsi o‘rniga 6 ta ustoz, o‘qish A1 dan boshlanadi.
    """
    INSERT OR REPLACE INTO settings (key, value)
        SELECT 'tutor', COALESCE((SELECT value FROM settings WHERE key = 'mode'), 'teacher')
            || CASE (SELECT value FROM settings WHERE key = 'voice_gender') WHEN 'female' THEN '_f' ELSE '_m' END
        WHERE EXISTS (SELECT 1 FROM settings WHERE key IN ('mode', 'voice_gender'));
    DELETE FROM settings WHERE key IN ('mode', 'voice_gender', 'level');
    """,
    # 2.1: kurs darslari, takrorlanadigan savollar, eshitish o‘yinlari natijasi va bulut nusxasi uchun o‘zgarish vaqtlari.
    """
    ALTER TABLE words ADD COLUMN lesson INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE videos ADD COLUMN lesson INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE videos ADD COLUMN updated_at TEXT NOT NULL DEFAULT '';
    ALTER TABLE removed ADD COLUMN removed_at TEXT NOT NULL DEFAULT '';
    CREATE TABLE lesson_steps (
        level TEXT NOT NULL,
        lesson INTEGER NOT NULL,
        step TEXT NOT NULL,
        score INTEGER NOT NULL,
        done_at TEXT NOT NULL,
        PRIMARY KEY (level, lesson, step)
    );
    CREATE TABLE weak_items (
        level TEXT NOT NULL,
        key TEXT NOT NULL,
        streak INTEGER NOT NULL DEFAULT 0,
        due_date TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (level, key)
    );
    CREATE TABLE game_scores (
        game TEXT PRIMARY KEY,
        plays INTEGER NOT NULL,
        best INTEGER NOT NULL,
        played_at TEXT NOT NULL
    );
    """,
    # 2.2: ilova rad etgan, keyin “Javobim ham to‘g‘ri” orqali qabul qilingan javoblar.
    """
    CREATE TABLE accepted_answers (
        key TEXT NOT NULL,
        answer TEXT NOT NULL,
        created_at TEXT NOT NULL,
        PRIMARY KEY (key, answer)
    );
    """,
    # 2.3: videosi yo‘q darslarga foydalanuvchi biriktirgan videolar.
    """
    CREATE TABLE lesson_videos (
        level TEXT NOT NULL,
        lesson INTEGER NOT NULL,
        url TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        PRIMARY KEY (level, lesson)
    );
    """,
    # 2.4: foydalanuvchining o‘z kitoblari va to‘xtagan joyi: nechanchi bob (PDF da sahifa) va uning qancha qismi. Fayllar kabi bulutga chiqmaydi.
    """
    CREATE TABLE books (
        file TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        author TEXT NOT NULL DEFAULT '',
        chapter INTEGER NOT NULL DEFAULT 1,
        place REAL NOT NULL DEFAULT 0,
        total INTEGER NOT NULL DEFAULT 1,
        opened_at TEXT NOT NULL DEFAULT '',
        added_at TEXT NOT NULL
    );
    """,
    # 2.6: o‘tilgan har bir darsning lug‘ati va mavzusi, suhbat mavzusining lug‘ati o‘z jadvalida qaytadi (core/repeat.py).
    # due_date bo‘sh bo‘lsa, takrorlari tugagan. words.unit: so‘z suhbat kursining qaysi mavzusidan (core/videos.py).
    """
    CREATE TABLE repeats (
        level TEXT NOT NULL,
        lesson INTEGER NOT NULL,
        kind TEXT NOT NULL,
        done INTEGER NOT NULL DEFAULT 0,
        due_date TEXT NOT NULL,
        started_at TEXT NOT NULL,
        last_at TEXT NOT NULL,
        PRIMARY KEY (level, lesson, kind)
    );
    ALTER TABLE words ADD COLUMN unit INTEGER NOT NULL DEFAULT 0;
    """,
    # 2.9: foydalanuvchi dars yoki suhbat mavzusiga o‘zi qo‘shgan so‘zlar va AI shu so‘zlar bilan tuzgan mashqlar (core/own_words.py).
    # Suhbat mavzusida level “SUHBAT”, lesson esa mavzu raqami, lesson_steps dagi kabi. So‘zning o‘zi words jadvalida bitta bo‘lib turadi.
    """
    CREATE TABLE own_words (
        level TEXT NOT NULL,
        lesson INTEGER NOT NULL,
        pos TEXT NOT NULL,
        article TEXT NOT NULL,
        lemma TEXT NOT NULL,
        added_at TEXT NOT NULL,
        PRIMARY KEY (level, lesson, pos, article, lemma)
    );
    CREATE INDEX idx_own_words ON own_words (lemma, pos, article);
    CREATE TABLE own_items (
        key TEXT PRIMARY KEY,
        level TEXT NOT NULL,
        lesson INTEGER NOT NULL,
        exercise INTEGER NOT NULL,
        pos TEXT NOT NULL,
        article TEXT NOT NULL,
        lemma TEXT NOT NULL,
        item TEXT NOT NULL,
        used INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL
    );
    CREATE INDEX idx_own_items ON own_items (level, lesson);
    """,
]
WEAK_ITEM_GAPS = (1, 3)  # xato savol ertaga, keyin 3 kundan so‘ng qaytadi, ikkinchi to‘g‘ri javobdan keyin ro‘yxatdan chiqadi
OWN_WORDS_PER_DAY = 10  # foydalanuvchi joylagan uzun ro‘yxat shunchadan bo‘lib so‘raladi
# So‘z jadvaldagi darsga yoki suhbat mavzusiga tegishli
OF_ROUND = """(repeats.kind = 'words' AND repeats.level = words.level AND repeats.lesson = words.lesson
               OR repeats.kind = 'talk' AND repeats.lesson = words.unit)"""
IN_ROUNDS = f"EXISTS (SELECT 1 FROM repeats WHERE {OF_ROUND})"
# Foydalanuvchi darsga o‘zi qo‘shgan so‘z: u darsi bilan birga ham so‘raladi, o‘z sanasi ham saqlanadi
SAME_WORD = "own_words.lemma = words.lemma AND own_words.pos = words.pos AND own_words.article = words.article"
OWN_ROUND = f"""(own_words.lesson = repeats.lesson AND (repeats.kind = 'words' AND repeats.level = own_words.level
                 OR repeats.kind = 'talk' AND own_words.level = '{videos.STEPS}'))"""
IS_OWN = f"EXISTS (SELECT 1 FROM own_words WHERE {SAME_WORD})"
# So‘z bugun so‘raladi: yo o‘z sanasi kelgan, yo darsining takrori ochiq va u shu takrorda hali so‘ralmagan. Uchala ? bugun.
# Darsda qiyin so‘zlar bo‘lsa, birorta xatosiz kelayotganlari to‘rtinchi takrorda (14-kun) so‘ralmaydi va keyingisida qaytadi.
EASY = f"""(repeats.done = {repeat.EASY_ROUND} AND words.wrong_count = 0 AND words.correct_count >= {repeat.EASY_ROUND} AND EXISTS (SELECT 1 FROM words AS other
            WHERE other.wrong_count > 0 AND other.level = words.level AND other.lesson = words.lesson AND other.unit = words.unit))"""
ASKED = f"(COALESCE(substr(words.last_review, 1, 10), '') >= repeats.due_date OR {EASY})"
DUE = f"""(words.due_date <= ? OR EXISTS (SELECT 1 FROM repeats WHERE {OF_ROUND} AND repeats.due_date <> '' AND repeats.due_date <= ?
          AND NOT {ASKED}) OR EXISTS (SELECT 1 FROM own_words JOIN repeats ON {OWN_ROUND} WHERE {SAME_WORD}
          AND repeats.due_date <> '' AND repeats.due_date <= ? AND NOT {ASKED}))"""


def _now() -> str:
    return dates.now().isoformat(timespec="seconds")


def _today() -> str:
    return dates.today().isoformat()


def _word_key(word: dict) -> str:
    return f"{word['pos']}|{word['article']}|{word['lemma']}"


OF_WORD = "pos = ? AND article = ? AND lemma = ?"


def _of_word(word: dict) -> tuple[str, str, str]:
    return word["pos"], word["article"], word["lemma"]


class Database:
    def __init__(self, path: Path | str = config.DB_PATH) -> None:
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.execute("PRAGMA synchronous = NORMAL")
        self._migrate()
        self._import_seed()
        self.fill_repeats()

    # --- umumiy yordamchilar -------------------------------------------------
    def _all(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        with self._lock:
            return [dict(row) for row in self._conn.execute(sql, tuple(params))]

    def _one(self, sql: str, params: Iterable[Any] = ()) -> dict | None:
        rows = self._all(sql, params)
        return rows[0] if rows else None

    def _value(self, sql: str, params: Iterable[Any] = ()) -> Any:
        with self._lock:
            row = self._conn.execute(sql, tuple(params)).fetchone()
        return row[0] if row else None

    def _run(self, sql: str, params: Iterable[Any] | dict = ()) -> sqlite3.Cursor:
        with self._lock, self._conn:
            return self._conn.execute(sql, params if isinstance(params, dict) else tuple(params))

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Bir nechta amalni birga bajarish uchun ulanish (faqat core/merge.py ishlatadi)."""
        with self._lock, self._conn:
            yield self._conn

    @property
    def changes(self) -> int:
        """Shu ochilishda nechta yozuv o‘zgardi: bulutga saqlash kerakligini bildiradi."""
        return self._conn.total_changes

    def _migrate(self) -> None:
        with self._lock:
            version = self._conn.execute("PRAGMA user_version").fetchone()[0]
            for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
                self._conn.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")

    def _import_seed(self) -> None:
        """data_seed/ o‘zgarsa, so‘z va videolar yangilanadi.

        O‘rganish natijalari va foydalanuvchi o‘zi qo‘shganlari saqlanadi. U o‘chirgani qaytib kelmaydi,
        fayldan olib tashlangan va hali o‘rganilmagan so‘zlar esa o‘chadi.
        """
        found = {_word_key(word): {**word, "unit": 0} for word in [*importer.seed_words(), *course.seed_words()]}
        for word in videos.seed_words():  # kursda ham bo‘lgan so‘z bitta kartochka bo‘lib qoladi
            found[_word_key(word)] = {**found.get(_word_key(word), word), "unit": word["unit"]}
        words = list(found.values())
        links = importer.seed_videos()
        digest = hashlib.sha256(json.dumps([words, links], ensure_ascii=False).encode("utf-8")).hexdigest()
        if self.setting("seed_digest") == digest:
            return
        removed = {(row["kind"], row["key"]) for row in self._all("SELECT kind, key FROM removed")}
        keys = {_word_key(word) for word in words}
        self._run(f"UPDATE words SET source = 'lesson' WHERE source = 'seed' AND last_review IS NULL AND {IS_OWN} AND id IN "
                  f"({', '.join(str(row['id']) for row in self._all('SELECT * FROM words') if _word_key(row) not in keys)})")
        stale = [row["id"] for row in self._all("SELECT * FROM words WHERE source = 'seed' AND last_review IS NULL") if _word_key(row) not in keys]
        with self._lock, self._conn:
            self._conn.executemany("DELETE FROM words WHERE id = ?", [(word_id,) for word_id in stale])
            self._conn.executemany(
                """INSERT INTO words (level, topic, lesson, unit, pos, article, lemma, plural, forms, uz, example_de, example_uz, created_at)
                   VALUES (:level, :topic, :lesson, :unit, :pos, :article, :lemma, :plural, :forms, :uz, :example_de, :example_uz, :created_at)
                   ON CONFLICT (lemma, pos, article) DO UPDATE SET
                     level = excluded.level, topic = excluded.topic, lesson = excluded.lesson, unit = excluded.unit, plural = excluded.plural,
                     forms = excluded.forms, uz = excluded.uz, example_de = excluded.example_de, example_uz = excluded.example_uz
                   WHERE words.source = 'seed'""",
                [{**word, "created_at": _now()} for word in words if ("word", _word_key(word)) not in removed],
            )
            self._conn.executemany(
                "INSERT OR IGNORE INTO videos (url, title, topic, level, created_at) VALUES (:url, :title, :topic, :level, :created_at)",
                [{**video, "created_at": _now()} for video in reversed(links) if ("video", video["url"]) not in removed],
            )
        self.set_setting("seed_digest", digest)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # --- sozlamalar ----------------------------------------------------------
    def setting(self, key: str) -> str:
        value = self._value("SELECT value FROM settings WHERE key = ?", (key,))
        return config.DEFAULT_SETTINGS.get(key, "") if value is None else value

    def set_setting(self, key: str, value: str) -> None:
        self._run(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )

    @property
    def level(self) -> str:
        """O‘quvchi hozir o‘qiyotgan daraja. Kurs, kunlik vazifalar, eshitish va lug‘at shunga qaraydi."""
        chosen = self.setting("level")
        return chosen if chosen in content.ACTIVE_LEVELS else content.ACTIVE_LEVELS[0]

    # --- lug‘at --------------------------------------------------------------
    def _word_filter(self, level: str = "", topic: str = "", search: str = "", only: str = "") -> tuple[str, list[Any]]:
        clauses, params = ["1 = 1"], []
        if level:
            clauses.append("level = ?")
            params.append(level)
        elif only != "due":  # keyingi darajadagi so‘z faqat oldin o‘rganilgan yoki foydalanuvchi qo‘shgan bo‘lsa ko‘rinadi
            reached = content.levels_up_to(self.level)
            clauses.append(f"(level IN ({', '.join('?' * len(reached))}) OR last_review IS NOT NULL OR due_date IS NOT NULL OR source <> 'seed')")
            params.extend(reached)
        if topic:
            clauses.append("topic = ?")
            params.append(topic)
        if search:
            clauses.append("(lemma LIKE ? OR uz LIKE ? OR plural LIKE ?)")
            params.extend([f"%{search}%"] * 3)
        if only == "mistakes":
            clauses.append("in_mistakes = 1")
        elif only == "due":
            clauses.append(DUE)
            params.extend([_today()] * 3)
        elif only == "new":
            clauses.append(f"due_date IS NULL AND last_review IS NULL AND NOT {IN_ROUNDS}")
        elif only == "learned":
            clauses.append("last_review IS NOT NULL")
        return " AND ".join(clauses), params

    def words(self, level: str = "", topic: str = "", search: str = "", only: str = "", limit: int = 1000) -> list[dict]:
        where, params = self._word_filter(level, topic, search, only)
        return self._all(f"SELECT * FROM words WHERE {where} ORDER BY level, topic, lemma COLLATE NOCASE LIMIT ?", [*params, limit])

    def all_words(self) -> list[dict]:
        """Lug‘atdagi hamma so‘z, hali yetib borilmagan darajalarniki ham."""
        return self._all("SELECT * FROM words")

    def count_words(self, level: str = "", topic: str = "", only: str = "") -> int:
        where, params = self._word_filter(level, topic, only=only)
        return self._value(f"SELECT COUNT(*) FROM words WHERE {where}", params)

    def word(self, word_id: int) -> dict | None:
        return self._one("SELECT * FROM words WHERE id = ?", (word_id,))

    def find_word(self, lemma: str) -> dict | None:
        return self._one("SELECT * FROM words WHERE lemma = ? COLLATE NOCASE ORDER BY pos = 'n' DESC LIMIT 1", (lemma.strip(),))

    def add_word(self, *, level: str, topic: str, pos: str, lemma: str, uz: str, article: str = "", plural: str = "",
                 forms: str = "", example_de: str = "", example_uz: str = "", source: str = "user", days: int = 0) -> int:
        """days: necha kundan keyin birinchi marta so‘raladi (0 — bugun). Keyinga qoldirilgan so‘zning birinchi oralig‘i o‘tgan hisoblanadi: 1, 3, 7-kun."""
        word = importer.check_word({"level": level, "topic": topic, "pos": pos, "article": article, "lemma": lemma, "plural": plural,
                                    "forms": forms, "uz": uz, "example_de": example_de, "example_uz": example_uz})
        try:
            return self._run(
                """INSERT INTO words (level, topic, pos, article, lemma, plural, forms, uz, example_de, example_uz, source, created_at, due_date, reps)
                   VALUES (:level, :topic, :pos, :article, :lemma, :plural, :forms, :uz, :example_de, :example_uz, :source, :created_at, :due_date, :reps)""",
                {**word, "source": source, "created_at": _now(), "due_date": (dates.today() + timedelta(days=days)).isoformat(), "reps": int(days > 0)},
            ).lastrowid
        except sqlite3.IntegrityError as error:
            raise ValueError("Bu so‘z lug‘atda allaqachon bor.") from error

    def same_word(self, word: dict) -> dict | None:
        """Lug‘atdagi xuddi shu so‘z: der See va die See boshqa-boshqa so‘zlar."""
        return self._one("SELECT * FROM words WHERE lemma = ? AND article = ?", (word["lemma"], word["article"]))

    def is_card(self, word: dict) -> bool:
        """So‘z takrorlanyaptimi: o‘z sanasi bor yoki darsining takrorlari hali tugamagan."""
        return bool(self._value(f"""SELECT 1 FROM words WHERE lemma = ? AND article = ? AND (due_date IS NOT NULL OR EXISTS (
                                    SELECT 1 FROM repeats WHERE {OF_ROUND} AND repeats.due_date <> ''))""", (word["lemma"], word["article"])))

    def collect_word(self, word: dict, level: str, example: str = "", source: str = "library", topic: str = "KI", days: int = 0) -> str:
        """Kitob, tarjima yoki suhbatda uchragan so‘z kartochkalarga tushadi, days kundan keyin so‘raladi (0 — bugun).

        Qaytaradi: “new” — qo‘shildi, “planned” — lug‘atda bor edi, “known” — allaqachon o‘rganilyapti.
        """
        known = self.same_word(word)
        if known and self.is_card(known):
            return "known"
        word_id = known["id"] if known else self.add_word(
            level=level, topic=topic, source=source, example_de=example, **{key: word[key] for key in ("pos", "lemma", "uz", "article", "plural", "forms")})
        self._run("UPDATE words SET due_date = ?, reps = MAX(reps, ?) WHERE id = ?", ((dates.today() + timedelta(days=days)).isoformat(), int(days > 0), word_id))
        return "planned" if known else "new"

    def drop_word(self, word: dict) -> None:
        """collect_word() ni qaytaradi: qo‘shilgan so‘z o‘chadi, kursdagi so‘z esa o‘z darsini kutadi."""
        known = self.same_word(word)
        if known and known["source"] == "seed":
            self._run("UPDATE words SET due_date = NULL WHERE id = ?", (known["id"],))
        elif known:
            self.delete_word(known["id"])

    def add_words(self, words: list[dict]) -> int:
        """Ro‘yxatni birdan qo‘shadi. Lug‘atda bor so‘zlar o‘zgarmaydi. Qaytaradi: nechta yangi so‘z qo‘shildi."""
        with self._lock, self._conn:
            before = self._conn.total_changes
            self._conn.executemany(
                """INSERT OR IGNORE INTO words (level, topic, pos, article, lemma, plural, forms, uz, example_de, example_uz, source, created_at)
                   VALUES (:level, :topic, :pos, :article, :lemma, :plural, :forms, :uz, :example_de, :example_uz, 'user', :created_at)""",
                [{**word, "created_at": _now()} for word in words],
            )
            added = self._conn.total_changes - before
        self._date_own_words()
        return added

    def _date_own_words(self) -> None:
        """Foydalanuvchining hali sanasi yo‘q so‘zlari kuniga OWN_WORDS_PER_DAY tadan navbatga qo‘yiladi."""
        rows = self._all("SELECT id FROM words WHERE source <> 'seed' AND last_review IS NULL AND due_date IS NULL ORDER BY id")
        if rows:
            waiting = self._value("SELECT COUNT(*) FROM words WHERE source <> 'seed' AND last_review IS NULL AND due_date IS NOT NULL")
            days = [((dates.today() + timedelta(days=place // OWN_WORDS_PER_DAY)).isoformat(), row["id"]) for place, row in enumerate(rows, waiting)]
            with self._lock, self._conn:
                self._conn.executemany("UPDATE words SET due_date = ? WHERE id = ?", days)

    def delete_word(self, word_id: int) -> None:
        word = self.word(word_id)
        if word:
            self._run("INSERT OR REPLACE INTO removed (kind, key, removed_at) VALUES ('word', ?, ?)", (_word_key(word), _now()))
            self._run("DELETE FROM words WHERE id = ?", (word_id,))
            for table in ("own_words", "own_items"):
                self._run(f"DELETE FROM {table} WHERE {OF_WORD}", _of_word(word))

    def card_session(self, level: str = "", topic: str = "", only: str = "due", limit: int = 1000) -> list[dict]:
        """Kartochkalar. only: “due” — bugun so‘raladiganlar, “mistakes” — Xatolar banki, “new” — hali o‘rganilmaganlar, “learned” — hamma o‘tilganlar.

        Bugungi takrorda avval darslar o‘z navbati bilan keladi (eng kechikkani birinchi), keyin alohida so‘zlar.
        """
        where, params = self._word_filter(level, topic, only=only)
        words = self._all(f"SELECT * FROM words WHERE {where} ORDER BY RANDOM()", params)
        order = {}
        for place, row in enumerate(row for row in self.repeats() if row["kind"] != repeat.TOPIC and "" < row["due_date"] <= _today()):
            order[(row["level"], row["lesson"]) if row["kind"] == repeat.WORDS else row["lesson"]] = place
        own = self.own_places()
        words.sort(key=lambda word: min(order.get(place, len(order)) for place in ((word["level"], word["lesson"]), word["unit"], *own.get(_of_word(word), ()))))
        return words[:limit]

    def lesson_words(self, level: str, lesson: int) -> list[dict]:
        return self._all("SELECT * FROM words WHERE level = ? AND lesson = ? ORDER BY id", (level, lesson))

    def unit_words(self, unit: int) -> list[dict]:
        """Suhbat kursidagi mavzuning so‘zlari."""
        return self._all("SELECT * FROM words WHERE unit = ? ORDER BY id", (unit,))

    # --- foydalanuvchi darsga o‘zi qo‘shgan so‘zlar (qoidasi core/own_words.py da) ------------
    def own_words(self, level: str, lesson: int) -> list[dict]:
        """Shu darsga (suhbat mavzusida level videos.STEPS) qo‘shilgan so‘zlar, qo‘shilish tartibida."""
        return self._all(f"SELECT words.* FROM own_words JOIN words ON {SAME_WORD} WHERE own_words.level = ? AND own_words.lesson = ? "
                         "ORDER BY own_words.added_at, words.id", (level, lesson))

    def own_lessons(self) -> list[tuple[str, int]]:
        """O‘z so‘zi bor joylar: (level, lesson), oxirgi qo‘shilgani birinchi."""
        return [(row["level"], row["lesson"]) for row in self._all("SELECT level, lesson FROM own_words GROUP BY level, lesson ORDER BY MAX(added_at) DESC")]

    def own_places(self) -> dict[tuple[str, str, str], list]:
        """{(pos, article, lemma): joylar}. Darsda (level, raqam), suhbat mavzusida faqat raqam."""
        found: dict[tuple[str, str, str], list] = {}
        for row in self._all("SELECT * FROM own_words"):
            found.setdefault(_of_word(row), []).append(row["lesson"] if row["level"] == videos.STEPS else (row["level"], row["lesson"]))
        return found

    def link_word(self, level: str, lesson: int, word: dict) -> bool:
        """So‘zni darsga bog‘laydi. False: allaqachon bog‘langan."""
        return self._run("INSERT OR IGNORE INTO own_words (level, lesson, pos, article, lemma, added_at) VALUES (?, ?, ?, ?, ?, ?)",
                         (level, lesson, *_of_word(word), _now())).rowcount > 0

    def unlink_word(self, level: str, lesson: int, word: dict) -> None:
        place = (level, lesson, *_of_word(word))
        self._run("INSERT OR REPLACE INTO removed (kind, key, removed_at) VALUES ('own', ?, ?)", ("|".join(map(str, place)), _now()))
        for table in ("own_words", "own_items"):
            self._run(f"DELETE FROM {table} WHERE level = ? AND lesson = ? AND {OF_WORD}", place)

    def add_own_item(self, level: str, lesson: int, exercise: int, word: dict, key: str, item: dict) -> None:
        self._run("INSERT OR IGNORE INTO own_items (key, level, lesson, exercise, pos, article, lemma, item, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  (key, level, lesson, exercise, *_of_word(word), json.dumps(item, ensure_ascii=False), _now()))

    def own_items(self, level: str, lesson: int) -> list[dict]:
        """AI tuzgan, tekshirilgan savollar, kam so‘ralgani birinchi: {"key", "exercise", "pos", "article", "lemma", "item", "used", …}."""
        return [{**row, "item": json.loads(row["item"])} for row in
                self._all("SELECT * FROM own_items WHERE level = ? AND lesson = ? ORDER BY used, updated_at, key", (level, lesson))]

    def use_own_item(self, key: str) -> bool:
        """Savol so‘raldi. False: bu AI tuzgan savol emas."""
        return self._run("UPDATE own_items SET used = used + 1, updated_at = ? WHERE key = ?", (_now(), key)).rowcount > 0

    def own_talk_words(self, limit: int, skip: Iterable[int] = ()) -> list[dict]:
        """Foydalanuvchi o‘zi qo‘shgan so‘zlar (ustoz va tarjimadan o‘zi yozilganlari emas): ustoz bilan suhbatda eng kam aytilgani birinchi."""
        return self._all(
            f"""SELECT * FROM words WHERE ({IS_OWN} OR source IN ('user', 'library', 'lesson')) AND id NOT IN ({', '.join(str(int(one)) for one in skip)})
                ORDER BY in_mistakes DESC, (SELECT MAX(created_at) FROM reviews WHERE word_id = words.id AND reviews.source = 'speaking') IS NOT NULL,
                         (SELECT MAX(created_at) FROM reviews WHERE word_id = words.id AND reviews.source = 'speaking'), RANDOM() LIMIT ?""", (limit,))

    def review_word(self, word_id: int, quality: int, source: str, user_answer: str = "", error_type: str = "") -> dict:
        """Javobni yozadi. Xato bo‘lsa, so‘z Xatolar bankiga tushadi. Darsining hamma so‘zi so‘ralgan bo‘lsa, dars keyingi takrorga o‘tadi."""
        with self._lock:
            word = self.word(word_id)
            if word is None:
                raise ValueError("So‘z topilmadi.")
            today, ok = dates.today(), quality >= 3
            own = not self._value(f"SELECT {IN_ROUNDS} FROM words WHERE id = ?", (word_id,))
            state = srs.CardState(word["reps"], date.fromisoformat(word["due_date"]) if word["due_date"] else None, bool(word["in_mistakes"]),
                                  word["mistake_streak"])
            new = srs.review(state, ok, self.gaps(repeat.WORDS), today, own)
            with self._conn:
                self._conn.execute(
                    """UPDATE words SET reps = ?, interval_days = ?, due_date = ?, last_review = ?, in_mistakes = ?,
                       mistake_streak = ?, correct_count = correct_count + ?, wrong_count = wrong_count + ? WHERE id = ?""",
                    (new.done, (new.due - today).days if new.due else 0, new.due.isoformat() if new.due else None, _now(), int(new.in_mistakes),
                     new.streak, int(ok), int(not ok), word_id),
                )
                self._conn.execute("INSERT INTO reviews (word_id, quality, source, created_at) VALUES (?, ?, ?, ?)",
                                   (word_id, quality, source, _now()))
                if not ok:
                    self._conn.execute(
                        """INSERT INTO mistakes (word_id, source, error_type, user_answer, correct_answer, created_at)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (word_id, source, error_type, user_answer, srs.full_form(word), _now()),
                    )
            self._close_rounds()
            return self.word(word_id)

    # --- takrorlash jadvali (qoidasi core/repeat.py da) --------------------------
    def repeat_days(self, kind: str) -> tuple[int, ...]:
        """Dars o‘tilgandan keyingi takror kunlari: (1, 3, 7, …)."""
        key = repeat.SETTINGS[kind]
        try:
            return repeat.read_days(self.setting(key))
        except ValueError:
            return repeat.read_days(config.DEFAULT_SETTINGS[key])

    def gaps(self, kind: str) -> tuple[int, ...]:
        return repeat.gaps(self.repeat_days(kind))

    def set_repeat_days(self, setting: str, text: str) -> None:
        """Yangi takror kunlari. Kutilayotgan takrorlarning sanasi ham qayta hisoblanadi, muddati kelganlari esa joyida qoladi.

        setting: “repeat_words” yoki “repeat_topic”.
        """
        days, tomorrow = repeat.read_days(text), dates.today() + timedelta(days=1)
        gaps = repeat.gaps(days)
        self.set_setting(setting, ", ".join(map(str, days)))
        for row in self.repeats():
            if repeat.SETTINGS[row["kind"]] != setting or "" < row["due_date"] <= tomorrow.isoformat():
                continue
            last = date.fromisoformat(row["last_at"][:10])
            due = max(tomorrow, last + timedelta(days=gaps[row["done"]])).isoformat() if row["done"] < len(gaps) else ""
            self._run("UPDATE repeats SET due_date = ? WHERE level = ? AND lesson = ? AND kind = ?", (due, row["level"], row["lesson"], row["kind"]))

    def repeats(self, kind: str = "") -> list[dict]:
        """Jadval qatorlari, muddati yaqini birinchi: {"level", "lesson", "kind", "done", "due_date", …}. Tugaganlari oxirida."""
        self._close_rounds()
        return self._all("SELECT * FROM repeats WHERE ? IN ('', kind) ORDER BY due_date = '', due_date, level, lesson", (kind,))

    def start_repeat(self, level: str, lesson: int, kind: str, due: date | None = None, started_at: str = "") -> None:
        """Dars jadvalga qo‘shiladi. Allaqachon bor bo‘lsa, hech narsa o‘zgarmaydi."""
        day, start = due or dates.today() + timedelta(days=self.repeat_days(kind)[0]), started_at or _now()
        self._run("INSERT OR IGNORE INTO repeats (level, lesson, kind, done, due_date, started_at, last_at) VALUES (?, ?, ?, 0, ?, ?, ?)",
                  (level, lesson, kind, day.isoformat(), start, start))
        if kind != repeat.TOPIC:
            self._join_rounds()

    def _join_rounds(self) -> None:
        """Jadvaldagi dars so‘zlari darsi bilan birga so‘raladi, o‘z sanasi qolmaydi. Xatolar bankidagilar har kuni alohida qaytadi."""
        self._run(f"UPDATE words SET due_date = NULL WHERE due_date IS NOT NULL AND in_mistakes = 0 AND {IN_ROUNDS}")

    def finish_repeat(self, level: str, lesson: int, kind: str, ok: bool = True) -> None:
        """Takror bajarildi: keyingisining sanasi bugundan hisoblanadi. ok=False: shu takror ertaga yana keladi."""
        row = self._one("SELECT done FROM repeats WHERE level = ? AND lesson = ? AND kind = ?", (level, lesson, kind))
        if row is None:
            return
        gaps, done = self.gaps(kind), row["done"] + int(ok)
        due = dates.today() + timedelta(days=1 if not ok else gaps[done] if done < len(gaps) else 0)
        self._run("UPDATE repeats SET done = ?, due_date = ?, last_at = ? WHERE level = ? AND lesson = ? AND kind = ?",
                  (done, due.isoformat() if done < len(gaps) else "", _now(), level, lesson, kind))

    def recall_topic(self, level: str, lesson: int) -> None:
        """Mavzu bugunga qaytariladi: oraliq imtihonda unda xato ko‘p chiqdi. Takrorlari tugagan bo‘lsa ham yana bir marta so‘raladi."""
        self._run("UPDATE repeats SET done = MIN(done, ?), due_date = ?, last_at = ? WHERE level = ? AND lesson = ? AND kind = ?",
                  (len(self.gaps(repeat.TOPIC)) - 1, _today(), _now(), level, lesson, repeat.TOPIC))

    def _close_rounds(self) -> None:
        """Darsning hamma so‘zi shu takrorda so‘ralgan bo‘lsa, takror bajarilgan hisoblanadi."""
        rows = self._all(f"""SELECT level, lesson, kind FROM repeats WHERE kind <> 'topic' AND due_date <> '' AND due_date <= ?
                             AND NOT EXISTS (SELECT 1 FROM words WHERE {OF_ROUND} AND NOT {ASKED})
                             AND NOT EXISTS (SELECT 1 FROM own_words JOIN words ON {SAME_WORD} WHERE {OWN_ROUND} AND NOT {ASKED})""", (_today(),))
        for row in rows:
            self.finish_repeat(row["level"], row["lesson"], row["kind"])

    def fill_repeats(self) -> None:
        """O‘tilgan, lekin jadvalga tushmagan darslar: 2.6 dan oldin yoki boshqa qurilmada o‘tilgan. Muddati o‘tganlari kuniga bir nechtadan boshlanadi."""
        self._date_own_words()
        self._join_rounds()
        today = dates.today()
        for kind, per_day in repeat.LATE_PER_DAY.items():
            first, late = timedelta(days=self.repeat_days(kind)[0]), 0
            rows = self._all("""SELECT level, lesson, MIN(done_at) AS done_at FROM lesson_steps
                                WHERE level <> 'SUHBAT' AND (step = ? OR step = 'test' AND score >= ?)
                                AND NOT EXISTS (SELECT 1 FROM repeats WHERE repeats.level = lesson_steps.level AND repeats.lesson = lesson_steps.lesson
                                AND kind = ?) GROUP BY level, lesson ORDER BY level, lesson""", (kind, PASS_SCORE, kind))
            for row in rows:
                due = date.fromisoformat(row["done_at"][:10]) + first
                if due < today:
                    due, late = today + timedelta(days=late // per_day), late + 1
                self.start_repeat(row["level"], row["lesson"], kind, due, row["done_at"])

    def synonyms(self, word: dict) -> list[dict]:
        """Tarjimasi bir xil bo‘lgan boshqa so‘zlar: ularni yozgan foydalanuvchi jazolanmaydi."""
        parts = set(srs.meanings(word["uz"]))
        others = self._all("SELECT * FROM words WHERE id <> ? AND pos = ?", (word["id"], word["pos"]))
        return [other for other in others if parts.intersection(srs.meanings(other["uz"]))]

    def practice_words(self, level: str, topic: str = "", limit: int = 8, skip: Iterable[int] = ()) -> list[dict]:
        """Suhbat uchun so‘zlar: bugun takrorlanadiganlar, Xatolar banki, joriy darsniki, keyin eng kam ishlatilganlar. skip: hozir kerak bo‘lmaganlari.

        Shu darajadagi so‘zlardan tashqari boshqa darajalarda o‘rganilganlari ham kiradi: ularning ham takror vaqti keladi.
        """
        where, params = self._word_filter("", topic)
        skipped = ", ".join(str(int(word_id)) for word_id in skip)
        params += [level, level]
        return self._all(
            f"""SELECT * FROM words WHERE {where} AND (? = '' OR level = ? OR last_review IS NOT NULL) AND id NOT IN ({skipped})
                AND (last_review IS NOT NULL OR lesson > 0 AND (level <> ? OR lesson <= ?) OR source <> 'seed')
                ORDER BY {DUE} DESC, in_mistakes DESC, level = ? AND lesson = ? DESC, last_review IS NULL,
                         (SELECT COUNT(*) FROM reviews WHERE word_id = words.id AND reviews.source = 'speaking'), RANDOM() LIMIT ?""",
            [*params, self.level, self.open_lesson(), *[_today()] * 3, self.level, self.open_lesson(), limit],
        )

    def learned_words(self, limit: int = 80) -> list[dict]:
        """Oxirgi takrorlangan so‘zlar, yangisi birinchi: ustoz o‘z gaplarini shulardan tuzadi."""
        return self._all("SELECT * FROM words WHERE last_review IS NOT NULL ORDER BY last_review DESC, id LIMIT ?", (limit,))

    def arena_words(self, level: str, lesson: int, topic: str = "", limit: int = 3) -> list[dict]:
        """AI gap tuzishi uchun so‘zlar: faqat o‘tilgan darslardan, takrorlangan yoki foydalanuvchi o‘zi qo‘shganlari."""
        where, params = self._word_filter(level, topic)
        return self._all(
            f"""SELECT * FROM words WHERE {where} AND (lesson BETWEEN 1 AND ? OR last_review IS NOT NULL OR source <> 'seed')
                ORDER BY in_mistakes DESC, last_review IS NULL, RANDOM() LIMIT ?""",
            [*params, lesson, limit],
        )

    def recent_mistakes(self, limit: int = 200) -> list[dict]:
        return self._all(
            """SELECT words.*, COUNT(mistakes.id) AS times, MAX(mistakes.created_at) AS last_time,
                      (SELECT user_answer FROM mistakes m WHERE m.word_id = words.id ORDER BY m.id DESC LIMIT 1) AS last_answer,
                      (SELECT error_type FROM mistakes m WHERE m.word_id = words.id ORDER BY m.id DESC LIMIT 1) AS last_type
               FROM words LEFT JOIN mistakes ON mistakes.word_id = words.id
               WHERE words.in_mistakes = 1 GROUP BY words.id ORDER BY last_time DESC LIMIT ?""",
            (limit,),
        )

    # --- videolar ------------------------------------------------------------
    def add_video(self, url: str, title: str, topic: str, level: str) -> int:
        try:
            return self._run("INSERT INTO videos (url, title, topic, level, created_at) VALUES (?, ?, ?, ?, ?)",
                             (url, title.strip(), topic, level, _now())).lastrowid
        except sqlite3.IntegrityError as error:
            raise ValueError("Bu video allaqachon qo‘shilgan.") from error

    def videos(self, level: str = "", topic: str = "", watched: int | None = None) -> list[dict]:
        clauses, params = ["1 = 1"], []
        for column, value in (("level", level), ("topic", topic)):
            if value:
                clauses.append(f"{column} = ?")
                params.append(value)
        if watched is not None:
            clauses.append("watched = ?")
            params.append(watched)
        return self._all(f"SELECT * FROM videos WHERE {' AND '.join(clauses)} ORDER BY watched, id DESC", params)

    def video(self, video_id: int) -> dict | None:
        return self._one("SELECT * FROM videos WHERE id = ?", (video_id,))

    def video_by_url(self, url: str) -> dict | None:
        return self._one("SELECT * FROM videos WHERE url = ?", (url,))

    def lesson_video(self, level: str, lesson: int) -> dict | None:
        """Foydalanuvchi shu darsga biriktirgan video. Videolar bo‘limidan o‘chirilgan bo‘lsa, darsda ham qolmaydi."""
        return self._one("SELECT videos.* FROM lesson_videos JOIN videos USING (url) WHERE lesson_videos.level = ? AND lesson_videos.lesson = ?", (level, lesson))

    def attach_video(self, level: str, lesson: int, url: str) -> None:
        """Bir darsga bitta video: yangisi oldingisining o‘rnini oladi, eskisi videolar ro‘yxatida qoladi."""
        self._run("INSERT OR REPLACE INTO lesson_videos (level, lesson, url, updated_at) VALUES (?, ?, ?, ?)", (level, lesson, url, _now()))

    def save_video_notes(self, url: str, notes: str, title: str, topic: str, level: str) -> None:
        """Kurs videosi hali ko‘rilgan deb belgilanmagan bo‘lsa ham konspekt saqlanadi: qatori shu yerda ochiladi."""
        self._run("""INSERT INTO videos (url, title, topic, level, notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)
                     ON CONFLICT (url) DO UPDATE SET notes = excluded.notes, updated_at = excluded.updated_at""",
                  (url, title, topic, level, notes, _now(), _now()))

    def update_video(self, video_id: int, *, title: str, topic: str, level: str, notes: str, watched: bool) -> None:
        self._run("UPDATE videos SET title = ?, topic = ?, level = ?, notes = ?, watched = ?, updated_at = ? WHERE id = ?",
                  (title.strip(), topic, level, notes, int(watched), _now(), video_id))

    def delete_video(self, video_id: int) -> None:
        video = self.video(video_id)
        if video:
            self._run("INSERT OR REPLACE INTO removed (kind, key, removed_at) VALUES ('video', ?, ?)", (video["url"], _now()))
            self._run("DELETE FROM videos WHERE id = ?", (video_id,))

    # --- arenalar natijalari ---------------------------------------------------
    def add_attempt(self, kind: str, level: str, title: str, score: int, payload: dict) -> int:
        return self._run("INSERT INTO attempts (kind, level, title, score, payload, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                         (kind, level, title, int(score), json.dumps(payload, ensure_ascii=False), _now())).lastrowid

    def attempts(self, kind: str = "", limit: int = 20) -> list[dict]:
        where, params = ("WHERE kind = ?", [kind]) if kind else ("", [])
        return self._read_attempts(f"{where} ORDER BY id DESC LIMIT ?", [*params, limit])

    def today_attempts(self, kind: str) -> list[dict]:
        """Bugun bajarilganlari, avvalgisi birinchi."""
        return self._read_attempts("WHERE kind = ? AND created_at >= ? ORDER BY id", (kind, _today()))

    def _read_attempts(self, where: str, params: Iterable[Any]) -> list[dict]:
        rows = self._all(f"SELECT * FROM attempts {where}", params)
        for row in rows:
            row["payload"] = json.loads(row["payload"])
        return rows

    def last_scores(self, kind: str) -> dict[str, int]:
        """{topshiriq nomi: oxirgi natijasi}, eng avval ishlangani birinchi."""
        rows = self._all("SELECT title, score, MAX(id) AS last FROM attempts WHERE kind = ? GROUP BY title ORDER BY last", (kind,))
        return {row["title"]: row["score"] for row in rows}

    def seen_task_ids(self, kind: str) -> set[str]:
        return {row["payload"].get("task_id", "") for row in self.attempts(kind, limit=100)}

    # --- kurs --------------------------------------------------------------------
    def lesson_steps(self, level: str) -> dict[int, dict[str, int]]:
        """{dars raqami: {qadam: eng yaxshi natija}}"""
        result: dict[int, dict[str, int]] = {}
        for row in self._all("SELECT lesson, step, score FROM lesson_steps WHERE level = ?", (level,)):
            result.setdefault(row["lesson"], {})[row["step"]] = row["score"]
        return result

    def open_lesson(self) -> int:
        """Joriy darajadagi eng oxirgi ochiq dars raqami: darslar ketma-ket, har o‘tilgan sinov keyingisini ochadi."""
        return 1 + self._value("SELECT COUNT(*) FROM lesson_steps WHERE level = ? AND step = 'test' AND score >= ?", (self.level, PASS_SCORE))

    def finish_step(self, level: str, lesson: int, step: str, score: int = 100) -> None:
        """Eng yaxshi natija saqlanadi, sana esa oxirgi mashq kunini bildiradi."""
        self._run(
            """INSERT INTO lesson_steps (level, lesson, step, score, done_at) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT (level, lesson, step) DO UPDATE SET score = MAX(score, excluded.score), done_at = excluded.done_at""",
            (level, lesson, step, int(score), _now()))
        passed = step == "test" and score >= PASS_SCORE
        if level == videos.STEPS:
            if step == videos.WORDS:
                self.start_repeat(videos.unit(lesson).level, lesson, repeat.TALK)
            return
        if step == "words" or passed:
            self.start_repeat(level, lesson, repeat.WORDS)
        if passed:
            self.start_repeat(level, lesson, repeat.TOPIC)

    def answer_item(self, level: str, key: str, correct: bool) -> None:
        """Xato savol takrorlash ro‘yxatiga tushadi. Ro‘yxatdagi savolga to‘g‘ri javob uni asta-sekin chiqaradi.

        O‘rganib bo‘lingan savol o‘chirilmaydi, streak bilan belgilanadi: aks holda bulutdagi eski nusxa uni qaytarib olib kelardi.
        """
        with self._lock:
            row = self._one("SELECT streak FROM weak_items WHERE level = ? AND key = ?", (level, key))
            if correct and (row is None or row["streak"] >= len(WEAK_ITEM_GAPS)):
                return
            streak = row["streak"] + 1 if row and correct else 0
            due = (dates.today() + timedelta(days=WEAK_ITEM_GAPS[streak] if streak < len(WEAK_ITEM_GAPS) else 0)).isoformat()
            self._run("INSERT OR REPLACE INTO weak_items (level, key, streak, due_date, updated_at) VALUES (?, ?, ?, ?, ?)",
                      (level, key, streak, due, _now()))

    def weak_items(self, level: str, due_only: bool = True) -> list[str]:
        rows = self._all("SELECT key, due_date FROM weak_items WHERE level = ? AND streak < ? ORDER BY due_date, updated_at",
                         (level, len(WEAK_ITEM_GAPS)))
        today = _today()
        return [row["key"] for row in rows if (not due_only or row["due_date"] <= today) and questions.by_key(level, row["key"])]

    def weak_marks(self, level: str) -> dict[str, int]:
        """Hali o‘zlashtirilmagan xato savollar: {belgisi: ketma-ket to‘g‘ri javoblar soni}."""
        return {row["key"]: row["streak"] for row in self._all("SELECT key, streak FROM weak_items WHERE level = ? AND streak < ?",
                                                             (level, len(WEAK_ITEM_GAPS)))}

    def accept_answer(self, level: str, key: str, answer: str) -> None:
        """Javob keyingi safar ham to‘g‘ri sanaladi, savol esa takrorlash ro‘yxatidan chiqadi."""
        self._run("INSERT OR IGNORE INTO accepted_answers (key, answer, created_at) VALUES (?, ?, ?)", (key, answer, _now()))
        self._run("UPDATE weak_items SET streak = ?, updated_at = ? WHERE level = ? AND key = ?", (len(WEAK_ITEM_GAPS), _now(), level, key))

    def is_accepted(self, key: str, answer: str) -> bool:
        return self._value("SELECT 1 FROM accepted_answers WHERE key = ? AND answer = ?", (key, answer)) is not None

    def watch_video(self, url: str, title: str, topic: str, level: str, watched: bool = True) -> None:
        """Kurs videosi ko‘rildi (yoki belgisi olindi). Jadvalda hali yo‘q bo‘lsa, qo‘shiladi."""
        self._run("""INSERT INTO videos (url, title, topic, level, watched, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)
                     ON CONFLICT (url) DO UPDATE SET watched = excluded.watched, updated_at = excluded.updated_at""",
                  (url, title, topic, level, int(watched), _now(), _now()))

    def watched_urls(self) -> set[str]:
        return {row["url"] for row in self._all("SELECT url FROM videos WHERE watched = 1")}

    def save_game(self, game: str, score: int) -> None:
        self._run("""INSERT INTO game_scores (game, plays, best, played_at) VALUES (?, 1, ?, ?)
                     ON CONFLICT (game) DO UPDATE SET plays = plays + 1, best = MAX(best, excluded.best), played_at = excluded.played_at""",
                  (game, score, _now()))

    def game_scores(self) -> dict[str, dict]:
        return {row["game"]: row for row in self._all("SELECT * FROM game_scores")}

    # --- foydalanuvchining kitoblari (core/shelf.py) -----------------------------
    def add_book(self, file: str, title: str, author: str) -> None:
        self._run("INSERT OR IGNORE INTO books (file, title, author, added_at) VALUES (?, ?, ?, ?)", (file, title, author, _now()))

    def books(self) -> list[dict]:
        return self._all("SELECT * FROM books ORDER BY MAX(opened_at, added_at) DESC, title")

    def book(self, file: str) -> dict | None:
        return self._one("SELECT * FROM books WHERE file = ?", (file,))

    def save_place(self, file: str, chapter: int, place: float, total: int) -> None:
        self._run("UPDATE books SET chapter = ?, place = ?, total = ?, opened_at = ? WHERE file = ?", (chapter, place, total, _now(), file))

    def delete_book(self, file: str) -> None:
        self._run("DELETE FROM books WHERE file = ?", (file,))

    # --- suhbat ----------------------------------------------------------------
    def add_message(self, role: str, lang: str, mode: str, text: str, payload: dict | None = None) -> int:
        return self._run("INSERT INTO chat_messages (role, lang, mode, text, payload, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                         (role, lang, mode, text, json.dumps(payload or {}, ensure_ascii=False), _now())).lastrowid

    # --- bosh sahifa statistikasi ----------------------------------------------
    def active_days(self) -> set[str]:
        rows = self._all(
            """SELECT DISTINCT substr(created_at, 1, 10) AS day FROM reviews
               UNION SELECT DISTINCT substr(created_at, 1, 10) FROM attempts
               UNION SELECT DISTINCT substr(created_at, 1, 10) FROM chat_messages
               UNION SELECT DISTINCT substr(done_at, 1, 10) FROM lesson_steps"""
        )
        return {row["day"] for row in rows}

    def today_counts(self) -> dict[str, int]:
        """Bugun nechta mashq bajarildi: {"cards": 12, "speaking": 4, "sentence": 1, "listening": 1, ...}"""
        today = _today() + "%"
        counts = {row["kind"]: row["times"] for row in
                  self._all("SELECT kind, COUNT(*) AS times FROM attempts WHERE created_at LIKE ? GROUP BY kind", (today,))}
        counts["speaking"] = self._value("SELECT COUNT(*) FROM chat_messages WHERE role = 'user' AND created_at LIKE ?", (today,))
        counts["course"] = self._value(f"SELECT COUNT(*) FROM lesson_steps WHERE level IN {content.LEVELS} AND done_at LIKE ?", (today,))
        counts["unit"] = self._value("SELECT COUNT(*) FROM lesson_steps WHERE level = 'SUHBAT' AND done_at LIKE ?", (today,))
        counts["guide"] = self._value("SELECT COUNT(*) FROM lesson_steps WHERE (level LIKE 'EMAIL %' OR level LIKE 'ESSAY %') AND step = 'practice' "
                                      "AND done_at LIKE ?", (today,))
        counts["cards"] = self._value("SELECT COUNT(DISTINCT word_id) FROM reviews WHERE source = 'cards' AND created_at LIKE ?", (today,))
        return counts

    def streak(self) -> int:
        days, cursor, count = self.active_days(), dates.today(), 0
        if cursor.isoformat() not in days:
            cursor -= timedelta(days=1)
        while cursor.isoformat() in days:
            count, cursor = count + 1, cursor - timedelta(days=1)
        return count

    def summary(self) -> dict:
        return {
            "total": self.count_words(),
            "learned": self.count_words(only="learned"),
            "due": self.count_words(only="due"),
            "mistakes": self.count_words(only="mistakes"),
            "streak": self.streak(),
        }
