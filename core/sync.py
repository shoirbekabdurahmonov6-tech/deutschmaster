"""Bulutga saqlash: Drive dagi nusxani bazaga qo‘shadi va yangilangan nusxani qayta yuklaydi.

Ishga tushganda, o‘zgarish bo‘lsa har 10 daqiqada va ilova yopilgach alohida jarayonda (main.py --saqlash) bajariladi.
"""
from __future__ import annotations

import gzip
import json
import logging
import threading
import time
from datetime import datetime

from core import cloud_keys, merge
from core.database import Database
from core.google_drive import GoogleAccount, GoogleError

log = logging.getLogger(__name__)
FILE_NAME = "deutschmaster.json.gz"
EVERY_SECONDS = 600


class CloudSync:
    def __init__(self, db: Database, account: GoogleAccount) -> None:
        self._db, self.account = db, account
        self._lock = threading.Lock()
        self._seen = -1  # oxirgi saqlash paytidagi Database.changes
        self._tried = float("-inf")
        self.keys_arrived = False  # boshqa qurilmadan AI kaliti keldi, ko‘rsatgan sahifa False qiladi

    @property
    def wanted(self) -> bool:
        """Akkaunt ulangan, avtomatik saqlash yoqilgan va hali saqlanmagan o‘zgarish bor."""
        return self.account.signed_in and self._db.setting("cloud_auto") == "1" and self._db.changes != self._seen

    def due(self) -> bool:
        return self.wanted and not self._lock.locked() and time.monotonic() - self._tried > EVERY_SECONDS

    def run(self) -> bool:
        """Fon oqimida chaqiring. True: bulutdan yangi ma’lumot keldi, sahifalarni yangilash kerak."""
        with self._lock:
            self._tried = time.monotonic()
            before, keys = merge.dump(self._db), {}
            remote = unpack(self.account.read(FILE_NAME))
            if remote:
                merge.merge(self._db, remote)
                keys = remote.get("keys")
                self.keys_arrived = cloud_keys.merge(self._db, keys) or self.keys_arrived
            changes, current = self._db.changes, merge.dump(self._db)
            copy = current | {"keys": cloud_keys.dump(self._db, keys)}
            if copy != remote:
                self.account.write(FILE_NAME, pack(copy))
            self.account.remember(saved_at=datetime.now().isoformat(timespec="seconds"))
            self._seen = changes
            return current != before or self.keys_arrived


def pack(data: dict) -> bytes:
    return gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), mtime=0)


def unpack(content: bytes | None) -> dict | None:
    """Buzilgan nusxa e’tiborga olinmaydi: o‘rniga shu qurilmadagi to‘liq nusxa yoziladi."""
    if not content:
        return None
    try:
        data = json.loads(gzip.decompress(content))
        found = int(data["format"])
        tables = isinstance(data["tables"], dict)
    except (OSError, EOFError, ValueError, KeyError, TypeError) as error:
        log.error("Bulutdagi nusxa o‘qilmadi: %s", error)
        return None
    if found > merge.FORMAT:
        raise GoogleError("Bulutdagi nusxa ilovaning yangiroq versiyasida saqlangan. Avval ilovani yangilang.")
    return data if tables else None
