"""Mashq oynasi: savollarni birma-bir beradi, javobni tekshiradi va xatolarni oxirida yana so‘raydi.

Kurs mashqlari, dars sinovi, takrorlash va eshitish o‘yinlari shu bitta oynadan foydalanadi.
Yangi mashq turi: core/items.py dagi KINDS ga nomini, core/exercises.py dagi check() ga qoidasini, pastdagi _ask() ga ko‘rinishini qo‘shing.
"""
from __future__ import annotations

import random
import tkinter
from typing import Callable

import customtkinter as ctk

from core import exercises, srs, tts_stt
from core.items import GAP, Item
from ui import theme
from ui.widgets import Flow, UmlautBar, WrapLabel, bind_enter, button, card, clear, focus_soon, label, plain, scroll
from ui.word_text import WordText

Results = list[tuple[Item, bool]]  # bool: birinchi urinishda to‘g‘ri javob berildimi
ROW_KINDS = ("truefalse", "sort")  # variantlari qisqa, bir qatorga sig‘adi


class ExerciseView(ctk.CTkFrame):
    """start(savollar, on_done) boshlaydi, on_done(Results) oxirida chaqiriladi.

    Klaviatura: 1–4 variantni tanlaydi, Enter tekshiradi va keyingisiga o‘tkazadi, Backspace oxirgi so‘zni qaytaradi.
    """

    def __init__(self, parent, app, level: str = "A1") -> None:
        super().__init__(parent, fg_color="transparent")
        self.app, self.db, self._level = app, app.db, level
        top = plain(self)
        top.pack(fill="x", padx=6, pady=(2, 8))
        self._count = label(top, "", 13, theme.MUTED)
        self._count.pack(side="right", padx=(12, 0))
        self._line = ctk.CTkProgressBar(top, height=6)
        self._line.pack(side="left", fill="x", expand=True)
        self._panel = card(self)
        self._panel.pack(side="bottom", fill="x", padx=6, pady=(8, 2))
        self._stage = scroll(self)
        self._stage.pack(fill="both", expand=True)
        self._request = 0
        self._screens: list[tuple[int, ...]] = []
        self._answered = True
        tkinter.Misc.bind(self, "<Key>", self._key)

    def start(self, items: list[Item], on_done: Callable[[Results], None], *, repeat: bool = True) -> None:
        """repeat: yozma savoldagi birinchi xatodan keyin maslahat chiqadi, xato qilingan savol to‘g‘ri javob berilguncha oxirida yana so‘raladi.

        Sinovda ikkalasi ham o‘chiriladi.
        """
        seed = random.randrange(10 ** 6)
        self._items = [exercises.shuffled(item, seed) for item in items]
        self._on_done, self._repeat, self._seed = on_done, repeat, seed
        self._first: dict[int, bool] = {}
        self._played: tuple[dict, ...] = ()  # oxirgi o‘zi yangragan yozuv: bitta dialogga bir nechta savol bo‘lsa, u qayta-qayta boshlanmaydi
        self._screens = self._group()
        self._next()

    def _group(self) -> list[tuple[int, ...]]:
        """“Juftini topish” savollari bitta ekranda chiqadi, qolganlari bittadan."""
        screens: list[tuple[int, ...]] = []
        for index, item in enumerate(self._items):
            last = self._items[screens[-1][0]] if screens else None
            if item.kind == "match" and last and last.kind == "match" and (last.lesson, last.title) == (item.lesson, item.title):
                screens[-1] += (index,)
            else:
                screens.append((index,))
        return screens

    # --- savol --------------------------------------------------------------------
    def _next(self) -> None:
        self._request += 1
        self.app.player.stop()
        clear(self._stage)
        if not self._screens:
            self._answered = True
            self._on_done([(self._items[index], ok) for index, ok in sorted(self._first.items())])
            return
        self._screen = self._screens.pop(0)
        self._item = self._items[self._screen[0]]
        self._answered = False
        self._options: dict[str, ctk.CTkButton] = {}
        self._count.configure(text=f"{len(self._first)} / {len(self._items)}")
        self._line.set(len(self._first) / len(self._items))
        self._ask(self._item)
        self._prepare_next()

    def _ask(self, item: Item) -> None:
        if item.text:
            passage = card(self._stage)
            passage.pack(fill="x", padx=2, pady=(0, 10))
            sheet = WordText(passage, size=17)
            sheet.pack(fill="x", padx=24, pady=(14, 8))
            sheet.show(item.text)
        box = card(self._stage)
        box.pack(fill="x", padx=2)
        again = "Yana bir marta: " if self._screen[0] in self._first else ""
        WrapLabel(box, again + item.title, 14, theme.MUTED).pack(fill="x", padx=24, pady=(18, 4))
        if item.sound:
            self._sound_row(box, item)
        if item.prompt.strip(GAP) and item.kind not in ("dictation", "match"):
            WrapLabel(box, item.prompt.replace(GAP, "……"), 23 if len(item.prompt) < 60 else 19, bold=True).pack(fill="x", padx=24, pady=(2, 4))
        if item.kind == "match":
            self._ask_match(box)
        elif item.kind == "order":
            self._ask_order(box, item)
        elif item.kind in exercises.OPTION_KINDS:
            self._ask_options(box, item)
        else:
            self._ask_text(box, item)

    # --- ovoz ------------------------------------------------------------------------
    def _sound_row(self, box, item: Item) -> None:
        row = plain(box)
        row.pack(anchor="w", padx=22, pady=(6, 8))
        self._listen = button(row, "Tinglash", lambda: self._play(item, 1.0), kind="primary", icon="volume-2", height=48, width=150)
        self._listen.pack(side="left")
        button(row, "Sekin", lambda: self._play(item, 0.7), icon="turtle", height=48).pack(side="left", padx=8)
        if item.kind == "dictation" and item.hint:
            hint = button(row, "Tarjimasi", kind="ghost", icon="lightbulb", height=48)
            hint.configure(command=lambda: hint.configure(text=item.hint, state="disabled"))
            hint.pack(side="left")
        request = self._request
        if item.sound != self._played:
            self._played = item.sound
            self.after(120, lambda: request == self._request and self._play(item, 1.0, quiet=item.kind == "reply"))

    def _play(self, item: Item, speed: float, quiet: bool = False) -> None:
        """quiet: ovoz shart bo‘lmagan savolda internet yo‘qligi haqida xabar chiqmaydi."""
        if self.winfo_ismapped():
            self.app.speak(tts_stt.dialogue_phrases(list(item.sound), speed), quiet=quiet)

    def _prepare_next(self) -> None:
        """Keyingi savolning ovozi oldindan yuklab qo‘yiladi, shunda kutish bo‘lmaydi."""
        following = next((self._items[screen[0]] for screen in self._screens if self._items[screen[0]].sound), None)
        if following:
            phrases = tts_stt.dialogue_phrases(list(following.sound), 1.0)
            self.app.tasks.run(lambda: tts_stt.prefetch(phrases))

    # --- javob usullari -----------------------------------------------------------------
    def _ask_options(self, box, item: Item) -> None:
        area = plain(box)
        area.pack(fill="x", padx=22, pady=(8, 22))
        in_row = item.kind in ROW_KINDS and sum(map(len, item.options)) < 40
        for number, option in enumerate(item.options, 1):
            color = theme.ARTICLE_COLORS.get(option, theme.TEXT)
            choice = button(area, option if in_row else f"{number}.   {option}", lambda value=option: self._submit(value), height=50, text_color=color,
                            font=theme.font(16, bold=in_row), anchor="center" if in_row else "w", text_color_disabled=color)
            if in_row:
                area.grid_columnconfigure(number - 1, weight=1, uniform="options")
                choice.grid(row=0, column=number - 1, sticky="ew", padx=4)
            else:
                choice.pack(fill="x", pady=4)
            self._options[option] = choice
        self._wait_panel("Javobni tanlang. Klaviaturada 1, 2, 3 ham ishlaydi.")
        self.focus_set()

    def _ask_text(self, box, item: Item) -> None:
        self._entry = ctk.CTkEntry(box, height=52, font=theme.font(19), placeholder_text="Javobni nemischa yozing")
        self._entry.pack(fill="x", padx=22, pady=(8, 10))
        UmlautBar(box, self._entry).pack(anchor="w", padx=22, pady=(0, 20))
        bind_enter(self._entry, lambda: self._submit(self._entry.get()))
        self._check_panel(lambda: self._submit(self._entry.get()))
        focus_soon(self, self._entry)

    def _ask_order(self, box, item: Item) -> None:
        self._chips = exercises.chips(item, self._seed)
        self._picked: list[int] = []
        self._answer_line = Flow(box, height=52)
        self._answer_line.pack(fill="x", padx=22, pady=(10, 6))
        ctk.CTkFrame(box, height=2, fg_color=theme.BORDER, corner_radius=0).pack(fill="x", padx=22, pady=(0, 12))
        pool = Flow(box)
        pool.pack(fill="x", padx=22, pady=(0, 22))
        self._pool = [button(pool, word, lambda place=place: self._pick(place), height=42, font=theme.font(16)) for place, word in enumerate(self._chips)]
        pool.arrange()
        self._check_panel(self._submit_order)
        self.focus_set()

    def _pick(self, place: int) -> None:
        if self._answered or place in self._picked:
            return
        self._picked.append(place)
        self._show_order()

    def _put_back(self, place: int) -> None:
        if not self._answered and place in self._picked:
            self._picked.remove(place)
            self._show_order()

    def _show_order(self) -> None:
        clear(self._answer_line)
        for place in self._picked:
            button(self._answer_line, self._chips[place], lambda value=place: self._put_back(value), height=42, font=theme.font(16), fg_color=theme.HOVER)
        self._answer_line.arrange()
        for place, chip in enumerate(self._pool):
            used = place in self._picked
            chip.configure(state="disabled" if used else "normal", fg_color=theme.CARD if used else theme.RAISED,
                           text_color_disabled=theme.CARD)

    def _submit_order(self) -> None:
        self._submit(" ".join(self._chips[place] for place in self._picked))

    # --- juftini topish --------------------------------------------------------------------
    def _ask_match(self, box) -> None:
        area = plain(box)
        area.pack(fill="x", padx=22, pady=(8, 22))
        area.grid_columnconfigure((0, 1), weight=1, uniform="pairs")
        right_side = list(self._screen)
        random.Random(self._seed).shuffle(right_side)
        self._sides: dict[str, dict[int, ctk.CTkButton]] = {"left": {}, "right": {}}
        self._active: tuple[str, int] | None = None
        self._missed: set[int] = set()
        for column, (side, order) in enumerate((("left", self._screen), ("right", right_side))):
            for row, index in enumerate(order):
                text = self._items[index].prompt if side == "left" else self._items[index].answers[0]
                cell = button(area, text, lambda place=side, value=index: self._touch(place, value), height=50, font=theme.font(15), border_width=2,
                              border_color=theme.CARD)
                cell.grid(row=row, column=column, sticky="ew", padx=5, pady=5)
                self._sides[side][index] = cell
        self._wait_panel("Chapdan bittasini, keyin o‘ngdan unga mosini bosing.")
        self.focus_set()

    def _touch(self, side: str, index: int) -> None:
        if self._active is None or self._active[0] == side:
            if self._active:
                self._sides[side][self._active[1]].configure(border_color=theme.CARD)
            self._active = (side, index)
            self._sides[side][index].configure(border_color=theme.ACCENT)
            return
        first_side, first = self._active
        self._active = None
        left, right = (first, index) if first_side == "left" else (index, first)
        cells = (self._sides["left"][left], self._sides["right"][right])
        if self._items[left].answers[0] == self._items[right].answers[0]:
            for cell in cells:
                cell.configure(state="disabled", fg_color=theme.GOOD_BG, border_color=theme.GOOD, text_color_disabled=theme.TEXT)
            self._matched(left)
            return
        self._missed.add(left)
        for cell in cells:
            cell.configure(border_color=theme.BAD)
        self.after(450, lambda: self._calm(cells))

    def _calm(self, cells) -> None:
        for cell in cells:
            if cell.winfo_exists() and cell.cget("state") != "disabled" and cell.cget("border_color") == theme.BAD:
                cell.configure(border_color=theme.CARD)

    def _matched(self, index: int) -> None:
        self._remember(index, index not in self._missed, "")
        if any(place not in self._first for place in self._screen):
            return
        self._answered = True
        missed = len(self._missed)
        text = f"{missed} ta juftlikda adashdingiz." if missed else "Hammasi birinchi urinishda topildi."
        self._show_panel("minor" if missed else "correct", "Juftliklar topildi", text)

    # --- tekshirish ------------------------------------------------------------------------
    def _submit(self, answer: str) -> None:
        if self._answered:
            self._next()
            return
        item, index = self._item, self._screen[0]
        if item.kind not in exercises.OPTION_KINDS and not answer.strip():
            self.app.toast("Avval javob bering. Bilmasangiz, “Bilmayman” tugmasini bosing.")
            return
        verdict = exercises.judge(self.db, item, answer)
        hint = "" if verdict.ok or not self._repeat or index in self._first else exercises.hint(item, answer)
        if hint:
            self._remember(index, False, answer)
            self._hint_panel(hint, answer if item.kind in exercises.OPEN_KINDS else "")
        else:
            self._finish(index, item, verdict, answer)

    def _give_up(self) -> None:
        if not self._answered:
            self._finish(self._screen[0], self._item, exercises.Verdict("wrong", self._item.answers[0]), "")

    def _finish(self, index: int, item: Item, verdict: exercises.Verdict, answer: str) -> None:
        self._answered = True
        self._remember(index, verdict.ok, answer)
        if not verdict.ok and self._repeat:  # maslahatdan keyin o‘zi tuzatgani oxirida qayta so‘ralmaydi
            self._screens.append((index,))
        for option, choice in self._options.items():
            choice.configure(state="disabled")
            if option in item.answers:
                choice.configure(fg_color=theme.GOOD_BG, text_color_disabled=theme.GOOD)
            elif option == answer:
                choice.configure(fg_color=theme.BAD_BG, text_color_disabled=theme.BAD)
        shown = verdict.answer if verdict.status != "correct" or verdict.message else ""
        fixed = "Xatoni o‘zingiz tuzatdingiz." if verdict.ok and not self._first[index] else ""
        self._show_panel(verdict.status, shown, " ".join(filter(None, (fixed, verdict.message, item.note, item.hint if item.kind == "dictation" else ""))),
                         answer if not verdict.ok and item.kind in exercises.OPEN_KINDS else "")
        sentence = "" if item.say else exercises.spoken(item)
        if item.say and not verdict.ok:
            self._play(item, 1.0, quiet=True)  # xatodan keyin matnni ko‘rib turib yana eshitadi
        elif sentence and self.db.setting("speak_cards") == "1" and self.winfo_ismapped():
            self.app.speak_german(sentence, quiet=True)

    def _remember(self, index: int, ok: bool, answer: str) -> None:
        """Faqat birinchi urinish natijaga va takrorlash jadvaliga ta’sir qiladi."""
        if index not in self._first:
            self._first[index] = ok
            exercises.record(self.db, self._level, self._items[index], ok, answer)

    # --- “Javobim ham to‘g‘ri” ------------------------------------------------------------------
    def _appeal(self, answer: str, opinion_button: ctk.CTkButton) -> None:
        """AI javobni qayta ko‘radi. AI bo‘lmasa, o‘quvchining so‘ziga ishonamiz: namuna oldida turibdi."""
        opinion_button.configure(state="disabled", text="AI qayta ko‘ryapti…")
        item, index, first, request = self._item, self._screen[0], self._first, self._request
        if not self._answered:  # maslahat chiqqan paytda: savol shu yerda yakunlanadi, xato bo‘lsa oxirida qaytadi
            self._answered = True
            self._screens.append((index,))
        engine, level = self.app.engine, item.level or self._level

        def decide(ok: bool, note: str) -> None:
            if ok:
                exercises.accept(self.db, level, item, answer)
                first[index] = True  # javob kelguncha keyingi savolga o‘tilgan bo‘lsa ham natija to‘g‘rilanadi
                if first is self._first:
                    self._screens = [screen for screen in self._screens if screen != (index,)]
            if request == self._request and self.winfo_exists():
                self._show_panel("correct" if ok else "wrong", item.answers[0], note)

        self.app.tasks.run(lambda: engine.second_opinion(item, answer, level), lambda opinion: decide(opinion["ok"], opinion["note"]),
                           lambda _error: decide(True, "AI bilan tekshirib bo‘lmadi, shuning uchun sizga ishondik. Namuna bilan solishtirib ko‘ring."))

    # --- pastki panel -------------------------------------------------------------------------
    def _wait_panel(self, text: str) -> None:
        clear(self._panel)
        self._panel.configure(fg_color=theme.CARD)
        WrapLabel(self._panel, text, 13, theme.MUTED).pack(fill="x", padx=20, pady=16)

    def _check_panel(self, command: Callable[[], None]) -> None:
        clear(self._panel)
        self._panel.configure(fg_color=theme.CARD)
        button(self._panel, "Tekshirish", command, kind="primary", icon="check", height=44, width=150).pack(side="right", padx=14, pady=10)
        button(self._panel, "Bilmayman", self._give_up, kind="ghost", height=44).pack(side="right")
        label(self._panel, "Enter ham tekshiradi", 13, theme.FAINT).pack(side="left", padx=20)

    def _hint_panel(self, hint: str, appeal: str) -> None:
        """Birinchi xato: javob aytilmaydi, o‘quvchi o‘zi tuzatib ko‘radi."""
        self._check_panel(self._submit_order if self._item.kind == "order" else lambda: self._submit(self._entry.get()))
        self._panel.configure(fg_color=theme.INFO_BG)
        for child in self._panel.winfo_children()[2:]:
            child.destroy()
        ctk.CTkLabel(self._panel, text="", image=theme.icon("lightbulb", 26, theme.INFO)).pack(side="left", padx=(18, 12), pady=12)
        texts = plain(self._panel)
        texts.pack(side="left", fill="x", expand=True, pady=10)
        label(texts, "O‘zingiz tuzatib ko‘ring", 16, theme.INFO, bold=True).pack(anchor="w")
        WrapLabel(texts, hint, 15).pack(fill="x")
        self._appeal_button(texts, appeal)

    def _appeal_button(self, parent, answer: str) -> None:
        """answer: o‘quvchi “bu ham to‘g‘ri” deyishi mumkin bo‘lgan javobi."""
        if answer:
            opinion = button(parent, "Javobim ham to‘g‘ri", kind="ghost", icon="circle-help", height=32, font=theme.font(13))
            opinion.configure(command=lambda: self._appeal(answer, opinion))
            opinion.pack(anchor="w", pady=(4, 0))

    def _show_panel(self, status: str, answer: str, note: str, appeal: str = "") -> None:
        title, icon_name, color, background = theme.STATUS[status]
        clear(self._panel)
        self._panel.configure(fg_color=background)
        button(self._panel, "Keyingisi" if self._screens else "Yakunlash", self._next, kind="primary", icon="arrow-right", height=44,
               width=150).pack(side="right", padx=14, pady=12)
        sentence = "" if self._item.kind == "match" or self._item.say else exercises.spoken(self._item)
        if sentence:
            button(self._panel, "Tinglash", lambda: self.app.speak_german(sentence), kind="ghost", icon="volume-2", height=44).pack(side="right")
        ctk.CTkLabel(self._panel, text="", image=theme.icon(icon_name, 26, color)).pack(side="left", padx=(18, 12), pady=12)
        texts = plain(self._panel)
        texts.pack(side="left", fill="x", expand=True, pady=10)
        label(texts, title, 16, color, bold=True).pack(anchor="w")
        if answer:
            WrapLabel(texts, answer, 16, bold=True).pack(fill="x")
        if note:
            WrapLabel(texts, note, 14, theme.TEXT).pack(fill="x")
        self._appeal_button(texts, appeal)
        self.focus_set()

    def _key(self, event) -> None:
        """Yozish maydoni fokusda bo‘lsa, bu metod chaqirilmaydi."""
        if event.keysym in ("Return", "KP_Enter"):
            if self._answered and self._panel.winfo_ismapped():
                self._next()
            elif self._item.kind == "order":
                self._submit_order()
        elif event.keysym == "BackSpace" and self._item.kind == "order" and not self._answered and self._picked:
            self._put_back(self._picked[-1])
        elif event.char.isdigit() and not self._answered and 0 < int(event.char) <= len(self._options):
            self._submit(list(self._options)[int(event.char) - 1])


