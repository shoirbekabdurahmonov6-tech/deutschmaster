"""Fon ishlari: og‘ir ish alohida oqimda, natija esa doim UI oqimida.

Tkinter boshqa oqimdan chaqirilsa buziladi. Shuning uchun fon oqimlari natijani
navbatga qo‘yadi, UI oqimi esa navbatni har 25 ms da tekshiradi.
"""
from __future__ import annotations

import logging
import queue
import threading
from typing import Any, Callable

log = logging.getLogger(__name__)


class TaskRunner:
    POLL_MS = 25

    def __init__(self, root) -> None:
        self._root = root
        self._queue: queue.SimpleQueue = queue.SimpleQueue()
        self._closed = False
        self._root.after(self.POLL_MS, self._poll)

    def post(self, callback: Callable, *args: Any) -> None:
        """Istalgan oqimdan chaqirish mumkin: callback UI oqimida bajariladi."""
        self._queue.put((callback, args))

    def run(
        self,
        work: Callable[[], Any],
        on_done: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ) -> None:
        def worker() -> None:
            try:
                result = work()
            except Exception as error:  # noqa: BLE001 - har qanday xato UI ga yetkaziladi
                log.exception("Fon ishida xato")
                if on_error:
                    self.post(on_error, error)
                return
            if on_done:
                self.post(on_done, result)

        threading.Thread(target=worker, daemon=True).start()

    def close(self) -> None:
        self._closed = True

    def _poll(self) -> None:
        if self._closed:
            return
        for _ in range(50):
            try:
                callback, args = self._queue.get_nowait()
            except queue.Empty:
                break
            try:
                callback(*args)
            except Exception:  # noqa: BLE001 - bitta xato butun navbatni to‘xtatmasin
                log.exception("UI javobida xato")
        self._root.after(self.POLL_MS, self._poll)
