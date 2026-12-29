"""Foydalanuvchining o‘z kitoblari: fayllarni o‘qish, javon, to‘xtagan joy va kitobdan olingan so‘zlar."""
import io
import zipfile

import pytest

from core import config, ebooks, library, plan, shelf, upgrade
from core.database import Database
from core.library import BookError

TEXT = "Es war einmal ein Mann, der wohnte in einem kleinen Haus am Rand der Stadt und hatte einen Hund. "
CONTAINER = '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/book.opf"/></rootfiles></container>'
OPF = """<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/"><metadata><dc:title>Der Hund</dc:title>
<dc:creator>Anna Klein</dc:creator></metadata><manifest><item id="toc" href="toc.ncx" media-type="application/x-dtbncx+xml"/>
<item id="cover" href="cover.xhtml" media-type="application/xhtml+xml"/><item id="a" href="text/a%201.xhtml" media-type="application/xhtml+xml"/>
<item id="b" href="text/b.xhtml" media-type="application/xhtml+xml"/><item id="c" href="text/c.xhtml" media-type="application/xhtml+xml"/>
<item id="img" href="cover.jpg" media-type="image/jpeg"/></manifest>
<spine toc="toc"><itemref idref="cover"/><itemref idref="a"/><itemref idref="b"/><itemref idref="c"/></spine></package>"""
NCX = """<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/"><navMap><navPoint><navLabel><text>Erstes  Kapitel</text></navLabel>
<content src="text/a%201.xhtml#start"/></navPoint></navMap></ncx>"""


def epub(**changes):
    files = {"META-INF/container.xml": CONTAINER, "OEBPS/book.opf": OPF, "OEBPS/toc.ncx": NCX,
             "OEBPS/cover.xhtml": "<html><head><title>Cover</title><style>p{}</style></head><body><img src='cover.jpg'/></body></html>",
             "OEBPS/text/a 1.xhtml": f"<html><body><p>{TEXT}</p><p>Der Hund hieß Bello&nbsp;&ndash; ein guter Name.<br/>Er bell\u00adte.</p></body></html>",
             "OEBPS/text/b.xhtml": f"<html><body><p>Noch ein Satz aus demselben Kapitel. {TEXT}</p></body></html>",
             "OEBPS/text/c.xhtml": f"<html><body><h2>Der <i>zweite</i> Tag</h2><p>{TEXT}</p><script>alert(1)</script></body></html>", **changes}
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name, text in files.items():
            if text:
                archive.writestr(name, text)
    return data.getvalue()


@pytest.fixture
def file(tmp_path):
    def write(name, data):
        path = tmp_path / name
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        return path
    return write


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    return tmp_path / "data"


# --- fayllar ------------------------------------------------------------------------------
def test_epub_chapters_titles_and_text(file):
    book = ebooks.load(file("hund.epub", epub()))
    assert (book.title, book.author) == ("Der Hund", "Anna Klein")
    assert [chapter.title for chapter in book.chapters] == ["Erstes Kapitel", "Der zweite Tag"]
    first = book.chapters[0].paragraphs
    assert first[1] == "Der Hund hieß Bello – ein guter Name." and first[2] == "Er bellte."
    assert first[-1].startswith("Noch ein Satz")  # bitta bob ikki faylga bo‘lingan
    assert "alert" not in " ".join(book.chapters[1].paragraphs)


def test_locked_epub_is_explained_and_locked_fonts_do_not_matter(file):
    def lock(*names):
        parts = "".join(f'<EncryptedData xmlns="http://www.w3.org/2001/04/xmlenc#"><CipherData><CipherReference URI="{name}"/></CipherData></EncryptedData>'
                        for name in names)
        return {"META-INF/encryption.xml": f'<encryption xmlns="urn:oasis:names:tc:opendocument:xmlns:container">{parts}</encryption>'}

    assert len(ebooks.load(file("shrift.epub", epub(**lock("OEBPS/fonts/a.otf")))).chapters) == 2
    with pytest.raises(BookError, match="DRM"):
        ebooks.load(file("dokon.epub", epub(**lock("OEBPS/toc.ncx", "OEBPS/text/a%201.xhtml"), **{"OEBPS/toc.ncx": "\x01\x02"})))


