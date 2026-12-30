# DeutschMaster AI: Android

Kompyuter versiyasi bilan bitta `core/` ishlatiladi. Bu papkada faqat telefon uchun kerak bo‘lgan qismlar bor. Foydalanuvchi matnlari o‘zbekcha (lotin, ‘ va ’).

## Xarita

| Joy | Vazifasi |
|---|---|
| `app/src/main/assets/web/` | Sahifalar (HTML, CSS, JavaScript), bitta WebView ichida |
| `app/src/main/python/mobile/` | Sahifalar bilan `core/` orasidagi ko‘prik. `@api` funksiyani JS `call('nomi', {…})` bilan chaqiradi |
| `app/src/main/java/…/ai/` | Telefon qismi: oyna, mikrofon, budilnik, bildirishnoma |
| `SharedFiles.java`, `mobile/handout_pages.py`, `js/pdf.js` | Lug‘at PDF: `core/handout.py` yasaydi, foydalanuvchi ochadi, ulashadi yoki saqlaydi |
| `MainActivity.java` (`installUpdate`), `mobile/update_pages.py`, `js/update.js` | Yangi versiya: `core/updates.py` tekshiradi va yuklaydi, Android o‘rnatish oynasini ochadi |
| `mobile/own_pages.py`, `js/own.js` | Mening so‘zlarim: `core/own_words.py`. `wordAdder(joy)` dars, grammatika va suhbatda so‘z qo‘shadi, `topicWords(joy)` ularni mavzu lug‘ati bilan birga ko‘rsatadi. Fon ishi (`Maker`) `state.py` da |
| `mobile/guide_pages.py`, `mobile/writing_pages.py`, `js/writing.js` | Email va esse: “Qanday yoziladi” darslari (`core/writing_guide.py`) va yozish varag‘i |
| `js/lesson.js`, `mobile/course_pages.py` | Dars bosqichlari. Tartibi, eng kam talabi va yopiqligi `core/progress.py` da, savollari `core/flow.py` da: bu yerda qoida yozilmaydi. Savollar `exercise_start(type=…)` dan (`practice_pages.py`, `LESSON`) |
| `mobile/weakness_pages.py`, `js/weakness.js` | “Kamchiliklarim” sahifasi va har 10 darsdan keyingi xulosa: `core/weakness.py` |
| `mobile/longtext_pages.py`, `js/longtext.js` | Lesen va Hören uzun matnlari: `core/longtext.py`. So‘zlar lavhasi `js/stage.js` dagi `runCloze(…, {board: true})` |
| `mobile/workbook_pages.py`, `js/workbook.js`, `js/photo.js` | Mashqlar kitobi: PDF, javoblarni qo‘lda yoki suratdan tekshirish. AI faqat yozuvni o‘qiydi, kalit bilan `core/workbooks.py` solishtiradi. Surat faqat shu yerda ishlatiladi |
| `MainActivity.java` (`camera`), `SharedFiles.java` (`PHOTO`) | Kamera: ruxsat so‘ralmaydi, telefonning kamera ilovasi suratni bitta vaqtinchalik faylga yozadi |
| `mobile/exam_page.py`, `js/exam.js` | Imtihon: variantlar, topshirish, natija. Vaqt, ball va tanaffus qoidasi `core/exam_formats.py` da |
| `PdfPages.java`, `mobile/pdf_text.py` | PDF kitob: sahifa rasmini Android chizadi, bosiladigan matnni pypdf oladi |
| `python/core/`, `assets/res/` | `sync_core.py` ko‘chiradigan nusxa. Bu yerda tuzatmang, asl `core/` da tuzating |

## Yig‘ish

Ubuntu **24.04** (yangirog‘ida `openjdk-8` yoki `dalvik-exchange` bo‘lmasligi mumkin), root yoki sudo:

```
IMZO_FAYL=/yo‘l/deutschmaster.jks IMZO_PAROL=… bash yigish.sh [kod papkasi]
```

