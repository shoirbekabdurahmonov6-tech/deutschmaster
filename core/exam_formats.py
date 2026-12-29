"""Goethe-Zertifikat imtihonlarining tuzilishi: bo‘limlar, Teil turlari, vaqt va o‘tish qoidasi.

Manba: Goethe-Institut namunaviy variantlari (Modellsatz) va o‘tkazish qoidalari (Durchführungsbestimmungen).
Yangi daraja: FORMATS ga qo‘shing, variantlarini data_seed/exam/<daraja>/ papkasiga yozing (fayl qoidasi core/exam.py da).
"""
from __future__ import annotations

from dataclasses import dataclass

from core.items import TRUE_FALSE


@dataclass(frozen=True)
class Teil:
    view: str  # ko‘rinishi: questions | ads | match | form | letter | speaking (ui/exam_parts.py)
    title: str
    note: str
    plays: int = 0  # yozuvni necha marta eshitish mumkin
    words: int = 0  # yozma ishda so‘raladigan so‘zlar soni
    joker: str = ""  # match: hech biri mos kelmasa tanlanadigan belgi
    labels: tuple[str, str] = ("Richtig", "Falsch")  # to‘g‘ri va noto‘g‘ri tugmalarining nomi
    criteria: tuple[tuple[str, int], ...] = ()  # yozma ish mezonlari va ballari. Bo‘sh: har band alohida baholanadi (A1)
    least: int = 0  # yozma ishda bundan kam so‘z yozilsa, rasmiy qoidaga ko‘ra 0 ball
    scale: tuple[float, ...] = (1, 0.75, 0.5, 0.25, 0)  # A, B, C, D, E bahosi mezon ballining qancha qismini beradi

    @property
    def names(self) -> dict[str, str]:
        return dict(zip(TRUE_FALSE, self.labels))


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    uz: str
    minutes: int
    icon: str
    page: str  # shu ko‘nikma mashq qilinadigan sahifa (ui/registry.py)
    teile: tuple[Teil, ...]


@dataclass(frozen=True)
class Format:
    name: str
    rule: str  # o‘tish qoidasi, o‘quvchiga
    groups: tuple[tuple[str, ...], ...]  # har bir guruhning o‘rtacha natijasi alohida pass_score dan kam bo‘lmasin
    sections: tuple[Section, ...]
    pass_score: int = 60
    most: int = 100  # har bo‘limning sertifikatdagi eng ko‘p bali: A1 va A2 da 25, modulli imtihonlarda 100
    nonstop: tuple[str, ...] = ()  # to‘liq imtihonda orasida tanaffus berilmaydigan bo‘limlar
    grades: tuple[tuple[int, str, str], ...] = (  # (eng kam ball, nemischa baho, o‘zbekcha baho)
        (90, "sehr gut", "a’lo"), (80, "gut", "yaxshi"), (70, "befriedigend", "qoniqarli"), (60, "ausreichend", "yetarli"))

    def section(self, section_id: str) -> Section:
        return next(section for section in self.sections if section.id == section_id)

    @property
    def minutes(self) -> int:
        return sum(section.minutes for section in self.sections)

    def grade(self, score: int) -> tuple[str, str]:
        return next(((german, uzbek) for least, german, uzbek in self.grades if score >= least), ("nicht bestanden", "hali o‘tmadi"))


def _hoeren(minutes: int, *teile: Teil) -> Section:
    return Section("hoeren", "Hören", "Eshitish", minutes, "headphones", "listening", teile)


def _lesen(minutes: int, *teile: Teil) -> Section:
    return Section("lesen", "Lesen", "O‘qish", minutes, "book-open", "course", teile)


def _schreiben(minutes: int, page: str, *teile: Teil) -> Section:
    return Section("schreiben", "Schreiben", "Yozish", minutes, "pencil-line", page, teile)


def _sprechen(minutes: int, *teile: Teil) -> Section:
    return Section("sprechen", "Sprechen", "Gapirish", minutes, "mic", "speaking", teile)


