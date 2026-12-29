"""Ochilgan darslarning videolari bir joyda: bittalab yoki pleylist qilib ketma-ket ochiladi, ro‘yxati so‘zlari bilan PDF bo‘ladi.

Qaysi darslar kirishi va YouTube manzillari core/videos.py da, PDF mazmuni core/handout.py da.
"""
from __future__ import annotations

import webbrowser

from core import handout, videos
from core.videos import Opened
from ui import theme
from ui.handout_view import save_pdf
from ui.widgets import Tile, View, WrapLabel, button, card, clear, label, plain, scroll


class OpenedVideos(View):
    """Videolar bo‘limining bitta varag‘i (videos.py)."""

    def __init__(self, page, parent) -> None:
        super().__init__(page, parent)
        self._drawn: tuple | None = None
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))

    def refresh(self) -> None:
        """Yangi dars ochilmagan va video ko‘rilmagan bo‘lsa, hech narsa qayta chizilmaydi."""
        lessons, units = videos.opened(self.db), videos.opened_units(self.db)
        watched = self.db.watched_urls()
        state = tuple((one.name, one.videos, _seen(one, watched)) for one in (*lessons, *units))
        if state == self._drawn:
            return
        self._drawn = state
        clear(self._body)
        self._top()
        self._group("Kurs darslari", lessons, watched)
        self._group("Suhbat mavzulari", units, watched)

    def _top(self) -> None:
        box = card(self._body)
        box.pack(fill="x", padx=6)
        button(box, "PDF qilib saqlash", lambda: save_pdf(self.app, self, handout.OPENED), kind="primary", icon="save", height=44).pack(side="right", padx=20, pady=20)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, padx=(22, 0), pady=16)
        WrapLabel(texts, "Hamma ochilgan darslaringiz videosi shu yerda. PDF’da ularning havolalari va so‘zlari bo‘ladi.", 15).pack(fill="x")
        WrapLabel(texts, videos.OFFLINE_NOTE, 13, theme.MUTED).pack(fill="x", pady=(6, 0))

    def _group(self, title: str, lessons: list[Opened], watched: set[str]) -> None:
        if not lessons:
            return
        row = plain(self._body)
        row.pack(fill="x", padx=6, pady=(18, 6))
        label(row, title, 16, bold=True).pack(side="left", padx=2)
        links = videos.playlists(address for one in lessons for address, _title in one.videos)
        for number, link in reversed(list(enumerate(links, 1))):
            text = "Hammasini ketma-ket ochish" if len(links) == 1 else f"{number}-qism"
            button(row, text, lambda link=link: self._open(link), icon="play", height=36).pack(side="right", padx=(8, 0))
        if len(links) > 1:
            label(row, "Ketma-ket ochish:", 14, theme.MUTED).pack(side="right", padx=(0, 4))
        grid = plain(self._body)
        grid.pack(fill="x")
        grid.grid_columnconfigure((0, 1), weight=1, uniform="videos")
        for index, one in enumerate(lessons):
            tile = Tile(grid, lambda one=one: self._open_lesson(one))
            tile.grid(row=index // 2, column=index % 2, sticky="ew", padx=6, pady=5)
            self._show_tile(tile, one, _seen(one, watched))

    @staticmethod
    def _show_tile(tile: Tile, one: Opened, seen: bool) -> None:
        if not one.videos:
            tile.show(one.name, "Kursda bu mavzuga video yo‘q, dars ochiladi", "graduation-cap", theme.FAINT, quiet=True)
            return
        note = one.videos[0][1] if len(one.videos) == 1 else f"{len(one.videos)} ta video: {one.videos[0][1]}"
        tile.show(one.name, note, "circle-check" if seen else "square-play", theme.GOOD if seen else theme.INFO, quiet=seen)

    def _open_lesson(self, one: Opened) -> None:
        if one.videos:
            self._open(videos.playlists(address for address, _title in one.videos)[0])
        else:
            self.app.open_page("course", lesson=one.number, level=one.level)

    def _open(self, address: str) -> None:
        self.app.tasks.run(lambda: webbrowser.open(address))


def _seen(one: Opened, watched: set[str]) -> bool:
    return bool(one.videos) and all(address in watched for address, _title in one.videos)
