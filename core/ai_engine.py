"""AI bilan bajariladigan o‘quv vazifalari. Har bir funksiya: prompt + sxema -> tekshirilgan natija.

Matnlar prompts/ papkasida, javob shakllari schemas.py da, HTTP qismi ai_client.py da.
Barcha funksiyalar sekin (tarmoq), shuning uchun ularni faqat TaskRunner orqali chaqiring.
"""
from __future__ import annotations

import re
from string import Template
from typing import Sequence

from core import answers, checkpoint, config, content, exam, exercises, lexicon, own_words, schemas, sentences, srs, translation, tutor
from core.ai_client import AIClient, AIError, make_error
from core.workbooks import Workbook
from core.course import Lesson
from core.exam import Attempt, Part, Teil
from core.items import Item
from core.videos import Unit

HISTORY_LIMIT = 12  # suhbatdan AI ga yuboriladigan oxirgi xabarlar soni (bepul token limiti uchun)


def load_prompt(prompt_name: str, /, **values: object) -> str:
    template = Template((config.PROMPTS_DIR / f"{prompt_name}.md").read_text(encoding="utf-8"))
    return template.substitute({key: str(value) for key, value in values.items()})


class AIEngine:
    def __init__(self, client: AIClient) -> None:
        self.client = client

    # --- ovozli ustoz ----------------------------------------------------------
    def transcribe(self, wav: bytes, target_lang: str, speech_lang: str = "auto", hint_words: list[str] = ()) -> str:
        """Nutqni matnga aylantiradi.

        speech_lang: “auto” — o‘zbekcha va o‘rganilayotgan til aralash bo‘lishi mumkin, aks holda faqat shu til.
        hint_words faqat til aniq bo‘lganda beriladi: aralash nutqda ular o‘zbekcha gapni nemischaga burib yuboradi.
        """
        languages = [speech_lang] if speech_lang != "auto" else list(dict.fromkeys(("uz", target_lang)))
        names = " and ".join(content.LANGUAGE_EN[code] for code in languages)
        vocabulary = list(hint_words) if len(languages) == 1 else []
        versions = self.client.transcribe(wav, languages, vocabulary, load_prompt("transcribe", languages=names), schemas.TRANSCRIPT)
        if len(versions) == 1 or not all(versions):
            return next(filter(None, versions), "")
        return self._pick_transcript(dict(zip(languages, versions)), target_lang)

    def _pick_transcript(self, versions: dict[str, str], target_lang: str) -> str:
        """Whisper bitta yozuvni ikki tilda eshitgan bo‘lsa, ma’noli variantni tanlaydi yoki ularni birlashtiradi."""
        lines = "\n".join(f"Forced into {content.LANGUAGE_EN[code]}: {text}" for code, text in versions.items())
        system = load_prompt("transcribe_pick", target_lang=content.LANGUAGE_EN[target_lang])
        try:
            answer = self.client.ask_json("tutor", system, [{"role": "user", "text": lines}], schemas.TRANSCRIPT, max_tokens=500)
        except AIError:
            return versions[target_lang]
        return str(answer.get("text", "")).strip() or versions[target_lang]

    def tutor_reply(self, history: list[dict], *, tutor_id: str, level: str, target_lang: str, explain_lang: str, practice: list[dict],
                    said: list[dict] = (), learned: list[dict] = (), known_grammar: list[str] = (), lesson: Lesson | None = None,
                    unit: Unit | None = None) -> dict:
        """Ustozning javobi: doim ikki tilda, oxirida bitta savol (tuzilishi core/tutor.py da).

        history: {"role", "text"}, ustoz xabarida “example” (oldingi javobning shu maydoni) ham tursa, yordam so‘ralganda o‘sha namuna beriladi.
        practice: suhbatda aytilishi kerak bo‘lgan so‘zlar, ustoz avval birinchisini so‘raydi, gapga yopishmasa boshqasini tanlaydi. said: aytib bo‘linganlari.
        learned, known_grammar, lesson: kursda nimalar o‘tilgan, ustoz shu doirada gapiradi. unit: suhbat kursining mavzusi.

        Qaytadi: {"parts", "segments", "text", "example", "asked", "helped", "correction", "new_words", "used", "missed"}.
        asked: savolga javob berish uchun kerak so‘zning id si yoki 0. helped: “step”, “full” yoki bo‘sh.
        """
        who, language = config.tutor(tutor_id), content.LANGUAGE_EN[target_lang]
        meaning_lang = "" if target_lang == "uz" else explain_lang if explain_lang != target_lang else "uz"
        lesson_block = unit_block = course_block = vocab_block = now_block = ""
        if lesson:
            lesson_block = load_prompt("tutor_lesson", number=lesson.number, title=f"{lesson.title_de} ({lesson.title})", grammar=lesson.grammar, talk=lesson.talk)
        if unit:
            unit_block = load_prompt("tutor_unit", title=f"{unit.title_de} ({unit.title})", phrases="; ".join(german for german, _uzbek in unit.phrases) or "none")
        if known_grammar:
            course_block = load_prompt("tutor_course", level=level, known="; ".join(known_grammar), target_lang=language,
                                       learned="; ".join(map(srs.headword, learned)) or "none yet", lesson_block=f"{lesson_block}{unit_block}")
        if practice:
            heard = {word["id"] for word in lexicon.words_in(history[-1]["text"], practice)}
            left = [word for word in practice if word["id"] not in heard]
            aim = _with_meaning(left[0]) if left else "none, all of them have been said: just go on with the talk"
            vocab_block = load_prompt("tutor_vocab", words="; ".join(map(_with_meaning, practice)), aim=aim,
                                      said="; ".join(map(srs.headword, said)) or "none yet")
        wanted, example = tutor.help_wanted(history, tutor_id), tutor.last_example(history)
        if wanted:
            now_block = load_prompt(f"tutor_now_{wanted}", example=f"“{example['text']}” ({example['meaning']})" if example else "(build one yourself)")
        names = {"target_lang": language, "meaning_lang": content.LANGUAGE_EN.get(meaning_lang, "")}
        system = load_prompt(
            "tutor",
            name=who["name"],
            gender="woman" if who["gender"] == "female" else "man",
            persona=load_prompt(f"persona_{who['persona']}"),
            target_lang=language,
            explain_lang=content.LANGUAGE_EN[explain_lang],
            level=level,
            languages_block=load_prompt("tutor_two_languages" if meaning_lang else "tutor_one_language", **names),
            meaning_rule=f"meaning is the same sentence in {names['meaning_lang']}, never empty." if meaning_lang else "meaning stays empty.",
            help_block=load_prompt(f"tutor_help_{who['help']}"),
            course_block=course_block,
            vocab_block=vocab_block,
            now_block=now_block,
        )
        recent = [{"role": message["role"], "text": message["text"]} for message in history[-HISTORY_LIMIT:]]
        while recent and recent[0]["role"] != "user":
            recent = recent[1:]
        reply = self.client.ask_json("tutor", system, recent, schemas.TUTOR, effort="low", max_tokens=1600)
        lines = [found for line in reply.get("lines", [])[:3] if (found := tutor.pair(line, speakable, target_lang))["text"]]
        question, answer = (tutor.pair(reply.get(name), speakable, target_lang) for name in ("question", "example"))
        lines = tutor.helped_lines(lines, example, wanted)
        if not lines and not question["text"]:
            raise make_error("bad_json")
        if meaning_lang:
            self._add_meanings([found for found in (*lines, question, answer) if found["text"] and not found["meaning"]], names)
        parts = [{"kind": tutor.LINE, **line} for line in lines]
        if explained := speakable(str(reply.get("explain") or "")):
            parts.append({"kind": tutor.EXPLAIN, "text": explained, "meaning": ""})
        if question["text"]:
            parts.append({"kind": tutor.QUESTION, **tutor.one_question(question)})
        fix = reply.get("correction") or {}
        used, missed = _spoken_words(practice, recent[-1]["text"], reply)
        return {
            "parts": parts,
            "segments": tutor.segments(parts, target_lang, meaning_lang, explain_lang),
            "text": tutor.as_text(parts),
            "example": answer if answer["text"] and question["text"] else None,
            "asked": next((word["id"] for word in practice if srs.headword(word) == _named(reply.get("asks_for"))), 0),
            "helped": wanted,
            "correction": {key: str(fix.get(key, "")).strip() for key in ("you_said", "correct", "why")} if fix.get("has_error") and fix.get("correct") else None,
            "new_words": [w for w in map(valid_word, reply.get("new_words", [])[:3]) if w] if target_lang == "de" else [],
            "used": [word["id"] for word in used],
            "missed": [] if wanted else [word["id"] for word in missed],  # yordam so‘rash xato emas: so‘z suhbatda yana so‘raladi
        }

    def _add_meanings(self, found: list[dict], names: dict[str, str]) -> None:
        """AI ma’nosini yozmay qoldirgan gaplar bitta qisqa so‘rov bilan tarjima qilinadi. Bo‘lmasa, suhbat to‘xtamaydi: gapning o‘zi ko‘rinadi."""
        if not found:
            return
        system = load_prompt("tutor_meanings", **names)
        lines = "\n".join(f"{number}. {one['text']}" for number, one in enumerate(found, 1))
        try:
            items = self.client.ask_json("sentence", system, [{"role": "user", "text": lines}], schemas.MEANINGS, effort="low", max_tokens=700).get("items", [])
        except AIError:
            return
        if len(items) == len(found):
            for one, meaning in zip(found, items):
                one["meaning"] = speakable(re.sub(r"^\d+\.\s*", "", str(meaning)))

    # --- gap tuzish --------------------------------------------------------------
    def make_sentence(self, level: str, lesson: int, words: list[dict], grammar: str = "") -> dict:
        """Tayyor bazada gap qolmaganda yangisini tuzadi (core/sentences.py). O‘tilmagan so‘z ishlatilgan gap qabul qilinmaydi.

        words: gapda ishlatilishi kerak bo‘lgan so‘zlar. Natijaga sentences.with_words() lug‘at so‘zlarini qo‘shadi.
        """
        names = [srs.headword(word) for word in words]
        system = load_prompt("sentence_make", level=level, words="; ".join(names), grammar=grammar or "free choice from what the learner knows",
                             known="; ".join(sentences.known_words(level, lesson)))
        task = self.client.ask_json("sentence", system, [{"role": "user", "text": "Create the exercise now."}],
                                    schemas.SENTENCE_TASK, effort="low", max_tokens=700)
        uz, de = str(task.get("uz", "")).strip(), str(task.get("de", "")).strip()
        strange = sentences.untaught(uz, de, level, lesson, words)
        if not uz or not de or strange:
            raise AIError("bad_json", f"AI o‘tilmagan so‘z ishlatdi: {', '.join(strange)}." if strange else "AI javobi buzilib keldi.")
        return {"uz": uz, "de": de, "answers": [de], "hint": str(task.get("hint", "")).strip(), "note": "", "left": 0}

    def check_sentence(self, task: dict, answer: str, level: str, from_mic: bool = False) -> dict:
        """Namunaga mos javob darhol qabul qilinadi, boshqasini AI tahlil qiladi. AI javob bermasa, namunadan farqi aytiladi.

        Qaytadi: {"status", "message", "natural", "wrong_words"}, AI tahlili bo‘lsa yana artikel, wortstellung, verb, kasus: {"ok", "note"}.
        """
        quick = sentences.check(task, answer)
        if quick["status"] != "wrong" or not self.client.has_any_key():
            return quick
        try:
            return self.analyse_sentence(task, answer, level, from_mic)
        except AIError as error:
            return {**quick, "message": f"{quick['message']} AI tahlili olinmadi: {error}".strip()}

    def analyse_sentence(self, task: dict, answer: str, level: str, from_mic: bool = False) -> dict:
        system = load_prompt("sentence_check", level=level, uz=task["uz"], reference=" / ".join(task["answers"]),
                             words="; ".join(task["words"]), from_mic="yes" if from_mic else "no")
        text = f"Learner's translation: {answers.polish(answer, task['de'])}"
        result = self.client.ask_json("sentence", system, [{"role": "user", "text": text}], schemas.SENTENCE_CHECK, effort="low", max_tokens=1300)
        if result.get("status") not in ("correct", "minor", "wrong"):
            raise make_error("bad_json")
        empty = {"ok": True, "note": ""}
        for area in schemas.SENTENCE_AREAS:
            result[area] = {**empty, **(result.get(area) or {})}
        result["natural"] = result.get("natural") or task["de"]
        result["wrong_words"] = [word for word in task["words"] if word in result.get("wrong_words", [])]
        if result["status"] == "wrong" and not result["wrong_words"] and all(result[area]["ok"] for area in schemas.SENTENCE_AREAS):
            result["status"] = "minor"  # grammatika ham, so‘zlar ham joyida: qolgani mayda narsa
        return {**result, "message": ""}

    def second_opinion(self, item: Item, answer: str, level: str) -> dict:
        """“Javobim ham to‘g‘ri”: ilova rad etgan javobni AI qayta ko‘radi. {"ok", "note"}"""
        system = load_prompt("second_opinion", level=level, title=item.title, task=item.prompt, reference=" / ".join(item.answers))
        text = f"Learner's answer: {answers.polish(answer, item.answers[0]) if item.kind != 'fill' else answer}"
        result = self.client.ask_json("sentence", system, [{"role": "user", "text": text}], schemas.NOTE, effort="low", max_tokens=500)
        return {"ok": bool(result.get("ok")), "note": str(result.get("note", "")).strip()}

    # --- foydalanuvchining o‘z so‘zlari (core/own_words.py) -------------------------------
    def find_word(self, text: str, level: str, topic: str) -> dict | None:
        """Videoda eshitilgan, balki xato yozilgan so‘zning lug‘at yozuvi, misoli bilan. Bunday so‘z bo‘lmasa None."""
        result = self.client.ask_json("sentence", load_prompt("own_word", level=level, topic=topic), [{"role": "user", "text": text}],
                                      schemas.OWN_WORD, effort="low", max_tokens=600)
        found = valid_word(result) if result.get("found") else None
        if found is None:
            return None
        forms = str(result.get("forms", "")).strip() if found["pos"] == "v" else ""
        word = {"level": level, "topic": "", **found, "forms": forms}
        example, meaning = (str(result.get(key, "")).strip() for key in ("example_de", "example_uz"))
        fits = bool(example and meaning and lexicon.words_in(example, [word]))
        return {**word, "example_de": example if fits else "", "example_uz": meaning if fits else ""}

    def make_own_items(self, lesson: Lesson, words: list[dict]) -> list[dict]:
        """Darsning tayyor mashqlariga o‘xshash, lekin shu so‘zlar bilan tuzilgan savollar. Tekshirilmagan: own_words.prepare() saralaydi."""
        ready = "\n".join(f"{number} | {exercise.kind} | {exercise.title}\n" + "\n".join(f"   {_as_line(item)}" for item in exercise.items)
                          for number, exercise in own_words.usable(lesson))
        system = load_prompt("own_items", level=lesson.level, title=f"{lesson.title_de} ({lesson.title})", grammar=lesson.grammar,
                             words="\n".join(f"- {srs.full_form(word)} ({word['uz']})" for word in words), exercises=ready,
                             known="; ".join(sentences.known_words(lesson.level, lesson.number)))
        result = self.client.ask_json("generate", system, [{"role": "user", "text": "Write the items now."}], schemas.OWN_ITEMS, effort="medium", max_tokens=3000)
        return [item for item in result.get("items", []) if isinstance(item, dict)]

    def solve_own_items(self, lesson: Lesson, items: list[Item]) -> list[bool]:
        """Savollarni javobini ko‘rsatmasdan ikkinchi marta yechdiradi. True: gap to‘g‘ri va tabiiy, topilgan javob ham bir xil."""
        lines = "\n".join(f"{number}. {_as_question(item)}" for number, item in enumerate(items, 1))
        system = load_prompt("own_items_solve", level=lesson.level, grammar=lesson.grammar)
        result = self.client.ask_json("evaluate", system, [{"role": "user", "text": lines}], schemas.OWN_ITEMS_SOLVED, effort="medium", max_tokens=2000)
        solved = {one.get("number"): one for one in result.get("items", [])}
        return [bool((found := solved.get(number, {})).get("good")) and exercises.check(item, str(found.get("answer", "")).strip()).status == "correct"
                for number, item in enumerate(items, 1)]

    # --- dars oxirida o‘zi haqida yozgani (core/flow.py) ------------------------------------
    def review_own(self, lesson: Lesson, prompts: Sequence[str], text: str) -> dict:
        """{"corrected", "mistakes": [{"original", "corrected", "why"}], "praise"}. Ball qo‘yilmaydi: bosqich talabini flow.check_own tekshiradi."""
        system = load_prompt("own_text", level=lesson.level, title=lesson.title_de, grammar=lesson.grammar, prompts="\n".join(f"- {one}" for one in prompts),
                             words="; ".join(srs.full_form(word) for word in lesson.words))
        result = self.client.ask_json("evaluate", system, [{"role": "user", "text": text}], schemas.OWN_TEXT, effort="low", max_tokens=1500)
        corrected = str(result.get("corrected", "")).strip()
        if not corrected:
            raise make_error("bad_json")
        mistakes = [{key: str(one.get(key, "")).strip() for key in ("original", "corrected", "why")} for one in result.get("mistakes", []) if isinstance(one, dict)]
        mistakes = [one for one in mistakes if one["corrected"] and lexicon.tokens(one["original"]) != lexicon.tokens(one["corrected"])]
        return {"corrected": corrected, "mistakes": mistakes[:6], "praise": str(result.get("praise", "")).strip()}

    # --- mashqlar kitobi (core/workbooks.py) -----------------------------------------------------
    def read_page(self, jpeg: bytes, book: Workbook) -> list[dict]:
        """Suratdagi yozilgan javoblar: [{"code", "answers": {savol raqami: yozilgani}, "unsure": [raqamlar]}], kitobdagi tartibda.

        Kalit AI ga berilmaydi: u faqat yozuvni o‘qiydi, to‘g‘ri-noto‘g‘rini workbooks.check hal qiladi. O‘qilganini o‘quvchi tasdiqlashi kerak.
        """
        tasks = "\n".join(f"{task.code} | {task.kind} | {len(task.items)} | {task.title}" for task in book.tasks)
        result = self.client.read_image(jpeg, load_prompt("page_answers", tasks=tasks), schemas.PAGE_ANSWERS)
        found: dict[str, dict] = {}
        for one in result.get("tasks") or []:
            task = book.task(str(one.get("code", ""))) if isinstance(one, dict) else None
            if task is None:
                continue
            row = found.setdefault(task.code, {"code": task.code, "answers": {}, "unsure": []})
            for answer in one.get("answers") or []:
                number, text = answer.get("number"), str(answer.get("text", "")).strip()
                if isinstance(number, int) and 1 <= number <= len(task.items) and text:
                    row["answers"][number] = text
                    if not answer.get("sure", True):
                        row["unsure"].append(number)
        order = [task.code for task in book.tasks]
        return sorted((row for row in found.values() if row["answers"]), key=lambda row: order.index(row["code"]))

    # --- email va esse -------------------------------------------------------------
    def make_writing_task(self, kind: str, level: str, group: str, avoid: list[str]) -> dict:
        spec = content.LEVEL_SPECS[level]
        groups = content.EMAIL_SITUATIONS if kind == "email" else content.ESSAY_THEMES
        system = load_prompt(f"writing_{kind}", level=level, situation=groups[group], avoid="; ".join(avoid[:8]) or "none",
                             words_target=spec.email_words if kind == "email" else spec.essay_words)
        task = self.client.ask_json("generate", system, [{"role": "user", "text": "Create the task now."}],
                                    schemas.WRITING_TASK, effort="low", max_tokens=1600)
        if not task.get("situation_de") or not task.get("points"):
            raise make_error("bad_json")
        task["phrases"] = task.get("phrases", [])[:5]
        return {**task, "id": "", "level": level, "group": group}

    def grade_writing(self, kind: str, task: dict, text: str, level: str, words_target: int, words_actual: int) -> dict:
        criteria = content.EMAIL_CRITERIA if kind == "email" else content.ESSAY_CRITERIA
        points = "\n".join(f"- {point['de']}" for point in task["points"])
        checks_rule = (
            "one entry per Leitpunkt, label = the Leitpunkt shortened in Uzbek, ok = handled in the text."
            if kind == "email" else
            "exactly three entries with the labels Einleitung, Hauptteil, Schluss, ok = that part exists and does its job."
        )
        system = load_prompt(
            "writing_grade", kind="e-mail" if kind == "email" else "opinion essay", level=level,
            task=f"{task['situation_de']}\nRegister: {task['register']}\n{points}",
            words_target=words_target, words_actual=words_actual, checks_rule=checks_rule,
            criteria="\n".join(f"- {c.id}: 0 to {c.max_score} points. {c.rubric}" for c in criteria),
        )
        grade = self.client.ask_json("evaluate", system, [{"role": "user", "text": text}],
                                     schemas.WRITING_GRADE, effort="medium", max_tokens=4200)
        return self._clean_grade(grade, criteria)

    @staticmethod
    def _clean_grade(grade: dict, criteria: tuple[content.Criterion, ...]) -> dict:
        given = {entry.get("id"): entry for entry in grade.get("scores", [])}
        if not any(criterion.id in given for criterion in criteria):
            raise make_error("bad_json")
        scores = []
        for criterion in criteria:
            entry = given.get(criterion.id, {})
            score = max(0, min(criterion.max_score, int(entry.get("score") or 0)))
            scores.append({"title": criterion.title, "score": score, "max": criterion.max_score, "comment": entry.get("comment", "")})
        # Umumiy ballni AI emas, dastur hisoblaydi: qo‘shishda xato bo‘lmaydi.
        return {
            "total": sum(item["score"] for item in scores),
            "scores": scores,
            "checks": grade.get("checks", []),
            "corrections": [c for c in grade.get("corrections", []) if c.get("original", "").strip() != c.get("corrected", "").strip()],
            "model_text": grade.get("model_text", "").strip(),
            "summary": grade.get("summary", "").strip(),
        }

    # --- imtihon ---------------------------------------------------------------------
    def grade_exam(self, attempt: Attempt, group: str) -> dict:
        """Imtihonning ochiq qismini baholaydi: bitta yozma ish yoki butun gapirish (attempt.waiting() dagi guruh). Ballar attempt ga yoziladi.

        A1 rasmiy shkala bo‘yicha har band alohida (to‘liq, yarim, yo‘q), keyingi darajalar mezonlar bo‘yicha A dan E gacha baholanadi.
        Qaytadi: {"summary": maslahat, "corrected": tuzatilgan matn}
        """
        level, units, letter = attempt.variant.level, attempt.waiting()[group], attempt.letter(group)
        if letter:
            grade, entries = self._grade_text(letter, attempt.answers[letter.key], attempt.teil(letter), level)
        else:
            answers = "\n".join(f"{number}. {unit.task.kind} | {'the learner hears' if unit.task.heard else 'card'}: {unit.task.card}\n"
                                f"   learner: {attempt.answers[unit.key]}" for number, unit in enumerate(units, 1))
            situation = "\n".join(part.text for part in attempt.variant.of(group) if part.text)
            name, shape = ("exam_speaking", schemas.EXAM_SPEAKING) if level == content.LEVELS[0] else ("exam_talk", schemas.EXAM_TALK)
            grade = self.client.ask_json("evaluate", load_prompt(name, level=level, answers=answers, situation=situation or "none"),
                                         [{"role": "user", "text": "Grade the answers now."}], shape, effort="low", max_tokens=3200)
            entries = grade.get("answers", [])
        for unit, entry in zip(units, _numbered(entries, len(units))):
            attempt.mark(unit, attempt.share(letter, entry["result"]), str(entry.get("comment", "")).strip(), str(entry.get("better", "")).strip())
        if letter and attempt.teil(letter).criteria and attempt.marks[units[0].key].points == 0:
            for unit in units:  # rasmiy qoida: topshiriq bajarilmagan bo‘lsa, matnga umuman ball berilmaydi
                attempt.mark(unit, 0, attempt.marks[unit.key].comment)
        return {"summary": str(grade.get("summary", "")).strip(), "corrected": str(grade.get("corrected", "")).strip()}

    def grade_letter(self, letter: Part, text: str, level: str) -> dict:
        """Oraliq imtihondagi yozma ish: {"share": bajarilgan ulushi (0–1), "marks": [(band, bahosi, izoh)], "corrected", "summary"}."""
        grade, entries = self._grade_text(letter, text, checkpoint.LETTER, level)
        marks = [(unit, entry["result"], str(entry.get("comment", "")).strip()) for unit, entry in zip(letter.units, _numbered(entries, len(letter.units)))]
        return {"share": sum(unit.most * exam.SHARES[result] for unit, result, _comment in marks) / sum(unit.most for unit in letter.units),
                "marks": [(unit.title, result, comment) for unit, result, comment in marks],
                "corrected": str(grade.get("corrected", "")).strip(), "summary": str(grade.get("summary", "")).strip()}

    def _grade_text(self, letter: Part, text: str, teil: Teil, level: str) -> tuple[dict, list[dict]]:
        points = "\n".join(f"{number}. {point}" for number, point in enumerate(letter.points, 1))
        message = [{"role": "user", "text": text}]
        if not teil.criteria:
            grade = self.client.ask_json("evaluate", load_prompt("exam_letter", level=level, situation=letter.text, points=points), message,
                                         schemas.EXAM_LETTER, effort="low", max_tokens=1600)
            return grade, [*grade.get("points", []), {"number": len(letter.units), "result": grade.get("form"), "comment": grade.get("form_comment", "")}]
        system = load_prompt("exam_text", level=level, title=teil.title, situation=letter.text, points=points or "none", words=teil.words,
                             count=len(text.split()), criteria="\n".join(f"{number}. {name}" for number, (name, _most) in enumerate(teil.criteria, 1)))
        grade = self.client.ask_json("evaluate", system, message, schemas.EXAM_TEXT, effort="low", max_tokens=2600)
        return grade, grade.get("criteria", [])

    # --- eshitish --------------------------------------------------------------------
    def make_listening(self, level: str, topic: str, scene: str, avoid: list[str]) -> dict:
        system = load_prompt("listening", level=level, topic=content.TOPICS[topic], scene=scene,
                             avoid="; ".join(avoid[:8]) or "none", words_target=content.LEVEL_SPECS[level].listening_words)
        data = self.client.ask_json("generate", system, [{"role": "user", "text": "Create the exercise now."}],
                                    schemas.LISTENING, effort="low", max_tokens=2600)
        lines = [{**line, "text": speakable(line.get("text", ""))} for line in data.get("lines", [])]
        lines = [line for line in lines if line["text"]]
        questions = [q for q in data.get("questions", []) if len(q.get("options", [])) >= 2 and 0 <= q.get("correct", -1) < len(q["options"])]
        if not lines or len(questions) < 3:
            raise make_error("bad_json")
        return {"id": "", "level": level, "group": topic, "title": data.get("title", ""), "intro": data.get("intro", ""),
                "lines": lines, "questions": questions[:4]}

    # --- tarjima arenasi ----------------------------------------------------------------
    def check_translation(self, text: translation.Text, answers_uz: list[str]) -> dict:
        """Butun matn bitta so‘rovda baholanadi: {"lines": [{"result", "comment", "better", "missed"}], "summary"}. missed: tushunilmagan nemischa so‘zlar."""
        lines = "\n".join(f"{number}. German: {line.de}\n   Model: {line.uz[0]}\n   Learner: {answer.strip() or '(empty)'}"
                          for number, (line, answer) in enumerate(zip(text.lines, answers_uz), 1))
        grade = self.client.ask_json("evaluate", load_prompt("translation_check", level=text.level, title=text.title, lines=lines),
                                     [{"role": "user", "text": "Check the translation now."}], schemas.TRANSLATION_CHECK, effort="low", max_tokens=2600)
        found = _numbered(grade.get("lines", []), len(text.lines), translation.RESULTS)
        return {"lines": [{"result": entry["result"], "comment": str(entry.get("comment", "")).strip(), "better": str(entry.get("better", "")).strip(),
                           "missed": [str(word).strip() for word in entry.get("missed", []) if str(word).strip() in line.de] if entry["result"] != "full" else []}
                          for line, entry in zip(text.lines, found)],
                "summary": str(grade.get("summary", "")).strip()}

    # --- kutubxona -------------------------------------------------------------------
    def explain_word(self, word: str, sentence: str, level: str) -> dict:
        """Kitobdagi so‘zning shu gapdagi ma’nosi, lug‘at yozuvi ko‘rinishida. note: shakli haqida qisqa izoh, kerak bo‘lmasa bo‘sh."""
        result = self.client.ask_json("sentence", load_prompt("word", level=level), [{"role": "user", "text": f"Word: {word}\nSentence: {sentence}"}],
                                      schemas.WORD_NOTE, effort="low", max_tokens=600)
        if result.get("pos") == "n" and not result.get("article"):  # ism yoki joy nomi: artiklsiz ot
            result["pos"] = "x"
        found = valid_word(result)
        if found is None:
            raise make_error("bad_json")
        forms = str(result.get("forms", "")).strip() if found["pos"] == "v" else ""
        return {**found, "forms": forms, "note": str(result.get("note", "")).strip()}

    def translate(self, sentence: str, level: str) -> dict:
        """Bitta gapning tarjimasi: {"uz", "note"}."""
        result = self.client.ask_json("sentence", load_prompt("translate", level=level), [{"role": "user", "text": sentence}],
                                      schemas.TRANSLATION, effort="low", max_tokens=700)
        uz = str(result.get("uz", "")).strip()
        if not uz:
            raise make_error("bad_json")
        return {"uz": uz, "note": str(result.get("note", "")).strip()}


