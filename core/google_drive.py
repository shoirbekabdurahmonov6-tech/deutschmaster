"""Google akkaunt: bitta tugma bilan ulash (OAuth 2.0, PKCE) va Drive dagi ilova papkasida fayl saqlash.

So‘raladigan ruxsat faqat “drive.appdata”: ilova Drive dagi boshqa fayllarni ko‘ra olmaydi.
Ilovaning o‘z mijozi (client) google_client.json da turadi: u bor bo‘lsa, foydalanuvchi faqat Google oynasida akkauntini tanlaydi.
Bu fayl bo‘lmasa, mijoz faylini foydalanuvchi Google Cloud’da bir marta oladi, uni connect() Yuklamalar papkasidan o‘zi topadi.
Barcha tarmoq metodlari sekin, shuning uchun ularni faqat TaskRunner orqali chaqiring.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlencode, urlsplit

import requests

from core import config

log = logging.getLogger(__name__)
# Google’ning “Personal mode” sahifasi: shaxsiy mijozni bir qadamda yaratadi, tekshiruv ham, 7 kunlik muddat ham yo‘q.
SETUP_PAGE = "https://console.cloud.google.com/auth/overview/personal?apis=ws&clientType=desktop"
DRIVE_API_PAGE = "https://console.developers.google.com/apis/api/drive.googleapis.com/overview"
CLIENT_FILES = "client_secret*.json"  # “Download JSON” shu nom bilan saqlaydi
AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
PROFILE = "https://openidconnect.googleapis.com/v1/userinfo"
FILES = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.appdata"
SCOPES = f"openid email profile {DRIVE_SCOPE}"
SETUP_SECONDS = 1800  # foydalanuvchi brauzerda shoshilmasdan bajarishi uchun
SIGN_IN_SECONDS = 600
TIMEOUT = (10, 60)


class GoogleError(ValueError):
    """kind: offline | signed_out | drive_api | cancelled | other. Matni foydalanuvchiga ko‘rsatiladi (cancelled: o‘zi bekor qilgan)."""

    def __init__(self, text: str, kind: str = "other") -> None:
        super().__init__(text)
        self.kind = kind


class GoogleAccount:
    def __init__(self, path: Path = config.ACCOUNT_PATH) -> None:
        self._path = path
        self._shared = _shared_client(config.GOOGLE_CLIENT_PATH)
        self._data: dict = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self._http = requests.Session()
        self._access, self._expires = "", 0.0
        self._lock = threading.Lock()
        self._cancelled = threading.Event()

    # --- holat -----------------------------------------------------------------------
    @property
    def one_step(self) -> bool:
        """Ilovaning o‘z mijozi bor: ulanish fayli kerak emas, kirish bitta tugma."""
        return bool(self._shared)

    @property
    def outdated(self) -> bool:
        """Hali shaxsiy mijoz bilan ulangan. Bulutdagi papka mijozga bog‘liq, shuning uchun boshqa qurilmalar uning nusxasini ko‘rmaydi."""
        return self.one_step and self.signed_in and self._data.get("client_id") != self._shared["client_id"]

    @property
    def has_client(self) -> bool:
        return bool(self._data.get("client_id"))

    @property
    def signed_in(self) -> bool:
        return bool(self._data.get("refresh_token"))

    @property
    def email(self) -> str:
        return self._data.get("email", "")

    @property
    def saved_at(self) -> str:
        """Bulutga oxirgi muvaffaqiyatli saqlash vaqti (ISO) yoki bo‘sh matn."""
        return self._data.get("saved_at", "")

    def remember(self, **values: str | float) -> None:
        self._data.update(values)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), encoding="utf-8")
        temporary.replace(self._path)

    # --- ulash -------------------------------------------------------------------------
    def connect(self, show: Callable[[str, str], None], afresh: bool = False) -> str:
        """Yetishmayotgan hamma qadamni bajaradi: mijoz fayli, kirish va Drive ishlayotganini tekshirish. Qaytadi: email.

        Har qadamda show(qadam, sahifa) chaqiriladi: sahifani brauzerda ochish va yo‘riqnomasini ko‘rsatish kerak.
        Qadamlar: “file”, “sign_in” va “drive” (loyihada Drive API o‘chiq bo‘lsa). afresh: Google’dagi eski mijoz endi ishlamaydi.
        """
        self._cancelled.clear()
        if self.one_step:
            return self._connect_shared(show)
        if afresh:
            self.forget_client()
        if not self.has_client and not self._find_client():
            show("file", SETUP_PAGE)
            deadline = time.monotonic() + SETUP_SECONDS
            while not self.has_client and not self._find_client():
                self._wait(0.7, deadline)
        if not self.signed_in:
            self.sign_in(lambda page: show("sign_in", page))
        self._check_drive(show)
        return self.email

    def _connect_shared(self, show: Callable[[str, str], None]) -> str:
        """Ilovaning o‘z mijozi bilan kirish. Oxiriga yetmasa, shaxsiy mijoz bilan ochilgan eski ulanish joyida qoladi."""
        before = dict(self._data)
        if self._data.get("client_id") != self._shared["client_id"]:
            self._access = ""
            self.remember(**self._shared, refresh_token="", email="", saved_at="")
        try:
            if not self.signed_in:
                self.sign_in(lambda page: show("sign_in", page))
            self._check_drive(show)
        except GoogleError:
            if before.get("refresh_token") and before["client_id"] != self._shared["client_id"]:
                self._access = ""
                self.remember(**before)
            raise
        return self.email

    def cancel(self) -> None:
        self._cancelled.set()

    def use_client_file(self, path: str | Path) -> None:
        """Google Cloud’dan yuklab olingan client_secret_….json faylini qabul qiladi."""
        try:
            values = _read_client(path)
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise GoogleError("Bu fayl mos emas. Google Cloud’da “Desktop app” turidagi mijoz yarating va “Download JSON” bilan olingan "
                              "client_secret… faylini tanlang.") from error
        self._access = ""
        self.remember(**values, refresh_token="", email="", saved_at="")

    def client_file(self) -> str:
        """Boshqa kompyuterda ulash uchun shu mijozning fayli: Google uni ikkinchi marta yuklab bermaydi."""
        return json.dumps({"installed": {name: self._data[name] for name in ("client_id", "client_secret")}}, indent=1)

    def forget_client(self) -> None:
        """Google’da o‘chirilgan mijoz. Uning fayli Yuklamalar papkasida qolgan bo‘lishi mumkin, endi faqat undan yangisi olinadi."""
        self._access = ""
        self.remember(client_id="", client_secret="", refresh_token="", email="", saved_at="", files_after=time.time())

    def _find_client(self) -> bool:
        """Yuklangan mijoz faylini topib, qabul qiladi. Hali to‘liq yuklanmagan yoki boshqa turdagi fayl o‘tkazib yuboriladi."""
        for path in _client_files(self._data.get("files_after", 0)):
            try:
                self.use_client_file(path)
                return True
            except GoogleError as error:
                log.info("Mijoz fayli o‘qilmadi: %s", error.__cause__)
        return False

    def _check_drive(self, show: Callable[[str, str], None]) -> None:
        """Loyihada Drive API yoqilmagan bo‘lsa, yoqish sahifasini ko‘rsatadi va ishlaguncha kutadi."""
        deadline = 0.0
        while True:
            try:
                self._find("tekshiruv")
                return
            except GoogleError as error:
                if error.kind != "drive_api":
                    raise
            if not deadline:
                show("drive", f"{DRIVE_API_PAGE}?project={self._data['client_id'].partition('-')[0]}")
                deadline = time.monotonic() + SETUP_SECONDS
            self._wait(5, deadline)

    def _wait(self, seconds: float, deadline: float) -> None:
        if self._cancelled.wait(seconds):
            raise GoogleError("Ulash bekor qilindi.", "cancelled")
        if time.monotonic() > deadline:
            raise GoogleError("Kutish vaqti tugadi. “Google bilan kirish” tugmasini qayta bosing, kelgan joyidan davom etadi.")

    def sign_in(self, open_browser: Callable[[str], object]) -> str:
        """Brauzerda Google oynasini ochadi, javobni shu kompyuterdagi vaqtinchalik serverda kutadi. Qaytadi: email."""
        verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(24)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        answer: dict[str, str] = {}
        with HTTPServer(("127.0.0.1", 0), _answer_page(state, answer)) as server:
            server.timeout = 0.5
            address = f"http://127.0.0.1:{server.server_port}"
            open_browser(f"{AUTH}?" + urlencode({
                "client_id": self._data["client_id"], "redirect_uri": address, "response_type": "code", "scope": SCOPES, "state": state,
                "code_challenge": challenge, "code_challenge_method": "S256", "access_type": "offline", "prompt": "select_account consent"}))
            deadline = time.monotonic() + SIGN_IN_SECONDS
            while not answer:
                self._wait(0, deadline)
                server.handle_request()
        if "code" not in answer:
            raise GoogleError("Google’da ruxsat berilmadi. Qayta ulab, “Continue” yoki “Allow” tugmasini bosing.")
        token = self._token({"grant_type": "authorization_code", "code": answer["code"], "code_verifier": verifier, "redirect_uri": address})
        if DRIVE_SCOPE not in token.get("scope", "").split() or not token.get("refresh_token"):
            raise GoogleError("Drive ruxsati belgilanmay qoldi. Qayta kiring va ilova ma’lumotini saqlash katakchasini belgilang.")
        profile = self._send("GET", PROFILE)
        self.remember(refresh_token=token["refresh_token"], email=str(profile.json().get("email", "")), saved_at="")
        return self.email

    def sign_out(self) -> None:
        """Ruxsatni Google’da ham bekor qiladi. Bulutdagi nusxa o‘chmaydi: qayta kirilganda yana qo‘shiladi."""
        token = self._data.get("refresh_token", "")
        self._access = ""
        self.remember(refresh_token="", email="", saved_at="")
        try:
            self._http.post(REVOKE, data={"token": token}, timeout=TIMEOUT)
        except requests.RequestException as error:
            log.info("Ruxsat Google’da bekor qilinmadi: %s", error)

    # --- fayl ---------------------------------------------------------------------------
    def read(self, name: str) -> bytes | None:
        """Ilova papkasidagi fayl mazmuni yoki hali saqlanmagan bo‘lsa None."""
        file_id = self._find(name)
        return self._send("GET", f"{FILES}/{file_id}", params={"alt": "media"}).content if file_id else None

    def write(self, name: str, content: bytes) -> None:
        file_id = self._find(name)
        if file_id:
            self._send("PATCH", f"{UPLOAD}/{file_id}", params={"uploadType": "media"}, data=content, headers={"Content-Type": "application/gzip"})
            return
        about = json.dumps({"name": name, "parents": ["appDataFolder"]})
        border = secrets.token_hex(16)
        body = (f"--{border}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{about}\r\n"
                f"--{border}\r\nContent-Type: application/gzip\r\n\r\n").encode() + content + f"\r\n--{border}--\r\n".encode()
        self._send("POST", UPLOAD, params={"uploadType": "multipart"}, data=body, headers={"Content-Type": f"multipart/related; boundary={border}"})

    def _find(self, name: str) -> str:
        found = self._send("GET", FILES, params={"spaces": "appDataFolder", "q": f"name = '{name}'", "orderBy": "modifiedTime desc", "fields": "files(id)"})
        files = found.json().get("files", [])
        return files[0]["id"] if files else ""

    # --- so‘rovlar ------------------------------------------------------------------------
    def _token(self, values: dict[str, str]) -> dict:
        """Kirish kodini yoki uzoq muddatli ruxsatni bir soatlik kalitga almashtiradi."""
        client = {"client_id": self._data["client_id"], "client_secret": self._data.get("client_secret", "")}
        try:
            response = self._http.post(TOKEN, data={**client, **values}, timeout=TIMEOUT)
        except requests.RequestException as error:
            raise _offline(error) from error
        body = _json(response)
        if response.status_code != 200 or not body.get("access_token"):
            log.warning("Google token xatosi %s: %s", response.status_code, body.get("error"))
            if body.get("error") == "invalid_grant" and self.signed_in:
                self.remember(refresh_token="")
                raise GoogleError("Google ruxsati tugagan. Sozlamalarda qayta ulang.", "signed_out")
            if body.get("error") in ("invalid_client", "deleted_client", "unauthorized_client"):  # Google 6 oy ishlatilmaganini o‘chiradi
                self.forget_client()
                raise GoogleError("Google bu versiyadagi ulanishni qabul qilmay qo‘ydi. Ilovaning yangi versiyasini o‘rnating." if self.one_step else
                                  "Google’dagi ulanish fayli eskirgan. Sozlamalarda “Google bilan kirish” tugmasini bosib, yangisini oling.", "signed_out")
            raise GoogleError(f"Google kirishni qabul qilmadi ({body.get('error', response.status_code)}). Qayta ulab ko‘ring.")
        self._access, self._expires = body["access_token"], time.monotonic() + int(body.get("expires_in", 3600)) - 60
        return body

    def _send(self, method: str, url: str, headers: dict | None = None, **options) -> requests.Response:
        for attempt in range(2):
            with self._lock:
                if not self._access or time.monotonic() > self._expires:
                    if not self.signed_in:
                        raise GoogleError("Google akkaunt ulanmagan. Sozlamalarda kiring.", "signed_out")
                    self._token({"grant_type": "refresh_token", "refresh_token": self._data["refresh_token"]})
                access = self._access
            try:
                response = self._http.request(method, url, headers={**(headers or {}), "Authorization": f"Bearer {access}"}, timeout=TIMEOUT, **options)
            except requests.RequestException as error:
                raise _offline(error) from error
            if response.status_code == 401 and attempt == 0:
                self._access = ""
                continue
            break
        if response.ok:
            return response
        error = _json(response).get("error", {})
        text = json.dumps(error)
        log.warning("Google javobi %s: %s", response.status_code, text[:500])
        if response.status_code == 403 and ("accessNotConfigured" in text or "SERVICE_DISABLED" in text):
            raise GoogleError("Google Cloud loyihangizda Drive API yoqilmagan. “Drive API ni yoqish” tugmasini bosing.", "drive_api")
        raise GoogleError(f"Google Drive javob bermadi ({response.status_code}). Birozdan keyin qayta urinib ko‘ring.")


def _read_client(path: str | Path) -> dict[str, str]:
    """Google bergan “Desktop app” mijozining faylidan kerakli ikki qiymat."""
    client = json.loads(Path(path).read_text(encoding="utf-8-sig"))["installed"]
    return {"client_id": client["client_id"], "client_secret": client.get("client_secret", "")}


def _shared_client(path: Path) -> dict[str, str]:
    """Dastur bilan keladigan mijoz. Yo‘q yoki buzuq bo‘lsa, bo‘sh: ilova foydalanuvchining o‘z ulanish faylini so‘raydi."""
    if not path.exists():
        return {}
    try:
        return _read_client(path)
    except (OSError, ValueError, KeyError, TypeError) as error:
        log.error("%s o‘qilmadi: %r", path.name, error)
        return {}


def _client_files(after: float) -> list[Path]:
    """Yuklamalar papkasi va ish stolidagi mijoz fayllari, eng yangisi birinchi. Telegram orqali boshqa kompyuterdan kelgani ham topiladi."""
    downloads, found = config.user_folder("Downloads"), {}
    for folder in (downloads, downloads / "Telegram Desktop", config.user_folder("Desktop")):
        for path in folder.glob(CLIENT_FILES):
            try:
                about = path.stat()
            except OSError:  # shu orada o‘chirilgan
                continue
            found[path] = max(about.st_mtime, about.st_ctime)  # nusxalangan faylda tahrirlangan vaqti eski, yaratilgani yangi
    return sorted((path for path, changed in found.items() if changed > after), key=found.get, reverse=True)


def _offline(error: Exception) -> GoogleError:
    log.info("Google bilan aloqa yo‘q: %s", error)
    return GoogleError("Google bilan aloqa yo‘q. Internetni tekshiring.", "offline")


def _json(response: requests.Response) -> dict:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _answer_page(state: str, answer: dict[str, str]) -> type[BaseHTTPRequestHandler]:
    """Google brauzerni qaytaradigan sahifa. Faqat shu urinishda yaratilgan state qabul qilinadi."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            query = {key: values[0] for key, values in parse_qs(urlsplit(self.path).query).items()}
            known = secrets.compare_digest(query.get("state", ""), state)
            if known:
                answer.update({key: query[key] for key in ("code", "error") if key in query})
            text = "Google akkaunt ulandi." if "code" in answer else "Google akkaunt ulanmadi."
            page = (f"<!doctype html><html lang='uz'><meta charset='utf-8'><title>DeutschMaster AI</title><body style='font:20px Segoe UI,sans-serif;"
                    f"background:#0F1319;color:#E9EDF3;text-align:center;padding-top:18vh'><h2>{text}</h2>"
                    f"<p>Bu sahifani yoping va DeutschMaster AI oynasiga qayting.</p></body></html>").encode()
            self.send_response(200 if known else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, *_details) -> None:
            """Manzilda kirish kodi bor, shuning uchun so‘rovlar jurnalga yozilmaydi."""

    return Handler
