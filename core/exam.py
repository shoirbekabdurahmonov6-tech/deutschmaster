"""Sinov imtihoni: variant fayllari, topshirish va ballash. Har darajaning tuzilishi core/exam_formats.py da.

Yangi variant: data_seed/exam/<daraja>/ papkasiga navbatdagi raqam bilan fayl yozing (namuna: a1/1.md, b1/1.md). Kod o‘zgarmaydi.

Fayl qatorlari:
    ## hoeren 1                                  bo‘lim va Teil raqami
    >> Sollen Handys in der Schule erlaubt sein?  butun Teil uchun umumiy kirish
    > Liebe Anna,                                o‘qiladigan matn yoki vaziyat. Lesen 3 da (A1): joyi | yozuv
    Anna (f): Hallo!                             eshittiriladigan gap
    ? Savol = *a / b / c  # izoh                 yuqoridagi matn yoki yozuvga savol (qoidasi items.py da), bir nechta bo‘lishi mumkin
    a | Sarlavha | matn                          moslashtirish kartochkasi (e’lon, odam, gap), sarlavhasiz ham bo‘ladi
    ? Kim nimani qidiryapti = c  # izoh          moslashtirish savoli: kartochka harfi yoki “hech biri” belgisi (X, 0)
    Vorname: = Dilnoza | D. Karimova             to‘ldiriladigan katak va qabul qilinadigan javoblar
    Familienname: Karimova                       oldindan to‘ldirilgan katak
    - Warum schreiben Sie?                       yozma ishda yoritiladigan band
    = Sehr geehrte Damen und Herren,             namunaviy matn qatori
    ask 2 | Wohnen: Zimmer = Wie viele …?        gapirish: turi, balli, kartochkasi va namunaviy javob
"""
from __future__ import annotations

import logging
import random
import re
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Callable

from core import config, content, exercises
from core.exam_formats import FORMATS, Section, Teil
from core.items import Item, read_question, read_speech

log = logging.getLogger(__name__)


# --- variant mazmuni --------------------------------------------------------------------
# Gapirish topshirig‘i turi -> (o‘quvchiga ko‘rsatma, kartochka matni ovozda o‘qiladimi)
SPEAKING = {
    "intro": ("Kartochkadagi so‘zlar bo‘yicha o‘zingiz haqingizda gapiring", False),
    "spell": ("Savolni tinglang va harflab ayting", True),
    "number": ("Savolni tinglang va raqamni ayting", True),
    "ask": ("Shu mavzu va so‘z bilan savol bering", False),
    "answer": ("Savolni tinglang va javob bering", True),
    "request": ("Shu kartochka bo‘yicha iltimos qiling", False),
    "react": ("Iltimosni tinglang va unga javob bering", True),
    "tell": ("Mavzu haqida gapirib bering, bandlar yordam beradi", False),
    "suggest": ("Hamrohingizga shu band bo‘yicha taklif bering", False),
    "respond": ("Hamrohingizni tinglang va javob bering: fikringiz va sababi", True),
    "question": ("Qisqa taqdimotni tinglang va unga bitta savol bering", True),
}


@dataclass(frozen=True)
class SpeakTask:
    kind: str
    card: str
    model: str

    @property
    def title(self) -> str:
        return SPEAKING[self.kind][0]

    @property
    def heard(self) -> bool:
        return SPEAKING[self.kind][1]


@dataclass(frozen=True)
class Unit:
    """Ball beriladigan bitta joy. item avtomatik tekshiriladi, qolganini AI yoki o‘quvchining o‘zi baholaydi."""
    key: str
    most: float
    title: str
    item: Item | None = None
    task: SpeakTask | None = None


@dataclass(frozen=True)
class Passage:
    """Bitta matn yoki yozuv va unga tegishli savollar."""
    text: str
    units: tuple[Unit, ...]
    say: tuple[dict, ...] = ()

    @property
    def key(self) -> str:
        """Yozuv necha marta eshitilgani shu belgi bilan sanaladi."""
        return self.units[0].key