ABC = "Was ist richtig? a, b oder c?"
JA_NEIN = ("Ja", "Nein")
A2_TEXT = (("Aufgabenerfüllung", 5), ("Sprache", 5))
A2_SCALE = (1, 0.7, 0.4, 0.1, 0)  # 5; 3,5; 2; 0,5; 0 ball
B1_TEXT = (("Erfüllung", 10), ("Kohärenz", 10), ("Wortschatz", 10), ("Strukturen", 10))
B1_SHORT_TEXT = (("Erfüllung", 5), ("Kohärenz", 5), ("Wortschatz", 5), ("Strukturen", 5))
B2_FORUM = (("Erfüllung", 15), ("Kohärenz", 15), ("Wortschatz", 15), ("Strukturen", 15))
B2_MESSAGE = (("Erfüllung", 10), ("Kohärenz", 10), ("Wortschatz", 10), ("Strukturen", 10))
MODULES = (("lesen",), ("hoeren",), ("schreiben",), ("sprechen",))
MODULE_RULE = "To‘rtta modul alohida baholanadi, har biridan kamida 60 ball kerak."

FORMATS = {
    "A1": Format(
        name="Goethe-Zertifikat A1: Start Deutsch 1",
        rule="O‘tish uchun 100 balldan 60 ball kerak.",
        groups=(("hoeren", "lesen", "schreiben", "sprechen"),),
        most=25,
        nonstop=("hoeren", "lesen", "schreiben"),
        sections=(
            _hoeren(
                20,
                Teil("questions", ABC, "Qisqa suhbatni tinglang va to‘g‘ri javobni tanlang. Har suhbat 2 marta eshitiladi.", 2),
                Teil("questions", "Richtig oder falsch?", "E’lonni tinglang: gap to‘g‘rimi yoki noto‘g‘rimi? Har e’lon faqat 1 marta eshitiladi.", 1),
                Teil("questions", ABC, "Telefondagi xabarni tinglang va to‘g‘ri javobni tanlang. Har xabar 2 marta eshitiladi.", 2),
            ),
            _lesen(
                25,
                Teil("questions", "Lesen Sie die Texte. Richtig oder falsch?", "Ikki xatni o‘qing: gaplar to‘g‘rimi yoki noto‘g‘rimi?"),
                Teil("ads", "Wo finden Sie Informationen? a oder b?", "Har vaziyatga mos saytni tanlang."),
                Teil("questions", "Lesen Sie die Schilder. Richtig oder falsch?", "E’lon va yozuvlarni o‘qing: gap to‘g‘rimi yoki noto‘g‘rimi?"),
            ),
            _schreiben(
                20, "email",
                Teil("form", "Füllen Sie das Formular aus.", "Matndan ma’lumotni topib, blankadagi 5 ta bo‘sh katakni to‘ldiring."),
                Teil("letter", "Schreiben Sie zu jedem Punkt ein bis zwei Sätze.", "Taxminan 30 ta so‘z yozing. Murojaat va xayrlashuvni ham unutmang.",
                     words=30),
            ),
            _sprechen(
                15,
                Teil("speaking", "Sich vorstellen", "O‘zingizni tanishtiring, keyin imtihon oluvchining ikki savoliga javob bering."),
                Teil("speaking", "Um Informationen bitten und Informationen geben", "Kartochkadagi so‘z bilan savol bering va berilgan savolga javob ayting."),
                Teil("speaking", "Bitten formulieren und darauf reagieren", "Kartochkaga qarab iltimos qiling va sizdan so‘ralgan iltimosga javob bering."),
            ),
        ),
    ),
    "A2": Format(
        name="Goethe-Zertifikat A2",
        rule="O‘tish uchun 100 balldan 60 ball kerak: yozma bo‘limlardan kamida 45, gapirishdan kamida 15.",
        groups=(("lesen", "hoeren", "schreiben"), ("sprechen",)),
        most=25,
        nonstop=("lesen", "hoeren", "schreiben"),
        sections=(
            _lesen(
                30,
                Teil("questions", ABC, "Gazeta maqolasini o‘qing va to‘g‘ri javobni tanlang."),
                Teil("questions", "In welchen Stock gehen Sie?", "Do‘kondagi ma’lumot taxtasini o‘qing: kerakli narsa qaysi qavatda?"),
                Teil("questions", ABC, "Xatni o‘qing va to‘g‘ri javobni tanlang."),
                Teil("match", "Welche Anzeige passt zu welcher Person?", "Har odamga mos e’lonni toping. Bittasiga hech qaysi e’lon mos kelmaydi: X.",
                     joker="X"),
            ),
            _hoeren(
                30,
                Teil("questions", ABC, "Radio, telefon xabari yoki e’lonni tinglang. Har biri 2 marta eshitiladi.", 2),
                Teil("match", "Was passiert an welchem Tag?", "Suhbatni tinglang: qaysi kuni nima bo‘ladi? Suhbat faqat 1 marta eshitiladi.", 1),
                Teil("questions", ABC, "Qisqa suhbatni tinglang va to‘g‘ri javobni tanlang. Har suhbat faqat 1 marta eshitiladi.", 1),
                Teil("questions", "Ja oder Nein?", "Radio intervyusini tinglang: gap to‘g‘rimi? Intervyu 2 marta eshitiladi.", 2, labels=JA_NEIN),
            ),
            _schreiben(
                30, "email",
                Teil("letter", "Schreiben Sie eine SMS (20–30 Wörter).", "Do‘stingizga qisqa xabar yozing. Uchala bandni ham yoriting.",
                     words=25, criteria=A2_TEXT, least=10, scale=A2_SCALE),
                Teil("letter", "Schreiben Sie eine E-Mail (30–40 Wörter).", "Rasmiyroq xat yozing. Uchala bandni yoriting, murojaat va xayrlashuvni unutmang.",
                     words=35, criteria=A2_TEXT, least=15, scale=A2_SCALE),
            ),
            _sprechen(
                15,
                Teil("speaking", "Fragen zur Person", "Kartochkadagi so‘z bilan savol bering va sizga berilgan savollarga javob ayting."),
                Teil("speaking", "Von sich erzählen", "Kartochkadagi savol haqida o‘zingizdan gapirib bering."),
                Teil("speaking", "Gemeinsam etwas planen", "Hamrohingiz bilan reja tuzing: taklif bering va uning gapiga javob ayting."),
            ),
        ),
    ),
    "B1": Format(
        name="Goethe-Zertifikat B1",
        rule=MODULE_RULE,
        groups=MODULES,
        sections=(
            _lesen(
                65,
                Teil("questions", "Richtig oder falsch?", "Blogdagi matnni o‘qing: gaplar to‘g‘rimi yoki noto‘g‘rimi? Tavsiya: 10 daqiqa."),
                Teil("questions", ABC, "Ikkita gazeta matnini o‘qing va to‘g‘ri javobni tanlang. Tavsiya: 20 daqiqa."),
                Teil("match", "Welche Anzeige passt zu welcher Situation?",
                     "Har vaziyatga mos e’lonni toping. Bittasiga mos e’lon yo‘q: 0. Tavsiya: 10 daqiqa.", joker="0"),
                Teil("questions", "Ist die Person dafür? Ja oder Nein?", "O‘quvchilar fikrini o‘qing: bu odam tarafdormi? Tavsiya: 15 daqiqa.", labels=JA_NEIN),
                Teil("questions", ABC, "Qoida yoki yo‘riqnomani o‘qing va to‘g‘ri javobni tanlang. Tavsiya: 10 daqiqa."),
            ),
            _hoeren(
                40,
                Teil("questions", "Richtig oder falsch? a, b oder c?", "5 ta qisqa matn, har biriga 2 ta savol. Har matn 2 marta eshitiladi.", 2),
                Teil("questions", ABC, "Ekskursiya yoki ma’ruzani tinglang. Yozuv faqat 1 marta eshitiladi.", 1),
                Teil("questions", "Richtig oder falsch?", "Ikki kishining suhbatini tinglang. Yozuv faqat 1 marta eshitiladi.", 1),
                Teil("questions", "Wer sagt was?", "Radiodagi bahsni tinglang: bu fikr kimniki? Yozuv 2 marta eshitiladi.", 2),
            ),
            _schreiben(
                60, "email",
                Teil("letter", "Schreiben Sie eine E-Mail (circa 80 Wörter).", "Do‘stingizga xat yozing. Hamma bandni yoriting. Tavsiya: 20 daqiqa.",
                     words=80, criteria=B1_TEXT),
                Teil("letter", "Schreiben Sie Ihre Meinung (circa 80 Wörter).", "Forumdagi fikrga javoban o‘z fikringizni yozing va asoslang. Tavsiya: 25 daqiqa.",
                     words=80, criteria=B1_TEXT),
                Teil("letter", "Schreiben Sie eine E-Mail (circa 40 Wörter).", "Rasmiy, muloyim xat yozing. Murojaat va xayrlashuvni unutmang. Tavsiya: 15 daqiqa.",
                     words=40, criteria=B1_SHORT_TEXT),
            ),
            _sprechen(
                15,
                Teil("speaking", "Gemeinsam etwas planen", "Hamrohingiz bilan reja tuzing: taklif bering, uning gapiga javob ayting, sababini tushuntiring."),
                Teil("speaking", "Ein Thema präsentieren", "Mavzu bo‘yicha 5 qismli taqdimot qiling. Har qismda 3–4 gap ayting."),
                Teil("speaking", "Über ein Thema sprechen", "Hamrohingiz taqdimotiga fikr bildiring, savol bering va o‘zingizga berilgan savollarga javob ayting."),
            ),
        ),
    ),
    "B2": Format(
        name="Goethe-Zertifikat B2",
        rule=MODULE_RULE,
        groups=MODULES,
        sections=(
            _lesen(
                65,
                Teil("match", "Welche Aussage passt zu welcher Person?", "Forumdagi 4 kishining fikrini o‘qing: bu gap kimga mos? Bir odam bir necha marta "
                     "tanlanishi mumkin. Tavsiya: 18 daqiqa."),
                Teil("match", "Welcher Satz passt in die Lücke?", "Maqoladagi bo‘sh joylarga mos gapni tanlang. Ikkita gap ortiqcha. Tavsiya: 12 daqiqa."),
                Teil("questions", ABC, "Maqolani o‘qing va to‘g‘ri javobni tanlang. Tavsiya: 12 daqiqa."),
                Teil("match", "Welche Äußerung passt zu welcher Überschrift?", "Har sarlavhaga mos fikrni toping. Ikkita fikr ortiqcha. Tavsiya: 12 daqiqa."),
                Teil("match", "Welche Überschrift passt zu welchem Abschnitt?", "Qoidaning har bandiga mos sarlavhani tanlang. Tavsiya: 6 daqiqa."),
            ),
            _hoeren(
                40,
                Teil("questions", "Richtig oder falsch? a, b oder c?", "5 ta suhbat yoki xabar, har biriga 2 ta savol. Har biri faqat 1 marta eshitiladi.", 1),
                Teil("questions", ABC, "Mutaxassis bilan intervyuni tinglang. Yozuv 2 marta eshitiladi.", 2),
                Teil("questions", "Wer sagt das?", "Radiodagi suhbatni tinglang: bu fikr kimniki? Yozuv faqat 1 marta eshitiladi.", 1),
                Teil("questions", ABC, "Ma’ruzani tinglang va to‘g‘ri javobni tanlang. Yozuv 2 marta eshitiladi.", 2),
            ),
            _schreiben(
                75, "essay",
                Teil("letter", "Schreiben Sie einen Forumsbeitrag (circa 150 Wörter).", "Fikringizni asoslang, 4 ta bandning hammasini yoriting. Kirish, asosiy "
                     "qism va xulosa bo‘lsin. Tavsiya: 50 daqiqa.", words=150, criteria=B2_FORUM),
                Teil("letter", "Schreiben Sie eine Nachricht (circa 100 Wörter).", "Rahbaringizga rasmiy xabar yozing. 4 ta bandning hammasini yoriting. "
                     "Tavsiya: 25 daqiqa.", words=100, criteria=B2_MESSAGE),
            ),
            _sprechen(
                15,
                Teil("speaking", "Einen Vortrag halten", "Mavzu bo‘yicha taxminan 4 daqiqa gapiring, keyin tinglovchining savoliga javob bering."),
                Teil("speaking", "Eine Diskussion führen", "Bahsda o‘z fikringizni himoya qiling: suhbatdoshning gapiga javob bering, oxirida xulosa ayting."),
            ),
        ),
    ),
}
