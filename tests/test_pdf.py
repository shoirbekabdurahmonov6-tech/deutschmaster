"""PDF kitob: sahifa matni gaplarga ulanishi va bosilgan joydagi so‘zning topilishi."""
import pytest

pytest.importorskip("pypdfium2")

from core.library import BookError
from ui.pdf_file import PageText, PdfFile

LEFT, TOP, STEP, SIZE = 60, 700, 18, 14  # matnning sahifadagi o‘rni, punktda
WIDTH, HEIGHT = 595, 842


def pdf(*pages, extra=b""):
    """Har sahifa — qatorlar ro‘yxati. Bitta shriftli eng sodda PDF."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", None, b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>"]
    kids = []
    for lines in pages:
        rows = b"".join(b"1 0 0 1 %d %d Tm (%s) Tj " % (LEFT, TOP - STEP * number, line.encode("cp1252")) for number, line in enumerate(lines))
        stream = b"BT /F1 %d Tf %sET" % (SIZE, rows) if lines else b""
        objects.append(b"<< /Length %d >> stream\n%s\nendstream" % (len(stream), stream))
        kids.append(len(objects) + 1)
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R /Resources << /Font << /F1 3 0 R >> >> %s>>"
                       % (WIDTH, HEIGHT, len(objects), extra))
    objects[1] = b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(kids), b" ".join(b"%d 0 R" % kid for kid in kids))
    data, places = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        places.append(len(data))
        data += b"%d 0 obj %s endobj\n" % (number, body)
    table = b"".join(b"%010d 00000 n \n" % place for place in places)
    return data + b"xref\n0 %d\n0000000000 65535 f \n%strailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (
        len(objects) + 1, table, len(objects) + 1, len(data))


@pytest.fixture
def opened(tmp_path):
    files = []

    def make(*pages, **options):
        path = tmp_path / "kitob.pdf"
        path.write_bytes(pdf(*pages, **options))
        files.append(PdfFile(path))
        return files[-1]
    yield make
    for file in files:
        file.close()


def spot(line, column):
    """Courier: har harf 0.6 kenglikda. Harfning o‘rtasi, sahifaga nisbatan ulushda."""
    return (LEFT + (column + 0.5) * SIZE * 0.6) / WIDTH, (HEIGHT - TOP + STEP * line - SIZE * 0.25) / HEIGHT


def flat(text, short=()):
    """short: xatboshi oxiridagi qisqa qatorlarning raqami."""
    rights, line = [], 0
    for char in text:
        line += char == "\n"
        rights.append(0.0 if char.isspace() else 100.0 if line in short else 500.0)
    return PageText(list(text), rights).text


@pytest.mark.parametrize("raw, text", [
    ("Das Schloss\r\nist alt.", "Das Schloss ist alt."),
    ("Das Sch\u0002loss ist alt.", "Das Schloss ist alt."),
    ("Das Sch-\r\nloss ist alt.", "Das Schloss ist alt."),
    ("Haus\u0002\r\nund Gartenarbeit", "Haus- und Gartenarbeit"),
    ("Die U-\r\nBahn kommt.", "Die U-Bahn kommt."),
    ("ein  gut-gelaunter   Mann", "ein gut-gelaunter Mann"),
])
def test_lines_become_text(raw, text):
    assert flat(raw) == text


def test_paragraph_ends_at_a_short_line():
    assert flat("Er ging\r\nnach Hause.\r\nSie blieb\r\nnoch.", short=(1,)) == "Er ging nach Hause.\nSie blieb noch."


def test_clicked_word_comes_with_its_sentence(opened):
    file = opened(["Der Mann wohnt hier. Er sieht ein altes Sch-", "loss am See. Die Tür ist grün."])
    word = file.word_at(0, *spot(0, 5))
    assert (word.raw, word.sentence, word.start) == ("Mann", "Der Mann wohnt hier.", 4) and len(word.boxes) == 1
    x1, y1, x2, y2 = word.boxes[0]
    x, y = spot(0, 5)
    assert x1 < x < x2 and y1 < y < y2 and x2 - x1 == pytest.approx(4 * SIZE * 0.6 / WIDTH, rel=0.1)
    for place in (spot(0, 41), spot(1, 2)):  # ikki qatorga bo‘lingan so‘z: qaysi yarmi bosilsa ham butuni chiqadi
        word = file.word_at(0, *place)
        assert (word.raw, word.sentence) == ("Schloss", "Er sieht ein altes Schloss am See.") and len(word.boxes) == 2
    assert file.word_at(0, *spot(1, 26)).raw == "grün"
    assert file.word_at(0, 0.5, 0.9) is None


def test_rotated_page_is_clicked_correctly(opened):
    file = opened(["Der Mann wohnt hier."], extra=b"/Rotate 90 ")
    x, y = spot(0, 5)
    assert file.word_at(0, 1 - y, x).raw == "Mann"
    assert file.render(0, 400).size[0] == 400 > file.render(0, 400).size[1]


def test_pages_and_scans(opened):
    file = opened(["Eins."], [], ["Drei."])
    assert file.pages == 3 and [file.has_text(number) for number in range(3)] == [True, False, True]
    assert file.render(0, 300).size[0] == 300
    assert file.word_at(1, 0.2, 0.2) is None


def test_broken_file_is_refused(tmp_path):
    path = tmp_path / "buzuq.pdf"
    path.write_bytes(b"%PDF-1.4 bu yerda hech narsa yo'q")
    with pytest.raises(BookError, match="buzilgan"):
        PdfFile(path)
