"""Esse yozish arenasi: Einleitung -> Hauptteil -> Schluss. Butun mantiq writing_base.py da."""
from __future__ import annotations

from core import content
from ui.writing_base import WritingPage


class EssayPage(WritingPage):
    kind = "essay"
    title = "Esse yozish"
    subtitle = "Fikr bildirish va dalillash: qoida, qolip va namuna, keyin yozish."
    groups = content.ESSAY_THEMES
    phrases_title = "Redemittel va bog‘lovchilar"
    checks_title = "Tuzilishi"

    def limits(self, level: str) -> tuple[int, int]:
        spec = content.LEVEL_SPECS[level]
        return spec.essay_words, spec.essay_minutes
