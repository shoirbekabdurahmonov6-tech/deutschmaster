"""Eshitish arenasi: o‘yinlar ro‘yxati, o‘yin oynasi va dialoglar.

O‘yinlar mazmuni core/listening.py da. Savollar ui/exercise_view.py, dialoglar ui/dialog_view.py orqali ko‘rsatiladi.
"""
from __future__ import annotations

import random

import customtkinter as ctk

from core import content, course, exercises, listening
from core.listening import Game
from ui import theme
from ui.dialog_view import DialogView
from ui.exercise_view import ExerciseView, Results, result_card, score_of
from ui.widgets import Busy, Page, Tile, WrapLabel, button, card, clear, header, label, menu, plain, scroll

ANY_TOPIC = "Istalgan mavzu"


class ListeningPage(Page):
    def build(self) -> None:
        self._games = GamesView(self)
        self._play: PlayView | None = None
        self._shown: ctk.CTkFrame | None = None

    def on_show(self) -> None:
        if self._shown is None or self._shown is self._games:
            self.show_games()

    def on_hide(self) -> None:
        if self._play and self._shown is self._play:
            self._play.page_left()

    def on_context(self, game: str = "") -> None:
        self.start(game) if game else self.show_games()

    def _swap(self, view: ctk.CTkFrame) -> None:
        self.app.player.stop()
        if self._shown is not None and self._shown is not view:
            self._shown.pack_forget()
        self._shown = view
        view.pack(fill="both", expand=True)

    def show_games(self) -> None:
        self._swap(self._games)
        self._games.refresh()

    def start(self, game_id: str) -> None:
        game = listening.game(game_id)
        if not listening.is_open(game, self.db.level, self.db.open_lesson()):
            self.app.toast(f"“{game.title}” o‘yini kursda {game.opens}-darsga yetganingizda ochiladi.")
            return
        if self._play is None:
            self._play = PlayView(self)
        self._swap(self._play)
        self._play.start(game)


