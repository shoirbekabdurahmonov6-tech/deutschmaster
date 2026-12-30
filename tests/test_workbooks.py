"""Mashqlar kitobi: kalit PDF ga mos, qo‘lda kiritilgan yoki suratdan o‘qilgan javob adolatli tekshiriladi."""
import pytest

from core import config, content, questions, workbooks
from core.ai_engine import AIEngine
from core.items import GAP

BOOKS = [book for level in content.ACTIVE_LEVELS for book in workbooks.shelf(level)]
BOOK = workbooks.shelf("A1")[0]
IDS = [book.id for book in BOOKS]


def right_answers(task) -> dict[int, str]:
    return {number: workbooks.right(task, item)[0] if task.by_letter else item.answers[0] for number, item in enumerate(task.items, 1)}


# --- kalit -----------------------------------------------------------------------------------
@pytest.mark.parametrize("book", BOOKS, ids=IDS)
def test_key_marks_its_own_answers_right(db, book):
    assert book.size == 200 and {"L", "H"} <= {task.code[0] for task in book.tasks}
    for task in book.tasks:
        marks = workbooks.check(db, task, right_answers(task))
        assert workbooks.score_of(marks) == 100, (task.code, [mark for mark in marks if not mark.ok])
        assert workbooks.score_of(workbooks.check(db, task, {})) == 0


@pytest.mark.parametrize("book", BOOKS, ids=IDS)
def test_codes_stand_on_the_pages_the_key_names(book):
    pypdf = pytest.importorskip("pypdf")
    for path in (book.color, book.gray):
        pages = [page.extract_text() for page in pypdf.PdfReader(path).pages]
        for task in book.tasks:
            found = [number for number, text in enumerate(pages, 1) if task.code in text.split()]
            assert found and (not task.page or task.page in found), (path.name, task.code, task.page, found)


def test_every_file_of_the_folder_is_used():
    names = {path.name for path in (config.SEED_DIR / "books").iterdir()}
    assert names == {name for book in BOOKS for name in (book.color.name, book.gray.name, book.color.with_suffix(".md").name)}


@pytest.mark.parametrize("text", ["# A1, 1–5-darslar\n## 1.1 | fill | x | 3\nIch ___ da. = bin", "# A1, 1–6-darslar\n## 1.1 | fill | x\nIch ___ da. = bin",
                                  "# A1, 1–6-darslar\n## 1.1 | match | x | 3\nIch = bin", "# A1, 1–6-darslar\n## 99.1 | fill | x | 3\nIch ___ da. = bin"])
def test_mistake_in_the_key_is_named(text):
    with pytest.raises(ValueError):
        workbooks.parse(text, "A1", BOOK.color.with_suffix(".md"))


# --- tekshirish -----------------------------------------------------------------------------------
@pytest.mark.parametrize("code, given, ok", [
    ("2.1", "b", True), ("2.1", "B)", True), ("2.1", "bin", True), ("2.1", "a", False),
    ("4.1", "+", True), ("4.1", "−", False), ("4.1", "-", False), ("4.1", "To‘g‘ri", True),
    ("6.1", "c", True), ("6.1", "aus Usbekistan", True), ("6.1", "a", False),
    ("1.3", "ei", True), ("1.3", "heiße", True), ("1.3", "ie", False),
    ("1.4", "Das ist ein Buch", True), ("1.4", "Das ist ein buch.", False),  # savolning o‘zi bosh harf haqida
    ("2.2", "bin", True), ("2.2", "BIN", True), ("2.2", "bist", False),
])
def test_answers_are_judged_fairly(db, code, given, ok):
    assert workbooks.check(db, BOOK.task(code), {1: given})[0].ok is ok


def test_codes_are_found_however_they_are_written():
    assert BOOK.task("l6.1").code == "L6.1" and BOOK.task(" 2.3. ").code == "2.3" and BOOK.task("(6.5)").code == "6.5" and BOOK.task("9.9") is None


def test_mistakes_go_to_repetition(db):
    task = BOOK.task("2.2")
    answers = right_answers(task) | {1: "bist"}
    del answers[2]
    marks = workbooks.check(db, task, answers)
    workbooks.save(db, BOOK, task, marks)
    assert db.weak_items("A1", due_only=False) == [task.items[0].key] and questions.by_key("A1", task.items[0].key).answers == ("bin",)
    assert workbooks.scores(db, BOOK) == {"2.2": 75} and GAP not in task.question(1)


def test_accepted_answer_raises_the_score(db):
    task = BOOK.task("3.4")
    marks = workbooks.check(db, task, right_answers(task) | {1: "Ich bin hungrig."})
    workbooks.save(db, BOOK, task, marks)
    assert workbooks.scores(db, BOOK)["3.4"] == 80
    marks[0] = workbooks.Mark(1, marks[0].given, True, marks[0].right, "")
    workbooks.accept(db, BOOK, task, marks, 1)
    assert workbooks.scores(db, BOOK)["3.4"] == 100 and workbooks.check(db, task, {1: "ich bin hungrig"})[0].ok


def test_checkpoint_finds_its_book():
    assert workbooks.before("A1", BOOK.last) is BOOK and workbooks.before("A1", 7) is None


# --- suratdan o‘qish --------------------------------------------------------------------------------
class Reader:
    def __init__(self, tasks) -> None:
        self.tasks, self.prompt = tasks, ""

    def read_image(self, jpeg, prompt, schema, max_tokens=0):
        self.prompt = prompt
        return {"tasks": self.tasks}


def read(db, tasks) -> tuple[list[dict], str]:
    engine = AIEngine(db)
    engine.client = Reader(tasks)
    return engine.read_page(b"jpeg", BOOK), engine.client.prompt


def test_picture_is_only_transcribed(db):
    found, prompt = read(db, [{"code": "2.2", "answers": [{"number": 1, "text": " bist ", "sure": False}, {"number": 2, "text": "ist", "sure": True},
                                                          {"number": 99, "text": "x", "sure": True}, {"number": 3, "text": "", "sure": True}]},
                              {"code": "2.1", "answers": [{"number": 1, "text": "b", "sure": True}]}, {"code": "9.9", "answers": [{"number": 1, "text": "b"}]},
                              {"code": "2.3", "answers": []}, "axlat"])
    assert found == [{"code": "2.1", "answers": {1: "b"}, "unsure": []}, {"code": "2.2", "answers": {1: "bist", 2: "ist"}, "unsure": [1]}]
    assert "2.2 | fill | 8 |" in prompt and "Never repair German" in prompt
    assert "Ich habe Hunger" not in prompt and "* " not in prompt  # kalit AI ga berilmaydi


def test_empty_picture_is_not_an_error(db):
    assert read(db, [])[0] == [] and read(db, None)[0] == []


def test_every_vision_model_is_in_the_table():
    table = config.models()
    assert table["routes"]["vision"]["providers"] == ["gemini", "groq"] and all(table["providers"][name]["vision"] for name in ("gemini", "groq"))
    assert "JSON" in (config.PROMPTS_DIR / "page_answers.md").read_text(encoding="utf-8")  # Groq shu so‘zsiz JSON rejimini rad etadi
