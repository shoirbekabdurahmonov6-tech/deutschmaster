"""Kutubxona: tayyor kitoblar, ularning so‘zlari, so‘zni internetsiz topish va o‘qilgan joy."""
import pytest

from core import content, course, german, glossary, library
from core.progress import steps

BOOKS = [book for level in content.LEVELS for book in library.books(level)]
SAMPLE = """# Die Katze | Mushuk
lesson: 3
author: Sinov uchun
about: Mushuk haqida.
## 1 | Im Garten
Die Katze schläft.
Der Hund steht auf.
? Wer schläft? = *die Katze / der Hund / der Vogel  # Birinchi gapga qarang.
## So‘zlar
die Katze, die Katzen = mushuk
"""


def look(sentence, word, own=None):
    return glossary.find(sentence, sentence.index(word), own)


def meaning(sentence, word):
    found = look(sentence, word)
    return (found[0].word["lemma"], found[0].note) if found else None


# --- tayyor kitoblar ------------------------------------------------------------------------
def test_every_level_has_books_and_no_file_was_refused():
    files = {level: len(list((library.config.SEED_DIR / "library" / level.lower()).glob("*.md"))) for level in content.LEVELS}
    assert files == {level: len(library.books(level)) for level in content.LEVELS} and min(files.values()) >= 4


@pytest.mark.parametrize("book", BOOKS, ids=lambda book: book.id)
def test_book_is_complete(book):
    assert library.book(book.id) is book
    assert 1 <= book.lesson <= len(course.lessons(book.level)) and book.size > 100
    for chapter in book.chapters:
        assert chapter.questions and {item.kind for item in chapter.questions} <= {"choice", "truefalse"}, chapter.title


@pytest.mark.parametrize("book", BOOKS, ids=lambda book: book.id)
def test_every_word_of_a_book_is_explained_without_internet(book):
    """Topilmaydigani faqat ismlar, joy nomlari va o‘ylab topilgan bo‘g‘inlar."""
    unknown = set()
    for text in (text for chapter in book.chapters for text in chapter.paragraphs):
        for start, end in german.spans(text):
            sentence = text[start:end]
            unknown |= {match.group() for match in glossary.WORD.finditer(sentence) if not glossary.find(sentence, match.start(), book.words)}
    assert {word for word in unknown if word.islower()} <= {"wux", "caz", "bik"}
    assert len(unknown) < 20


@pytest.mark.parametrize("change, words", [
    (("lesson: 3", "lessen: 3"), "tushunarsiz qator"),
    (("lesson: 3", "lesson: 99"), "99-dars yo‘q"),
    (("about: Mushuk haqida.\n", ""), "about"),
    (("## 1 | Im Garten", "## 2 | Im Garten"), "## 1 |"),
    (("Die Katze schläft.\nDer Hund steht auf.\n", ""), "matn yo‘q"),
])
def test_broken_book_says_what_is_wrong(change, words):
    with pytest.raises(library.BookError, match=words.replace("|", r"\|")):
        library.parse(SAMPLE.replace(*change), "A1", 1)


def test_sample_book_is_read():
    book = library.parse(SAMPLE, "A1", 7)
    assert (book.id, book.title_uz, book.lesson, book.icon) == ("a1/7", "Mushuk", 3, "book-open")
    chapter = book.chapter(1)
    assert chapter.paragraphs == ("Die Katze schläft.", "Der Hund steht auf.") and chapter.size == 7
    assert chapter.questions[0].answers == ("die Katze",)
    assert look("Die Katzen schlafen.", "Katzen", book.words)[0].word["uz"] == "mushuk"


# --- so‘zni topish -----------------------------------------------------------------------------
@pytest.mark.parametrize("sentence, word, lemma, note", [
    ("Er steht jeden Morgen um sechs Uhr auf.", "steht", "aufstehen", ""),
    ("Er steht jeden Morgen um sechs Uhr auf.", "auf", "aufstehen", ""),
    ("Er steht auf dem Tisch.", "steht", "stehen", ""),
    ("Er steht und macht die Tür auf.", "steht", "stehen", ""),
    ("Er rief seine Mutter an und ging nach Hause.", "rief", "anrufen", glossary.PAST),
    ("Er rief seine Mutter an und ging nach Hause.", "ging", "gehen", glossary.PAST),
    ("Er hatte vergessen, die Tür zuzumachen.", "zuzumachen", "zumachen", glossary.WITH_ZU),
    ("Wenn ich Zeit hätte, käme ich gern.", "käme", "kommen", glossary.WISH),
    ("Ich habe Musik gehört.", "gehört", "hören", glossary.PERFECT),
    ("Das gehört mir.", "gehört", "gehören", ""),
    ("Sie trafen sich im größten Park der Stadt.", "trafen", "sich treffen", glossary.PAST),
    ("Sie trafen sich im größten Park der Stadt.", "größten", "groß", glossary.MOST),
    ("Das spielt keine Rolle.", "spielt", "eine Rolle spielen", ""),
    ("Je mehr man liest, desto besser versteht man.", "Je", "je … desto", ""),
    ("Wir haben zwei Bücher gekauft.", "Bücher", "Buch", glossary.PLURAL),
    ("Der Fluss kann viel Wasser führen.", "führen", "führen", ""),
    ("Das ist ein seltener Vogel.", "seltener", "selten", ""),
    ("Man muss es beweisen.", "beweisen", "beweisen", ""),
    ("Wir gehen heute spazieren.", "gehen", "spazieren gehen", ""),
])
def test_word_is_found_in_the_form_it_has_in_the_sentence(sentence, word, lemma, note):
    assert meaning(sentence, word) == (lemma, note)


