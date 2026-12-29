"""Yangi versiya: soxta “Releases” sahifasi bilan tekshirish, yuklash, uzilish va buzuq fayllar."""
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from core import config, updates
from core.updates import UpdateError
from tools import nashr

NAME = "DeutschMaster_AI_9.0.0_ornatish.exe"
PROGRAM = bytes(range(256)) * 4000  # 1 MB


class Releases:
    """GitHub’ning ilova ishlatadigan ikki manzili."""

    def __init__(self):
        self.files, self.asked, self.cut = {}, [], 0
        page = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                page.asked.append((self.path, self.headers.get("Range")))
                body = page.files.get(self.path)
                if body is None:
                    self.send_error(404)
                    return
                start = int(self.headers["Range"][6:-1]) if self.headers.get("Range") else 0
                self.send_response(206 if start else 200)
                self.send_header("Content-Length", str(len(body) - start))
                self.end_headers()
                self.wfile.write(body[start:page.cut or None])

            def log_message(self, *_details):
                """Test chiqishini ifloslantirmaydi."""

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.address = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def publish(self, version="9.0.0", program=PROGRAM, **changes):
        file = {"name": NAME, "size": len(program), "sha256": hashlib.sha256(program).hexdigest()} | changes
        self.files["/latest/download/yangilanish.json"] = json.dumps(
            {"version": version, "notes": ["Yangi mashqlar", " "], "files": {"windows": file}}).encode()
        self.files[f"/download/v{version}/{NAME}"] = program


@pytest.fixture
def releases(monkeypatch):
    page = Releases()
    monkeypatch.setattr(config, "UPDATE_PAGE", page.address)
    yield page
    page.server.shutdown()
    page.server.server_close()


def test_page_is_a_safe_address():
    assert config.UPDATE_PAGE.startswith("https://github.com/") and config.UPDATE_PAGE.endswith("/releases")


def test_versions_are_compared_as_numbers():
    assert updates.numbers("2.10.0") > updates.numbers("2.9.9") and updates.numbers("3.0") == updates.numbers("3.0.0")
    for wrong in ("", "2", "2.x", "2.9.0-beta", "../2.9", "2.9.0\n"):
        with pytest.raises(ValueError):
            updates.numbers(wrong)


def test_new_version_is_found_and_downloaded(releases, tmp_path):
    releases.publish()
    found = updates.check("windows", "2.8.0")
    assert (found.version, found.notes, found.size) == ("9.0.0", ("Yangi mashqlar",), len(PROGRAM))
    assert updates.check("windows", "9.0.0") is None and updates.check("windows", "9.1") is None and updates.check("android", "2.8.0") is None
    (tmp_path / "eski.exe").write_bytes(b"oldingi")
    shares = []
    path = updates.download(found, tmp_path, shares.append)
    assert path == tmp_path / NAME and path.read_bytes() == PROGRAM and shares[-1] == 1 and shares == sorted(shares)
    assert [item.name for item in tmp_path.iterdir()] == [NAME]
    count = len(releases.asked)
    assert updates.download(found, tmp_path) == path and len(releases.asked) == count  # tayyor fayl qayta yuklanmaydi


def test_interrupted_download_goes_on(releases, tmp_path):
    releases.publish()
    found = updates.check("windows", "2.8.0")
    releases.cut = 600_000
    with pytest.raises(UpdateError) as error:
        updates.download(found, tmp_path)
    assert error.value.kind == "offline" and not (tmp_path / NAME).exists()
    left = (tmp_path / (NAME + updates.PART)).stat().st_size
    releases.cut = 0
    assert updates.download(found, tmp_path).read_bytes() == PROGRAM
    assert left and releases.asked[-1][1] == f"bytes={left}-"


def test_cancelled_download_is_not_installed(releases, tmp_path):
    releases.publish()
    assert updates.download(updates.check("windows", "2.8.0"), tmp_path, cancelled=lambda: True) is None
    assert not (tmp_path / NAME).exists()


@pytest.mark.parametrize("program", [b"x" * len(PROGRAM), PROGRAM[:-1], PROGRAM + b"x"])
def test_changed_file_is_refused(releases, tmp_path, program):
    releases.publish()
    found = updates.check("windows", "2.8.0")
    releases.files[f"/download/v9.0.0/{NAME}"] = program
    with pytest.raises(UpdateError):
        updates.download(found, tmp_path)
    assert not (tmp_path / NAME).exists()