Kod papkasi ko‘rsatilmasa, ustki papkadagi `core/` olinadi. Kalit `imzo/` papkasida (`deutschmaster.jks` va `imzo.properties`) turgan bo‘lsa, o‘zgaruvchilar kerak emas. Natija: `dist/DeutschMaster_AI_<versiya>.apk`.

`google_client.json` ham kod papkasining ildizidan olinadi. U ochiq repoga qo‘yilmaydi. Bo‘lmasa, yig‘uvchi ogohlantiradi va APK da Google’ga bir bosishda kirish ishlamaydi. Foydalanuvchilarga chiqadigan versiyada u albatta bo‘lsin.

Internetdan olinadigani:

- Ubuntu paketlari: ro‘yxati `yigish.sh` da.
- PyPI: `uv`, `requests`, `python-dotenv`, `edge-tts`, `pypdf` va ularga kerakli kutubxonalar.
- GitHub: Python 3.11 (`uv` yuklaydi, Ubuntu 24.04 da 3.12).
- Maven Central: Chaquopy 17.2.0, telefon uchun Python 3.11.17, android-all (Android API), Retrolambda.

Ochiq bo‘lishi kerak bo‘lgan manzillar: `archive.ubuntu.com`, `security.ubuntu.com`, `pypi.org`, `files.pythonhosted.org`, `repo1.maven.org`, `github.com`, `release-assets.githubusercontent.com`. Google’ning Android SDK si (`dl.google.com`) kerak emas.

## Versiya

Faqat `core/config.py` dagi `APP_VERSION` oshiriladi. Android ichki raqami shundan hisoblanadi: 2.8.0 → 20800. Android kichikroq yoki teng raqamli APK ni yangilanish deb qabul qilmaydi. Kompyuter va telefon versiyasi bir xil bo‘lsin.

## Imzo kaliti

- Telefon yangi APK ni faqat eskisi bilan bir xil kalitda imzolangan bo‘lsa qabul qiladi. Kalit yo‘qolsa, hamma ilovani o‘chirib, qaytadan o‘rnatishi kerak.
- **Hech qachon yangi kalit yasamang.** Kalit yo‘q bo‘lsa, ilova egasidan so‘rang. `build_apk.py` boshqa kalitni rad etadi.
- Bu papka ochiq repoda turadi: kalit va parolni repoga, relizga, xabarga yoki logga chiqarmang. GitHub Actions ularni `IMZO_FAYL` (base64) va `IMZO_PAROL` secretlaridan oladi. Kimda kalit bo‘lsa, ilova nomidan soxta yangi versiya yasay oladi.

## Litsenziyalar

Chaquopy, Python va Lucide belgilarining matni `app/src/main/assets/litsenziya/` da. PyPI kutubxonalarining litsenziyasi APK ichiga o‘zi tushadi. Yangi begona fayl qo‘shsangiz, litsenziyasini ham qo‘shing.

## Sinash

```
python sync_core.py
pip install requests python-dotenv "edge-tts>=7.2.8,<8" "pypdf>=7,<8" pypdfium2 pillow
npm install playwright && npx playwright install chromium
bash sinov/run.sh; node sinov/t.js update        # guruh nomlari t.js dagi step('…')
bash sinov/run.sh 1; node sinov/t.js lesson,topic,video
```

`tutor`, `talk`, `ownword`, `cloud`, `shared` guruhlari yangi ochilgan serverda (`run.sh`, 1 siz) o‘tadi. `cloud` va `shared` uchun `assets/res/google_client.json` vaqtincha olib qo‘yiladi, `onestep` uchun esa joyida tursin. Qo‘lda ko‘rish: `python dev_server.py`.

Brauzerda sinab bo‘lmaydi, haqiqiy telefonda tekshiriladi: mikrofon, budilnik, Google’ga kirish, kamera, yangi versiyani o‘rnatish.