def _with_meaning(word: dict) -> str:
    """das Brot (non)"""
    return f"{srs.headword(word)} ({srs.meanings(word['uz'])[0]})"


def _named(name) -> str:
    """AI qaytargan so‘z nomi: “das Brot (non)” -> das Brot."""
    return str(name or "").partition(" (")[0].strip()


def _spoken_words(practice: list[dict], message: str, reply: dict) -> tuple[list[dict], list[dict]]:
    """O‘quvchi so‘nggi gapida to‘g‘ri ishlatgan va bilmagan so‘zlar. Shaklini ilovaning o‘zi ham taniydi: AI ko‘rmay qolsa ham sanaladi."""
    named = {field: set(map(_named, reply.get(field, []))) for field in ("learner_used", "learner_missed")}
    heard = {word["id"] for word in lexicon.words_in(message, practice)}
    missed = [word for word in practice if srs.headword(word) in named["learner_missed"]]
    used = [word for word in practice if word not in missed and (word["id"] in heard or srs.headword(word) in named["learner_used"])]
    return used, missed


def _as_line(item: Item) -> str:
    """Tayyor savol AI ga namuna sifatida: “Das ist ein Tisch. ___ Tisch ist groß. = *Der / Ein / Den”."""
    options = " / ".join(f"*{option}" if option in item.answers else option for option in item.options)
    return f"{item.prompt} = {options or item.answers[0]}{f'  # {item.note}' if item.note else ''}"


