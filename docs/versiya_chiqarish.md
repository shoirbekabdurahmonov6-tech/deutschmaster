# Yangi versiya chiqarish

Bu qo‘llanma ilova egasi va u ishlatayotgan istalgan Claude akkaunti uchun. Oldingi suhbatlar yoki fayllar kerak emas: hamma narsa shu repoda.

## Nima qayerda turadi

| Joy | Ichida nima | Kim ko‘radi |
|---|---|---|
| [GitHub repo](https://github.com/shoirbekabdurahmonov6-tech/deutschmaster) | Kompyuter va Android kodi, darslar, testlar, qo‘llanmalar. **Releases**: tayyor EXE va APK. **Pages**: bosh sahifa, maxfiylik va shartlar sahifalari | Hamma |
| Egasining o‘zida (ikki joyda) | Kodning ZIP nusxasi, `google_client.json`, Android imzo kaliti va paroli | Faqat egasi |
| Reponing Secrets bo‘limi | `google_client.json` va imzoning nusxasi, GitHub yig‘ishi uchun | Hech kim, faqat yig‘ish jarayoni |

O‘rnatilgan ilovalar yangi versiyani Releases sahifasidan o‘zi topadi. Ular kimning Claude’i kod yozganini bilmaydi, shuning uchun akkaunt almashsa ham hech narsa o‘zgarmaydi.

## Boshqa Claude akkaunti bilan ishlash

1. Yangi akkauntda [claude.ai/code](https://claude.ai/code) ni oching va GitHub’ni ulang.
2. `deutschmaster` reposini tanlab, shunday yozing: “CLAUDE.md va docs/versiya_chiqarish.md ni o‘qi. Men … xohlayman. Tayyor bo‘lsa, yangi versiya qilib chiqaramiz.”
3. GitHub’siz: kodning ZIP nusxasini (repoda **Code → Download ZIP**) suhbatga yuklang va o‘sha gapni yozing. Imzo ZIP’ini suhbatga yuklamang.

Yangi akkauntga kerak bo‘ladigani shu: GitHub hisobingizga kirish. Kodning tuzilishini Claude `CLAUDE.md` dan bilib oladi. Imzo kaliti va `google_client.json` ni Claude’ga berish shart emas: ular bir marta GitHub Secrets’ga kiritiladi (pastda) va ZIP nusxasi o‘zingizda saqlanadi.

Hammaga chiqarish ruxsatini doim o‘zingiz berasiz: Claude Code sessiyasiga reliz ochish ruxsat etilmagan bo‘lishi mumkin, kod va fayllarni esa u tayyorlab beradi.

## Har safar: versiya chiqarish

1. `core/config.py` dagi `APP_VERSION` ni oshiring: kichik tuzatish 2.8.0 → 2.8.1, yangi bo‘lim 2.8.1 → 2.9.0.
2. `docs/yangiliklar.md` ga shu versiya uchun 1–5 qator yozing. Foydalanuvchi ularni “Yangi versiya keldi” xabarida o‘qiydi.
3. Testlar o‘tsin: `python -m pytest -q tests`. O‘zgarishlarni asosiy tarmoqqa (`main`) qo‘shing: Claude so‘rov (pull request) ochsa, uni ko‘rib, **Merge** ni bosasiz.
4. Ikki yo‘ldan biri bilan chiqaring. Bir necha daqiqada versiya Releases’da paydo bo‘ladi, ilovalar uni ochilganda yoki 6 soat ichida ko‘radi.

### Bitta tugma bilan (asosiy yo‘l)

Claude EXE va APK ni o‘zi yig‘ib, tayyorlab qo‘yadi, egasi esa faqat ruxsat beradi: havolani ochib, **Merge pull request → Confirm merge** ni bosadi. Secretlar kerak emas.

Claude uchun:

1. `dist/` ga `DeutschMaster_AI_<versiya>_ornatish.exe` va `DeutschMaster_AI_<versiya>.apk` ni qo‘ying. Ikkalasi `google_client.json` bilan yig‘ilgan, APK esa asl kalit bilan imzolangan bo‘lsin. Keyin `python tools/nashr.py`.
2. Shu ikki faylni `main` ga aloqasi yo‘q yangi `fayllar/<versiya>` tarmog‘iga joylang (`git switch --orphan`), ildizida faqat o‘shalar tursin.
3. `main` dan `chiqarish/<versiya>` tarmog‘ini oching, unda faqat `nashr/yangilanish.json` o‘zgaradi (`dist/yangilanish.json` ning nusxasi).
4. **Ruxsat berilgan versiya** jarayonini shu tarmoqda qo‘lda ishga tushiring: u fayllarni ro‘yxat bilan solishtiradi, hech narsa chiqarmaydi.
5. `main` ga pull request oching: nomi “2.9.0 ni hammaga chiqarish” kabi, ichida “nima yangi” qatorlari. Havolasini egasiga yuboring. **O‘zingiz Merge qilmang**, bu egasining ruxsati.
6. Oldingi versiyaning so‘rovi hali ochiq bo‘lsa, `main` ni yangilashdan oldin uni yoping (Close): yangi kod ustiga eski ro‘yxat qo‘shilsa, tekshiruv o‘tmaydi. Eski `chiqarish/…` va `fayllar/…` tarmoqlari turaversa ham zarari yo‘q. Egasiga qaysi havola qolganini ayting.

Merge bosilgach, `.github/workflows/ruxsat.yml` fayllarni yana tekshiradi, relizni ochadi va vaqtinchalik `fayllar/…` tarmog‘ini o‘chiradi.

### Secretlar bilan (GitHub’ning o‘zi yig‘adi)

EXE va APK ni yig‘adigan joy yoki imzo kaliti Claude’da bo‘lmasa: pastdagi “Bir martalik sozlash” dan keyin **Actions → Versiya chiqarish → Run workflow**. Avval katakchani belgilamay yig‘ib ko‘rish mumkin, natija sahifasidagi `nashr` faylida EXE va APK bo‘ladi. Sinab ko‘rgach, **Hammaga chiqarilsin** katakchasi bilan qayta ishga tushiring.

Xato versiya chiqib ketsa: Releases’da uni o‘chiring yoki oldingisini **Set as the latest release** qiling. Yangilab bo‘lganlar orqaga qaytmaydi, ularga raqami kattaroq tuzatilgan versiya chiqaring.

### Qo‘lda chiqarish (Actions ishlamasa)

1. Windows kompyuterda kod papkasiga `google_client.json` ni qo‘yib, `tools/EXE_YASASH.bat` ni oching. APK bo‘lsa, uni oldindan `dist` papkasiga qo‘ying. Natijada `dist` da EXE va `yangilanish.json` turadi.
2. Repoda [yangi reliz](https://github.com/shoirbekabdurahmonov6-tech/deutschmaster/releases/new) oching, **tag**: `v2.9.0` ko‘rinishida (v harfi va versiya raqami).
3. `DeutschMaster_AI_…_ornatish.exe`, `DeutschMaster_AI_….apk` va `yangilanish.json` ni tashlang. Uchalasi yuklanib bo‘lgach **Publish release** ni bosing.

`yangilanish.json` da faylning sha256 izi bor. EXE yoki APK keyin almashtirilsa, ilova uni o‘rnatmaydi: ro‘yxatni `python tools/nashr.py` bilan qayta yozing.

## Bir martalik sozlash

Faqat “Secretlar bilan” yo‘li uchun. **Settings → Secrets and variables → Actions → New repository secret:**

| Nomi | Qiymati |
|---|---|
| `GOOGLE_MIJOZ` | `google_client.json` faylining to‘liq ichi (Bloknotda ochib, hammasini nusxalang) |
| `IMZO_FAYL`, `IMZO_PAROL` | Android imzo kaliti. Qanday tayyorlash: `android/CLAUDE.md` |

Bu qiymatlarni Claude’ga yubormang va suhbatga yozmang, GitHub’ning o‘ziga kiriting. GitHub ularni keyin hech kimga ko‘rsatmaydi.

Ochiq repoda GitHub yig‘ishi [bepul](https://docs.github.com/en/billing/concepts/product-billing/github-actions). Secretlar bo‘lmasa ham sinov uchun yig‘ish ishlaydi, faqat hammaga chiqarish to‘xtaydi.

Sahifalar: **Settings → Pages → Deploy from a branch → `main`, `/docs` → Save**.

## Buzilmasligi kerak bo‘lgan narsalar

- **Android imzo kaliti yo‘qolmasin.** Boshqa kalit bilan yig‘ilgan APK eskisining ustiga o‘rnatilmaydi: hamma ilovani o‘chirib, qayta o‘rnatishi kerak bo‘ladi. Kalitni kamida ikki joyda saqlang (masalan, o‘z Google Drive’ingiz va fleshka), hech qaysi repoga qo‘ymang.
- **`config.UPDATE_PAGE` va reponing nomi o‘zgarmasin.** O‘rnatilgan ilovalar faqat shu manzilni biladi. Ko‘chish shart bo‘lsa, avval eski manzilda yangi manzilni biladigan versiya chiqaring.
- **Fayl nomlari:** `DeutschMaster_AI_<versiya>_ornatish.exe`, `DeutschMaster_AI_<versiya>.apk`, `yangilanish.json`, yorliq `v<versiya>`.
- **Versiya raqami faqat oshadi.** Bir xil yoki kichik raqamli versiyani ilova ko‘rmaydi.
- **Foydalanuvchi bazasi:** `core/database.py` dagi `MIGRATIONS` ning eski qadamlari o‘zgarmaydi, yangisi oxiriga qo‘shiladi.
- **Maxfiy fayllar repoga tushmasin:** `.env`, `data/`, `google.json`, `client_secret*.json`, `google_client.json`, `imzo/`. Ularni `.gitignore` to‘sib turadi. `google_client.json` EXE va APK ichida tarqatiladi, lekin repoga qo‘yilmaydi: GitHub uni Google siri deb to‘sadi.
- **GitHub akkaunti himoyasi.** Repoga yoza olgan odam hamma foydalanuvchiga fayl yubora oladi. Ikki bosqichli kirish yoqilgan bo‘lsin.

## Texnik tomoni

- Tekshirish, yuklash, sha256: `core/updates.py` (kompyuter va telefon uchun umumiy). Ro‘yxatni yozadi va ruxsat bilan solishtiradi: `tools/nashr.py`. Relizni ikkala jarayon ham `tools/chiqarish.sh` orqali ochadi.
- Windows: `ui/updater.py` o‘rnatgichni `/YANGILASH` bilan ochadi va ilovani yopadi, `tools/ornatgich.nsi` fayllarni almashtirib, ilovani qayta ochadi. O‘rnatish yarmida to‘xtasa, oldingi versiya qaytadi.
- Android: `android/CLAUDE.md`.
