"""Mashqlar kitobi: javondagi kartochkasi va javoblarni tekshirish (qo‘lda yoki varaq suratidan).

Suratdagi yozuvni AI o‘qiydi, o‘qilganini o‘quvchi ko‘rib tuzatadi, baholash esa kalit bilan ilovada bajariladi (core/workbooks.py).
"""
from __future__ import annotations

import shutil
import webbrowser
from pathlib import Path
from tkinter import filedialog
from typing import TYPE_CHECKING, Callable

import customtkinter as ctk
from PIL import Image

from core import config, course, longtext, workbooks
from core.workbooks import Mark, Task, Workbook
from ui import photo, theme
from ui.stage_view import StageView
from ui.widgets import Busy, Flow, LevelTabs, UmlautBar, WrapLabel, button, callout, card, clear, label, plain, scroll

if TYPE_CHECKING:
    from ui.library import LibraryPage

SENTENCES = ("order", "translate", "fix")


def save_copy(app, parent, book: Workbook, gray: bool) -> None:
    """PDF nusxasini tanlangan joyga yozadi va PDF dasturida ochadi: o‘sha yerdan chop etiladi."""
    source = book.gray if gray else book.color
    name = f"DeutschMaster {book.title}{' (oq-qora)' if gray else ''}.pdf"
    path = filedialog.asksaveasfilename(parent=parent, title="Kitobni saqlash", filetypes=[("PDF fayl", "*.pdf")], defaultextension=".pdf",
                                        initialdir=str(config.user_folder("Downloads")), initialfile=name)
    if not path:
        return

    def write() -> Path:
        try:
            return Path(shutil.copyfile(source, path))
        except OSError as error:
            raise ValueError("Fayl saqlanmadi. Shu nomli PDF ochiq bo‘lsa, yoping yoki boshqa papkani tanlang.") from error

    def saved(file: Path) -> None:
        app.toast(f"Saqlandi: {file.name}", "good")
        app.tasks.run(lambda: webbrowser.open(file.as_uri()))

    app.tasks.run(write, saved, app.show_error)


def _score_text(score: int | None) -> str:
    return "" if score is None else f"  {score} %"


class Workbooks(ctk.CTkFrame):
    """Kutubxonaning “Mashqlar kitobi” varag‘i."""

    def __init__(self, parent) -> None:
        super().__init__(parent, fg_color="transparent")
        self._page, self.app, self.db = parent.page, parent.app, parent.db
        self._level = LevelTabs(self, self.db.level, lambda _level: self.refresh())
        self._level.pack(anchor="w", padx=6, pady=(0, 10))
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True)

    def refresh(self) -> None:
        self._level.follow(self.db.level)
        clear(self._body)
        level = self._level.get()
        for book in workbooks.shelf(level):
            self._row(book)
        if not workbooks.shelf(level):
            callout(self._body, f"{level} darajasi uchun mashqlar kitobi hali tayyor emas. Hozircha A1 ning birinchi kitobi bor.").pack(fill="x", padx=6, pady=4)

    def _row(self, book: Workbook) -> None:
        done = workbooks.scores(self.db, book)
        box = card(self._body)
        box.pack(fill="x", padx=6, pady=5)
        texts = plain(box)
        texts.pack(fill="x", padx=22, pady=(18, 0))
        WrapLabel(texts, book.title, 20, bold=True).pack(fill="x")
        WrapLabel(texts, f"{book.size} ta topshiriq: test, bo‘sh joy, gap tuzish, xatoni tuzatish, tarjima, o‘qish va eshitish. "
                  f"{book.last}-darsdan keyingi oraliq imtihonga tayyorlaydi. Qog‘ozda ishlang, javobni shu yerda tekshiring.", 14, theme.MUTED).pack(fill="x", pady=(4, 10))
        bar = ctk.CTkProgressBar(texts, height=6, progress_color=theme.GOOD if len(done) == len(book.tasks) else theme.ACCENT)
        bar.set(len(done) / len(book.tasks))
        bar.pack(fill="x")
        label(texts, f"{len(done)} / {len(book.tasks)} mashq tekshirildi" + (f"  ·  o‘rtacha {round(sum(done.values()) / len(done))} %" if done else ""),
              13, theme.MUTED).pack(anchor="w", pady=(6, 0))
        row = Flow(box)
        row.pack(fill="x", padx=22, pady=(12, 20))
        button(row, "Javoblarni tekshirish", lambda: self._page.check_workbook(book), kind="primary", icon="camera", height=44)
        button(row, "Kitobni ochish", lambda: self._page.open_workbook(book), icon="book-open", height=44)
        button(row, "Rangli PDF", lambda: save_copy(self.app, self, book, gray=False), icon="save", height=44)
        button(row, "Oq-qora PDF (chop etish)", lambda: save_copy(self.app, self, book, gray=True), icon="file-text", height=44)
        row.arrange()


