"""Sozlamalardagi “Google akkaunt” bo‘limi: bitta tugma bilan ulash, hozir saqlash va akkauntni uzish.

Ulash qadamlarini GoogleAccount.connect boshqaradi. Bu yerda faqat yo‘riqnoma: Google sahifasida nimani bosish kerakligini
brauzer ustida turadigan kichik oyna ko‘rsatadi.
"""
from __future__ import annotations

import tkinter
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from core import cloud_keys, config
from ui import theme
from ui.widgets import WrapLabel, button, clear, label, plain

# Har qadam: sarlavha, brauzerda qilinadigan ishlar va keyin nima bo‘lishi. Tugma nomlari Google sahifasidagi bilan bir xil.
GUIDE = {
    "start": ("Brauzer ochilmoqda…", (), ""),
    "file": ("Ulanish faylini yuklab oling",
             ("Shaxsiy Gmail akkauntingiz bilan kiring.", "Shartlar (Terms of Service) katagini belgilab, “Continue” ni bosing. Qolganiga tegmang.",
              "Chiqqan oynada “Download JSON” ni bosing."),
             "Faylni ilova o‘zi topadi va davom etadi."),
    "sign_in": ("Google’da ruxsat bering",
                ("Akkauntingizni tanlang: fayl qaysi Gmail bilan olingan bo‘lsa, o‘shani.", "Davom etish tugmasini (“Continue” yoki “Allow”) bosing. Katakcha chiqsa, belgilang."),
                "Keyin ilova o‘zi ochiladi. Google xato ko‘rsatsa, sahifani qayta ochib, boshqa akkauntni tanlang."),
    "account": ("Google akkauntingizni tanlang",
                ("Brauzerda Gmail akkauntingizni tanlang.", "Davom etish tugmasini (“Continue” yoki “Allow”) bosing. Katakcha chiqsa, belgilang."),
                "Keyin ilova o‘zi ochiladi. Google “Access blocked” desa, emailingiz hali sinov ro‘yxatida yo‘q: ilova muallifidan qo‘shishni so‘rang."),
    "drive": ("Google Drive’ni yoqing", ("Ochilgan sahifada “Enable” tugmasini bosing.",), "Ishga tushishiga 1–2 daqiqa ketadi, ilova o‘zi kutib turadi."),
}


