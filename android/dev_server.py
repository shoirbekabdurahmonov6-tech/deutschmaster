"""Interfeysni telefonsiz, brauzerda sinash: python dev_server.py [port]. Natijalar .dev_home papkasida."""
from __future__ import annotations

import io
import mimetypes
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

HERE = Path(__file__).resolve().parent
MAIN = HERE / "app" / "src" / "main"
HOME = Path(os.environ.get("DEV_HOME", HERE / ".dev_home"))
sys.path.insert(0, str(MAIN / "python"))
from mobile import state  # noqa: E402


PDF_TURN = threading.Lock()  # pypdfium2 bir vaqtda bitta oqimda ishlaydi


class Browser:
    def openUrl(self, url: str) -> None:
        print("Brauzerda oching:", url)

    def connecting(self, text: str) -> None:
        print("Bildirishnoma:", text or "yopildi")

    def downloading(self, text: str) -> None:
        print("Yuklash bildirishnomasi:", text or "yopildi")

    def signedIn(self) -> None:
        print("Ilova oynasi oldinga chiqdi")


def pdf_page(name: str, query: dict[str, list[str]]) -> bytes:
    """Telefonda sahifani PdfPages.java chizadi, bu yerda pypdfium2."""
    import pypdfium2

    file = next(one for one in (HOME / "data" / "kitoblar" / name, HOME / "data" / "pdf" / name) if one.is_file())
    page = pypdfium2.PdfDocument(file)[int(query["page"][0]) - 1]
    image, target = page.render(scale=int(query["width"][0]) / page.get_width()).to_pil(), io.BytesIO()
    image.convert("RGB").save(target, "JPEG", quality=85)
    return target.getvalue()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = self.path.partition("?")[0]
        if path.startswith("/pdf/"):
            with PDF_TURN:
                page = pdf_page(unquote(path[5:]), parse_qs(urlsplit(self.path).query))
            self._send(page, "image/jpeg")
            return
        roots = {"/res/": MAIN / "assets" / "res", "/audio/": HOME / "data" / "audio_cache"}
        prefix = next((one for one in roots if path.startswith(one)), "/")
        root = roots.get(prefix, MAIN / "assets" / "web").resolve()
        file = (root / (path[len(prefix):] or "index.html")).resolve()
        if root not in file.parents or not file.is_file():
            self.send_error(404)
            return
        self._send(file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream")

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8")
        self._send(state.call(self.path.removeprefix("/api/"), body).encode("utf-8"), "application/json")

    def _send(self, body: bytes, kind: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_details) -> None:
        pass


if __name__ == "__main__":
    HOME.mkdir(parents=True, exist_ok=True)
    state.start(str(HOME), str(MAIN / "assets" / "res"), Browser())
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