class CheckView(StageView):
    """Mashqlar ro‘yxati, surat, o‘qilgan javoblar va natija."""

    def __init__(self, page: LibraryPage, book: Workbook) -> None:
        super().__init__(page, self._back)
        self._book = book
        self._picture: Image.Image | None = None
        self._read: dict[str, dict] = {}  # suratdan o‘qilganlari: {kod: {"answers", "unsure"}}
        self._turn = object()
        self._leave_to = page.show_books
        self.show_list()

    def page_left(self) -> None:
        self.leave()

    def _back(self) -> None:
        self._leave_to()

    # --- ro‘yxat ------------------------------------------------------------------------------
    def show_list(self) -> None:
        self._picture, self._read, self._turn, self._leave_to = None, {}, object(), self._page.show_books
        done = workbooks.scores(self.db, self._book)
        self._show_head("Javoblarni tekshirish", self._book.title, f"{len(done)} / {len(self._book.tasks)} mashq")
        body = self._page_body()
        self._photo_card(body)
        box = card(body)
        box.pack(fill="x", padx=2, pady=(10, 0))
        label(box, "Yoki mashqni tanlab, javobni o‘zingiz kiriting", 16, bold=True).pack(anchor="w", padx=22, pady=(16, 2))
        label(box, "Kod mashqning yonida yozilgan. Bunga internet kerak emas.", 14, theme.MUTED).pack(anchor="w", padx=22, pady=(0, 6))
        for name, tasks in self._groups():
            row = plain(box)
            row.pack(fill="x", padx=22, pady=4)
            WrapLabel(row, name, 14, theme.MUTED, width=190).pack(side="left", padx=(0, 10))
            flow = Flow(row)
            flow.pack(side="left", fill="x", expand=True)
            for task in tasks:
                score = done.get(task.code)
                color = theme.TEXT if score is None else theme.score_color(score)
                button(flow, f"{task.code}{_score_text(score)}", lambda one=task: self.show_task(one), width=64, height=34, text_color=color)
            flow.arrange()
        plain(box, height=12).pack()

    def _groups(self) -> list[tuple[str, list[Task]]]:
        found: dict[str, list[Task]] = {}
        for task in self._book.tasks:
            first = task.code.partition(".")[0]
            name = f"{first}. {course.lesson(self._book.level, int(first)).title}" if first.isdigit() else longtext.TITLES[longtext.LESEN if first[0] == "L" else longtext.HOEREN]
            found.setdefault(name, []).append(task)
        return list(found.items())

    def _photo_card(self, body) -> None:
        box = card(body)
        box.pack(fill="x", padx=2)
        head = plain(box)
        head.pack(fill="x", padx=22, pady=(18, 4))
        ctk.CTkLabel(head, text="", image=theme.icon("camera", 26, theme.ACCENT)).pack(side="left", padx=(0, 12))
        label(head, "Varaqni suratga oling", 19, bold=True).pack(side="left")
        WrapLabel(box, "Bir bet to‘liq, tik va yorug‘ tushsin, mashq kodi ko‘rinib tursin. Oq-qora nusxa yoki daftarga kodi bilan yozilgan javob ham bo‘ladi. "
                  "Telefondagi suratni kompyuterga Telegramdagi “Saqlangan xabarlar” orqali o‘tkazish oson.", 14, theme.MUTED).pack(fill="x", padx=22)
        row = plain(box)
        row.pack(fill="x", padx=22, pady=(12, 18))
        button(row, "Suratni tanlash", self._choose, kind="primary", icon="image", height=44).pack(side="left", padx=(0, 10))
        button(row, "Buferdan qo‘yish", lambda: self._load(photo.from_clipboard), icon="plus", height=44).pack(side="left")
        if not self.app.ai_client.has_any_key():
            callout(body, "Suratdagi yozuvni AI o‘qiydi, buning uchun bepul kalit va internet kerak. Kalitsiz javobni pastdan qo‘lda kiriting.", "Sozlamalar",
                    lambda: self.app.open_page("settings"), "warn").pack(fill="x", padx=2, pady=(10, 0))

    # --- surat --------------------------------------------------------------------------------
    def _choose(self) -> None:
        path = filedialog.askopenfilename(parent=self, title="Varaq suratini tanlang", filetypes=[("Suratlar", photo.PATTERNS), ("Hamma fayllar", "*.*")])
        if path:
            self._load(lambda: photo.load(Path(path)))

    def _load(self, take: Callable[[], Image.Image]) -> None:
        self._run(take, self.show_picture)

    def _run(self, work: Callable, on_done: Callable, on_error: Callable | None = None) -> None:
        """Fonda bajaradi. Shu orada boshqa ekranga o‘tilgan bo‘lsa, kechikkan javob e’tiborga olinmaydi."""
        turn = self._turn = object()
        alive = lambda: self._turn is turn and self.winfo_exists()  # noqa: E731

        def failed(error: Exception) -> None:
            if alive():
                self.app.show_error(error)
                if on_error:
                    on_error()

        self.app.tasks.run(work, lambda result: alive() and on_done(result), failed)

    def show_picture(self, picture: Image.Image) -> None:
        """Yuborishdan oldin: surat to‘g‘ri turibdimi."""
        self._picture, self._read, self._leave_to = picture, {}, self.show_list
        self._show_head("Surat to‘g‘ri turibdimi?", "Yozuvlar tik ko‘rinsin")
        side = self._beside_picture()
        box = card(side)
        box.pack(fill="x")
        for text in ("Harflar yotib qolgan bo‘lsa, “Burish” tugmasini bosing.", "Suratni bossangiz, o‘sha joyi yaqinlashadi.",
                     "Surat yozuvni o‘qish uchun Google yoki Groq xizmatiga yuboriladi. Unda ism, telefon kabi shaxsiy ma’lumot bo‘lmasin."):
            row = plain(box)
            row.pack(fill="x", padx=20, pady=(12, 0))
            ctk.CTkLabel(row, text="", image=theme.icon("check", 17, theme.ACCENT)).pack(side="left", anchor="n", padx=(0, 10), pady=2)
            WrapLabel(row, text, 14).pack(side="left", fill="x", expand=True)
        self._tools = plain(box)
        self._tools.pack(fill="x", padx=20, pady=(16, 18))
        button(self._tools, "Javoblarni o‘qish", self._read_picture, kind="primary", icon="wand-sparkles", height=46).pack(fill="x")
        row = plain(self._tools)
        row.pack(fill="x", pady=(8, 0))
        button(row, "Burish", lambda: self.show_picture(picture.transpose(Image.Transpose.ROTATE_270)), icon="refresh-cw", height=40).pack(side="left", padx=(0, 8))
        button(row, "Boshqa surat", self._choose, kind="ghost", icon="image", height=40).pack(side="left")

    def _beside_picture(self) -> ctk.CTkFrame:
        """Chapda surat, qaytarilgani o‘ngdagi ustun."""
        self.app.player.stop()
        clear(self._stage)
        self._stage.update_idletasks()
        share = self._stage.winfo_width() / self._get_widget_scaling()
        pane = photo.PhotoPane(self._stage, self._picture, width=max(240, round(share * 0.38)))
        pane.pack_propagate(False)
        pane.pack(side="left", fill="y", padx=(2, 12))
        side = plain(self._stage)
        side.pack(side="left", fill="both", expand=True)
        return side

    def _read_picture(self) -> None:
        clear(self._tools)
        Busy(self._tools, "Yozuvingiz o‘qilmoqda…").pack()
        picture, engine, book = self._picture, self.app.engine, self._book
        self._run(lambda: engine.read_page(photo.to_jpeg(picture), book), self._was_read, lambda: self.show_picture(picture))

    def _was_read(self, found: list[dict]) -> None:
        if not found:
            self.app.toast("Suratda kitobning mashqi topilmadi. Mashq kodi va javoblar aniq ko‘rinadigan qilib qayta oling.", "bad")
            self.show_picture(self._picture)
            return
        self._read = {row["code"]: row for row in found}
        self.show_task(self._book.task(found[0]["code"]))

    # --- javoblar -----------------------------------------------------------------------------
    def show_task(self, task: Task, answers: dict[int, str] | None = None) -> None:
        """answers: qo‘lda kiritilganlari (tuzatishga qaytilganda), bo‘lmasa suratdan o‘qilganlari."""
        read = self._read.get(task.code, {"answers": {}, "unsure": []})
        self._task, self._turn, self._leave_to = task, object(), self.show_list
        order = list(self._read)
        self._show_head(f"{task.code}  {task.title}", "O‘qilgani to‘g‘rimi? Xatosini tuzatib, keyin tekshiring." if self._read else f"{task.name}{f', kitobning {task.page}-beti' if task.page else ''}. Javob: {task.advice}",
                        f"{order.index(task.code) + 1} / {len(order)} mashq" if len(order) > 1 and task.code in order else "")
        side = self._beside_picture() if self._picture else self._whole()
        self._foot = plain(side)
        self._foot.pack(side="bottom", fill="x", pady=(10, 0))
        self._body = scroll(side)
        self._body.pack(fill="both", expand=True)
        given = answers if answers is not None else read["answers"]
        self._rows = [AnswerRow(self._body, task, number, given.get(number, ""), number in read["unsure"] and answers is None, self._focused)
                      for number in range(1, len(task.items) + 1)]
        button(self._foot, "Tekshirish", self._check, kind="primary", icon="check", height=46, width=150).pack(side="right")
        self._target = next((row.entry for row in self._rows if row.entry), None)
        if self._target:
            UmlautBar(self._foot, self).pack(side="left")

    def _whole(self) -> ctk.CTkFrame:
        self.app.player.stop()
        clear(self._stage)
        side = plain(self._stage)
        side.pack(fill="both", expand=True)
        return side

    # UmlautBar harfni oxirgi bosilgan maydonga yozadi
    def _focused(self, entry: ctk.CTkEntry) -> None:
        self._target = entry

    def insert(self, place: str, text: str) -> None:
        self._target.insert(place, text)
        self._target.focus_set()

    # --- natija -------------------------------------------------------------------------------
    def _check(self) -> None:
        answers = {row.number: row.value for row in self._rows}
        if not any(answers.values()):
            self.app.toast("Avval javobingizni kiriting.")
            return
        self._marks = workbooks.check(self.db, self._task, answers)
        workbooks.save(self.db, self._book, self._task, self._marks)
        self.app.refresh_today()
        for row, mark in zip(self._rows, self._marks):
            row.show(mark, lambda one=mark, line=row: self._appeal(one, line))
        self._show_result()

    def _show_result(self) -> None:
        good, score, answers = sum(mark.ok for mark in self._marks), workbooks.score_of(self._marks), {mark.number: mark.given for mark in self._marks}
        clear(self._foot)
        self._show_head(f"{self._task.code}  {self._task.title}", "Natija. Xato savollar takrorlash ro‘yxatiga qo‘shildi." if good < len(self._marks) else "Natija. Hammasi to‘g‘ri!")
        label(self._foot, f"{good} / {len(self._marks)} to‘g‘ri", 20, theme.score_color(score), bold=True).pack(side="left", padx=(4, 14))
        codes = list(self._read) or [task.code for task in self._book.tasks]  # suratda bo‘lsa, faqat undagilari
        following = "".join(codes[codes.index(self._task.code) + 1:][:1])
        if following:
            button(self._foot, f"Keyingisi: {following}", lambda: self.show_task(self._book.task(following)), kind="primary", icon="arrow-right", height=44).pack(side="right")
        else:
            button(self._foot, "Mashqlar ro‘yxati", self.show_list, kind="primary", icon="list-checks", height=44).pack(side="right")
        button(self._foot, "Tuzatish", lambda: self.show_task(self._task, answers), kind="ghost", icon="pencil-line", height=44).pack(side="right", padx=8)

    def _appeal(self, mark: Mark, row: AnswerRow) -> None:
        """“Javobim ham to‘g‘ri”: AI qayta ko‘radi."""
        item, engine, level = self._task.items[mark.number - 1], self.app.engine, self._book.level

        def decided(opinion: dict) -> None:
            if opinion["ok"]:
                self._marks = [Mark(one.number, one.given, one.ok or one is mark, one.right, one.note) for one in self._marks]
                workbooks.accept(self.db, self._book, self._task, self._marks, mark.number)
                self._show_result()
            row.show(Mark(mark.number, mark.given, opinion["ok"], mark.right, opinion["note"]), None)

        self._run(lambda: engine.second_opinion(item, mark.given, level), decided, lambda: row.show(mark, lambda: self._appeal(mark, row)))


