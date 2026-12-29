"""Foydalanuvchining o‘z kitobi: EPUB, FB2, TXT va HTML fayldan boblar.

PDF bu yerda emas: uning sahifalari rasm bo‘lib ko‘rinadi (ui/pdf_view.py). Yangi tur qo‘shish: o‘qiydigan funksiya yozing va READERS ga
bitta qator qo‘shing. Fayl begona bo‘lgani uchun hajmi cheklanadi va ichidagi hech narsa ishga tushirilmaydi.
"""
from __future__ import annotations

import io
import posixpath
import re
import xml.etree.ElementTree as ElementTree
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable
from urllib.parse import unquote

from core.library import BookError, Chapter

MAX_FILE = 60 * 1024 * 1024
MAX_PART = 25 * 1024 * 1024  # arxiv ichidagi bitta fayl ochilganda
CHAPTER_WORDS = 2500  # bundan uzun bob bo‘laklarga bo‘linadi: sahifa tez ochiladi va o‘qigan joy aniq saqlanadi
SCRAP_WORDS = 12  # muqova va titul varag‘i alohida bob bo‘lmaydi

BLOCKS = frozenset("p div li blockquote h1 h2 h3 h4 h5 h6 td th dt dd pre section article figcaption br tr".split())
HEADINGS = frozenset(("h1", "h2", "h3"))
HIDDEN = frozenset(("script", "style", "head", "nav", "svg", "math"))
CHAPTER_LINE = re.compile(r"(?:(?:erstes|zweites|drittes|viertes|fünftes|sechstes|siebtes|achtes|neuntes|zehntes)\s+)?(?:kapitel|teil|abschnitt)\b.{0,60}"
                          r"|\d{1,3}\.?(?:\s+\S.{0,50})?|[IVXL]{1,7}\.?(?:\s+\S.{0,50})?|(?:vorwort|einleitung|prolog|epilog|nachwort)", re.IGNORECASE)
TITLE_LINE = re.compile(r"[A-ZÄÖÜ„].{0,58}[^\W\d_]")  # bosh harf bilan boshlanadi, tinish belgisi bilan tugamaydi
SHORT_CHAPTER = 60  # belgisiz sarlavhalar orasida o‘rtacha shuncha so‘z bo‘lsa, ular rostdan sarlavha
GUTENBERG = re.compile(r"\*\*\* ?(START|END) OF (?:THE|THIS) PROJECT GUTENBERG.*?\*\*\*", re.IGNORECASE | re.DOTALL)


@dataclass(frozen=True)
class Ebook:
    title: str
    author: str
    chapters: tuple[Chapter, ...]


@dataclass
class Draft:
    """Yig‘ilayotgan bob."""
    title: str = ""
    paragraphs: list[str] = field(default_factory=list)

    @property
    def words(self) -> int:
        return sum(len(text.split()) for text in self.paragraphs)


def load(path: Path) -> Ebook:
    """Kitobni o‘qiydi. Ochib bo‘lmasa, sababi yozilgan BookError chiqadi."""
    if path.stat().st_size > MAX_FILE:
        raise BookError(f"Fayl juda katta. Eng ko‘pi {MAX_FILE // 1024 // 1024} MB.")
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        raise BookError(f"Bu turdagi fayl ochilmaydi. {FILE_KINDS} fayl tanlang.")
    try:
        title, author, drafts = reader(path.read_bytes())
    except BookError:
        raise
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError, OSError, RuntimeError) as error:
        raise BookError("Fayl buzilgan yoki himoyalangan, ichini o‘qib bo‘lmadi.") from error
    chapters = _chapters(drafts)
    if not chapters:
        raise BookError("Faylda matn topilmadi. U rasmlardan iborat bo‘lishi mumkin.")
    return Ebook(" ".join(title.split()) or path.stem.replace("_", " "), " ".join(author.split()), chapters)


def _chapters(drafts: list[Draft]) -> tuple[Chapter, ...]:
    """Bo‘sh va mayda bo‘laklar keyingisiga qo‘shiladi, juda uzunlari bo‘linadi."""
    whole: list[Draft] = []
    scraps: list[str] = []
    for draft in drafts:
        if draft.words <= SCRAP_WORDS:
            scraps += [*([draft.title] if draft.title and draft.paragraphs else []), *draft.paragraphs]
        else:
            whole.append(Draft(draft.title, scraps + draft.paragraphs))
            scraps = []
    if scraps:
        whole = [*whole[:-1], Draft(whole[-1].title, whole[-1].paragraphs + scraps)] if whole else [Draft("", scraps)]
    found: list[Chapter] = []
    for draft in whole:
        pieces = _split(draft.paragraphs)
        for number, piece in enumerate(pieces, 1):
            title = draft.title or f"{len(found) + 1}-qism"
            found.append(Chapter(len(found) + 1, f"{title} ({number}/{len(pieces)})" if draft.title and len(pieces) > 1 else title, tuple(piece)))
    return tuple(found)