@dataclass(frozen=True)
class Part:
    section: str
    number: int
    text: str = ""  # vaziyat yoki umumiy kirish
    passages: tuple[Passage, ...] = ()
    cards: tuple[tuple[str, str, str], ...] = ()  # moslashtirishda: (harfi, sarlavhasi, matni)
    fields: tuple[tuple[str, str, Unit | None], ...] = ()  # (nomi, tayyor qiymat, to‘ldiriladigan katak)
    units: tuple[Unit, ...] = ()
    points: tuple[str, ...] = ()  # yozma ishda yoritiladigan bandlar
    model: str = ""

    @property
    def key(self) -> str:
        return f"{self.section}-{self.number}"

    def named(self, letter: str) -> str:
        """Moslashtirishdagi javob natijada harfning o‘zi emas, kartochka nomi bilan ko‘rinadi."""
        title, text = next(((title, text) for one, title, text in self.cards if one == letter), ("", ""))
        shown = title or text
        return f"{letter}   {shown if len(shown) <= 90 else shown[:88] + '…'}" if shown else letter


@dataclass(frozen=True)
class Variant:
    level: str
    number: int
    parts: tuple[Part, ...]

    @property
    def title(self) -> str:
        return f"{self.number}-variant"

    def of(self, section_id: str) -> list[Part]:
        return [part for part in self.parts if part.section == section_id]


@lru_cache(maxsize=None)
def variants(level: str) -> tuple[Variant, ...]:
    folder = config.SEED_DIR / "exam" / level.lower()
    found = []
    for path in sorted(folder.glob("*.md"), key=lambda path: int(path.stem)):
        try:
            found.append(Variant(level, int(path.stem), parse(path.read_text(encoding="utf-8-sig"), level)))
        except ValueError as error:
            log.error("Imtihon varianti o‘qilmadi: %s: %s", path.name, error)
    return tuple(found)


def variant(level: str, number: int) -> Variant:
    return next(one for one in variants(level) if one.number == number)


def parse(text: str, level: str) -> tuple[Part, ...]:
    teile = {f"{section.id} {number}": teil for section in FORMATS[level].sections for number, teil in enumerate(section.teile, 1)}
    blocks: dict[str, list[str]] = {}
    rows: list[str] = []
    for line in (line.strip() for line in text.splitlines()):
        if line.startswith("## "):
            rows = blocks.setdefault(line[3:].strip(), [])
        elif line and not line.startswith("# "):
            rows.append(line)
    if list(blocks) != list(teile):
        raise ValueError(f"bo‘limlar tartibi shunday bo‘lsin: {', '.join(teile)}")
    parts = []
    for name, lines in blocks.items():
        section, number = name.split()
        try:
            parts.append(READERS[teile[name].view](Part(section, int(number)), lines, teile[name]))
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
    return tuple(parts)


def _passages(part: Part, lines: list[str], read: Callable[[str, tuple[dict, ...]], Item]) -> Part:
    """Matn yoki yozuv, keyin uning savollari. Savoldan keyingi yangi matn yoki gap navbatdagi yozuvni boshlaydi."""
    passages: list[Passage] = []
    text: list[str] = []
    speech: list[dict] = []
    units: list[Unit] = []
    count = 0

    def close() -> None:
        if units:
            passages.append(Passage("\n".join(text), tuple(units), tuple(speech)))
            for rows in (text, speech, units):
                rows.clear()

    for line in lines:
        if line.startswith(">> "):
            continue
        if line.startswith("? "):
            count += 1
            item = read(line, tuple(speech))
            units.append(Unit(f"{part.key}-{count}", 1, item.prompt, item=item))
            continue
        close()
        if line.startswith("> "):
            text.append(line[2:])
        else:
            speech.append(read_speech(line))
    if not units:
        raise ValueError("oxirgi matn yoki yozuvdan keyin savol yo‘q")
    close()
    return replace(part, text=_text(lines, ">> "), passages=tuple(passages), units=tuple(unit for passage in passages for unit in passage.units))


