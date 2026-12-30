"""Bosqichli oyna asosi: chapda bosqichlar ro‘yxati, o‘ngda tanlangan bosqich.

Dars (lesson_view.py) va suhbat mavzusi (unit_view.py) shundan meros oladi. Ular _steps(), _done() va _save() ni, har bosqich uchun esa
_step_<id> metodini yozadi. Bosqichlari majburiy tartibda bo‘lsa, _closed() ham yoziladi. So‘zlarni yodlash bosqichi ikkalasida bir xil, u shu yerda.
"""
from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from core import own_words
from core.own_words import Spot
from core.progress import Step
from ui import theme
from ui.flashcards import CardTrainer, missed_words
from ui.own_words_view import TopicWords
from ui.video_card import NotesBox
from ui.widgets import View, WrapLabel, button, card, clear, label, plain, reveal, scroll


class StepsView(View):
    def __init__(self, page, back: Callable[[], None]) -> None:
        super().__init__(page)
        head = plain(self)
        head.pack(fill="x", padx=22, pady=(18, 10))
        button(head, "", back, kind="ghost", icon="arrow-left", width=42, height=42).pack(side="left", padx=(0, 8))
        names = plain(head)
        names.pack(side="left", fill="x", expand=True)
        self._title = label(names, "", 21, bold=True)
        self._title.pack(anchor="w")
        self._subtitle = label(names, "", 14, theme.MUTED)
        self._subtitle.pack(anchor="w")
        body = plain(self)
        body.pack(fill="both", expand=True, padx=(22, 24), pady=(0, 18))
        self._steps_box = scroll(body, width=232)
        self._steps_box.pack(side="left", fill="y", padx=(0, 12))
        self._stage = plain(body)
        self._stage.pack(side="left", fill="both", expand=True)
        self._rows: dict[str, ctk.CTkButton] = {}
        self._heads: dict[str, ctk.CTkLabel] = {}
        self._active = ""
        self._notes: NotesBox | None = None

    def _show_list(self, shown: bool) -> None:
        """Chapdagi bosqichlar ro‘yxati. Kichik oynada keng joy kerak bo‘lgan bosqich uni vaqtincha yashiradi."""
        if shown:
            self._steps_box.pack(side="left", fill="y", padx=(0, 12), before=self._stage)
        else:
            self._steps_box.pack_forget()

    # --- meros oluvchi yozadi -------------------------------------------------------------
    def _steps(self) -> list[Step]:
        raise NotImplementedError

    def _done(self) -> set[str]:
        """Bajarilgan bosqichlar."""
        raise NotImplementedError

    def _closed(self) -> set[str]:
        """Hali ochilmagan bosqichlar. Tartibi majburiy bo‘lmagan mavzuda bo‘sh."""
        return set()

    def _why_closed(self, step_id: str) -> str:
        """Yopiq bosqich bosilganda chiqadigan gap."""
        raise NotImplementedError

    def _spot(self) -> Spot:
        """Shu yerda qo‘shilgan so‘zlar qaysi mavzuga yozilishi."""
        raise NotImplementedError

    def _save(self, score: int) -> None:
        """Ochiq bosqich natijasini bazaga yozadi."""
        raise NotImplementedError

    def _repeats_note(self) -> str:
        """So‘zlar yodlangach chiqadigan izoh: ular qachon qaytadi."""
        raise NotImplementedError

    # --- bosqichlar --------------------------------------------------------------------------
    def _begin(self, title: str, subtitle: str, step: str) -> None:
        self._title.configure(text=title)
        self._subtitle.configure(text=subtitle)
        self._list_steps()
        self.open_step(step)

    def _list_steps(self) -> None:
        steps = self._steps()
        for name in self._rows.keys() - {item.id for item in steps}:
            self._rows.pop(name).destroy()
        for item in steps:
            name = item.title.partition(":")[0]
            if item.id not in self._rows:
                self._rows[item.id] = button(self._steps_box, name, lambda step_id=item.id: self._pick(step_id), kind="ghost", icon=item.icon,
                                             height=36, anchor="w")
            elif self._rows[item.id].cget("text") != name:
                self._rows[item.id].configure(text=name)
        for widget in (*self._heads.values(), *self._rows.values()):  # bosqichi boshqa bo‘lgan mavzudan keyin ham tartib o‘z holida
            widget.pack_forget()
        group = ""
        for item in steps:
            if item.group != group:
                group = item.group
                if group not in self._heads:
                    self._heads[group] = label(self._steps_box, group, 12, theme.FAINT, bold=True)
                self._heads[group].pack(anchor="w", padx=12, pady=(8 if item is not steps[0] else 0, 0))
            self._rows[item.id].pack(fill="x", pady=1)

    def _words_changed(self) -> None:
        """Birinchi o‘z so‘zi qo‘shilgan mavzuda so‘z yodlash bosqichi paydo bo‘ladi."""
        self._list_steps()
        self.refresh_steps()

    def refresh_steps(self) -> None:
        finished, closed = self._done(), self._closed()
        for item in self._steps():
            active, done, locked = item.id == self._active, item.id in finished, item.id in closed
            color = theme.GOOD if done else theme.ACCENT if active else theme.FAINT if locked else theme.MUTED
            self._rows[item.id].configure(image=theme.icon("circle-check" if done else "lock" if locked else item.icon, 18, color),
                                          fg_color=theme.RAISED if active else "transparent",
                                          text_color=theme.TEXT if active else theme.FAINT if locked else theme.MUTED)

    def _pick(self, step_id: str) -> None:
        if step_id in self._closed():
            self.app.toast(self._why_closed(step_id))
        else:
            self.open_step(step_id)

    def leave(self) -> None:
        if self._notes is not None:
            self._notes.save()
        self._notes = None

    def open_step(self, step_id: str) -> None:
        self.app.player.stop()
        self.leave()
        clear(self._stage)
        self._active = step_id
        self.refresh_steps()
        reveal(self._rows[step_id])
        self._show_step(step_id)

    def _show_step(self, step_id: str) -> None:
        getattr(self, f"_step_{step_id}")()

    def _finish(self, score: int = 100) -> None:
        """Ochiq bosqich bajarildi: natija yoziladi, chapdagi belgi va bugungi hisob yangilanadi."""
        self._save(score)
        self.refresh_steps()
        self.app.refresh_today()

    def _next_step(self) -> Step:
        plan = self._steps()
        position = next(index for index, item in enumerate(plan) if item.id == self._active)
        return plan[min(position + 1, len(plan) - 1)]

    def _go_on(self) -> None:
        self._pick(self._next_step().id)

    def _onward(self, again: Callable[[], None], text: str = "Yana bir marta") -> list[tuple[str, str, Callable[[], None]]]:
        """Natija ostidagi tugmalar. Minimal talab bajarilmagan bo‘lsa, faqat qayta ishlash: keyingi bosqich hali yopiq."""
        following = self._next_step()
        if following.id in self._closed():
            return [("Qayta ishlash", "rotate-ccw", again)]
        return [(following.name, "arrow-right", self._go_on), (text, "rotate-ccw", again)]

    def _finish_and_go(self) -> None:
        self._finish()
        self._go_on()

    def _footer(self, text: str, extra: list[tuple[str, str, Callable[[], None]]] = (), command: Callable[[], None] | None = None,
                icon: str = "arrow-right") -> None:
        """Pastki qator. Asosiy tugma bosqichni tugatib, keyingisiga o‘tkazadi yoki command ni bajaradi."""
        row = plain(self._stage)
        row.pack(side="bottom", fill="x", pady=(10, 0))
        button(row, text, command or self._finish_and_go, kind="primary", icon=icon, height=46).pack(side="right")
        for title, icon_name, action in extra:
            button(row, title, action, icon=icon_name, height=46).pack(side="right", padx=8)

    def _stage_body(self) -> ctk.CTkScrollableFrame:
        body = scroll(self._stage)
        body.pack(fill="both", expand=True)
        return body

    # --- so‘zlar ---------------------------------------------------------------------------------
    def _step_words(self) -> None:
        """Mavzu lug‘ati va foydalanuvchining o‘zi qo‘shganlari yonma-yon, kartochkalarda ham birga."""
        self._footer("Kartochka bilan yodlash", [("Bilaman, o‘tkazib yuborish", "", self._skip_words)], self._learn_all, "layers")
        TopicWords(self._stage_body(), self.app, self._spot(), self._words_changed).pack(fill="x", padx=2)

    def _skip_words(self) -> None:
        self._finish_and_go()

    def _learn_all(self) -> None:
        words = [*own_words.course(self.db, self._spot()), *own_words.mine(self.db, self._spot())]
        if words:
            self._learn_words(words)
        else:
            self._finish_and_go()

    def _learn_words(self, words: list[dict]) -> None:
        clear(self._stage)
        trainer = CardTrainer(self._stage, self.app, lambda results: self._words_done(results, words), source="lesson")
        trainer.pack(fill="both", expand=True)
        trainer.start(words)

    def _words_done(self, results: dict[int, bool], words: list[dict]) -> None:
        self._finish(round(sum(results.values()) / max(1, len(results)) * 100))
        clear(self._stage)
        box = card(self._stage_body())
        box.pack(fill="x", padx=2, pady=2)
        WrapLabel(box, f"{len(results)} ta so‘zdan {sum(results.values())} tasi birinchi urinishda to‘g‘ri", 20, bold=True).pack(
            fill="x", padx=24, pady=(24, 4))
        WrapLabel(box, self._repeats_note(), 14, theme.MUTED).pack(fill="x", padx=24, pady=(0, 4))
        missed_words(box, self.db, results)
        row = plain(box)
        row.pack(anchor="w", padx=20, pady=(18, 22))
        button(row, self._next_step().name, self._go_on, kind="primary", icon="arrow-right", height=44).pack(side="left", padx=4)
        button(row, "Yana bir marta", lambda: self._learn_words(words), icon="rotate-ccw", height=44).pack(side="left", padx=4)