def test_fb2_plain_and_zipped(file):
    text = f"""<?xml version="1.0" encoding="windows-1251"?><FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0"><description><title-info>
        <author><first-name>Anna</first-name><last-name>Klein</last-name></author><book-title>Der Hund</book-title></title-info></description>
        <body><section><title><p>Teil eins</p></title><section><title><p>Am Morgen</p></title><p>{TEXT}</p></section>
        <section><title><p>Am Abend</p></title><p>{TEXT}</p></section></section></body>
        <body name="notes"><section><p>{TEXT}</p></section></body></FictionBook>""".encode("cp1251")
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as archive:
        archive.writestr("hund.fb2", text)
    for book in (ebooks.load(file("hund.fb2", text)), ebooks.load(file("hund.fb2.zip", zipped.getvalue()))):
        assert (book.title, book.author) == ("Der Hund", "Anna Klein")
        assert [chapter.title for chapter in book.chapters] == ["Am Morgen", "Am Abend"]


def test_plain_text_finds_chapters_and_joins_broken_lines(file):
    long, wrapped = TEXT * 5, TEXT.replace("kleinen Haus", "kleinen\r\nHaus")
    book = ebooks.load(file("mein_buch.txt", f"Erstes Kapitel\r\n\r\n{wrapped}\r\n\r\n{long}\r\n\r\nKapitel 2\r\n\r\nDer Regen\r\n\r\n{long}"))
    assert book.title == "mein buch" and [chapter.title for chapter in book.chapters] == ["Erstes Kapitel", "Kapitel 2. Der Regen"]
    assert "kleinen Haus" in book.chapters[0].paragraphs[0] and len(book.chapters[0].paragraphs) == 2


def test_gutenberg_text_loses_its_english_frame(file):
    text = f"Title: Der Hund\nAuthor: Anna Klein\n\n*** START OF THE PROJECT GUTENBERG EBOOK DER HUND ***\n\n{TEXT}\n\n*** END OF THE PROJECT GUTENBERG EBOOK ***\nLicense"
    book = ebooks.load(file("pg1.txt", text))
    assert (book.title, book.author) == ("Der Hund", "Anna Klein") and len(book.chapters) == 1 and "License" not in str(book.chapters)


@pytest.mark.parametrize("data", ["Grüße aus Köln".encode("utf-8"), "Grüße aus Köln".encode("cp1252"), "Grüße aus Köln".encode("utf-16")])
def test_text_encodings(data):
    assert ebooks.decode(data) == "Grüße aus Köln"


def test_long_chapter_is_split_and_nothing_is_lost(file):
    paragraphs = [f"{number}. {TEXT}".strip() for number in range(400)]
    book = ebooks.load(file("lang.txt", "\n\n".join(paragraphs)))
    sizes = [chapter.size for chapter in book.chapters]
    assert len(sizes) == 3 and max(sizes) < ebooks.CHAPTER_WORDS * 1.3
    assert [text for chapter in book.chapters for text in chapter.paragraphs] == paragraphs


@pytest.mark.parametrize("name, data, message", [
    ("a.docx", b"PK", "turdagi fayl"), ("a.epub", b"rar!", "buzilgan"), ("a.epub", epub(**{"META-INF/container.xml": ""}), "buzilgan"),
    ("a.txt", b"  \n ", "matn topilmadi"), ("a.zip", epub(), "kitob topilmadi"), ("a.fb2", b"<a>", "buzilgan"),
])
def test_bad_files_are_explained(file, name, data, message):
    with pytest.raises(BookError, match=message):
        ebooks.load(file(name, data))


# --- javon ---------------------------------------------------------------------------------------
def test_book_is_copied_opened_and_removed(db, home, file):
    source = file("hund.epub", epub())
    row = shelf.add(db, source)
    assert (row["file"], row["title"], row["author"]) == ("hund.epub", "Der Hund", "Anna Klein") and shelf.path("hund.epub").is_file()
    source.unlink()
    book = shelf.load(row, "A2")
    assert (book.id, book.level, len(book.chapters)) == ("own/hund.epub", "A2", 2) and book.words is not None
    assert shelf.suggestion(db) is None
    db.save_place("hund.epub", 2, 0.5, 2)
    row = shelf.suggestion(db)
    assert row["chapter"] == 2 and shelf.share(row) == 0.75
    shelf.remove(db, "hund.epub")
    assert shelf.books(db) == [] and not shelf.path("hund.epub").exists()


def test_same_file_is_kept_once_and_same_name_twice(db, home, file):
    first = shelf.add(db, file("a.txt", TEXT * 3))
    db.save_place("a.txt", 1, 0.4, 1)
    assert shelf.add(db, file("a.txt", TEXT * 3))["place"] == 0.4
    second = shelf.add(db, file("a.txt", TEXT * 4))
    assert (first["file"], second["file"]) == ("a.txt", "a (2).txt") and len(shelf.books(db)) == 2


