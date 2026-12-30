"""Kutubxona: tayyor kitoblar, o‘z kitoblari, so‘zning ma’nosi va gap tarjimasi. Mantiq core/library.py, shelf.py va glossary.py da."""
from __future__ import annotations

import base64
import csv
from pathlib import Path

from core import config, content, ebooks, german, glossary, library, longtext, shelf, srs, tts_stt
from core.library import Book, Chapter
from mobile import pdf_text
from mobile.state import State, api, level
from mobile.translate_pages import text_of

EXAMPLE_LIMIT = 140  # bundan uzun gap kartochkaga misol qilib yozilmaydi


# --- ro‘yxat ------------------------------------------------------------------------------
@api
def library_home(chosen: str = "") -> dict:
    chosen = chosen or level()
    read, following = library.scores(State.db), library.suggestion(State.db)
    return {
        "levels": list(content.LEVELS), "level": chosen, "kinds": ebooks.FILE_KINDS,
        "books": [_ready(one, read.get(one.id, {}), bool(following) and following[0] is one) for one in library.books(chosen)],
        "own": [{**row, "pdf": shelf.is_pdf(row), "unit": shelf.unit(row), "share": shelf.share(row) if row["opened_at"] else 0} for row in shelf.books(State.db)],
        "free": _free_sources(),
    }


def _ready(book: Book, read: dict[int, int], current: bool) -> dict:
    chapter = library.next_chapter(book, read)
    return {
        "id": book.id, "title": book.title, "title_uz": book.title_uz, "about": book.about, "icon": book.icon, "chapters": len(book.chapters), "size": book.size,
        "read": len(read), "score": round(sum(read.values()) / len(read)) if read else 0, "next": chapter.number if chapter else 0, "current": current,
        "lesson": 0 if library.is_ready(book, State.db) else book.lesson,
    }


