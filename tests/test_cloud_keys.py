"""AI kalitlari qurilmadan qurilmaga: bir marta kiritiladi, yangisi ustun, o‘chirgich hamma joyda ishlaydi."""
import json
from contextlib import contextmanager

import pytest

from core import cloud_keys, config
from core.database import Database
from core.google_drive import GoogleAccount
from core.sync import FILE_NAME, CloudSync, pack, unpack

GEMINI, GROQ = "GEMINI_API_KEY", "GROQ_API_KEY"


class Drive(GoogleAccount):
    """Bitta fayli bor soxta Drive."""
    content = None
    signed_in = True

    def read(self, name):
        assert name == FILE_NAME
        return self.content

    def write(self, name, content):
        self.content = content


class Device:
    def __init__(self, folder, drive, monkeypatch):
        folder.mkdir()
        self.env, self.db, self._patch = folder / ".env", Database(folder / "baza.db"), monkeypatch
        self.sync = CloudSync(self.db, drive)

    @contextmanager
    def active(self):
        self._patch.setattr(config, "ENV_PATH", self.env)
        yield self

    def key(self, name=GEMINI):
        with self.active():
            return config.api_key(name)

    def save(self, value, moment, name=GEMINI):
        self._patch.setattr(cloud_keys, "_now", lambda: moment)
        with self.active():
            cloud_keys.save(self.db, name, value)

    def switch(self, on, moment):
        self._patch.setattr(cloud_keys, "_now", lambda: moment)
        cloud_keys.switch(self.db, on)

    def run(self):
        self.sync.keys_arrived = False
        with self.active():
            self.sync.run()
        return self.sync.keys_arrived


@pytest.fixture
def world(tmp_path, monkeypatch):
    for name in (GEMINI, GROQ):
        monkeypatch.delenv(name, raising=False)
    drive = Drive(tmp_path / "google.json")
    computer, phone = (Device(tmp_path / name, drive, monkeypatch) for name in ("kompyuter", "telefon"))
    yield drive, computer, phone
    computer.db.close()
    phone.db.close()


def test_key_is_entered_once(world):
    drive, computer, phone = world
    computer.save(" AIza-birinchi\n", "2027-01-01T10:00:00+00:00")
    assert not computer.run() and phone.run() and phone.key() == "AIza-birinchi" and phone.key(GROQ) == ""
    assert not phone.run() and not computer.run()  # ikkinchi marta hech narsa o‘zgarmaydi
    before = drive.content
    computer.run()
    assert drive.content == before


def test_newer_key_wins_and_empty_one_erases_nothing(world):
    drive, computer, phone = world
    computer.save("AIza-birinchi", "2027-01-01T10:00:00+00:00")
    computer.run(), phone.run()
    phone.save("AIza-ikkinchi", "2027-01-02T10:00:00+00:00")
    phone.run()
    assert computer.run() and computer.key() == "AIza-ikkinchi"
    computer.save("", "2027-01-03T10:00:00+00:00")  # shu qurilmada ataylab o‘chirildi
    assert not computer.run() and computer.key() == ""
    assert not phone.run() and phone.key() == "AIza-ikkinchi"
    assert unpack(drive.content)["keys"][GEMINI][0] == "AIza-ikkinchi"
    phone.save("AIza-uchinchi", "2027-01-04T10:00:00+00:00")
    phone.run()
    assert computer.run() and computer.key() == "AIza-uchinchi"


def test_key_from_an_older_version_is_taken_too(world):
    """2.7 da kiritilgan kalitning vaqti yozilmagan, .env faylining vaqti olinadi."""
    _drive, computer, phone = world
    computer.env.write_text(f"{GEMINI}=AIza-eskidan\n", encoding="utf-8")
    computer.run()
    assert phone.run() and phone.key() == "AIza-eskidan"


def test_switch_removes_keys_from_drive_for_every_device(world):
    drive, computer, phone = world
    computer.save("AIza-birinchi", "2027-01-01T10:00:00+00:00")
    computer.run(), phone.run()
    phone.switch(False, "2027-01-02T10:00:00+00:00")
    phone.run(), computer.run()
    assert GEMINI not in unpack(drive.content)["keys"] and b"AIza" not in drive.content
    assert not cloud_keys.enabled(computer.db) and computer.key() == phone.key() == "AIza-birinchi"
    computer.switch(True, "2027-01-03T10:00:00+00:00")
    computer.run(), phone.run()
    assert cloud_keys.enabled(phone.db) and unpack(drive.content)["keys"][GEMINI][0] == "AIza-birinchi"


@pytest.mark.parametrize("keys", [None, [], "x", {GEMINI: "AIza"}, {GEMINI: ["a\nYOMON=1", "2030"]}, {GEMINI: [5, "2030"]}, {"BOSHQA": ["AIza-begona", "2030"]}])
def test_strange_copy_changes_nothing(world, keys):
    drive, computer, _phone = world
    computer.save("AIza-birinchi", "2027-01-01T10:00:00+00:00")
    computer.run()
    drive.content = pack(unpack(drive.content) | {"keys": keys})
    assert not computer.run() and computer.env.read_text(encoding="utf-8").strip() == f"{GEMINI}=AIza-birinchi"


def test_key_never_reaches_the_log(world, caplog):
    _drive, computer, phone = world
    caplog.set_level("DEBUG")
    computer.save("AIza-birinchi", "2027-01-01T10:00:00+00:00")
    computer.run(), phone.run()
    assert "AIza" not in caplog.text and "AIza" not in json.dumps(phone.db.setting(cloud_keys.TIMES))