def _questions(part: Part, lines: list[str], _teil: Teil) -> Part:
    return _passages(part, lines, lambda line, speech: read_question(line, say=speech))


CARD = re.compile(r"([a-z]) \| (?:(.+?) \| )?(.+)")


def _match(part: Part, lines: list[str], teil: Teil) -> Part:
    cards = tuple((match.group(1), match.group(2) or "", match.group(3)) for match in map(CARD.fullmatch, lines) if match)
    letters = tuple(card[0] for card in cards)
    if len(cards) < 2 or "".join(letters) != "abcdefghijklmnopqrstuvwxyz"[:len(cards)]:
        raise ValueError("kartochkalar “a | sarlavha | matn” ko‘rinishida va a, b, c tartibida bo‘lsin")
    letters += (teil.joker,) if teil.joker else ()

    def read(line: str, speech: tuple[dict, ...]) -> Item:
        body, _, note = line.removeprefix("? ").partition(" # ")
        prompt, _, answer = (piece.strip() for piece in body.rpartition(" = "))
        if not prompt or answer not in letters:
            raise ValueError(f"javob shu harflardan biri bo‘lsin ({', '.join(letters)}): {line}")
        return Item("choice", prompt, (answer,), letters, note=note.strip(), say=speech)

    return replace(_passages(part, [line for line in lines if not CARD.fullmatch(line)], read), cards=cards)


def _form(part: Part, lines: list[str], _teil: Teil) -> Part:
    fields: list[tuple[str, str, Unit | None]] = []
    for line in lines:
        if line.startswith("> "):
            continue
        name, separator, value = line.partition(": ")
        if not separator:
            raise ValueError(f"katak “Nomi: qiymat” ko‘rinishida bo‘lsin: {line}")
        if value.startswith("= "):
            item = Item("fill", name, tuple(answer.strip() for answer in value[2:].split(" | ")))
            fields.append((name, "", Unit(f"{part.key}-{len(fields) + 1}", 1, name, item=item)))
        else:
            fields.append((name, value, None))
    return replace(part, text=_text(lines), fields=tuple(fields), units=tuple(unit for _name, _value, unit in fields if unit))


def read_letter(part: Part, lines: list[str], teil: Teil) -> Part:
    """Yozma ish: vaziyat, bandlar, namuna va ball qo‘yiladigan joylar. Oraliq imtihonda ham shu (core/checkpoint.py)."""
    points = tuple(line[2:] for line in lines if line.startswith("- "))
    model = "\n".join(line[2:] for line in lines if line.startswith("= "))
    if not model:
        raise ValueError("namunaviy matn (“= ” qatorlari) yo‘q")
    scale = teil.criteria or (*((point, 3) for point in points), ("Murojaat va xayrlashuv", 1))
    units = tuple(Unit(f"{part.key}-{number}", most, title) for number, (title, most) in enumerate(scale, 1))
    return replace(part, text=_text(lines), points=points, units=units, model=model)


def _speaking(part: Part, lines: list[str], _teil: Teil) -> Part:
    units = []
    for line in (line for line in lines if not line.startswith("> ")):
        match = re.fullmatch(r"(\w+) (\d+) \| (.+?) = (.+)", line)
        if not match or match.group(1) not in SPEAKING:
            raise ValueError(f"gapirish topshirig‘i “ask 2 | kartochka = namuna” ko‘rinishida bo‘lsin: {line}")
        task = SpeakTask(match.group(1), match.group(3), match.group(4))
        units.append(Unit(f"{part.key}-{len(units) + 1}", int(match.group(2)), task.title, task=task))
    return replace(part, text=_text(lines), units=tuple(units))


