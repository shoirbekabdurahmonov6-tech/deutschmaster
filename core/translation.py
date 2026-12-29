"""Tarjima arenasi: nemischa ertak, hikoya va gazeta xabarini gapma-gap o‘zbekchaga o‘girish.

Matnlar data_seed/translate/<daraja>.md da:

    ## 8 | ertak | Der alte Hund | Qari it      qaysi darsdan keyin chiqadi | turi (KINDS) | nomi | tarjimasi
    Der Hund ist alt. = It qari. / Bu it qari.  bitta gap va uning to‘g‘ri tarjimalari, birinchisi namuna
    * das Schloss, die Schlösser = qasr         shu dargacha o‘tilmagan so‘z (yozilishi glossary.py dagi read_words da)

Tarjimani AI baholaydi (AIEngine.check_translation). Kalit yoki internet bo‘lmasa, o‘quvchi namunaga qarab o‘zi belgilaydi,
guess() esa birinchi taxminni qo‘yib beradi.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from core import cloze, config, content, exam, glossary
from core.progress import Progress

if TYPE_CHECKING:
    from core.database import Database

log = logging.getLogger(__name__)
KIND = "translate"  # attempts jadvalidagi turi
KINDS = {"ertak": ("Ertak", "wand-sparkles"), "hikoya": ("Hikoya", "book-open-text"), "gazeta": ("Gazeta", "newspaper")}
RESULTS = ("full", "half", "none")  # bitta gapning bahosi, ulushi exam.SHARES da
GUESS = ((0.6, "full"), (0.3, "half"), (0.0, "none"))  # namunaga o‘xshashligi -> taxminiy baho
STEM = 4  # o‘zbekcha so‘zlar shuncha harfi bilan solishtiriladi: qo‘shimchasi boshqa bo‘lsa ham taniladi


@dataclass(frozen=True)
class Line:
    de: str
    uz: tuple[str, ...]


@dataclass(frozen=True)
class Text:
    level: str
    lesson: int
    kind: str
    title: str
    title_uz: str
    lines: tuple[Line, ...]
    word_lines: tuple[str, ...]

    @property
    def id(self) -> str:
        return f"{self.level.lower()}/{self.title}"

    @property
    def words(self) -> glossary.Glossary:
        return _word_list(self)


@lru_cache(maxsize=None)
def _word_list(text: Text) -> glossary.Glossary:
    return glossary.Glossary(*glossary.read_words(text.word_lines, text.level))


@lru_cache(maxsize=None)
def texts(level: str) -> tuple[Text, ...]:
    """Darajadagi matnlar, osonidan boshlab. Xato yozilgani tashlab ketiladi va logga tushadi."""
    path = config.SEED_DIR / "translate" / f"{level.lower()}.md"
    found = []
    for block in cloze.split(path.read_text(encoding="utf-8-sig")) if path.exists() else ():
        try:
            found.append(read(block, level))
        except ValueError as error:
            log.error("Tarjima matni o‘qilmadi: %s, %s: %s", path.name, block[0], error)
    return tuple(sorted(found, key=lambda text: text.lesson))


def read(block: list[str], level: str) -> Text:
    head = [part.strip() for part in block[0].split("|")]
    if len(head) != 4 or not head[0].isdigit() or head[1] not in KINDS:
        raise ValueError(f"sarlavha “## dars | {' yoki '.join(KINDS)} | nemischa nomi | o‘zbekchasi” ko‘rinishida bo‘lsin")
    lines = []
    for line in (line for line in block[1:] if not line.startswith("* ")):
        german, _, uzbek = (part.strip() for part in line.partition(" = "))
        if not german or not uzbek:
            raise ValueError(f"gap “nemischa = o‘zbekcha” ko‘rinishida bo‘lsin: {line}")
        lines.append(Line(german, tuple(part.strip() for part in uzbek.split(" / "))))
    if not lines:
        raise ValueError("matnda gap yo‘q")
    return Text(level, int(head[0]), *head[1:], tuple(lines), tuple(line[2:] for line in block[1:] if line.startswith("* ")))


# --- tanlash ---------------------------------------------------------------------------
def is_ready(text: Text, db: Database) -> bool:
    """Matnning so‘z va grammatikasi o‘tilganmi. Oldingi darajalar matnlari doim tayyor."""
    if text.level != db.level:
        return text.level in content.levels_up_to(db.level)
    progress = Progress(db, text.level)
    return all(progress.finished(lesson) for lesson in progress.lessons if lesson.number <= text.lesson)


def scores(db: Database) -> dict[str, int]:
    """{matn: eng yaxshi natija}, eng avval ishlangani birinchi."""
    best: dict[str, int] = {}
    for row in reversed(db.attempts(KIND, limit=2000)):
        name = row["payload"].get("text", "")
        best[name] = max(row["score"], best.pop(name, 0))
    return best


def suggestion(db: Database) -> Text | None:
    """Navbatdagi matn: joriy darajadagi birinchi tarjima qilinmagani, bo‘lmasa oldingi darajadagisi. Hammasi tugagan bo‘lsa, eng eskisi yana keladi."""
    done = scores(db)
    ready = [text for level in reversed(content.levels_up_to(db.level)) for text in texts(level) if is_ready(text, db)]
    fresh = next((text for text in ready if text.id not in done), None)
    return fresh or next((text for name in done for text in ready if text.id == name), None)


# --- baholash ----------------------------------------------------------------------------
def likeness(answer: str, models: tuple[str, ...]) -> float:
    """Tarjima namunalarning eng yaqiniga qanchalik o‘xshaydi: 0 dan 1 gacha. So‘z tartibi va qo‘shimchalar hisobga olinmaydi."""
    given = _stems(answer)
    found = [_stems(model) for model in models]
    return max((2 * (given & model).total() / ((given.total() + model.total()) or 1) for model in found), default=0.0)


def guess(answer: str, models: tuple[str, ...]) -> str:
    share = likeness(answer, models)
    return next(name for least, name in GUESS if share >= least) if answer.strip() else "none"


def _stems(text: str) -> Counter[str]:
    plain = re.sub("[‘’ʻʼ'`´]", "", text.lower())
    return Counter(word[:STEM] for word in re.findall(r"[^\W_]+", plain))


def score(results: list[str]) -> int:
    return exam.percent(sum(exam.SHARES[result] for result in results), len(results))


def remember(db: Database, text: Text, missed: list[list[str]]) -> list[dict]:
    """Tushunilmagan so‘zlar ertaga so‘raladi: o‘rganilayotgani Xatolar bankiga, yangisi kartochkalarga tushadi.

    missed: har gapdagi so‘zlar, gapda qanday yozilgan bo‘lsa. Qaytaradi: lug‘atdagi so‘zlar.
    """
    found: dict[tuple[str, str], dict] = {}
    for line, names in zip(text.lines, missed):
        wanted = {part for name in names for part in name.split()}
        for match in glossary.WORD.finditer(line.de):
            meanings = glossary.find(line.de, match.start(), text.words) if match.group() in wanted else []
            if not meanings or not meanings[0].is_word:
                continue
            word = meanings[0].word
            key = (word["article"], word["lemma"])
            if key in found:
                continue
            if db.collect_word(word, word.get("level") or text.level, line.de, source=KIND, days=1) == "known":
                db.review_word(db.same_word(word)["id"], 1, KIND, error_type="so‘z")
            found[key] = word
    return list(found.values())


def finish(db: Database, text: Text, results: list[str]) -> int:
    points = score(results)
    db.add_attempt(KIND, text.level, text.title, points, {"text": text.id, "results": results})
    return points
