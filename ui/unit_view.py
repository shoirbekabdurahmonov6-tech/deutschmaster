"""Suhbat kursining bitta mavzusi: videosi, lug‘ati, iboralari va ustoz bilan suhbat. Mazmuni data_seed/video/suhbat/ da (core/videos.py)."""
from __future__ import annotations

from core import own_words, repeat, videos
from core.own_words import Spot
from core.progress import Step
from core.videos import Unit
from ui import theme
from ui.own_words_view import WordAdder
from ui.steps_view import StepsView
from ui.video_card import NotesBox, VideoCard, video_row
from ui.widgets import WrapLabel, button, card, label


class UnitView(StepsView):
    unit: Unit | None = None

    def open(self, one: Unit) -> None:
        self.leave()
        self.unit = one
        steps = self._steps()
        done = self._done()
        self._begin(f"{one.number}. {one.title}", f"{one.title_de}, {one.level}, {one.lesson}-darsdan keyin",
                    next((step.id for step in steps if step.id not in done), steps[0].id))

    def _spot(self) -> Spot:
        return own_words.of_unit(self.unit.number)

    def _steps(self) -> list[Step]:
        count = len(self.unit.words) + len(own_words.mine(self.db, self._spot()))
        return [Step(videos.VIDEO, "Video", "square-play"),
                *([Step(videos.WORDS, f"Yangi so‘zlar: {count} ta", "layers")] if count else []),
                Step(videos.TALK, "Ustoz bilan suhbat", "mic")]

    def _done(self) -> set[str]:
        return set(self.db.lesson_steps(videos.STEPS).get(self.unit.number, {}))

    def _save(self, score: int) -> None:
        self.db.finish_step(videos.STEPS, self.unit.number, self._active, score)

    def _repeats_note(self) -> str:
        return f"Bu so‘zlar o‘zi qaytadi: {', '.join(map(str, self.db.repeat_days(repeat.TALK)))}-kun."

    def _step_video(self) -> None:
        one, first = self.unit, self.unit.videos[0]
        self._footer("Ko‘rib bo‘ldim")
        body = self._stage_body()
        VideoCard(body, self.app, first.url, first.title, f"Ibrat Farzandlari, intensiv kurs, {first.number}-video, o‘qituvchi {videos.TEACHERS['talk']}. "
                  "YouTube’da ochiladi. Ko‘rib bo‘lgach, shu yerga qaytib davom eting.").pack(fill="x", padx=2)
        for video in one.videos[1:]:
            video_row(body, video.url, video.title, f"{video.number}-video, shu mavzuning davomi").pack(fill="x", padx=2, pady=(8, 0))
        WordAdder(body, self.app, self._spot(), self._words_changed).pack(fill="x", padx=2, pady=(12, 0))
        if one.review:
            box = card(body)
            box.pack(fill="x", padx=2, pady=(12, 0))
            label(box, "Kursda o‘tgan so‘zlaringizdan kerak bo‘ladi", 15, bold=True).pack(anchor="w", padx=18, pady=(12, 0))
            WrapLabel(box, ", ".join(one.review), 15, theme.MUTED).pack(fill="x", padx=18, pady=(2, 14))
        self._notes = NotesBox(body, self.db, first.url, first.title, one.topic, one.level)
        self._notes.pack(fill="x")

    def _step_talk(self) -> None:
        one, talk = self.unit, ("Suhbatni boshlash", "mic", lambda: self.app.open_page("speaking", unit=self.unit.number))
        if videos.TALK in self._done() or not self.app.ai_client.has_any_key():  # suhbat ixtiyoriy, kalitsiz esa ustoz javob bera olmaydi
            text, icon_name, command = self.app.next_action()
            self._footer(text, [talk], command, icon_name)
        else:
            text, icon_name, command = talk
            self._footer(text, [], command, icon_name)
        body = self._stage_body()
        box = card(body)
        box.pack(fill="x", padx=2)
        label(box, "Mavzuni ustoz bilan gaplashing", 20, bold=True).pack(anchor="w", padx=24, pady=(20, 0))
        text = "Avval iboralarni eshitib, ovoz chiqarib takrorlang. Keyin ustoz shu mavzuda savol beradi: " if one.phrases else "Ustoz shu mavzuda savol beradi: "
        WrapLabel(box, f"{text}uchta javob bersangiz, bosqich bajarilgan hisoblanadi.", 14, theme.MUTED).pack(fill="x", padx=24, pady=(2, 18))
        for german, uzbek in one.phrases:
            line = card(body)
            line.pack(fill="x", padx=2, pady=(8, 0))
            button(line, "", lambda text=german: self.app.speak_german(text), kind="ghost", icon="volume-2", width=40, height=40).pack(side="left", padx=8)
            WrapLabel(line, german, 16, bold=True).pack(fill="x", padx=(0, 16), pady=(8, 0))
            WrapLabel(line, uzbek, 14, theme.MUTED).pack(fill="x", padx=(0, 16), pady=(0, 8))
