"""Google akkaunt va bulutga saqlash: soxta Google serveri bilan to‘liq yo‘l."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

from core import config, google_drive, merge
from core.database import Database
from core.google_drive import DRIVE_SCOPE, GoogleAccount, GoogleError
from core.sync import FILE_NAME, CloudSync, pack, unpack


class FakeGoogle:
    """OAuth va Drive ning ilova ishlatadigan qismi."""

    def __init__(self):
        self.files, self.calls, self.scope = {}, [], f"openid {DRIVE_SCOPE}"
        self.refresh_error, self.drive_error, self.access = "", None, "kalit-1"
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def reply(self, status, body):
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def handle_one(self):
                address, body = urlsplit(self.path), self.rfile.read(int(self.headers.get("Content-Length", 0)))
                query = {key: values[0] for key, values in parse_qs(address.query).items()}
                fake.calls.append((self.command, address.path, query, body))
                if address.path == "/token":
                    return fake.token(self, {key: values[0] for key, values in parse_qs(body.decode()).items()})
                if address.path == "/revoke":
                    return self.reply(200, {})
                if self.headers.get("Authorization") != f"Bearer {fake.access}":
                    return self.reply(401, {"error": {"code": 401}})
                if address.path == "/userinfo":
                    return self.reply(200, {"email": "ism@example.com"})
                if fake.drive_error:
                    return self.reply(*fake.drive_error)
                return fake.drive(self, address.path, query, body)

            do_GET = do_POST = do_PATCH = handle_one

            def log_message(self, *_details):
                """Test chiqishini ifloslantirmaydi."""

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.address = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def token(self, handler, form):
        if form["grant_type"] == "refresh_token" and self.refresh_error:
            return handler.reply(400, {"error": self.refresh_error})
        self.last_form = form
        extra = {"refresh_token": "uzoq", "scope": self.scope} if form["grant_type"] == "authorization_code" else {}
        return handler.reply(200, {"access_token": self.access, "expires_in": 3600, **extra})

    def drive(self, handler, path, query, body):
        if handler.command == "GET" and path == "/files":
            assert query["spaces"] == "appDataFolder"
            return handler.reply(200, {"files": [{"id": key} for key, (name, _content) in self.files.items() if f"'{name}'" in query["q"]]})
        if handler.command == "GET":
            return handler.reply(200, self.files[path.rsplit("/", 1)[1]][1])
        if handler.command == "PATCH":
            key = path.rsplit("/", 1)[1]
            self.files[key] = (self.files[key][0], body)
            return handler.reply(200, {"id": key})
        about, content = body.split(b"\r\n\r\n", 2)[1:]
        about = json.loads(about.split(b"\r\n--")[0])
        assert about["parents"] == ["appDataFolder"]
        self.files["fayl-1"] = (about["name"], content.rsplit(b"\r\n--", 1)[0])
        return handler.reply(200, {"id": "fayl-1"})


@pytest.fixture
def google(monkeypatch):
    fake = FakeGoogle()
    for name, path in (("TOKEN", "/token"), ("REVOKE", "/revoke"), ("PROFILE", "/userinfo"), ("FILES", "/files"), ("UPLOAD", "/upload")):
        monkeypatch.setattr(google_drive, name, fake.address + path)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    yield fake
    fake.server.shutdown()


def make_account(tmp_path, name="google.json", signed_in=True):
    client = tmp_path / "client_secret.json"
    client.write_text(json.dumps({"installed": {"client_id": "id-1", "client_secret": "sir"}}), encoding="utf-8")
    account = GoogleAccount(tmp_path / name)
    account.use_client_file(client)
    if signed_in:
        account.remember(refresh_token="uzoq", email="ism@example.com")
    return account


def browser(answer=None, state=None):
    """Foydalanuvchi o‘rnida: Google oynasidan qaytish manziliga javob olib boradi."""
    opened = {}

    def open_page(url):
        query = {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}
        opened.update(query)

        def visit():
            requests.get(query["redirect_uri"] + "/favicon.ico", timeout=5)
            requests.get(query["redirect_uri"], params={"state": state or query["state"], **(answer or {"code": "kod-1"})}, timeout=5)

        threading.Thread(target=visit, daemon=True).start()

    return open_page, opened


# --- kirish ----------------------------------------------------------------------
def test_sign_in_with_pkce(google, tmp_path):
    account = make_account(tmp_path, signed_in=False)
    open_page, opened = browser()
    assert account.has_client and not account.signed_in
    assert account.sign_in(open_page) == "ism@example.com" and account.signed_in
    assert opened["code_challenge_method"] == "S256" and DRIVE_SCOPE in opened["scope"] and opened["redirect_uri"].startswith("http://127.0.0.1:")
    assert google.last_form["code"] == "kod-1" and len(google.last_form["code_verifier"]) >= 43
    assert GoogleAccount(tmp_path / "google.json").email == "ism@example.com"


def test_refused_or_partial_consent(google, tmp_path):
    account = make_account(tmp_path, signed_in=False)
    with pytest.raises(GoogleError, match="ruxsat berilmadi"):
        account.sign_in(browser({"error": "access_denied"})[0])
    google.scope = "openid email"
    with pytest.raises(GoogleError, match="katakchasini"):
        account.sign_in(browser()[0])
    assert not account.signed_in


def test_foreign_answer_is_ignored_and_waiting_can_be_cancelled(google, tmp_path):
    account = make_account(tmp_path, signed_in=False)
    threading.Timer(1.2, account.cancel).start()
    with pytest.raises(GoogleError) as caught:
        account.sign_in(browser(state="begona")[0])
    assert caught.value.kind == "cancelled" and not account.signed_in


def test_wrong_client_file(tmp_path):
    file = tmp_path / "web.json"
    file.write_text('{"web": {"client_id": "x"}}', encoding="utf-8")
    with pytest.raises(GoogleError, match="Desktop app"):
        GoogleAccount(tmp_path / "g.json").use_client_file(file)


# --- bitta tugma bilan ulash ---------------------------------------------------------
class Person:
    """Brauzerda yo‘riqnomani bajaradigan foydalanuvchi: har qadamda unga aytilgan ish bajariladi."""

    def __init__(self, home, **actions):
        self.home, self.actions, self.steps, self.pages = home, actions, [], []
        self.sign = browser()[0]

    def show(self, step, page):
        self.steps.append(step)
        self.pages.append(page)
        if step in self.actions:
            threading.Timer(0.2, self.actions[step]).start()
        elif step == "sign_in":
            self.sign(page)

    def download(self, name="client_secret_1.json", client="77-abc", folder="Downloads", age=0.0, **kind):
        path = self.home / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(kind or {"installed": {"client_id": client, "client_secret": "sir"}}), encoding="utf-8")
        if age:
            os.utime(path, (time.time() - age, time.time() - age))
        return path


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "user_folder", lambda name: tmp_path / "uy" / name)
    monkeypatch.setattr(GoogleAccount, "_wait", quick_wait(GoogleAccount._wait))
    return tmp_path / "uy"


def quick_wait(wait):
    return lambda self, seconds, deadline: wait(self, min(seconds, 0.05), deadline)


def client_of(account):
    return json.loads(account.client_file())["installed"]["client_id"]


def test_downloaded_file_is_found_and_connecting_goes_on(google, tmp_path, home):
    account = GoogleAccount(tmp_path / "google.json")
    person = Person(home)
    person.actions["file"] = person.download
    assert account.connect(person.show) == "ism@example.com" and account.signed_in and client_of(account) == "77-abc"
    assert person.steps == ["file", "sign_in"] and person.pages[0] == google_drive.SETUP_PAGE


@pytest.mark.parametrize("folder", ["Downloads", "Downloads/Telegram Desktop", "Desktop"])
def test_file_that_is_already_there_skips_the_first_step(google, tmp_path, home, folder):
    account, person = GoogleAccount(tmp_path / "google.json"), Person(home)
    person.download("client_secret_DeutschMaster (1).json", "5-tayyor", folder)
    account.connect(person.show)
    assert person.steps == ["sign_in"] and client_of(account) == "5-tayyor"


def test_newest_good_file_is_taken(tmp_path, home):
    account, person = GoogleAccount(tmp_path / "google.json"), Person(home)
    assert not account._find_client()  # papkalarning o‘zi ham yo‘q
    person.download("client_secret_web.json", web={"client_id": "sayt"})
    (home / "Downloads" / "client_secret_yarim.json").write_text('{"installed": {"client_id": "7', encoding="utf-8")
    (home / "Downloads" / "boshqa.json").write_text("{}", encoding="utf-8")
    assert not account._find_client() and not account.has_client
    person.download("client_secret_b.json", "1-birinchi")
    time.sleep(0.02)
    person.download("client_secret_a.json", "2-ikkinchi")
    assert account._find_client() and client_of(account) == "2-ikkinchi"


def test_new_client_ignores_the_old_file(google, tmp_path, home):
    account, person = GoogleAccount(tmp_path / "google.json"), Person(home)
    person.download(client="1-eski")
    account.use_client_file(home / "Downloads" / "client_secret_1.json")
    time.sleep(0.02)
    person.actions["file"] = lambda: person.download("client_secret_2.json", "2-yangi", age=86400)  # nusxalangan fayl: tahrirlangan vaqti eski
    account.connect(person.show, afresh=True)
    assert person.steps == ["file", "sign_in"] and client_of(account) == "2-yangi"


def test_file_chosen_by_hand_continues_too(google, tmp_path, home):
    account, person = GoogleAccount(tmp_path / "google.json"), Person(home)
    file = person.download("boshqa nom.json", "9-qo‘lda", "Hujjatlar")
    person.actions["file"] = lambda: account.use_client_file(file)
    account.connect(person.show)
    assert client_of(account) == "9-qo‘lda" and account.signed_in


def test_drive_is_turned_on_in_the_right_project(google, tmp_path, home):
    account, person = make_account(tmp_path), Person(home)
    account.remember(client_id="4815-abc.apps.googleusercontent.com")
    google.drive_error = (403, {"error": {"status": "PERMISSION_DENIED", "details": [{"reason": "SERVICE_DISABLED"}]}})
    person.actions["drive"] = lambda: setattr(google, "drive_error", None)
    account.connect(person.show)
    assert person.steps == ["drive"] and person.pages[0].endswith("drive.googleapis.com/overview?project=4815")


@pytest.fixture
def shared(tmp_path, monkeypatch):
    """Ilovaning o‘z mijozi (google_client.json) bor holat."""
    file = tmp_path / "google_client.json"
    file.write_text(json.dumps({"installed": {"client_id": "ilova-1", "client_secret": "ochiq"}}), encoding="utf-8")
    monkeypatch.setattr(config, "GOOGLE_CLIENT_PATH", file)
    return file


def test_shared_client_needs_only_the_account_choice(google, tmp_path, home, shared):
    account, person = GoogleAccount(tmp_path / "google.json"), Person(home)
    person.download(client="77-begona")  # Yuklamalardagi eski faylga qaralmaydi
    assert account.one_step and account.connect(person.show) == "ism@example.com"
    assert person.steps == ["sign_in"] and client_of(account) == "ilova-1" and google.last_form["client_id"] == "ilova-1"
    assert not account.outdated and GoogleAccount(tmp_path / "google.json").signed_in


def test_personal_client_moves_to_the_shared_one(google, tmp_path, home, shared):
    account, person = make_account(tmp_path), Person(home, sign_in=lambda: account.cancel())
    assert account.outdated and account.signed_in  # qayta kirilguncha eski ulanish ishlayveradi
    with pytest.raises(GoogleError, match="bekor"):
        account.connect(person.show)
    assert account.outdated and client_of(account) == "id-1" and account.email == "ism@example.com"
    account.connect(Person(home).show)
    assert account.signed_in and not account.outdated and client_of(account) == "ilova-1"


def test_shared_client_refused_by_google_asks_for_an_update(google, tmp_path, home, shared):
    account = GoogleAccount(tmp_path / "google.json")
    account.connect(Person(home).show)
    google.refresh_error, account._access = "deleted_client", ""
    with pytest.raises(GoogleError, match="yangi versiyasini"):
        account.read("x")
    assert not account.signed_in


def test_broken_shared_client_falls_back_to_the_file(tmp_path, home, shared):
    shared.write_text('{"web": {}}', encoding="utf-8")
    assert not GoogleAccount(tmp_path / "google.json").one_step


def test_connecting_can_be_cancelled_and_started_again(google, tmp_path, home):
    account, person = GoogleAccount(tmp_path / "google.json"), Person(home, file=lambda: account.cancel())
    with pytest.raises(GoogleError) as caught:
        account.connect(person.show)
    assert caught.value.kind == "cancelled" and not account.has_client
    person.actions["file"] = person.download
    account.connect(person.show)
    assert account.signed_in


def test_waiting_ends_by_itself(tmp_path, home, monkeypatch):
    monkeypatch.setattr(google_drive, "SETUP_SECONDS", 0.1)
    with pytest.raises(GoogleError, match="vaqti tugadi") as caught:
        GoogleAccount(tmp_path / "google.json").connect(Person(home).show)
    assert caught.value.kind == "other"


def test_deleted_client_starts_from_the_beginning(google, tmp_path, home):
    account, person = make_account(tmp_path), Person(home)
    person.download(client="1-eski")
    google.refresh_error = "deleted_client"
    with pytest.raises(GoogleError, match="eskirgan") as caught:
        account.read("a.gz")
    assert caught.value.kind == "signed_out" and not account.has_client and not account._find_client()


def test_second_computer_uses_the_shared_file(google, tmp_path, home):
    first, second = make_account(tmp_path), GoogleAccount(tmp_path / "ikkinchi.json")
    file = home / "Downloads" / "Telegram Desktop" / "client_secret_DeutschMaster.json"
    file.parent.mkdir(parents=True)
    file.write_text(first.client_file(), encoding="utf-8")
    person = Person(home)
    second.connect(person.show)
    assert person.steps == ["sign_in"] and client_of(second) == client_of(first) == "id-1"


def test_sign_out_revokes(google, tmp_path):
    account = make_account(tmp_path)
    account.sign_out()
    assert not account.signed_in and account.has_client and google.calls[-1][1] == "/revoke" and b"uzoq" in google.calls[-1][3]


# --- Drive ------------------------------------------------------------------------
def test_file_is_created_then_updated(google, tmp_path):
    account = make_account(tmp_path)
    assert account.read("a.gz") is None
    account.write("a.gz", b"\x00bir\r\n")
    assert account.read("a.gz") == b"\x00bir\r\n"
    account.write("a.gz", b"ikki")
    assert account.read("a.gz") == b"ikki" and len(google.files) == 1


def test_old_access_key_is_renewed_once(google, tmp_path):
    account = make_account(tmp_path)
    account.read("a.gz")
    google.access = "kalit-2"
    assert account.read("a.gz") is None


@pytest.mark.parametrize("reply, kind", [((403, {"error": {"status": "PERMISSION_DENIED", "details": [{"reason": "SERVICE_DISABLED"}]}}), "drive_api"),
                                         ((500, {"error": "boom"}), "other")])
def test_drive_errors_are_explained(google, tmp_path, reply, kind):
    google.drive_error = reply
    with pytest.raises(GoogleError) as caught:
        make_account(tmp_path).read("a.gz")
    assert caught.value.kind == kind


def test_ended_permission_signs_out(google, tmp_path):
    google.refresh_error = "invalid_grant"
    account = make_account(tmp_path)
    with pytest.raises(GoogleError) as caught:
        account.read("a.gz")
    assert caught.value.kind == "signed_out" and not account.signed_in


def test_nothing_is_sent_without_an_account(tmp_path, db):
    with pytest.raises(GoogleError) as caught:
        CloudSync(db, GoogleAccount(tmp_path / "yo‘q.json")).run()
    assert caught.value.kind == "signed_out"


def test_no_internet(tmp_path, monkeypatch):
    monkeypatch.setattr(google_drive, "TOKEN", "http://127.0.0.1:9/token")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    with pytest.raises(GoogleError) as caught:
        make_account(tmp_path).read("a.gz")
    assert caught.value.kind == "offline"


# --- birlashtirish ------------------------------------------------------------------
@pytest.fixture
def other(tmp_path):
    database = Database(tmp_path / "ikkinchi.db")
    yield database
    database.close()


def add(db, lemma="Testweg", **extra):
    return db.add_word(level="A1", topic="CT", pos="n", article="der", plural=f"{lemma}e", lemma=lemma, uz="yo‘l", **extra)


def copy(source, target):
    merge.merge(target, json.loads(json.dumps(merge.dump(source))))


def test_two_devices_become_equal(db, other):
    for device in (db, other):  # ikkala baza bir soniyada yaratilmagan bo‘lishi mumkin
        device._run("UPDATE words SET created_at = '2026-01-01T09:00:00'")
    word = add(db, "Testweg")
    db.review_word(word, 5, "cards")
    db.review_word(db.find_word("Haus")["id"], 2, "test", "der Haus", "artikl")
    db.finish_step("A1", 1, "test", 90)
    db.answer_item("A1", "savol-1", False)
    db.save_game("words", 80)
    db.add_attempt("listening", "A1", "So‘zni top", 80, {"game": "words"})
    db.add_message("user", "de", "teacher_m", "Hallo!")
    db.save_video_notes("https://www.youtube.com/watch?v=aaaaaaaaaaa", "eslatma", "Dativ", "KH", "A1")
    db.set_setting("tutor", "friend_f")
    other.finish_step("A1", 1, "test", 75)
    other.finish_step("A1", 1, "video")
    other.save_game("words", 95)
    copy(db, other)
    copy(other, db)
    assert merge.dump(db) == merge.dump(other)
    assert other.find_word("Testweg")["reps"] == 1 and other.find_word("Haus")["in_mistakes"] == 1 and len(other.recent_mistakes()) == 1
    assert {(row["lesson"], row["kind"]) for row in other.repeats()} == {(1, "topic"), (1, "words")}
    assert db.lesson_steps("A1") == {1: {"test": 90, "video": 100}} and db.game_scores()["words"]["best"] == 95
    assert other.setting("tutor") == "friend_f" and other.today_counts()["listening"] == 1 and other.streak() == 1
    assert other.videos()[0]["notes"] == "eslatma"


def test_merging_again_changes_nothing(db, other):
    db.review_word(add(db), 4, "cards")
    db.add_attempt("email", "A1", "Xat", 70, {})
    copy(db, other)
    first = merge.dump(other)
    copy(db, other)
    assert merge.dump(other) == first


def test_newer_progress_wins(db, other):
    for database, moment, reps in ((db, "2026-12-01T10:00:00", 5), (other, "2026-12-20T10:00:00", 2)):
        with database.transaction() as connection:
            connection.execute("UPDATE words SET reps = ?, last_review = ? WHERE lemma = 'Haus'", (reps, moment))
    copy(db, other)
    assert other.find_word("Haus")["reps"] == 2
    copy(other, db)
    assert db.find_word("Haus")["reps"] == 2


def test_deleted_words_stay_deleted_until_added_again(db, other):
    copy(db, other)
    add(db, "Testweg")
    copy(db, other)
    db.delete_word(db.find_word("Testweg")["id"])
    db.delete_word(db.find_word("Haus")["id"])
    copy(other, db)
    assert db.find_word("Testweg") is None and db.find_word("Haus") is None
    copy(db, other)
    assert other.find_word("Testweg") is None and other.find_word("Haus") is None
    for database in (db, other):
        with database.transaction() as connection:
            connection.execute("UPDATE removed SET removed_at = '2026-01-01T00:00:00'")
    add(db, "Testweg")
    copy(other, db)
    copy(db, other)
    assert db.find_word("Testweg") and other.find_word("Testweg") and not other.find_word("Haus")


def test_learned_question_does_not_come_back(db, other):
    db.answer_item("A1", "savol", False)
    copy(db, other)
    for _day in range(2):
        db.answer_item("A1", "savol", True)
    with other.transaction() as connection:
        connection.execute("UPDATE weak_items SET updated_at = '2026-01-01T00:00:00'")
    copy(other, db)
    copy(db, other)
    assert db.weak_items("A1", due_only=False) == [] == other.weak_items("A1", due_only=False)


def test_unknown_columns_and_broken_rows(db):
    before = merge.dump(db)
    merge.merge(db, {"format": 1, "tables": {"game_scores": {"columns": ["game", "plays", "best", "played_at", "yangi"], "rows": [["x", 1, 50, "2026", 7]]},
                                             "kelajak": {"columns": ["a"], "rows": [[1]]}}})
    assert db.game_scores()["x"]["best"] == 50
    with pytest.raises(Exception):
        merge.merge(db, {"format": 1, "tables": {"game_scores": {"columns": ["game"], "rows": [["y"]]}}})
    assert "y" not in db.game_scores() and merge.dump(db)["tables"]["words"] == before["tables"]["words"]


# --- to‘liq saqlash -------------------------------------------------------------------
def test_sync_between_two_computers(google, tmp_path, db, other):
    first, second = CloudSync(db, make_account(tmp_path)), CloudSync(other, make_account(tmp_path, "ikkinchi.json"))
    db.finish_step("A1", 1, "test", 88)
    assert first.due() and first.run() is False and not first.wanted
    assert first.account.saved_at and len(google.files) == 1
    assert second.run() is True and other.open_lesson() == 2
    uploads = sum(call[0] in ("PATCH", "POST") and call[1].startswith("/upload") for call in google.calls)
    assert second.run() is False
    assert sum(call[0] in ("PATCH", "POST") and call[1].startswith("/upload") for call in google.calls) == uploads
    other.save_game("words", 60)
    assert second.wanted and not second.due()
    other.set_setting("cloud_auto", "0")
    assert not second.wanted


def test_broken_copy_is_replaced_and_newer_one_is_kept(google, tmp_path, db):
    sync = CloudSync(db, make_account(tmp_path))
    google.files["fayl-1"] = (FILE_NAME, b"buzilgan")
    db.save_game("words", 60)
    sync.run()
    assert unpack(google.files["fayl-1"][1])["tables"]["game_scores"]["rows"][0][0] == "words"
    google.files["fayl-1"] = (FILE_NAME, pack({"format": 99, "tables": {}}))
    with pytest.raises(GoogleError, match="yangiroq"):
        sync.run()
    assert unpack.__doc__ and google.files["fayl-1"][1] == pack({"format": 99, "tables": {}})


def test_no_private_keys_in_the_copy(db, keys):
    db.set_setting("mic_device", "Mikrofon")
    text = json.dumps(merge.dump(db))
    assert "groq-test" not in text and "gemini-test" not in text and "Mikrofon" not in text and "alarms" not in text


def test_shipped_client_is_a_desktop_one():
    """Dastur bilan keladigan fayl bor bo‘lsa, o‘qiladigan va “Desktop app” turida bo‘lsin."""
    path = config.PROJECT_DIR / "google_client.json"
    if path.exists():
        client = google_drive._read_client(path)
        assert client["client_id"].endswith(".apps.googleusercontent.com") and client["client_secret"]