def result_card(parent, title: str, note: str, score: int, results: Results, actions: list[tuple[str, str, Callable[[], None]]],
                earned: int | None = None) -> ctk.CTkFrame:
    """Yakuniy natija: yulduzlar, ball, xato savollar va keyingi amallar.

    actions: [(matn, ikonka, buyruq)], birinchisi asosiy. earned: yulduzlar soni, berilmasa balldan hisoblanadi.
    """
    box = card(parent)
    box.pack(fill="x", padx=6, pady=4)
    head = plain(box)
    head.pack(fill="x", padx=24, pady=(22, 0))
    earned = exercises.stars(score) if earned is None else earned
    for number in range(3):
        ctk.CTkLabel(head, text="", image=theme.icon("star-full", 34, theme.ACCENT if number < earned else theme.BORDER)).pack(side="left", padx=(0, 6))
    label(head, f"{score} %", 26, theme.score_color(score), bold=True).pack(side="right")
    WrapLabel(box, title, 21, bold=True).pack(fill="x", padx=24, pady=(12, 2))
    if note:
        WrapLabel(box, note, 14, theme.MUTED).pack(fill="x", padx=24)
    missed = [item for item, ok in results if not ok]
    if missed:
        label(box, "Yana bir ko‘z tashlang", 14, theme.MUTED).pack(anchor="w", padx=24, pady=(14, 2))
        for item in missed[:8]:
            line = plain(box)
            line.pack(fill="x", padx=24, pady=2)
            right = exercises.spoken(item) or f"{srs.clean(item.prompt)}: {item.answers[0]}" if item.prompt else item.answers[0]
            WrapLabel(line, right, 15, bold=True).pack(fill="x")
            if item.note:
                WrapLabel(line, item.note, 13, theme.MUTED).pack(fill="x")
    row = plain(box)
    row.pack(anchor="w", padx=20, pady=(18, 22))
    for index, (text, icon_name, command) in enumerate(actions):
        button(row, text, command, kind="secondary" if index else "primary", icon=icon_name, height=44).pack(side="left", padx=4)
    return box


def score_of(results: Results) -> int:
    return round(sum(ok for _item, ok in results) / len(results) * 100) if results else 0