def _as_question(item: Item) -> str:
    """Javobi ko‘rinmaydigan savol. Tarjimada nemischasi ham beriladi: u ma’nosiga mosligi tekshiriladi."""
    title = item.title.removesuffix(f". {own_words.MARK}")
    if item.kind in ("order", "translate"):
        return f"Uzbek: {item.prompt} | German: {item.answers[0]}"
    if item.kind == "fix":
        return f"Sentence with a mistake: {item.prompt}"
    return f"[{title}] {item.prompt}" + (f" | options: {' / '.join(sorted(item.options))}" if item.options else "")


def _numbered(entries: list[dict], count: int, results=exam.SHARES) -> list[dict]:
    """AI ning raqamlangan baholari tartib bilan. Bittasi tushib qolgan yoki bahosi notanish bo‘lsa, javob buzilgan hisoblanadi."""
    found = {entry.get("number"): entry for entry in entries if entry.get("result") in results}
    if any(number not in found for number in range(1, count + 1)):
        raise make_error("bad_json")
    return [found[number] for number in range(1, count + 1)]


def speakable(text: str) -> str:
    """Ovozga xalaqit beradigan belgilarni (markdown, emoji) olib tashlaydi."""
    text = re.sub(r"[*_#`~|<>\[\]{}]", "", text)
    text = re.sub("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def valid_word(word: dict) -> dict | None:
    """AI taklif qilgan so‘z bazaga yaraydimi: otda artikl va ko‘plik bo‘lishi shart."""
    lemma, uz = str(word.get("lemma", "")).strip(), str(word.get("uz", "")).strip()
    pos = word.get("pos") if word.get("pos") in content.POS else "x"
    article, plural = str(word.get("article", "")).strip().lower(), str(word.get("plural", "")).strip()
    head, _, rest = lemma.partition(" ")
    if head.lower() in srs.ARTICLES and rest:
        article, lemma, pos = head.lower(), rest.strip(), "n"
    if plural.lower().startswith("die "):
        plural = plural[4:].strip()
    if not lemma or not uz or (pos == "n" and article not in srs.ARTICLES):
        return None
    if pos == "n":
        return {"lemma": lemma, "pos": pos, "article": article, "plural": plural or srs.NO_PLURAL, "uz": uz}
    return {"lemma": lemma, "pos": pos, "article": "", "plural": "", "uz": uz}


__all__ = ["AIEngine", "AIError", "load_prompt", "speakable", "valid_word"]
