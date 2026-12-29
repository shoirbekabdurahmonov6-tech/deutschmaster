"""Ilovaning bitta nusxasi: ikkinchi marta ochilsa yoki budilnikdan kirilsa, ochiq turgan oyna oldinga chiqadi.

Nusxalar faqat shu kompyuter ichida (127.0.0.1) xabar almashadi, tashqaridan ulanib bo‘lmaydi.
"""
from __future__ import annotations

import logging
import socket
import threading
import zlib
from typing import Callable

from core import config

log = logging.getLogger(__name__)
HELLO = b"DeutschMasterAI\n"


class Instance:
    def __init__(self, name: str) -> None:
        # Har papka va vazifa uchun o‘z porti, shunda sinov nusxasi asosiysiga xalaqit bermaydi.
        self._port = 49_152 + zlib.crc32(f"{config.HOME_DIR}|{name}".encode("utf-8")) % 16_000
        self._server: socket.socket | None = None

    def claim(self, on_call: Callable[[str], None] | None = None) -> bool:
        """Birinchi nusxa bo‘lsa True va boshqa nusxalar xabarini kuta boshlaydi. on_call fon oqimida chaqiriladi."""
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            server.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            server.bind(("127.0.0.1", self._port))
            server.listen(2)
        except OSError:
            server.close()
            return not self.call("")  # port boshqa dasturda bo‘lsa, ilova baribir ochiladi
        self._server = server
        threading.Thread(target=self._listen, args=(server, on_call), daemon=True).start()
        return True

    def call(self, message: str) -> bool:
        """Ochiq nusxaga xabar beradi. Ilova ochiq bo‘lmasa False."""
        try:
            with socket.create_connection(("127.0.0.1", self._port), timeout=1.5) as link:
                if link.recv(len(HELLO)) != HELLO:
                    return False
                link.sendall(message.encode("utf-8"))
                return True
        except OSError:
            return False

    def close(self) -> None:
        if self._server:
            try:
                self._server.shutdown(socket.SHUT_RDWR)  # Linux’da kutib turgan accept() ni uyg‘otadi
            except OSError:
                log.debug("Soket yopiq edi")
            self._server.close()
            self._server = None

    @staticmethod
    def _listen(server: socket.socket, on_call: Callable[[str], None] | None) -> None:
        while True:
            try:
                link, _address = server.accept()
            except OSError:
                return
            with link:
                try:
                    link.settimeout(1.5)
                    link.sendall(HELLO)
                    message = link.recv(200).decode("utf-8", "replace").strip()
                except OSError:
                    log.warning("Boshqa nusxadan kelgan xabar o‘qilmadi")
                    continue
            if message and on_call:
                on_call(message)
