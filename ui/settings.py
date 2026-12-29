"""Sozlamalar: API kalitlari, Google akkaunt, budilnik, takrorlash kunlari, ovoz, mikrofon, o‘rganish sozlamalari va ilova versiyasi."""
from __future__ import annotations

import webbrowser
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from core import cloud_keys, config, content, repeat, tts_stt, upgrade
from ui import theme
from ui.audio import input_devices
from ui.cloud import CloudSection
from ui.reminder import ReminderSection
from ui.widgets import Page, WrapLabel, bind_enter, button, card, clear, header, label, menu, plain, scroll, scroll_to

STEPS = {
    "groq": "Google yoki email bilan kiring, “Create API Key” tugmasini bosing va kalitni shu yerga joylang.",
    "gemini": "Google hisobingiz bilan kiring, “Create API key” tugmasini bosing va kalitni shu yerga joylang.",
}
USES = {"gemini": "Asosiy kalit: o‘zbekcha nutqni tushunadi, suhbatlashadi, yozma ishlarni tekshiradi.",
        "groq": "Zaxira kalit: Gemini’ning kunlik limiti tugaganda ishlaydi."}
REPEATS = {repeat.WORDS: "Dars va suhbat lug‘ati", repeat.TOPIC: "Dars mavzusi: savollar va matn"}
PREFERENCE = {"auto": "Avtomatik (tavsiya)", "gemini": "Avval Gemini", "groq": "Avval Groq"}
DEFAULT_MIC = "Tizimdagi asosiy mikrofon"


