"""Lesen: uzun matnlarni o‘qish. Matn o‘qilib, savollariga javob beriladi, keyin tushib qolgan so‘zlar joyiga qo‘yiladi."""
from __future__ import annotations

from core import longtext
from core.longtext import LESEN, LongText
from ui.longtext_view import LongTextView, TextTiles
from ui.widgets import StackPage, View, callout, clear, header, plain, scroll


class LesenPage(StackPage):
    def on_show(self) -> None:
        if not isinstance(self._shown, LongTextView):
            self.show_texts()

    def on_context(self, text: str = "", part: str = "") -> None:
        one = longtext.find(text)
        self.show_text(one, part) if one else self.show_texts()

    def show_texts(self) -> None:
        self.open_view(TextsView, lambda: TextsView(self)).refresh()

    def show_text(self, one: LongText, part: str = "") -> None:
        self.open_view(LongTextView, lambda: LongTextView(self, self.show_texts)).open(one, part)


class TextsView(View):
    def __init__(self, page: LesenPage) -> None:
        super().__init__(page)
        header(self, longtext.TITLES[LESEN], "Uzun matnni qismlab o‘qing, savollariga javob bering, keyin bo‘sh joylarni to‘ldiring.")
        body = scroll(self)
        body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        self._top = plain(body)
        self._top.pack(fill="x", padx=6)
        self._tiles = TextTiles(body, self.app, LESEN, page.show_text)
        self._tiles.pack(fill="x")

    def refresh(self) -> None:
        clear(self._top)
        following = longtext.suggestion(self.db, LESEN)
        if following:
            one, part = following
            callout(self._top, f"Navbatdagi matn: “{one.title}”, {one.title_uz}.", "O‘qish", lambda: self._page.show_text(one, part)).pack(fill="x", pady=(0, 14))
        self._tiles.show(following[0].level if following else self.db.level)