class GamesView(ctk.CTkFrame):
    def __init__(self, page: ListeningPage) -> None:
        super().__init__(page, fg_color="transparent")
        self._page, self.db = page, page.db
        header(self, "Eshitish", "Har o‘yin 8 ta savol. So‘z va gaplar kursda ochilgan darslaringizdan olinadi.")
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        self._top = card(self._body)
        self._top.pack(fill="x", padx=6, pady=(0, 14))
        grid = plain(self._body)
        grid.pack(fill="x")
        grid.grid_columnconfigure((0, 1), weight=1, uniform="games")
        self._tiles: dict[str, Tile] = {}
        for index, game in enumerate(listening.GAMES):
            self._tiles[game.id] = Tile(grid, lambda game_id=game.id: page.start(game_id), height=68)
            self._tiles[game.id].grid(row=index // 2, column=index % 2, sticky="ew", padx=6, pady=5)

    def refresh(self) -> None:
        level, opened, scores = self.db.level, self.db.open_lesson(), self.db.game_scores()
        best = listening.suggestion(scores, level, opened)
        clear(self._top)
        ctk.CTkLabel(self._top, text="", image=theme.icon(best.icon, 34, theme.ACCENT)).pack(side="left", padx=(24, 16), pady=22)
        button(self._top, "Boshlash", lambda: self._page.start(best.id), kind="primary", icon="play", height=48, width=150).pack(side="right", padx=22)
        texts = plain(self._top)
        texts.pack(side="left", fill="x", expand=True)
        label(texts, f"Bugungi o‘yin: {best.title}", 20, bold=True).pack(anchor="w")
        WrapLabel(texts, best.note, 14, theme.MUTED).pack(fill="x")
        for game in listening.GAMES:
            locked, row = not listening.is_open(game, level, opened), scores.get(game.id)
            note = f"{game.opens}-darsda ochiladi" if locked else game.note if not row else f"Eng yaxshi natija {row['best']} %, {row['plays']} marta"
            self._tiles[game.id].show(game.title, note, "lock" if locked else game.icon, theme.FAINT if locked else theme.INFO,
                                      exercises.stars(row["best"]) if row else 0, locked=locked)


class PlayView(ctk.CTkFrame):
    """Bitta o‘yin: savollar yoki dialog, oxirida natija."""

    def __init__(self, page: ListeningPage) -> None:
        super().__init__(page, fg_color="transparent")
        self._page, self.app, self.db = page, page.app, page.db
        head = plain(self)
        head.pack(fill="x", padx=22, pady=(18, 10))
        button(head, "", page.show_games, kind="ghost", icon="arrow-left", width=42, height=42).pack(side="left", padx=(0, 8))
        names = plain(head)
        names.pack(side="left")
        self._title = label(names, "", 21, bold=True)
        self._title.pack(anchor="w")
        self._note = label(names, "", 14, theme.MUTED)
        self._note.pack(anchor="w")
        self._tools = plain(head)
        self._tools.pack(side="right")
        self._stage = plain(self)
        self._stage.pack(fill="both", expand=True, padx=(22, 24), pady=(0, 18))
        self._dialog: DialogView | None = None
        self._last_dialog = ""

    def start(self, game: Game) -> None:
        self._game, self._dialog = game, None
        self._title.configure(text=game.title)
        self._note.configure(text=game.note)
        clear(self._tools)
        clear(self._stage)
        if game.build is None:
            self._dialog_tools()
            self._ready_dialog()
            return
        view = ExerciseView(self._stage, self.app, self.db.level)
        view.pack(fill="both", expand=True)
        view.start(listening.play(game, self.db.level, self.db.open_lesson()), self._done)

    def page_left(self) -> None:
        if self._dialog and self._dialog.winfo_exists():
            self._dialog.paused_by_page()

    def _save(self, score: int, title: str, payload: dict) -> None:
        self.db.save_game(self._game.id, score)
        self.db.add_attempt("listening", self.db.level, title, score, {"game": self._game.id, **payload})
        self.app.refresh_today()

    def _done(self, results: Results) -> None:
        score = score_of(results)
        self._save(score, self._game.title, {})
        clear(self._stage)
        body = scroll(self._stage)
        body.pack(fill="both", expand=True)
        following = listening.suggestion(self.db.game_scores(), self.db.level, self.db.open_lesson())
        result_card(body, f"{len(results)} tadan {sum(ok for _item, ok in results)} tasi birinchi eshitishda topildi", "", score, results,
                    [self.app.next_action(), ("Yana o‘ynash", "rotate-ccw", lambda: self.start(self._game)),
                     (f"Keyingi o‘yin: {following.title}", following.icon, lambda: self.start(following))])

    # --- dialog ------------------------------------------------------------------------
    def _dialog_tools(self) -> None:
        topics = [content.TOPICS[code] for code in content.LISTENING_SCENES]
        button(self._tools, "Boshqa dialog", self._ready_dialog, icon="shuffle").pack(side="left", padx=(0, 8))
        self._topic = menu(self._tools, [ANY_TOPIC, *topics], width=190)
        self._topic.pack(side="left")
        self._ai_button = button(self._tools, "AI dialog", self._ai_dialog, icon="sparkles")
        self._ai_button.pack(side="left", padx=(8, 0))

    def _ready_dialog(self) -> None:
        """Avval hali tinglanmagan tayyor dialog: ochilgan darslardan va umumiy to‘plamdan."""
        level, opened = self.db.level, self.db.open_lesson()
        tasks = [lesson.dialogue for lesson in course.lessons(level) if lesson.number <= opened] + content.ready_tasks("listening", level)
        seen = self.db.seen_task_ids("listening") | {self._last_dialog}
        fresh = [task for task in tasks if task["id"] not in seen]
        self._show_dialog(random.choice(fresh or [task for task in tasks if task["id"] != self._last_dialog] or tasks))

    def _show_dialog(self, task: dict) -> None:
        self.app.player.stop()
        self._last_dialog = task["id"]
        clear(self._stage)
        body = scroll(self._stage)
        body.pack(fill="both", expand=True)
        self._dialog = DialogView(body, self.app, task, lambda score, answers: self._save(
            score, task["title"], {"task_id": task["id"], "task": task, "answers": answers}))
        self._dialog.pack(fill="x")

    def _ai_dialog(self) -> None:
        level = self.db.level
        topic = content.TOPIC_BY_NAME.get(self._topic.get()) or random.choice(list(content.LISTENING_SCENES))
        scene = random.choice(content.LISTENING_SCENES[topic])
        avoid = [row["title"] for row in self.db.attempts("listening", 8)]
        self.app.player.stop()
        clear(self._stage)
        Busy(self._stage, "AI dialog yozmoqda…").pack()
        self._ai_button.configure(state="disabled")
        game = self._game

        def ready(show, value) -> None:
            if self._ai_button.winfo_exists() and self._game is game:
                self._ai_button.configure(state="normal")
                show(value)

        def failed(error: Exception) -> None:
            self._ready_dialog()
            self.app.show_error(error)

        self.app.tasks.run(lambda: self.app.engine.make_listening(level, topic, scene, avoid), lambda task: ready(self._show_dialog, task),
                           lambda error: ready(failed, error))