class SettingsPage(Page):
    def build(self) -> None:
        header(self, "Sozlamalar")
        self._body = scroll(self)
        self._body.pack(fill="both", expand=True, padx=(22, 14), pady=(0, 16))
        label(self._body, "Bepul AI kalitlari", 17, bold=True).pack(anchor="w", padx=8, pady=(0, 2))
        WrapLabel(self._body, "Gemini kalitining o‘zi yetadi. Ikkalasi bo‘lsa, birining kunlik limiti tugaganda dastur ikkinchisiga o‘zi o‘tadi. "
                              "Google bilan kirgan bo‘lsangiz, kalit boshqa qurilmangizga ham o‘zi o‘tadi: uni bir marta joylaysiz.", 14, theme.MUTED).pack(fill="x", padx=8, pady=(0, 8))
        self._keys: list[tuple[dict, ctk.CTkEntry, ctk.CTkLabel]] = []
        for name, provider in config.models()["providers"].items():
            self._key_card(name, provider)
        self.show_keys()
        self._cloud_title = self._title("Google akkaunt va bulutga saqlash")
        self._cloud = CloudSection(self._body, self.app)
        self._cloud.pack(fill="x", padx=6)
        self._reminder_title = self._title("Eslatma (budilnik)")
        ReminderSection(self._body, self.app).pack(fill="x", padx=6)
        self._repeats()
        self._learning()
        self._audio()
        self._files()
        self._version()

    def _title(self, text: str) -> ctk.CTkLabel:
        title = label(self._body, text, 17, bold=True)
        title.pack(anchor="w", padx=8, pady=(24, 8))
        return title

    def _section(self, title: str) -> ctk.CTkFrame:
        self._title(title)
        box = card(self._body)
        box.pack(fill="x", padx=6)
        return box

    def _option(self, parent, title: str, values: dict[str, str], key: str, last: bool = False) -> None:
        row = plain(parent)
        row.pack(fill="x", padx=20, pady=(5, 16 if last else 5))
        label(row, title, 15).pack(side="left")
        codes = {name: code for code, name in values.items()}
        menu(row, list(codes), values.get(self.db.setting(key), next(iter(codes))), lambda name: self.db.set_setting(key, codes[name]),
             width=230).pack(side="right")

    # --- kalitlar --------------------------------------------------------------
    def _key_card(self, name: str, provider: dict) -> None:
        box = card(self._body)
        box.pack(fill="x", padx=6, pady=5)
        top = plain(box)
        top.pack(fill="x", padx=20, pady=(14, 0))
        label(top, provider["title"], 16, bold=True).pack(side="left")
        status = label(top, "", 13, theme.MUTED)
        status.pack(side="left", padx=12)
        button(top, "Kalit olish", lambda: webbrowser.open(provider["key_url"]), icon="external-link", height=34).pack(side="right")
        WrapLabel(box, f"{USES[name]} {STEPS[name]}", 13, theme.MUTED).pack(fill="x", padx=20, pady=(4, 8))
        row = plain(box)
        row.pack(fill="x", padx=20, pady=(0, 16))
        entry = ctk.CTkEntry(row, height=40, font=theme.font(14), show="•", placeholder_text="Kalitni shu yerga joylang (Ctrl+V)")
        entry.pack(side="left", fill="x", expand=True)
        eye = button(row, "", kind="ghost", icon="eye", width=40, height=40)
        eye.configure(command=lambda: self._toggle_eye(entry, eye))
        eye.pack(side="left", padx=4)
        save = button(row, "Saqlash va tekshirish", kind="primary", height=40)
        save.configure(command=lambda: self._save_key(name, provider, entry, status, save))
        save.pack(side="left")
        self._keys.append((provider, entry, status))

    def show_keys(self) -> None:
        """Kalit boshqa qurilmadan kelgan bo‘lsa ham, katakda ko‘rinadi."""
        for provider, entry, status in self._keys:
            saved = config.api_key(provider["env_key"])
            if entry.get() != saved:
                entry.delete(0, "end")
                if saved:
                    entry.insert(0, saved)
            status.configure(text="Kalit saqlangan" if saved else "Kalit yo‘q", text_color=theme.GOOD if saved else theme.WARN)

    @staticmethod
    def _toggle_eye(entry: ctk.CTkEntry, eye: ctk.CTkButton) -> None:
        hidden = entry.cget("show") == "•"
        entry.configure(show="" if hidden else "•")
        eye.configure(image=theme.icon("eye-off" if hidden else "eye", 18, theme.MUTED))

    def _save_key(self, name: str, provider: dict, entry: ctk.CTkEntry, status, save) -> None:
        value = "".join(entry.get().split())
        cloud_keys.save(self.db, provider["env_key"], value)
        self.app.ai_client.reset()
        if not value:
            status.configure(text="Kalit yo‘q", text_color=theme.WARN)
            return
        status.configure(text="Tekshirilmoqda…", text_color=theme.INFO)
        save.configure(state="disabled")

        def done(model: str) -> None:
            save.configure(state="normal")
            status.configure(text=f"Ishlayapti: {model}", text_color=theme.GOOD)
            self.app.toast(f"{provider['title']} kaliti ishlayapti.", "good")

        def failed(error: Exception) -> None:
            save.configure(state="normal")
            status.configure(text="Kalit saqlandi, lekin tekshiruvdan o‘tmadi", text_color=theme.BAD)
            self.app.show_error(error)

        self.app.tasks.run(lambda: self.app.ai_client.test_provider(name), done, failed)

    # --- takrorlash kunlari -----------------------------------------------------------
    def _repeats(self) -> None:
        self._repeat_title = self._title("Takrorlash kunlari")
        box = card(self._body)
        box.pack(fill="x", padx=6)
        WrapLabel(box, "Dars o‘tilgandan keyin nechanchi kunlari o‘zi qaytishini yozing. Oxirgi kundan keyin dars boshqa so‘ralmaydi.", 14, theme.MUTED).pack(
            fill="x", padx=20, pady=(16, 6))
        for index, (kind, title) in enumerate(REPEATS.items()):
            row = plain(box)
            row.pack(fill="x", padx=20, pady=(5, 16 if index == len(REPEATS) - 1 else 5))
            label(row, title, 15).pack(side="left")
            entry = ctk.CTkEntry(row, width=230, height=38, font=theme.font(15))
            entry.insert(0, self.db.setting(repeat.SETTINGS[kind]))
            entry.pack(side="right")
            entry.bind("<FocusOut>", lambda _event, name=repeat.SETTINGS[kind], field=entry: self._save_days(name, field))
            bind_enter(entry, self.focus_set)

    def _save_days(self, setting: str, entry: ctk.CTkEntry) -> None:
        """Noto‘g‘ri yozilgan bo‘lsa, sababi aytiladi va oldingi kunlar qaytadi."""
        before = self.db.setting(setting)
        try:
            self.db.set_repeat_days(setting, entry.get())
        except ValueError as error:
            self.app.show_error(error)
        saved = self.db.setting(setting)
        if entry.get() != saved:
            entry.delete(0, "end")
            entry.insert(0, saved)
        if saved != before:
            self.app.toast("Takrorlash jadvali yangi kunlar bo‘yicha qayta hisoblandi.", "good")
            self.app.refresh_today()

    # --- o‘rganish va ovoz ----------------------------------------------------------
    def _learning(self) -> None:
        box = self._section("O‘rganish")
        row = plain(box)
        row.pack(fill="x", padx=20, pady=(16, 5))
        label(row, "Darajam", 15).pack(side="left")
        self._level = menu(row, list(content.ACTIVE_LEVELS), self.db.level, self.app.set_level, width=230)
        self._level.pack(side="right")
        self._option(box, "Tushuntirish tili", {code: content.LANGUAGES[code] for code in ("uz", "ru", "en")}, "explain_lang")
        self._option(box, "AI tanlovi", PREFERENCE, "ai_preference", last=True)

    def _files(self) -> None:
        box = self._section("Natijalar fayllari")
        for title, command, text in (
                ("Papkani ochish", lambda: webbrowser.open(config.HOME_DIR.as_uri()),
                 f"Natijalaringiz, kalitlar va xatolar yozuvi shu papkada: {config.HOME_DIR}"),
                ("Eski natijalarni qo‘shish", self._join_folder,
                 "Ilovaning boshqa nusxasida ham o‘qigan bo‘lsangiz, uning papkasini ko‘rsating: darslar, so‘zlar va kalitlar shu yerga qo‘shiladi. "
                 "Hozirgi natijalar ham, eski papka ham o‘zgarmay qoladi.")):
            row = plain(box)
            row.pack(fill="x", padx=20, pady=12)
            button(row, title, command, icon="folder-open", height=40, width=230).pack(side="right", padx=(16, 0))
            WrapLabel(row, text, 14, theme.MUTED).pack(side="left", fill="x", expand=True)

    # --- versiya ----------------------------------------------------------------------
    def _version(self) -> None:
        box = self._section("Ilova versiyasi")
        row = plain(box)
        row.pack(fill="x", padx=20, pady=(14, 5))
        self._check = button(row, "Yangi versiyani tekshirish", self._check_version, icon="refresh-cw", height=40, width=230)
        self._check.pack(side="right", padx=(16, 0))
        self._version_text = WrapLabel(row, f"Sizda {config.APP_VERSION} versiyasi.", 15)
        self._version_text.pack(side="left", fill="x", expand=True)
        auto = ctk.CTkSwitch(box, text="Yangi versiyani o‘zi tekshirsin va bosh sahifada aytsin", font=theme.font(15),
                             command=lambda: self.db.set_setting("update_auto", auto.get()))
        if self.db.setting("update_auto") == "1":
            auto.select()
        auto.pack(anchor="w", padx=20, pady=(5, 16))

    def _check_version(self) -> None:
        self._check.configure(state="disabled")
        self._version_text.configure(text="Tekshirilmoqda…")

        def done(found) -> None:
            self._check.configure(state="normal")
            self._version_text.configure(text=f"Sizda {config.APP_VERSION} versiyasi. " + (f"Yangisi bor: {found.version}." if found else "Bu eng yangisi."))
            if found:
                self.app.updater.remind()
                self.app.open_page("home")

        def failed(error: Exception) -> None:
            self._check.configure(state="normal")
            self._version_text.configure(text=f"Sizda {config.APP_VERSION} versiyasi.")
            self.app.show_error(error)

        self.app.updater.check(done, failed)

    def _join_folder(self) -> None:
        folder = filedialog.askdirectory(parent=self, title="DeutschMaster AI ning eski papkasi")
        if folder:
            self.app.tasks.run(lambda: upgrade.join(self.db, Path(folder)), self._joined, self.app.show_error)

    def _joined(self, _nothing: None) -> None:
        self.app.toast("Eski natijalar qo‘shildi.", "good")
        self.app.refresh_today()

    def _audio(self) -> None:
        box = self._section("Ovoz")
        self._mic_row = plain(box)
        self._mic_row.pack(fill="x", padx=20, pady=(16, 5))
        row = plain(box)
        row.pack(fill="x", padx=20, pady=5)
        speak_cards = ctk.CTkSwitch(row, text="Kartochkada javobni ovozda o‘qish", font=theme.font(15),
                                    command=lambda: self.db.set_setting("speak_cards", speak_cards.get()))
        if self.db.setting("speak_cards") == "1":
            speak_cards.select()
        speak_cards.pack(side="left")
        label(box, "Ustozlar ovozini tinglab ko‘ring", 15).pack(anchor="w", padx=20, pady=(8, 4))
        test = plain(box)
        test.pack(fill="x", padx=16, pady=(0, 16))
        for tutor_id in config.tutors()["order"]:
            button(test, config.tutor(tutor_id)["name"], lambda value=tutor_id: self._test_voice(value), icon="volume-2", height=34).pack(
                side="left", padx=3)

    def on_context(self, section: str) -> None:
        """Boshqa sahifalardagi tugmalar shu bo‘limga olib keladi. “google” ulashni darhol boshlaydi."""
        self.after(60, self._scroll_to, {"alarm": self._reminder_title, "google": self._cloud_title, "repeat": self._repeat_title}[section])
        if section == "google":
            self._cloud.connect()

    def _scroll_to(self, title: ctk.CTkLabel) -> None:
        self.update_idletasks()
        scroll_to(self._body, (title.winfo_y() - 8) / max(1, self._body.winfo_height()))

    def on_show(self) -> None:
        """Mikrofonlar ro‘yxati har safar yangilanadi: quloqchin keyin ulangan bo‘lishi mumkin. Bulutga ham shu orada saqlangan bo‘ladi."""
        self._level.set(self.db.level)
        self._cloud.refresh()
        self.app.tasks.run(input_devices, self._show_mics)

    def _show_mics(self, names: list[str]) -> None:
        clear(self._mic_row)
        label(self._mic_row, "Mikrofon", 15).pack(side="left")
        saved = self.db.setting("mic_device")
        menu(self._mic_row, [DEFAULT_MIC, *names], saved if saved in names else DEFAULT_MIC,
             lambda name: self.db.set_setting("mic_device", "" if name == DEFAULT_MIC else name), width=320).pack(side="right")

    def _test_voice(self, tutor_id: str) -> None:
        name = config.tutor(tutor_id)["name"]
        segments = [{"lang": "uz", "text": f"Salom, men {name}. Birga nemischa gaplashamiz!"},
                    {"lang": "de", "text": "Hallo! Schön, dass du da bist."}]
        self.app.speak(tts_stt.tutor_phrases(segments, tutor_id))