class CloudSection(ctk.CTkFrame):
    def __init__(self, parent, app) -> None:
        super().__init__(parent, corner_radius=theme.RADIUS)
        self.app, self.account = app, app.sync.account
        self._step, self._address = "", ""  # ulanayotgan paytdagi qadam (GUIDE) va brauzerda ochilgan sahifa
        self._window: GuideWindow | None = None
        self._drawn: tuple = ()
        self.refresh()

    def refresh(self) -> None:
        """Holat o‘zgarmagan bo‘lsa, hech narsa qayta chizilmaydi."""
        state = (self._step, self.account.has_client, self.account.signed_in, self.account.saved_at, self.account.outdated)
        if state == self._drawn:
            return
        self._drawn = state
        clear(self)
        if self._step:
            self._show_progress()
        elif self.account.signed_in:
            self._show_account()
        else:
            self._show_connect()

    def _text(self, text: str, size: int = 14, color: str = theme.MUTED, top: int = 0) -> None:
        WrapLabel(self, text, size, color).pack(fill="x", padx=20, pady=(top, 0))

    def _row(self) -> ctk.CTkFrame:
        row = plain(self)
        row.pack(fill="x", padx=16, pady=(12, 16))
        return row

    # --- 1-holat: ulanmagan --------------------------------------------------------------
    def _show_connect(self) -> None:
        self._text("Natijalaringiz Google Drive’ga o‘zi saqlanadi, telefonda va boshqa kompyuterda ham shu joydan davom etasiz. Bepul, karta so‘ralmaydi.",
                   15, theme.TEXT, 16)
        ready = self.account.has_client or self.account.one_step
        self._text("Brauzerda akkauntingizni tanlab, ruxsat berasiz. Ilova faqat o‘zining yashirin papkasini ko‘radi, Drive’dagi boshqa fayllaringizga "
                   "kira olmaydi." if ready else
                   "Tugmani bosing: Google sahifasi ochiladi, u yerda nimani bosishni kichik oyna ko‘rsatib turadi. Birinchi marta 2–3 daqiqa ketadi, "
                   "keyin qayta so‘ralmaydi.", top=6)
        row = self._row()
        button(row, "Google bilan kirish", self.connect, kind="primary", icon="log-in", height=42).pack(side="left", padx=4)
        if ready and not self.account.one_step:
            button(row, "Yangi fayl bilan ulash", lambda: self.connect(afresh=True), kind="ghost", icon="refresh-cw", height=42).pack(side="left", padx=4)

    def connect(self, afresh: bool = False) -> None:
        if self._step:
            return
        self._step = "start"
        self.refresh()
        self.app.tasks.run(lambda: self.account.connect(self._show_step, afresh), self._connected, self._failed)

    def _show_step(self, step: str, address: str) -> None:
        """Fon oqimida chaqiriladi: avval yo‘riqnoma, keyin uning ostida brauzer ochiladi."""
        self.app.tasks.post(self._at_step, "account" if step == "sign_in" and self.account.one_step else step, address)
        webbrowser.open(address)

    def _at_step(self, step: str, address: str) -> None:
        self._step, self._address = step, address
        self.refresh()
        if self._window is None:
            self._window = GuideWindow(self.app)
        self._window.show(step, self._open_again)

    def _open_again(self) -> None:
        self.app.tasks.run(lambda: webbrowser.open(self._address))

    def _finish(self) -> None:
        self._step = ""
        if self._window is not None:
            self._window.destroy()
            self._window = None
        self.refresh()

    def _connected(self, email: str) -> None:
        self._finish()
        self.app.come_forward("settings")
        self.app.toast(f"Google akkaunt ulandi: {email}", "good")
        self._save()

    def _failed(self, error: Exception) -> None:
        self._finish()
        if getattr(error, "kind", "") != "cancelled":
            self.app.come_forward("settings")
            self.app.show_error(error)

    # --- 2-holat: brauzerda davom etmoqda --------------------------------------------------
    def _show_progress(self) -> None:
        show_guide(self, self._step)
        row = self._row()
        if self._step != "start":
            button(row, "Sahifani qayta ochish", self._open_again, icon="external-link", height=40).pack(side="left", padx=4)
        if self._step == "file":
            button(row, "Faylni o‘zim ko‘rsataman", self._choose_file, kind="ghost", icon="folder-open", height=40).pack(side="left", padx=4)
        button(row, "Bekor qilish", self.account.cancel, kind="ghost", icon="x", height=40).pack(side="left", padx=4)

    def _choose_file(self) -> None:
        """Fayl odatdagidan boshqa papkaga yuklangan bo‘lsa. Qabul qilingach, ulash o‘zi davom etadi."""
        path = filedialog.askopenfilename(parent=self, title="client_secret… faylini tanlang", filetypes=[("JSON fayl", "*.json")])
        if path:
            try:
                self.account.use_client_file(path)
            except ValueError as error:
                self.app.show_error(error)

    # --- 3-holat: ulangan ----------------------------------------------------------------------
    def _show_account(self) -> None:
        head = plain(self)
        head.pack(fill="x", padx=20, pady=(16, 0))
        ctk.CTkLabel(head, text="", image=theme.icon("cloud", 26, theme.GOOD)).pack(side="left", padx=(0, 14))
        texts = plain(head)
        texts.pack(side="left")
        label(texts, self.account.email or "Google akkaunt", 16, bold=True).pack(anchor="w")
        self._state = label(texts, self._saved_text(), 13, theme.MUTED)
        self._state.pack(anchor="w")
        self._text("Saqlanadigani: so‘zlar va takrorlash jadvali, dars, o‘yin va imtihon natijalari, xatolar, video qaydlari, yozma ishlar va "
                   "ustoz bilan suhbatlar matni. Kitob fayllari saqlanmaydi.", top=10)
        if self.account.outdated:
            self._text("Kirish endi bitta tugma bilan bo‘ladi. Telefon va kompyuter bitta nusxani ko‘rishi uchun shu yerda bir marta qayta kiring. "
                       "Natijalaringiz joyida qoladi.", color=theme.WARN, top=6)
        elif self.account.one_step:
            self._text("Telefonda yoki boshqa kompyuterda ham shu akkaunt bilan kiring, natijalar o‘zi birlashadi.", top=6)
        else:
            self._text("Boshqa kompyuterda davom etish: “Ulanish fayli” ni saqlab, o‘zingizga Telegram orqali yuboring. U yerda faylni yuklab oling va "
                       "“Google bilan kirish” ni bosing.", top=6)
        auto = ctk.CTkSwitch(self, text="Avtomatik saqlash (har 10 daqiqada va ilova yopilganda)", font=theme.font(15),
                             command=lambda: self.app.db.set_setting("cloud_auto", auto.get()))
        if self.app.db.setting("cloud_auto") == "1":
            auto.select()
        auto.pack(anchor="w", padx=20, pady=(12, 0))
        keys = ctk.CTkSwitch(self, text="AI kalitlarim ham saqlansin, boshqa qurilmada qayta kiritmayman", font=theme.font(15),
                             command=lambda: self._switch_keys(bool(keys.get())))
        if cloud_keys.enabled(self.app.db):
            keys.select()
        keys.pack(anchor="w", padx=20, pady=(8, 0))
        self._text("Kalitlar o‘zingizning Drive’ingizda, faqat ilova ko‘radigan yashirin papkada turadi. O‘chirsangiz, Drive’dagi nusxasi ham o‘chadi.",
                   13, top=2)
        row = self._row()
        if self.account.outdated:
            button(row, "Qayta kirish", self.connect, kind="primary", icon="log-in", height=40).pack(side="left", padx=4)
        self._save_button = button(row, "Hozir saqlash", self._save, kind="secondary" if self.account.outdated else "primary", icon="cloud-upload", height=40)
        self._save_button.pack(side="left", padx=4)
        if not self.account.one_step:
            button(row, "Ulanish fayli", self._share_client, icon="save", height=40).pack(side="left", padx=4)
        button(row, "Akkauntni uzish", self._sign_out, kind="danger", icon="log-out", height=40).pack(side="left", padx=4)

    def _switch_keys(self, on: bool) -> None:
        """Kalitlar Drive’dan darhol o‘chsin yoki darhol saqlansin, 10 daqiqa kutilmaydi."""
        cloud_keys.switch(self.app.db, on)
        self._save()

    def _saved_text(self) -> str:
        if not self.account.saved_at:
            return "Hali saqlanmagan"
        return f"Oxirgi saqlash: {datetime.fromisoformat(self.account.saved_at):%d.%m.%Y %H:%M}"

    def _save(self) -> None:
        self._drawn = ()  # tugma va yozuv o‘zgaradi, tugagach qayta chiziladi
        self._save_button.configure(state="disabled", text="Saqlanmoqda…")
        self._state.configure(text="Google Drive bilan birlashtirilmoqda…", text_color=theme.INFO)

        def failed(error: Exception) -> None:
            self.refresh()
            self.app.show_error(error)
            if getattr(error, "kind", "") == "drive_api":
                button(self, "Drive API ni yoqish", self.connect, icon="external-link").pack(anchor="w", padx=20, pady=(0, 16))

        def done() -> None:
            self.refresh()
            self.app.toast("Natijalaringiz Google Drive’ga saqlandi.", "good")

        self.app.save_to_cloud(done, failed)

    def _share_client(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, title="Ulanish faylini saqlash", filetypes=[("JSON fayl", "*.json")],
                                            initialdir=str(config.user_folder("Desktop")), initialfile="client_secret_DeutschMaster.json")
        if not path:
            return
        try:
            Path(path).write_text(self.account.client_file(), encoding="utf-8")
        except OSError as error:
            self.app.show_error(error)
            return
        self.app.toast(f"Fayl saqlandi: {Path(path).name}", "good")

    def _sign_out(self) -> None:
        self.app.tasks.run(self.account.sign_out, lambda _nothing: self.refresh())
        self.app.toast("Akkaunt uzildi. Bu kompyuterdagi natijalar joyida qoladi.")


