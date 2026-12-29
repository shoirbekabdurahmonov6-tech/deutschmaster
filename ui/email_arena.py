"""Email yozish arenasi (Goethe/telc formati). Butun mantiq writing_base.py da."""
from __future__ import annotations

from core import content
from ui.writing_base import WritingPage


class EmailPage(WritingPage):
    kind = "email"
    title = "Email yozish"
    subtitle = "Qoida, qolip va namuna, keyin Goethe va telc formatida yozish."
    groups = content.EMAIL_SITUATIONS
    checks_title = "Leitpunkte bajarilishi"

    def limits(self, level: str) -> tuple[int, int]:
        spec = content.LEVEL_SPECS[level]
        return spec.email_words, spec.email_minutes
