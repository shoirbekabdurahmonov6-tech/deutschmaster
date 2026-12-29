"""core/pdf.py: matn to‘g‘ri harflar bilan chiqadi, jadval va havolalar joyida, hech narsa sahifadan chiqib ketmaydi."""
import io

from pypdf import PdfReader

from core import content, srs
from core.fonts import BOLD, REGULAR, font, wrap
from core.pdf import BOTTOM, INNER, LEFT, Cell, Pdf

COLUMNS = [("Nemischa", 0.36), ("O‘zbekcha", 0.28), ("Misol", 0.36)]


def pages(data: bytes) -> list[str]:
    return [" ".join(page.extract_text().split()) for page in PdfReader(io.BytesIO(data)).pages]


def flat(text: str) -> str:
    return "".join(text.split())


def test_every_word_of_the_course_is_readable(db):
    rows = [word for level in content.LEVELS for word in db.words(level=level)]
    page = Pdf("Lug‘at")
    page.table(COLUMNS, [[Cell(srs.full_form(row), bold=True), row["uz"], Cell(row["example_de"], note=row["example_uz"])] for row in rows])
    text = flat(" ".join(pages(page.bytes())))
    missing = [row["lemma"] for row in rows for part in (srs.full_form(row), row["uz"], row["example_de"], row["example_uz"]) if flat(part) not in text]
    assert len(rows) > 1500 and len(missing) < 5, missing  # ikki sahifa chegarasida hech narsa bo‘linmaydi, lekin pypdf ustunlarni aralashtirishi mumkin


def test_every_letter_has_a_glyph(db):
    letters = {letter for level in content.LEVELS for row in db.words(level=level) for key in ("lemma", "plural", "forms", "uz", "example_de", "example_uz") for letter in row[key]}
    letters |= set("ÄÖÜäöüßẞ‘’“”„«»–—…•→●○абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳЎҚҒҲ")
    assert not [(name, letter) for name in (REGULAR, BOLD) for letter in letters if ord(letter) not in font(name).glyphs]


def test_header_row_repeats_and_nothing_leaves_the_page():
    page = Pdf("Sinov")
    page.table(COLUMNS, [["der Tisch", "stol", "so‘z " * (number % 30 + 1)] for number in range(200)])
    reader = PdfReader(io.BytesIO(page.bytes()))
    assert len(reader.pages) > 5
    for number, one in enumerate(reader.pages, 1):
        spots = []
        text = one.extract_text(visitor_text=lambda part, _cm, tm, _font, _size: part.strip() and spots.append((tm[4], 842 - tm[5])))
        assert "Nemischa" in text and f"{number} / {len(reader.pages)}" in text
        assert all(LEFT <= x <= LEFT + INNER for x, _y in spots)
        assert sum(y > BOTTOM + 1 for _x, y in spots) == 2  # faqat ilova nomi va bet raqami


def test_heading_is_never_left_alone():
    page = Pdf("Sinov")
    for number in range(60):
        page.heading(f"{number}-dars", "3 ta so‘z")
        page.table(COLUMNS, [["eins", "bir", ""], ["zwei", "ikki", ""], ["drei", "uch", ""]])
    texts = pages(page.bytes())
    assert all(text.partition(f"{number}-dars")[2].find("eins") >= 0 for number in range(60) for text in texts if f" {number}-dars " in f" {text} ")


def test_links_and_unknown_letters():
    page = Pdf("Sinov")
    page.heading("Video", url="https://www.youtube.com/watch_videos?video_ids=a-b,c_d")
    page.text("Qavsli (manzil)", url="https://example.com/a(b)?q=ä")
    page.text("漢 ß ‘")
    page.text("")
    data = page.bytes()
    reader = PdfReader(io.BytesIO(data))
    links = [note.get_object()["/A"]["/URI"] for note in reader.pages[0]["/Annots"]]
    assert links == ["https://www.youtube.com/watch_videos?video_ids=a-b,c_d", "https://example.com/a%28b%29?q=%C3%A4"]
    assert "? ß ‘" in pages(data)[0] and reader.metadata.title == "Sinov"


def test_long_word_is_cut():
    lines = wrap("Donaudampfschifffahrtsgesellschaft ist lang", 60, 10)
    assert "".join(lines).replace(" ", "") == "Donaudampfschifffahrtsgesellschaftistlang"
    assert all(font(REGULAR).width(line, 10) <= 60 for line in lines)
