"""Kursdagi takrorlashlar: xato qilingan savollar (ReviewView) va muddati kelgan mavzu (TopicView). Jadval qoidasi core/repeat.py da."""
from __future__ import annotations

from core import cloze, dates, exercises, own_words, progress, repeat
from core.course import Lesson
from ui import theme
from ui.cloze_view import Actions
from ui.exercise_view import Results, result_card, score_of
from ui.own_words_view import TopicWords
from ui.stage_view import StageView
from ui.widgets import WrapLabel, button, card, clear, label, plain, scroll


class ReviewView(StageView):
    """Oldin xato qilingan savollar: ertaga va 3 kundan keyin qaytadi, ikki marta to‘g‘ri javobdan keyin ro‘yxatdan chiqadi."""
    LIMIT = 12

    def start(self) -> None:
        self._show_head("Xato savollarni takrorlash")
        items = progress.weak_items(self.db)[:self.LIMIT]
        self.running = bool(items)
        if items:
            self._ask(items, self.db.level, self._done)
            return
        box = card(self._page_body())
        box.pack(fill="x", padx=2)
        label(box, "Hozircha takrorlanadigan xato yo‘q", 20, bold=True).pack(anchor="w", padx=24, pady=(24, 4))
        WrapLabel(box, "Mashqlarda xato qilgan savollaringiz ertasiga shu yerga keladi.", 14, theme.MUTED).pack(fill="x", padx=24, pady=(0, 14))
        text, icon_name, command = self.app.next_action()
        button(box, text, command, kind="primary", icon=icon_name, height=44).pack(anchor="w", padx=24, pady=(0, 24))

    def _done(self, results: Results) -> None:
        self.running = False
        self.db.add_attempt("review", self.db.level, "Xatolarni takrorlash", score_of(results), {"items": [item.key for item, _ok in results]})
        self.app.refresh_today()
        left = len(progress.weak_items(self.db))
        again = [(f"Yana takrorlash: {left} ta", "rotate-ccw", self.start)] if left else []
        result_card(self._page_body(), f"{len(results)} ta savoldan {sum(ok for _item, ok in results)} tasi to‘g‘ri", "", score_of(results), results,
                    [*again, self.app.next_action()])


class TopicView(StageView):
    """Bitta mavzu takrori: lug‘atiga bir qarash, shu darsdan savollar, keyin uning matni. Natija jadvaldagi keyingi sanani belgilaydi."""

    def start(self, lesson: Lesson) -> None:
        self._lesson, self._results, self.running = lesson, [], True
        one = repeat.find(self.db, repeat.TOPIC, lesson.level, lesson.number)
        waiting = one and one.due
        note = f"{one.number}-takror, jami {one.total} ta" if waiting else "Jadvaldan tashqari mashq"
        self._show_head(f"Mavzu takrori: {lesson.number}-dars. {lesson.title}", f"{lesson.level}, {lesson.title_de}. {note}")
        items = repeat.questions(self.db, lesson, one.done if one else 0)
        footer = self._words_first(lesson)
        button(footer, f"Savollarga o‘tish: {len(items)} ta", lambda: self._ask(items, lesson.level, self._asked), kind="primary", icon="arrow-right",
               height=46).pack(side="right")

    def _words_first(self, lesson: Lesson):
        """Savollardan oldin mavzuning lug‘ati va shu mavzuda qo‘shilgan so‘zlar yonma-yon ko‘rinadi."""
        clear(self._stage)
        footer = plain(self._stage)
        footer.pack(side="bottom", fill="x", pady=(10, 0))
        body = scroll(self._stage)
        body.pack(fill="both", expand=True)
        TopicWords(body, self.app, own_words.of_lesson(lesson.level, lesson.number)).pack(fill="x", padx=2)
        return footer

    def _asked(self, results: Results) -> None:
        self._results = list(results)
        text = cloze.of(self._lesson.level, self._lesson.number)
        if text:
            self._fill(text, self._filled)
        else:
            self._finish()

    def _filled(self, results: Results) -> Actions:
        self._results += results
        return [("Natijani ko‘rish", "arrow-right", self._finish)]

    def _finish(self) -> None:
        lesson, results, score = self._lesson, self._results, score_of(self._results)
        one, self.running = repeat.finish(self.db, lesson, score), False
        self.app.refresh_today()
        passed = score >= exercises.PASS_SCORE
        if not passed:
            title, note = "Bu mavzu hali mustahkam emas", "Qoidani yana bir o‘qib chiqing. Mavzu ertaga qayta so‘raladi."
        elif one and one.due:
            title, note = "Mavzu takrorlandi", f"Keyingi takror: {dates.uz_due(one.due)} ({one.number}-takror, jami {one.total} ta)."
        else:
            title, note = "Mavzu to‘liq mustahkamlandi", "Hamma takrorlari bajarildi, bu mavzu boshqa so‘ralmaydi."
        rule = ("Qoidani o‘qish", "book-open", lambda: self._page.show_lesson(lesson.number, "grammar", lesson.level))
        following = self.app.next_action()
        result_card(self._page_body(), title, note, score, results, [following, rule] if passed else [rule, following])
