"""Testlar haqiqiy bazaga va internetga tegmaydi: hammasi vaqtinchalik papkada."""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["DEUTSCHMASTER_HOME"] = tempfile.mkdtemp(prefix="deutschmaster_test_")
sys.path.insert(0, str(ROOT))

import pytest

from core import config, dates
from core.database import Database


@pytest.fixture(autouse=True)
def no_shared_client(tmp_path, monkeypatch):
    """Dastur bilan keladigan Google mijozi bor-yo‘qligi testlarga ta’sir qilmaydi."""
    monkeypatch.setattr(config, "GOOGLE_CLIENT_PATH", tmp_path / "yo‘q.json")


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "test.db")
    yield database
    database.close()


class Clock:
    """Ilovaning “bugun”i: day(3) birinchi kundan uch kun keyingi kunni bildiradi."""
    START = datetime(2027, 1, 4, 18, 0)

    def __init__(self) -> None:
        self.moment = self.START

    def day(self, number: int) -> None:
        self.moment = self.START + timedelta(days=number)


@pytest.fixture
def clock(monkeypatch):
    """db dan oldin yozilsin: baza ham shu vaqtda yaratiladi."""
    made = Clock()
    monkeypatch.setattr(dates, "now", lambda: made.moment)
    return made


@pytest.fixture
def keys(tmp_path, monkeypatch):
    """Ikkala provayder uchun soxta kalit."""
    env = tmp_path / ".env"
    env.write_text("GROQ_API_KEY=groq-test\nGEMINI_API_KEY=gemini-test\n", encoding="utf-8")
    monkeypatch.setattr(config, "ENV_PATH", env)
    return env
