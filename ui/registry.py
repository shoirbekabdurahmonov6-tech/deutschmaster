"""Menyu tartibi. Yangi bo‘lim qo‘shish: ui/ da Page sinfi bilan fayl yarating va shu yerga bitta qator yozing."""
from __future__ import annotations

from importlib import import_module
from typing import NamedTuple


class PageSpec(NamedTuple):
    id: str
    title: str
    icon: str
    module: str
    class_name: str

    def load(self):
        return getattr(import_module(self.module), self.class_name)


PAGES = (
    PageSpec("home", "Bosh sahifa", "house", "ui.home", "HomePage"),
    PageSpec("course", "Kurs", "graduation-cap", "ui.course", "CoursePage"),
    PageSpec("weakness", "Kamchiliklarim", "target", "ui.weakness_page", "WeaknessPage"),
    PageSpec("videos", "Video darslar", "square-play", "ui.videos", "VideosPage"),
    PageSpec("speaking", "Ovozli ustoz", "mic", "ui.speaking", "SpeakingPage"),
    PageSpec("vocabulary", "Lug‘at", "book-open", "ui.vocabulary", "VocabularyPage"),
    PageSpec("library", "Kutubxona", "library", "ui.library", "LibraryPage"),
    PageSpec("lesen", "Lesen (o‘qish)", "book-open-text", "ui.lesen", "LesenPage"),
    PageSpec("listening", "Hören (eshitish)", "headphones", "ui.listening_arena", "ListeningPage"),
    PageSpec("sentence", "Gap tuzish", "pencil-line", "ui.sentence_arena", "SentencePage"),
    PageSpec("translate", "Tarjima", "languages", "ui.translate_arena", "TranslatePage"),
    PageSpec("email", "Email yozish", "mail", "ui.email_arena", "EmailPage"),
    PageSpec("essay", "Esse yozish", "file-text", "ui.essay_arena", "EssayPage"),
    PageSpec("exam", "Imtihon", "trophy", "ui.exam", "ExamPage"),
    PageSpec("settings", "Sozlamalar", "settings", "ui.settings", "SettingsPage"),
)