def _text(lines: list[str], mark: str = "> ") -> str:
    return "\n".join(line.removeprefix(mark) for line in lines if line.startswith(mark))


READERS = {"questions": _questions, "ads": _questions, "match": _match, "form": _form, "letter": read_letter, "speaking": _speaking}


# --- topshirish va ballash ---------------------------------------------------------------
FULL = "full"
HISTORY = 1000  # eng yaxshi natijalar shuncha oxirgi topshirish ichidan olinadi
GRADES = "ABCDE"
SHARES = {"full": 1.0, "half": 0.5, "none": 0.0, "A": 1.0, "B": 0.75, "C": 0.5, "D": 0.25, "E": 0.0}  # AI bahosi -> ballning qancha qismi


@dataclass(frozen=True)
class Mark:
    points: float
    comment: str = ""
    better: str = ""


class Attempt:
    """Bitta topshirish: javoblar va qo‘yilgan ballar. section bo‘sh bo‘lsa, to‘liq imtihon."""

    def __init__(self, chosen: Variant, section: str = "") -> None:
        self.variant, self.mode = chosen, section or FULL
        self.format = FORMATS[chosen.level]
        self.sections = [one for one in self.format.sections if section in ("", one.id)]
        self.seed = random.randrange(10 ** 6)  # variantlar o‘rni har topshirishda boshqacha
        self.answers: dict[str, str] = {}  # kalit: Unit.key, xatda esa Part.key
        self.marks: dict[str, Mark] = {}

    @property
    def parts(self) -> list[Part]:
        return [part for section in self.sections for part in self.variant.of(section.id)]

    def answered(self, part: Part) -> int:
        """Shu Teil da nechta topshiriqqa javob berilgan."""
        return sum(bool(self.answers.get(key, "").strip()) for key in self.keys(part))

    def keys(self, part: Part) -> list[str]:
        """Javob yoziladigan joylar: xat bitta matn, qolganida har topshiriqniki alohida."""
        return [part.key] if self.is_letter(part) else [unit.key for unit in part.units]

    @staticmethod
    def is_letter(part: Part) -> bool:
        return bool(part.model)

    def check(self) -> None:
        """Aniq javobli savollarni tekshiradi. Javobsiz ochiq topshiriqqa va juda qisqa matnga darhol 0 ball qo‘yiladi."""
        for part in self.parts:
            for unit in part.units:
                given = self.answers.get(part.key if self.is_letter(part) else unit.key, "").strip()
                if unit.item:
                    self.marks[unit.key] = Mark(unit.most if exercises.check(unit.item, given).ok else 0, unit.item.note)
                elif not given:
                    self.marks[unit.key] = Mark(0, "Javob berilmadi.")
                elif self.is_letter(part) and len(given.split()) < self.teil(part).least:
                    self.marks[unit.key] = Mark(0, f"Matn juda qisqa: {self.teil(part).least} so‘zdan kam yozilsa, imtihonda 0 ball qo‘yiladi.")

    def waiting(self) -> dict[str, list[Unit]]:
        """AI yoki o‘quvchi baholashi kerak bo‘lgan joylar: {guruh: [...]}. Har yozma ish alohida guruh, gapirish bitta guruh."""
        found: dict[str, list[Unit]] = {}
        for part in self.parts:
            for unit in part.units:
                if unit.key not in self.marks:
                    found.setdefault(part.key if self.is_letter(part) else part.section, []).append(unit)
        return found

    def letter(self, group: str) -> Part | None:
        return next((part for part in self.parts if part.key == group and self.is_letter(part)), None)

    def teil(self, part: Part) -> Teil:
        return self.format.section(part.section).teile[part.number - 1]

    def group_name(self, group: str) -> str:
        letter = self.letter(group)
        return f"{self.format.section(letter.section).title}, Teil {letter.number}" if letter else self.format.section(group).title

    def share(self, letter: Part | None, result: str) -> float:
        """AI bahosi (A dan E gacha yoki full, half, none) ballning qancha qismini beradi."""
        return self.teil(letter).scale[GRADES.index(result)] if letter and result in GRADES else SHARES[result]

    def mark(self, unit: Unit, share: float, comment: str = "", better: str = "") -> None:
        self.marks[unit.key] = Mark(unit.most * share, comment, better)

    def points(self, section_id: str) -> tuple[float, float]:
        """(to‘plangan, eng ko‘p) xom ball"""
        units = [unit for part in self.variant.of(section_id) for unit in part.units]
        return sum(self.marks[unit.key].points for unit in units if unit.key in self.marks), sum(unit.most for unit in units)

    def certificate(self, section_ids: list[str] | tuple[str, ...]) -> tuple[float, int]:
        """(ball, eng ko‘p ball) sertifikatdagi hisobda: A1 va A2 da har bo‘lim 25 ball, modulli imtihonlarda 100."""
        shares = [points / most for points, most in map(self.points, section_ids)]
        return round(sum(shares) * self.format.most, 1), self.format.most * len(shares)

    def _percent(self, section_ids: list[str] | tuple[str, ...]) -> int:
        """Bo‘limlarning o‘rtacha natijasi: Goethe imtihonida har bo‘lim teng vaznga ega."""
        shares = [points / most for points, most in map(self.points, section_ids)]
        return percent(sum(shares), len(shares))

    def score(self) -> int:
        """100 ballik natija. Bitta bo‘lim topshirilganda uning foizi."""
        return self._percent([section.id for section in self.sections])

    @property
    def passed(self) -> bool:
        if self.mode != FULL:
            return self.score() >= self.format.pass_score
        return all(self._percent(group) >= self.format.pass_score for group in self.format.groups)

    def weakest(self) -> Section:
        return min(self.sections, key=lambda section: self.points(section.id)[0] / self.points(section.id)[1])

    def payload(self) -> dict:
        return {"variant": self.variant.number, "mode": self.mode, "answers": self.answers,
                "sections": {section.id: list(self.points(section.id)) for section in self.sections}}