def _split(paragraphs: list[str]) -> list[list[str]]:
    """Teng bo‘laklar, chegarasi xatboshida."""
    total = sum(len(text.split()) for text in paragraphs)
    size = total / max(1, round(total / CHAPTER_WORDS))
    pieces, used = [[]], 0
    for text in paragraphs:
        if used >= size * len(pieces) and pieces[-1]:
            pieces.append([])
        pieces[-1].append(text)
        used += len(text.split())
    return pieces


# --- HTML -------------------------------------------------------------------------------
class _Page(HTMLParser):
    """Sahifadagi matn: sarlavha yangi bob boshlaydi, qolgan bloklar xatboshi bo‘ladi."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.drafts, self.title = [Draft()], ""
        self._text: list[str] = []
        self._hidden = self._heading = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HIDDEN:
            self._hidden += 1
        self._in_title = self._in_title or tag == "title"
        if tag in BLOCKS:
            self._flush()
        if tag in HEADINGS:
            self._heading += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in BLOCKS:
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        if tag in HIDDEN:
            self._hidden = max(0, self._hidden - 1)
        if tag == "title":
            self._in_title = False
        if tag in BLOCKS:
            self._flush()
        if tag in HEADINGS:
            self._heading = max(0, self._heading - 1)

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        elif not self._hidden:
            self._text.append(data)

    def close(self) -> None:
        super().close()
        self._flush()

    def _flush(self) -> None:
        text = " ".join("".join(self._text).replace("\u00ad", "").split())
        self._text = []
        if not text:
            return
        last = self.drafts[-1]
        if not self._heading:
            last.paragraphs.append(text)
        elif last.paragraphs:
            self.drafts.append(Draft(text))
        else:
            last.title = f"{last.title}. {text}" if last.title else text


def _page(text: str) -> _Page:
    page = _Page()
    page.feed(text)
    page.close()
    return page


def _read_html(data: bytes) -> tuple[str, str, list[Draft]]:
    page = _page(decode(data))
    return page.title, "", page.drafts


# --- EPUB ------------------------------------------------------------------------------------
def _read_epub(data: bytes) -> tuple[str, str, list[Draft]]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = next(node.get("full-path", "") for node in ElementTree.fromstring(_part(archive, "META-INF/container.xml")).iter() if _name(node) == "rootfile")
        package, folder = ElementTree.fromstring(_part(archive, root)), posixpath.dirname(root)
        title = next((node.text or "" for node in package.iter() if _name(node) == "title"), "")
        author = next((node.text or "" for node in package.iter() if _name(node) == "creator"), "")
        files = {node.get("id"): node for node in package.iter() if _name(node) == "item"}
        spine = [files[node.get("idref")] for node in package.iter() if _name(node) == "itemref" and node.get("idref") in files]
        paths = [_join(folder, item.get("href", "")) for item in spine
                 if "html" in item.get("media-type", "") and "nav" not in item.get("properties", "").split()]
        if _locked(archive).intersection(paths):
            raise BookError("Bu kitob do‘kon himoyasi (DRM) bilan yopilgan. Uni faqat do‘konning o‘z ilovasi ocha oladi.")
        names = _contents(archive, files, folder)
        drafts: list[Draft] = []
        for path in paths:
            pages = _page(decode(_part(archive, path))).drafts
            if not pages[0].title and names.get(path):
                pages[0].title = names[path]
            elif drafts and not pages[0].title and pages[0].paragraphs:  # bob bir nechta faylga bo‘lingan
                drafts[-1].paragraphs += pages.pop(0).paragraphs
            drafts += pages
    return title, author, drafts


def _locked(archive: zipfile.ZipFile) -> set[str]:
    """Shifrlangan fayllar. Himoyalangan kitobda boblar ham shifrlanadi, oddiy kitobda esa ko‘pi bilan shriftlar."""
    name = "META-INF/encryption.xml"
    if name not in archive.namelist():
        return set()
    return {_join("", node.get("URI", "")) for node in ElementTree.fromstring(_part(archive, name)).iter() if _name(node) == "CipherReference"}


def _contents(archive: zipfile.ZipFile, files: dict[str, ElementTree.Element], folder: str) -> dict[str, str]:
    """Mundarija: {fayl: sarlavha}. EPUB 3 da nav, EPUB 2 da ncx fayli."""
    names: dict[str, str] = {}
    for item in files.values():
        path = _join(folder, item.get("href", ""))
        if path not in archive.namelist():
            continue
        if "nav" in item.get("properties", "").split():
            links = re.findall(r"<a\b[^>]*?href=[\"']([^\"'#]+)[^>]*>(.*?)</a>", decode(_part(archive, path)), re.DOTALL)
            pairs = [(href, " ".join(text for draft in _page(label).drafts for text in draft.paragraphs)) for href, label in links]
        elif "ncx" in item.get("media-type", ""):
            points = [node for node in ElementTree.fromstring(_part(archive, path)).iter() if _name(node) == "navPoint"]
            pairs = [(next((node.get("src", "") for node in point.iter() if _name(node) == "content"), ""),
                      next((node.text or "" for node in point.iter() if _name(node) == "text"), "")) for point in points]
        else:
            continue
        for href, text in pairs:
            names.setdefault(_join(posixpath.dirname(path), href), " ".join(text.split()))
    return names


def _part(archive: zipfile.ZipFile, name: str) -> bytes:
    if archive.getinfo(name).file_size > MAX_PART:
        raise BookError("Arxiv ichidagi fayl juda katta.")
    return archive.read(name)


def _join(folder: str, href: str) -> str:
    return posixpath.normpath(posixpath.join(folder, unquote(href.partition("#")[0])))


def _name(node: ElementTree.Element) -> str:
    return node.tag.rpartition("}")[2] if isinstance(node.tag, str) else ""


# --- FB2 -----------------------------------------------------------------------------------------
def _read_fb2(data: bytes) -> tuple[str, str, list[Draft]]:
    root = ElementTree.fromstring(data)
    about = next((node for node in root.iter() if _name(node) == "title-info"), root)
    title = next((_text(node) for node in about.iter() if _name(node) == "book-title"), "")
    writer = next((node for node in about.iter() if _name(node) == "author"), None)
    author = " ".join(_text(node) for node in writer if _name(node) in ("first-name", "middle-name", "last-name")) if writer is not None else ""
    drafts: list[Draft] = []
    for body in (node for node in root if _name(node) == "body" and node.get("name") != "notes"):
        _fb2_section(body, drafts)
    return title, author, drafts


def _fb2_section(section: ElementTree.Element, drafts: list[Draft]) -> None:
    draft = Draft()
    drafts.append(draft)
    for node in section:
        name = _name(node)
        if name == "title":
            draft.title = ". ".join(filter(None, (_text(line) for line in node)))
        elif name == "section":
            _fb2_section(node, drafts)
        elif name in ("p", "subtitle"):
            draft.paragraphs += filter(None, [_text(node)])
        elif name in ("epigraph", "cite", "poem"):
            draft.paragraphs += filter(None, (_text(line) for line in node.iter() if _name(line) in ("p", "v", "text-author")))


def _text(node: ElementTree.Element) -> str:
    return " ".join("".join(node.itertext()).split())


def _read_zip(data: bytes) -> tuple[str, str, list[Draft]]:
    """Ko‘pincha FB2 kitob .fb2.zip bo‘lib tarqatiladi."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        name = next((name for name in archive.namelist() if Path(name).suffix.lower() in (".fb2", ".txt")), None)
        if name is None:
            raise BookError(f"Arxiv ichida kitob topilmadi. {FILE_KINDS} fayl tanlang.")
        return READERS[Path(name).suffix.lower()](_part(archive, name))