def show_guide(parent, step: str) -> None:
    title, lines, note = GUIDE[step]
    WrapLabel(parent, title, 17, bold=True).pack(fill="x", padx=20, pady=(16, 4))
    for number, line in enumerate(lines, 1):
        row = plain(parent)
        row.pack(fill="x", padx=20, pady=3)
        label(row, str(number), 15, theme.ACCENT, bold=True, width=24).pack(side="left", anchor="n")
        WrapLabel(row, line, 15).pack(side="left", fill="x", expand=True)
    if note:
        WrapLabel(parent, note, 14, theme.MUTED).pack(fill="x", padx=20, pady=(4, 0))


class GuideWindow(ctk.CTkToplevel):
    """Ekran burchagida, brauzer ustida turadigan yo‘riqnoma. Yopilsa ham ulash davom etadi, keyingi qadamda yana chiqadi."""

    WIDTH = 390

    def __init__(self, app) -> None:
        super().__init__(app, fg_color=theme.CARD)
        self.title("Google bilan kirish")
        tkinter.Toplevel.resizable(self, False, False)  # CTkToplevel.resizable yangi oynani Windows’da yashirib qo‘yadi
        self.protocol("WM_DELETE_WINDOW", self.withdraw)
        icon = config.ASSETS_DIR / "app.ico"
        if icon.exists() and self._windowingsystem == "win32":
            self.iconbitmap(str(icon))

    def show(self, step: str, open_again) -> None:
        clear(self)
        body = plain(self)
        body.pack(fill="both", expand=True)
        show_guide(body, step)
        button(body, "Sahifani qayta ochish", open_again, icon="external-link", height=36).pack(anchor="w", padx=20, pady=(12, 18))
        self.geometry(f"{self.WIDTH}x260")
        self.update_idletasks()  # matn oyna kengligida qatorlangach, balandligi aniq bo‘ladi
        scale = self._get_window_scaling()
        height = round(body.winfo_reqheight() / scale)
        x = self.winfo_screenwidth() - round((self.WIDTH + 24) * scale)
        y = self.winfo_screenheight() - round((height + 100) * scale)  # pastda Windows vazifalar paneli
        self.geometry(f"{self.WIDTH}x{height}+{x}+{max(0, y)}")
        if self.state() != "normal":  # ochiq oynani qayta ochish brauzerdan diqqatni tortib oladi
            self.deiconify()
        self.attributes("-topmost", True)
