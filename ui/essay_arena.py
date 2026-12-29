"""Esse yozish arenasi: Einleitung -> Hauptteil -> Schluss. Butun mantiq writing_base.py da."""
from __future__ import annotations

from core import content
from ui.writing_base import WritingArena


class EssayPage(WritingArena):
    kind = "essay"
    title = "Esse yozish"
    subtitle = "Fikr bildirish va dalillash: Einleitung, Hauptteil, Schluss."
    groups = content.ESSAY_THEMES
    phrases_title = "Redemittel va bog‘lovchilar"
    checks_title = "Tuzilishi"

    def limits(self, level: str) -> tuple[int, int]:
        spec = content.LEVEL_SPECS[level]
        return spec.essay_words, spec.essay_minutes