def test_sentence_start_offers_both_readings():
    assert [one.word["lemma"] for one in look("Morgen fahre ich weg.", "Morgen")] == ["morgen", "Morgen"]
    assert [one.word["lemma"] for one in look("Der Morgen war kalt.", "Morgen")] == ["Morgen"]


@pytest.mark.parametrize("sentence, word, uz", [
    ("Es waren zweiundneunzig Leute da.", "zweiundneunzig", "92"),
    ("Das war achtzehnhundertachtzig.", "achtzehnhundertachtzig", "1880"),
    ("Im Jahr 1880 war das neu.", "1880", "achtzehnhundertachtzig"),
    ("Er kam zum dreiundzwanzigsten Mal.", "dreiundzwanzigsten", "23-chi (tartib raqami)"),
    ("Ein zehnjähriges Kind spielt.", "zehnjähriges", "10 yoshli; 10 yillik"),
])
def test_numbers_are_explained(sentence, word, uz):
    found = look(sentence, word)[0]
    assert found.word["uz"] == uz and not found.is_word


def test_compound_and_derived_words_are_explained_by_their_parts():
    compound = look("Im Schlafzimmer ist es warm.", "Schlafzimmer")[0]
    assert [part["lemma"] for part in compound.parts] == ["schlafen", "Zimmer"] and not compound.is_word
    assert [part["lemma"] for part in look("Die Schulstraßen sind leer.", "Schulstraßen")[0].parts] == ["Schule", "Straße"]
    assert look("Die Leiterinnen kommen.", "Leiterinnen")[0].word["article"] == "die"
    assert look("Sie ist weggelaufen.", "weggelaufen")[0].parts[0]["lemma"] == "weg"
    assert look("Das war unklug.", "unklug")[0].word["lemma"] == "klug"


def test_unknown_word_has_no_meaning():
    assert look("Das ist Samarkand.", "Samarkand") == [] and glossary.find("Hallo Welt", 3) == []


def test_word_lists_accept_only_known_shapes():
    with pytest.raises(ValueError, match="nemischa = o‘zbekcha"):
        glossary.read_words(["der Topf qozon"])
    words, shapes = glossary.read_words(["der Topf, die Töpfe = qozon", "krähen (kräht, hat gekräht) = qichqirmoq", "reiste = reisen (Präteritum): sayohat qilmoq"])
    assert [word["pos"] for word in words] == ["n", "v"] and shapes[0].note == glossary.PAST


# --- gaplarga bo‘lish ------------------------------------------------------------------------------
@pytest.mark.parametrize("text, parts", [
    ("Er kommt. Sie geht!", ["Er kommt.", "Sie geht!"]),
    ("„Was willst du?“, fragt er. „Nichts!“ Sie lacht.", ["„Was willst du?“, fragt er.", "„Nichts!“", "Sie lacht."]),
    ("Am 3. Mai kam Dr. Klein. Er war müde …", ["Am 3. Mai kam Dr. Klein.", "Er war müde …"]),
    ("Das war 1998. Dann kam z. B. Anna.", ["Das war 1998.", "Dann kam z. B. Anna."]),
    ("  ", []),
])
def test_text_is_split_into_sentences(text, parts):
    assert [text[start:end] for start, end in german.spans(text)] == parts


# --- o‘qilgan joy --------------------------------------------------------------------------------------
def test_progress_and_daily_suggestion(db):
    first = library.books("A1")[0]
    assert library.suggestion(db) is None and not library.is_ready(first, db)
    for lesson in course.lessons("A1")[:first.lesson]:
        for step in steps(lesson):
            db.finish_step("A1", lesson.number, step.id)
    assert library.is_ready(first, db)
    assert library.suggestion(db) == (first, first.chapter(1))
    library.finish_chapter(db, first, first.chapter(1), 60)
    library.finish_chapter(db, first, first.chapter(1), 80)
    assert library.scores(db) == {first.id: {1: 80}}
    assert library.next_chapter(first, {1: 80}) == (first.chapter(2) if len(first.chapters) > 1 else None)