@pytest.mark.parametrize("changes", [{"name": "../../yomon.exe"}, {"name": "https://yomon.example/x.exe"}, {"name": "x.bat"}, {"size": 0}, {"size": 10**10},
                                     {"sha256": "abc"}, {"size": None}])
def test_wrong_list_is_refused(releases, changes):
    releases.publish(**changes)
    with pytest.raises(UpdateError):
        updates.check("windows", "2.8.0")


def test_missing_page_and_no_internet(releases, monkeypatch):
    with pytest.raises(UpdateError) as error:
        updates.check("windows")
    assert error.value.kind == "missing"
    releases.files["/latest/download/yangilanish.json"] = b"<html>"
    with pytest.raises(UpdateError) as error:
        updates.check("windows")
    assert error.value.kind == "broken"
    monkeypatch.setattr(config, "UPDATE_PAGE", "http://127.0.0.1:9")
    with pytest.raises(UpdateError) as error:
        updates.check("windows")
    assert error.value.kind == "offline"


def test_not_enough_room(releases, tmp_path, monkeypatch):
    releases.publish()
    monkeypatch.setattr(updates.shutil, "disk_usage", lambda _folder: type("Disk", (), {"free": 1000}))
    with pytest.raises(UpdateError) as error:
        updates.download(updates.check("windows", "2.8.0"), tmp_path)
    assert error.value.kind == "room"


def test_release_tool_writes_what_the_app_reads(tmp_path, monkeypatch):
    """tools/nashr.py yozgan ro‘yxatni ilovaning o‘zi o‘qiy oladi, noto‘g‘ri versiya raqami esa chiqarilmaydi."""
    program, phone = tmp_path / "DeutschMaster_AI_9.0.0_ornatish.exe", tmp_path / "DeutschMaster_AI_9.0.0.apk"
    program.write_bytes(PROGRAM)
    phone.write_bytes(b"apk")
    path = nashr.write_list("9.0.0", [program, phone], ["Bir", "Ikki"], tmp_path)
    for platform, file in (("windows", program), ("android", phone)):
        found = updates.read_list(path.read_bytes(), platform, "2.8.0")
        assert found.name == file.name and found.sha256 == updates.digest(file) and found.notes == ("Bir", "Ikki")
    with pytest.raises(SystemExit):
        nashr.write_list("9.0.1", [program], ["Bir"], tmp_path)  # fayl boshqa versiyaniki
    with pytest.raises(SystemExit):
        nashr.write_list("9.0.0", [program], [], tmp_path)


def test_only_the_approved_files_are_published(tmp_path):
    """Egasi ruxsat bergandan keyin almashtirilgan, yo‘qolgan yoki boshqa versiyadagi fayl hammaga chiqmaydi."""
    dist, approved = tmp_path / "dist", tmp_path / "nashr"
    dist.mkdir(), approved.mkdir()
    program, phone = dist / "DeutschMaster_AI_9.0.0_ornatish.exe", dist / "DeutschMaster_AI_9.0.0.apk"
    program.write_bytes(PROGRAM)
    phone.write_bytes(b"apk")
    path = nashr.write_list("9.0.0", [program, phone], ["Bir", "Ikki"], approved)
    nashr.check_approved("9.0.0", path, dist)
    assert (dist / updates.LIST_NAME).read_bytes() == path.read_bytes() and (dist / "izoh.md").read_text(encoding="utf-8") == "- Bir\n- Ikki\n"
    with pytest.raises(SystemExit):
        nashr.check_approved("9.0.1", path, dist)
    phone.write_bytes(b"boshqa apk")
    with pytest.raises(SystemExit):
        nashr.check_approved("9.0.0", path, dist)
    phone.unlink()
    with pytest.raises(SystemExit):
        nashr.check_approved("9.0.0", path, dist)


def test_this_version_has_news():
    """Yangi versiya raqami qo‘yilganda docs/yangiliklar.md ga ham yozilsin: foydalanuvchi nima o‘zgarganini ko‘radi."""
    news = nashr.notes(config.APP_VERSION, nashr.NEWS_PATH.read_text(encoding="utf-8"))
    assert 1 <= len(news) <= updates.NOTES and all(len(note) <= updates.NOTE_LENGTH for note in news)
    assert nashr.notes("2.8.0", "## 2.8.0\n- a\n- b\n\n## 2.7.0\n- c\n") == ["a", "b"] and nashr.notes("2.8", "## 2.8.0\n- a\n") == []