# --- TXT --------------------------------------------------------------------------------------------
def _read_txt(data: bytes) -> tuple[str, str, list[Draft]]:
    text = decode(data).replace("\r\n", "\n").replace("\r", "\n")
    title = author = ""
    marks = {match.group(1).upper(): match for match in GUTENBERG.finditer(text)}
    if "START" in marks:
        head = text[:marks["START"].start()]
        title, author = (next(iter(re.findall(rf"^{name}: (.+)$", head, re.MULTILINE)), "") for name in ("Title", "Author"))
        text = text[marks["START"].end():marks["END"].start() if "END" in marks else None]
    blocks = re.split(r"\n[ \t]*\n\s*", text) if re.search(r"\n[ \t]*\n", text) else text.split("\n")
    blocks = [block for block in (" ".join(block.split()) for block in blocks) if block]
    short = {block for block in blocks if TITLE_LINE.fullmatch(block) and len(block.split()) <= 8}
    if len(short) * SHORT_CHAPTER > sum(len(block.split()) for block in blocks):
        short = set()  # bunday qatorlar juda ko‘p: she’r yoki ro‘yxat, sarlavha emas
    drafts = [Draft()]
    for block in blocks:
        if block in short or CHAPTER_LINE.fullmatch(block) and not block.endswith((",", ";")):
            if drafts[-1].paragraphs or not drafts[-1].title:
                drafts.append(Draft(block))
            else:
                drafts[-1].title += f". {block}"
        else:
            drafts[-1].paragraphs.append(block)
    return title, author, drafts


def decode(data: bytes) -> str:
    """UTF-8 bo‘lmasa, eski Windows kodirovkasi (cp1252)."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    declared = re.search(rb"(?:charset|encoding)=[\"']?([\w-]+)", data[:1500])
    for encoding in filter(None, ("utf-8-sig", declared.group(1).decode("ascii") if declared else "")):
        try:
            return data.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("cp1252", errors="replace")


READERS: dict[str, Callable[[bytes], tuple[str, str, list[Draft]]]] = {
    ".epub": _read_epub, ".fb2": _read_fb2, ".zip": _read_zip, ".txt": _read_txt, ".html": _read_html, ".htm": _read_html, ".xhtml": _read_html,
}
FILE_KINDS = "PDF, EPUB, FB2 yoki TXT"