class LetterPick(ctk.CTkFrame):
    """a, b, c yoki +, − tugmalari. Tanlangani yana bosilsa, tanlov bekor bo‘ladi."""

    def __init__(self, parent, letters: list[str], command: Callable[[], None]) -> None:
        super().__init__(parent, fg_color=theme.SIDEBAR, corner_radius=10, width=0, height=0)
        self._letter, self._command = "", command
        self._buttons = {letter: button(self, letter.replace("-", "−"), lambda value=letter: self._press(value), kind="ghost", width=36, height=32,
                                        font=theme.font(15, bold=True)) for letter in letters}
        for one in self._buttons.values():
            one.pack(side="left", padx=2, pady=2)

    def get(self) -> str:
        return self._letter

    def set(self, letter: str) -> None:
        self._letter = letter
        for name, one in self._buttons.items():
            one.configure(fg_color=theme.ACCENT if name == letter else "transparent", hover_color=theme.ACCENT if name == letter else theme.HOVER,
                          text_color=theme.ON_ACCENT if name == letter else theme.MUTED)

    def close(self, color: str) -> None:
        """Tekshirildi: tanlangani shu rangda qoladi, boshqasi bosilmaydi."""
        for name, one in self._buttons.items():
            one.configure(state="disabled", fg_color=color if name == self._letter else "transparent",
                          text_color_disabled=theme.ON_ACCENT if name == self._letter else theme.FAINT)

    def _press(self, letter: str) -> None:
        self.set("" if letter == self._letter else letter)
        self._command()