def percent(points: float, most: float) -> int:
    return int(100 * points / most + 0.5)


def passed(best: dict[tuple[int, str], int], level: str) -> int:
    """Nechta variantning to‘liq imtihonidan o‘tilgan."""
    return sum(best.get((one.number, FULL), 0) >= FORMATS[level].pass_score for one in variants(level))


def level_for(level: str) -> str:
    """Shu darajaning imtihoni hali tayyor bo‘lmasa, undan oldingi eng yaqin daraja."""
    return next(name for name in reversed(content.levels_up_to(level)) if name in FORMATS and variants(name))


def best_scores(rows: list[dict], level: str) -> dict[tuple[int, str], int]:
    """Bazadagi natijalardan: {(variant raqami, bo‘lim yoki “full”): eng yaxshi foiz}. To‘liq imtihon har bo‘limga ham hisoblanadi."""
    best: dict[tuple[int, str], int] = {}
    for row in (row for row in rows if row["level"] == level):
        data = row["payload"]
        results = {section: percent(points, most) for section, (points, most) in data["sections"].items()}
        if data["mode"] == FULL:
            results[FULL] = row["score"]
        for name, score in results.items():
            best[(data["variant"], name)] = max(score, best.get((data["variant"], name), 0))
    return best


def suggestion(level: str, best: dict[tuple[int, str], int]) -> tuple[Variant, str]:
    """Navbatdagi mashq: avval bo‘limlar birma-bir, hammasi o‘tilgach shu variantning o‘zi to‘liq."""
    least = FORMATS[level].pass_score
    for one in variants(level):
        for section in [*(section.id for section in FORMATS[level].sections), FULL]:
            if best.get((one.number, section), 0) < least:
                return one, section
    return variants(level)[-1], FULL
