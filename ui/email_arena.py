"""Email yozish arenasi (Goethe/telc formati). Butun mantiq writing_base.py da."""
from __future__ import annotations

from core import content
from ui.writing_base import WritingArena


class EmailPage(WritingArena):
    kind = "email"
    title = "Email yozish"
    subtitle = "Goethe va telc formatidagi topshiriqlar."
    groups = content.EMAIL_SITUATIONS
    checks_title = "Leitpunkte bajarilishi"

    def limits(self, level: str) -> tuple[int, int]:
        spec = content.LEVEL_SPECS[level]
        return spec.email_words, spec.email_minutes