def _free_sources() -> list[dict]:
    with (config.SEED_DIR / "library" / "manbalar.tsv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


@api
def library_warm() -> None:
    """Lug‘at jadvallari oldindan tuziladi, shunda birinchi bosilgan so‘z ham darhol topiladi."""
    glossary.warm_up()


# --- o‘qish ---------------------------------------------------------------------------------
def _row(file: str) -> dict:
    row = State.db.book(file)
    if row is None or not shelf.path(file).is_file():
        raise ValueError("Kitob topilmadi. Uni qayta qo‘shing.")
    return row


def open_book(book: str = "", own: str = "") -> Book:
    found = shelf.load(_row(own), level()) if own else library.book(book)
    if found is None:
        raise ValueError("Kitob topilmadi.")
    return found


@api
def book_open(book: str = "", own: str = "", chapter: int = 0) -> dict:
    """chapter ko‘rsatilmasa, o‘z kitobi to‘xtagan joyidan, tayyor kitob boshidan ochiladi."""
    shown = {"size": int(State.db.setting("reader_size")), "speed": State.db.setting("reader_speed"), "ai": State.client.has_any_key()}
    row = _row(own) if own else None
    if row and shelf.is_pdf(row):
        return {**shown, "title": row["title"], "note": row["author"], "pdf": True, "total": pdf_text.pages(shelf.path(own)), "chapter": chapter or row["chapter"]}
    found = open_book(book, own)
    return {
        **shown, "title": found.title, "note": (found.author or "Mening kitobim") if own else f"{found.level}, {found.title_uz}", "pdf": False,
        "total": len(found.chapters), "titles": [one.title for one in found.chapters],
        "chapter": min(chapter or (row["chapter"] if row else 1), len(found.chapters)), "place": row["place"] if row and not chapter else 0,
    }


@api
def book_chapter(chapter: int, book: str = "", own: str = "") -> dict:
    """Bob matni: xatboshilar, har biri gaplarga bo‘lingan. PDF da bob — bitta sahifa."""
    if own and shelf.is_pdf(_row(own)):
        return {"title": "", "paragraphs": _sentences(pdf_text.paragraphs(shelf.path(own), chapter)), "questions": 0, "size": 0}
    one = open_book(book, own).chapter(chapter)
    return {"title": one.title, "paragraphs": _sentences(one.paragraphs), "questions": len(one.questions), "size": one.size}


def _sentences(paragraphs: tuple[str, ...] | list[str]) -> list[list[str]]:
    return [[text[start:end] for start, end in german.spans(text)] for text in paragraphs]


@api
def book_place(own: str, chapter: int, place: float, total: int) -> None:
    State.db.save_place(own, chapter, place, total)


@api
def book_finish(own: str, chapter: int) -> None:
    """Savolsiz bob yoki PDF sahifasi o‘qildi: kunlik vazifaga hisoblanadi."""
    row = _row(own)
    book = Book(shelf.ID + own, level(), row["title"], "", 0, row["author"], "", "", (), ())
    library.finish_chapter(State.db, book, Chapter(chapter, "", ()), 100, shelf.unit(row))


# --- so‘z va gap ------------------------------------------------------------------------------
def _meaning(word: dict, note: str = "", parts: tuple[dict, ...] = (), is_word: bool = True) -> dict:
    shapes = f"die {word['plural']}" if word["pos"] == "n" and word["plural"] not in ("", srs.NO_PLURAL) else word["forms"] if word["pos"] == "v" else ""
    return {"word": word, "head": srs.headword(word), "article": word["article"], "uz": word["uz"], "shapes": shapes, "note": note, "is_word": is_word,
            "parts": [{"head": srs.headword(one), "uz": one["uz"]} for one in parts], "is_card": is_word and State.db.is_card(word), "spoken": bool(word.get("pos"))}


@api
def word_look(sentence: str, start: int, book: str = "") -> list[dict]:
    """Bosilgan so‘zning ilova lug‘atidagi ma’nolari, eng mosi birinchi. Internet kerak emas."""
    ready = library.book(book) if book else None
    return [_meaning(one.word, one.note, one.parts, one.is_word) for one in glossary.find(sentence, start, ready.words if ready else None)]


@api
def text_look(text: str, start: int, translation: str = "", longtext_id: str = "") -> dict:
    """To‘ldiriladigan matn yoki tarjima matnidagi bosilgan so‘z: {"sentence": u turgan gap, "meanings"}. translation: tarjima matnining, longtext_id: Lesen yoki
    Hören matnining belgisi, ularning o‘z lug‘ati bor."""
    first, last = next((left, right) for left, right in german.spans(text) if left <= start < right)
    own = text_of(translation).words if translation else longtext.find(longtext_id).words if longtext_id else None
    return {"sentence": text[first:last], "meanings": [_meaning(one.word, one.note, one.parts, one.is_word)
                                                       for one in glossary.find(text[first:last], start - first, own)]}


@api
def word_explain(raw: str, sentence: str) -> dict:
    """AI so‘zni shu gapga qarab tushuntiradi."""
    found = State.engine.explain_word(raw, sentence, level())
    note = found.pop("note")
    return _meaning({"level": level(), **found}, note)


@api
def words_collect(rows: list[dict]) -> None:
    """rows: [{"word", "sentence"}]. So‘zlar bugungi kartochkalarga tushadi."""
    for row in rows:
        sentence = row["sentence"]
        State.db.collect_word(row["word"], row["word"].get("level") or level(), sentence if len(sentence) <= EXAMPLE_LIMIT else "")


@api
def sentence_translate(sentence: str) -> dict:
    return State.engine.translate(sentence, level())


@api
def say_ahead(texts: list[str], speed: float = 1.0) -> None:
    """Keyingi gaplarning ovozi oldindan yuklanadi, shunda orada kutish bo‘lmaydi."""
    tts_stt.prefetch([tts_stt.german_phrase(text, speed) for text in texts])


# --- o‘z kitoblari ------------------------------------------------------------------------------
@api
def book_upload(name: str, data: str, first: bool, last: bool) -> dict | None:
    """Fayl telefondan bo‘laklab keladi (base64). Oxirgi bo‘lakdan keyin javonga qo‘yiladi."""
    folder = config.DATA_DIR / "yuklanmoqda"
    folder.mkdir(parents=True, exist_ok=True)
    draft = folder / (Path(name.replace("\\", "/")).name or "kitob")
    if first:
        for old in folder.iterdir():
            old.unlink()
    with draft.open("wb" if first else "ab") as file:
        file.write(base64.b64decode(data))
    if not last:
        return None
    try:
        if draft.suffix.lower() not in shelf.SUFFIXES:
            draft = draft.rename(draft.with_name(draft.name + _suffix(draft)))
        return shelf.add(State.db, draft)
    finally:
        draft.unlink(missing_ok=True)


def _suffix(file: Path) -> str:
    """Ayrim ilovalar faylni kengaytmasiz beradi: turi ichidan bilinadi."""
    with file.open("rb") as source:
        head = source.read(1024)
    kinds = ((b"%PDF", ".pdf"), (b"epub+zip", ".epub"), (b"<FictionBook", ".fb2"))
    return next((suffix for mark, suffix in kinds if mark in head), "")


@api
def book_remove(own: str) -> None:
    shelf.remove(State.db, own)
