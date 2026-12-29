"""Video darslar: grammatika kursi, suhbat kursi va foydalanuvchining o‘z videolari (own_videos.py).

Kurslar mazmuni data_seed/video/ da, tartib va navbat qoidasi core/videos.py da. Suhbat mavzusining oynasi unit_view.py da,
ochilgan darslar ro‘yxati opened_videos.py da.
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import course, dates, exercises, own_words, repeat, videos
from core.progress import Progress
from core.videos import GrammarVideo
from ui import theme
from ui.exercise_view import Results, result_card, score_of
from ui.opened_videos import OpenedVideos
from ui.own_videos import OwnVideos
from ui.own_words_view import WordAdder
from ui.stage_view import StageView
from ui.steps_view import StepsView
from ui.unit_view import UnitView
from ui.video_card import NotesBox, VideoCard
from ui.widgets import StackPage, Tile, View, WrapLabel, button, card, clear, header, label, plain, scroll

TABS = {"grammar": "Grammatika", "talk": "Suhbat", "opened": "Ochilgan darslar", "own": "Mening videolarim"}


class VideosPage(StackPage):
    def on_show(self) -> None:
        """Boshlangan ish joyida turadi."""
        if isinstance(self._shown, StepsView):
            self._shown.refresh_steps()
        elif not (isinstance(self._shown, StageView) and self._shown.running):
            self.show_catalog()

    def on_context(self, tab: str = "", unit: int = 0, video: int = 0) -> None:
        if unit:
            self.show_unit(unit)
        elif video:
            self.show_video(video)
        else:
            self.show_catalog(tab)

    def show_catalog(self, tab: str = "") -> None:
        self.open_view(CatalogView, lambda: CatalogView(self)).show(tab)

    def show_unit(self, number: int) -> None:
        self.open_view(UnitView, lambda: UnitView(self, self.show_catalog)).open(videos.unit(number))

    def show_video(self, number: int) -> None:
        self.open_view(GrammarView, lambda: GrammarView(self, self.show_catalog)).start(videos.grammar()[number - 1])


class CatalogView(View):
    """To‘rtta varaq. Har biri birinchi marta ochilganda yaratiladi."""

    def __init__(self, page: VideosPage) -> None:
        super().__init__(page)
        side = header(self, "Video darslar", "Ibrat Farzandlari kurslari: videodan keyin shu mavzuning so‘zlari va mashqlari keladi.")
        self._tabs = ctk.CTkSegmentedButton(side, values=list(TABS.values()), height=36, font=theme.font(14), fg_color=theme.CARD, unselected_color=theme.CARD,
                                            command=lambda name: self.show(next(tab for tab, title in TABS.items() if title == name)))
        self._tabs.pack()
        self._makers = {"grammar": GrammarList, "talk": TalkList, "opened": OpenedVideos, "own": OwnVideos}
        self._sheets: dict[str, View] = {}
        self._active = "grammar"

    def show(self, tab: str = "") -> None:
        self.leave()
        tab = tab or self._active
        if tab != self._active and self._active in self._sheets:
            self._sheets[self._active].pack_forget()
        if tab not in self._sheets:
            self._sheets[tab] = self._makers[tab](self._page, self)
        self._active = tab
        self._tabs.set(TABS[tab])
        self._sheets[tab].refresh()
        self._sheets[tab].pack(fill="both", expand=True)

    def leave(self) -> None:
        if self._active in self._sheets:
            self._sheets[self._active].leave()


class CourseList(View):
    """Bitta kurs: tepada navbatdagi video, tagida hammasi kursdagi tartibda."""

    def __init__(self, page: VideosPage, parent, numbers: list[int], open_one: Callable[[int], None]) -> None:
        super().__init__(page, parent)
        self._open = open_one
        body = scroll(self)
        body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        self._top = plain(body)
        self._top.pack(fill="x")
        grid = plain(body)
        grid.pack(fill="x", pady=(10, 0))
        grid.grid_columnconfigure((0, 1), weight=1, uniform="videos")
        self._tiles: dict[int, Tile] = {}
        for index, number in enumerate(numbers):
            self._tiles[number] = Tile(grid, lambda number=number: open_one(number))
            self._tiles[number].grid(row=index // 2, column=index % 2, sticky="ew", padx=6, pady=5)

    def _show_top(self, title: str, note: str, done: int, action: tuple[str, str, Callable[[], None]]) -> None:
        clear(self._top)
        box = card(self._top)
        box.pack(fill="x", padx=6)
        text, icon_name, command = action
        button(box, text, command, kind="primary", icon=icon_name, height=48).pack(side="right", padx=22, pady=22)
        texts = plain(box)
        texts.pack(side="left", fill="x", expand=True, padx=22, pady=16)
        WrapLabel(texts, title, 20, bold=True).pack(fill="x")
        WrapLabel(texts, note, 14, theme.MUTED).pack(fill="x")
        row = plain(texts)
        row.pack(fill="x", pady=(8, 0))
        label(row, f"{done} / {len(self._tiles)}", 13, theme.MUTED).pack(side="right", padx=(12, 0))
        line = ctk.CTkProgressBar(row, height=8)
        line.set(done / len(self._tiles))
        line.pack(side="left", fill="x", expand=True)


class GrammarList(CourseList):
    def __init__(self, page: VideosPage, parent) -> None:
        super().__init__(page, parent, [one.number for one in videos.grammar()], page.show_video)

    def refresh(self) -> None:
        watched, following, scores = self.db.watched_urls(), videos.next_grammar(self.db), videos.extra_scores(self.db)
        for one in videos.grammar():
            seen, extra = one.url in watched, videos.extras().get(one.number)
            note = f"{_places(one)}, {len(extra.items)} ta savol" if extra else _places(one)
            if one.number in scores:
                note = f"{_places(one)}, savollar {scores[one.number]} %"
            self._tiles[one.number].show(f"{one.number}. {one.title}", note, "circle-check" if seen else "play" if one is following else "square-play",
                                         theme.GOOD if seen else theme.ACCENT if one is following else theme.INFO, current=one is following, quiet=seen)
        done = sum(one.url in watched for one in videos.grammar())
        if following:
            self._show_top(f"{following.number}. {following.title}", f"Navbatdagi video: {videos.TEACHERS['grammar']}, {_places(following)}", done,
                           ("Boshlash", "arrow-right", lambda: self._open(following.number)))
        else:
            self._show_top("Grammatika kursi to‘liq ko‘rildi", f"O‘qituvchi {videos.TEACHERS['grammar']}.", done, self.app.next_action())


class TalkList(CourseList):
    def __init__(self, page: VideosPage, parent) -> None:
        super().__init__(page, parent, [one.number for one in videos.units()], page.show_unit)

    def refresh(self) -> None:
        steps, following = self.db.lesson_steps(videos.STEPS), videos.suggestion(self.db)
        repeats = {one.lesson: one for one in repeat.schedule(self.db, repeat.TALK)}
        left = [one for one in videos.units() if not videos.step_done(steps, one)]
        for one in videos.units():
            seen, ready = one not in left, one is following or videos.is_ready(one, self.db)
            words = f"{len(one.words)} ta so‘z" if one.words else "takrorlash"
            if seen:
                due = repeats[one.number].due if one.number in repeats else None
                note = f"Lug‘at takrori: {dates.uz_due(due)}" if due else "O‘tildi"
            elif videos.VIDEO in steps.get(one.number, {}):
                note = f"Videosi ko‘rildi, endi {words}"
            else:
                note = f"{one.title_de}, {words}" if ready else f"{one.level}, {one.lesson}-darsdan keyin"
            self._tiles[one.number].show(f"{one.number}. {one.title}", note, "circle-check" if seen else "play" if one is following else "message-circle",
                                         theme.GOOD if seen else theme.ACCENT if one is following else theme.INFO if ready else theme.FAINT,
                                         current=one is following, quiet=seen or not ready)
        done = len(self._tiles) - len(left)
        teacher = f"O‘qituvchi {videos.TEACHERS['talk']}"
        if following:
            words = f"video, {len(following.words)} ta so‘z va ustoz bilan suhbat" if following.words else "video va ustoz bilan suhbat"
            self._show_top(f"{following.number}. {following.title}", f"Navbatdagi mavzu: {words}. {teacher}.", done,
                           ("Boshlash", "arrow-right", lambda: self._open(following.number)))
        elif left:
            self._show_top(f"Keyingi mavzu: {left[0].title}", f"U {left[0].level}, {left[0].lesson}-darsdan keyin keladi: o‘shanda kerakli so‘zlarni bilasiz. "
                           f"{teacher}.", done, self.app.next_action())
        else:
            self._show_top("Suhbat kursi to‘liq o‘tildi", f"{teacher}.", done, self.app.next_action())


class GrammarView(StageView):
    """Grammatika kursining bitta videosi: o‘zi, shu mavzudagi darslar yoki darsi bo‘lmasa, qisqa qoida va savollar."""
    _notes: NotesBox | None = None

    def start(self, one: GrammarVideo) -> None:
        self.leave()
        self._one, self._extra, self.running = one, videos.extras().get(one.number), False
        self._show_head(f"{one.number}. {one.title}", f"Grammatika kursi, o‘qituvchi {videos.TEACHERS['grammar']}", f"{one.number} / {len(videos.grammar())}")
        self.app.player.stop()
        clear(self._stage)
        self._footer = plain(self._stage)
        self._footer.pack(side="bottom", fill="x", pady=(10, 0))
        body = scroll(self._stage)
        body.pack(fill="both", expand=True)
        VideoCard(body, self.app, one.url, one.title, "Ibrat Farzandlari. YouTube’da ochiladi. Ko‘rib bo‘lgach, shu yerga qaytib davom eting.").pack(
            fill="x", padx=2)
        WordAdder(body, self.app, own_words.of_video(one.number)).pack(fill="x", padx=2, pady=(12, 0))
        self._rule(body) if self._extra else self._lessons(body)
        place = videos.place(one)
        self._notes = NotesBox(body, self.db, one.url, one.title, course.lesson(place.level, place.lesson).topic, place.level)
        self._notes.pack(fill="x")
        self._show_footer()

    def leave(self) -> None:
        if self._notes is not None:
            self._notes.save()
        self._notes = None

    # --- video tagidagi qism ------------------------------------------------------------
    def _lessons(self, body) -> None:
        label(body, "Shu mavzudagi darslar", 15, bold=True).pack(anchor="w", padx=6, pady=(18, 2))
        for place in self._one.places:
            lesson, state = course.lesson(place.level, place.lesson), Progress(self.db, place.level)
            is_open, finished = state.is_open(lesson), state.finished(lesson)
            box = card(body)
            box.pack(fill="x", padx=2, pady=(6, 0))
            icon_name, color = ("circle-check", theme.GOOD) if finished else ("graduation-cap", theme.ACCENT) if is_open else ("lock", theme.FAINT)
            ctk.CTkLabel(box, text="", image=theme.icon(icon_name, 22, color)).pack(side="left", padx=(18, 14), pady=12)
            if is_open:
                button(box, "Darsni ochish", lambda one=lesson: self.app.open_page("course", lesson=one.number, level=one.level), icon="arrow-right",
                       height=36).pack(side="right", padx=14)
            texts = plain(box)
            texts.pack(side="left", fill="x", expand=True, pady=8)
            WrapLabel(texts, f"{lesson.level}, {lesson.number}-dars. {lesson.title}", 15).pack(fill="x")
            note = "" if place.exact else "Mavzusi yaqin, lekin aynan o‘zi emas. "
            state_note = "O‘tilgan dars." if finished else "So‘zlari va mashqlari shu darsda." if is_open else "Bu darsga yetganda uning mashqlari ham ochiladi."
            WrapLabel(texts, note + state_note, 13, theme.MUTED).pack(fill="x")

    def _rule(self, body) -> None:
        box = card(body)
        box.pack(fill="x", padx=2, pady=(12, 0))
        label(box, "Qisqa qoida", 15, bold=True).pack(anchor="w", padx=18, pady=(14, 4))
        for block in self._extra.blocks:
            line = plain(box)
            line.pack(fill="x", padx=(18, 16), pady=3)
            if block[0] == "point":
                label(line, "•", 15, theme.ACCENT, bold=True).pack(side="left", anchor="n", padx=(4, 10))
                WrapLabel(line, block[1], 15).pack(side="left", fill="x", expand=True)
            else:
                button(line, "", lambda text=block[1]: self.app.speak_german(text), kind="ghost", icon="volume-2", width=36, height=34).pack(side="left", padx=(0, 6))
                WrapLabel(line, block[1], 15, bold=True).pack(fill="x")
                WrapLabel(line, block[2], 13, theme.MUTED).pack(fill="x")
        plain(box, height=10).pack()

    # --- pastki qator ----------------------------------------------------------------------
    def _show_footer(self) -> None:
        clear(self._footer)
        one, seen = self._one, self._one.url in self.db.watched_urls()
        following = next((other for other in videos.grammar() if other.number == one.number + 1), None)
        if not seen:
            action = ("Ko‘rib bo‘ldim", "check", lambda: self._watched(True))
        elif self._extra and one.number not in videos.extra_scores(self.db):
            action = (f"{len(self._extra.items)} ta savol", "arrow-right", self._ask_extra)
        elif following:
            action = ("Keyingi video", "arrow-right", lambda: self.start(following))
        else:
            action = self.app.next_action()
        text, icon_name, command = action
        button(self._footer, text, command, kind="primary", icon=icon_name, height=46).pack(side="right")
        if seen:
            button(self._footer, "Ko‘rilmagan deb belgilash", lambda: self._watched(False), kind="ghost", height=46).pack(side="left")
        if self._extra and (not seen or one.number in videos.extra_scores(self.db)):
            button(self._footer, f"{len(self._extra.items)} ta savol", self._ask_extra, icon="puzzle", height=46).pack(side="right", padx=8)

    def _watched(self, seen: bool) -> None:
        one, place = self._one, videos.place(self._one)
        self.db.watch_video(one.url, one.title, course.lesson(place.level, place.lesson).topic, place.level, seen)
        self.app.refresh_today()
        self._show_footer()

    # --- darsi yo‘q videoning savollari ---------------------------------------------------------
    def _ask_extra(self) -> None:
        self.leave()
        self.running = True
        self._ask(list(self._extra.items), self._extra.place.level, self._answered)

    def _answered(self, results: Results) -> None:
        self.running = False
        one, score = self._one, score_of(results)
        self.db.add_attempt(videos.KIND, self._extra.place.level, one.title, score, {"video": one.number})
        self.app.refresh_today()
        again = ("Yana bir marta", "rotate-ccw", self._ask_extra)
        rule = ("Qoida va video", "book-open", lambda: self.start(one))
        following = self.app.next_action()
        title = f"{len(results)} ta savoldan {sum(ok for _item, ok in results)} tasi birinchi urinishda to‘g‘ri"
        result_card(self._page_body(), title, "", score, results, [following, again] if score >= exercises.PASS_SCORE else [rule, again, following])


def _places(one: GrammarVideo) -> str:
    """“A1, 16-dars” yoki darsi bo‘lmasa, “A2, 14-darsdan keyin”"""
    if not one.places:
        place = videos.place(one)
        return f"{place.level}, {place.lesson}-darsdan keyin"
    return " va ".join(f"{place.level}, {place.lesson}-dars" for place in one.places)