class AnswerRow(ctk.CTkFrame):
    """Bitta savol: matni, javob maydoni (harf tugmalari yoki yozuv), tekshirilgach to‘g‘risi va izohi."""

    def __init__(self, parent, task: Task, number: int, given: str, unsure: bool, on_focus: Callable[[ctk.CTkEntry], None]) -> None:
        super().__init__(parent, fg_color=theme.CARD, corner_radius=12, border_width=2, border_color=theme.WARN if unsure else theme.CARD)
        self.pack(fill="x", padx=2, pady=4)
        self.number, self.entry, self._item = number, None, task.items[number - 1]
        self._letters = self._names(task)
        head = plain(self)
        head.pack(fill="x", padx=16, pady=(10, 4))
        label(head, f"{number}", 15, theme.ACCENT, bold=True, width=26).pack(side="left", anchor="n")
        if self._letters:
            self._pick = LetterPick(head, list(self._letters), self._name_choice)
            self._pick.pack(side="right", padx=(10, 0))
            letter = given.strip("()., ").lower().replace("−", "-").replace("–", "-")
            self._pick.set(letter if letter in self._letters else "")
        texts = plain(head)
        texts.pack(side="left", fill="x", expand=True)
        WrapLabel(texts, task.question(number), 15).pack(fill="x")
        self._chosen = WrapLabel(texts, "", 14, theme.MUTED)
        if not self._letters:
            self.entry = ctk.CTkEntry(self, height=38, font=theme.font(16), placeholder_text=task.advice)
            if given:
                self.entry.insert(0, given)
            self.entry.bind("<FocusIn>", lambda _event: on_focus(self.entry), add="+")
            self.entry.pack(fill="x", padx=(42, 16), pady=(0, 4)) if task.kind in SENTENCES else self.entry.pack(anchor="w", padx=(42, 16), pady=(0, 4))
            if task.kind not in SENTENCES:
                self.entry.configure(width=230)
        self._note = WrapLabel(self, "Aniq o‘qilmadi, tekshirib ko‘ring." if unsure else "", 13, theme.WARN)
        if unsure:
            self._note.pack(fill="x", padx=(42, 16))
        self._below = plain(self, height=6)
        self._below.pack(fill="x", padx=4, pady=(0, 4))
        self._name_choice()

    def _names(self, task: Task) -> dict[str, str]:
        """{harf: variant matni}. Yozma mashqda bo‘sh."""
        if task.kind == "truefalse":
            return {"+": "", "-": ""}
        if task.kind == "match":
            return {item.answers[0]: item.hint for item in sorted(task.items, key=lambda item: item.answers[0])}
        return dict(zip(workbooks.LETTERS, self._item.options)) if task.by_letter else {}

    def _name_choice(self) -> None:
        name = self._letters.get(self._pick.get(), "") if self._letters else ""
        self._chosen.configure(text=name)
        self._chosen.pack(fill="x") if name else self._chosen.pack_forget()

    @property
    def value(self) -> str:
        return (self.entry.get() if self.entry else self._pick.get()).strip()

    def show(self, mark: Mark, appeal: Callable[[], None] | None) -> None:
        color = theme.GOOD if mark.ok else theme.BAD
        self.configure(border_color=color)
        self._note.pack_forget()
        clear(self._below)
        if self.entry:
            self.entry.configure(state="disabled", text_color=color)
        else:
            self._pick.close(color)
        texts = plain(self._below)
        texts.pack(fill="x", padx=(38, 12), pady=(0, 6))
        if not mark.ok:
            WrapLabel(texts, mark.right if mark.given else f"Yozilmagan. Javobi: {mark.right}", 15, theme.GOOD, bold=True).pack(fill="x")
        if mark.note:
            WrapLabel(texts, mark.note, 14, theme.MUTED).pack(fill="x")
        if not mark.ok and mark.given and appeal and self._item.kind in ("translate", "order", "fix"):
            again = button(texts, "Javobim ham to‘g‘ri", kind="ghost", icon="circle-help", height=30, font=theme.font(13))
            again.configure(command=lambda: (again.configure(state="disabled", text="AI qayta ko‘ryapti…"), appeal()))
            again.pack(anchor="w")