def test_pdf_is_accepted_by_its_signature(db, home, file):
    row = shelf.add(db, file("menschen_a1 (1).pdf", b"%PDF-1.7 ..."))
    assert row["title"] == "menschen a1" and shelf.is_pdf(row)
    with pytest.raises(BookError, match="PDF emas"):
        shelf.add(db, file("b.pdf", b"<html>"))
    assert len(shelf.books(db)) == 1


def test_lost_file_disappears_from_the_shelf(db, home, file):
    shelf.add(db, file("a.txt", TEXT))
    shelf.path("a.txt").unlink()
    assert shelf.books(db) == []


def test_books_come_along_from_the_old_folder(db, home, tmp_path, monkeypatch):
    old = tmp_path / "DeutschMaster_AI"
    (old / "data" / "kitoblar").mkdir(parents=True)
    (old / "data" / "kitoblar" / "a.txt").write_text(TEXT, encoding="utf-8")
    source = Database(old / "data" / config.DB_PATH.name)
    source.add_book("a.txt", "Mening kitobim", "")
    source.close()
    upgrade.join(db, old)
    assert [row["title"] for row in shelf.books(db)] == ["Mening kitobim"]


# --- kitobdan olingan so‘zlar -------------------------------------------------------------------------
def test_word_from_a_book_becomes_a_card_for_today(db):
    word = {"level": "", "topic": "", "pos": "n", "article": "der", "lemma": "Papagei", "plural": "Papageien", "forms": "", "uz": "to‘tiqush"}
    assert db.collect_word(word, "A2", "Der Papagei spricht.") == "new" and db.collect_word(word, "A2") == "known"
    saved = db.find_word("Papagei")
    assert (saved["level"], saved["topic"], saved["example_de"]) == ("A2", "KI", "Der Papagei spricht.") and db.count_words(only="due") == 1
    course_word = db.lesson_words("A1", 1)[0]
    assert db.collect_word(course_word, "A1") == "planned" and db.count_words(only="due") == 2


def test_every_word_the_dictionary_offers_can_become_a_card(db):
    from core import glossary
    for sentence, start in (("Er steht um sechs Uhr auf.", 3), ("Die Leiterin kommt.", 4), ("Sie treffen sich heute.", 4), ("Weil es regnet.", 0)):
        found = glossary.find(sentence, start)[0]
        assert found.is_word and db.collect_word(found.word, "A1") in ("new", "planned"), found
    assert library.KIND == "library"


# --- kunlik vazifa ---------------------------------------------------------------------------
def test_reading_is_a_daily_task_only_when_there_is_a_book(home, file, tmp_path):
    db = Database(tmp_path / "app.db")

    def task():
        return plan._library(db, db.today_counts())

    assert task() is None  # hali dars o‘tilmagan, kitob qo‘shilmagan
    row = shelf.add(db, file("hund.epub", epub()))
    assert task() is None  # qo‘shilgan, lekin hali ochilmagan
    db.save_place(row["file"], 2, 0.3, 2)
    assert task().context == {"own": "hund.epub"} and task().note == "Der Hund, 2-bob." and not task().finished
    first = library.books("A1")[0]
    for number in range(1, first.lesson + 1):
        db.finish_step("A1", number, "test", 100)
    assert task().context == {"book": first.id, "chapter": 1} and first.title in task().note
    library.finish_chapter(db, first, first.chapter(1), 67)
    assert task().finished and task().context == {"book": first.id, "chapter": 2}
    db.close()


def test_finished_reading_stays_on_the_list(home, file, tmp_path):
    db = Database(tmp_path / "app.db")
    row = shelf.add(db, file("hund.txt", TEXT * 5))
    library.finish_chapter(db, shelf.load(row, "A1"), shelf.load(row, "A1").chapter(1), 100)
    task = next(one for one in plan.today(db) if one.id == "library")
    assert task.finished and task.context == {}
    db.close()


def test_pdf_place_is_named_by_page(home, file, tmp_path):
    db = Database(tmp_path / "app.db")
    row = shelf.add(db, file("kurs.pdf", b"%PDF-1.4 ..."))
    db.save_place(row["file"], 12, 1.0, 90)
    assert plan._library(db, {}).note == "kurs, 12-sahifa."
    db.close()
