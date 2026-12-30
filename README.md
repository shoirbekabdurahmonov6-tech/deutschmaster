# DeutschMaster AI

Nemis tilini noldan B2 darajasigacha o‘rganish uchun Windows ilovasi. Asosi to‘rtta kurs, jami 102 ta dars: A1 (30 ta), A2, B1 va B2 (24 tadan). 91 tasiga Ibrat Farzandlarining mavzuga mos videosi biriktirilgan. Lug‘at, ustoz, eshitish, gap tuzish, tarjima, kutubxona va imtihon shu kursdagi joyingizni biladi va faqat o‘tilgan narsani so‘raydi. O‘tilganini esa ilova o‘z vaqtida o‘zi qaytaradi. Hamma xizmatlari bepul.

## Eslatma: boshqa Claude bilan davom ettirish

Hech narsani yodda tutish shart emas, qolganini Claude `CLAUDE.md` dan o‘qib, o‘zi yetaklaydi.

1. Yangi akkauntda [claude.ai/code](https://claude.ai/code) ni oching, GitHub hisobingizni ulang va `deutschmaster` reposini tanlang.
2. Shuni nusxalab yozing, oxirini to‘ldiring:

   > Bu mening nemis tili ilovam: github.com/shoirbekabdurahmonov6-tech/deutschmaster. Avval CLAUDE.md ni o‘qi. Men shuni xohlayman: … Tayyor bo‘lsa, yangi versiyasini chiqarishgacha o‘zing yetakla.

3. Claude so‘rasa, ikkita fayl kerak bo‘lishi mumkin: **imzo kaliti ZIP’i** va **`client_secret….json`**. Ikkalasini o‘zingizning yopiq Google Drive papkangizda saqlang. Ularni suhbatga ham, shu repoga ham yuklamang: Claude qaysi sahifaga kiritishni ko‘rsatadi, bu bir marta qilinadi.

Gemini kalitingiz va o‘rganish natijalaringiz ilovada qoladi, ularni Claude’ga berish shart emas.

## O‘rnatish (bir marta)

1. `DeutschMaster_AI_…_ornatish.exe` faylini oching.
   Windows “Kompyuteringizni himoya qildik” deb ogohlantirsa: “Batafsil”, keyin “Baribir ishga tushirish”. Bu ogohlantirish pulli raqamli imzosi yo‘q dasturlarning hammasida chiqadi.
2. “O‘rnatish” tugmasini bosing. Python kerak emas, administrator paroli so‘ralmaydi. Belgisi ish stolida va “Pusk” menyusida paydo bo‘ladi.

**Yangilash:** yangi versiya chiqsa, bosh sahifada “Yangi versiya keldi” xabari ko‘rinadi. **Yangilash** ni bosasiz: ilova faylni yuklaydi, tekshiradi, yopilib o‘rnatadi va o‘zi qayta ochiladi. Qo‘lda tekshirish: Sozlamalar → Ilova versiyasi. 2.7.1 va undan eski versiyada bu yo‘q, 2.8.0 o‘rnatgichini bir marta o‘zingiz ochasiz. Natijalar va kalitlar dasturdan alohida, `%LOCALAPPDATA%\DeutschMaster AI` papkasida turadi, shuning uchun yangilashda ham, dasturni o‘chirganda ham qoladi.
**ZIP nusxadan o‘tish:** birinchi ochilishda ilova eski papkani o‘zi topib, natijalarni ko‘chirishni taklif qiladi. Topmasa: Sozlamalar → Natijalar fayllari → Eski natijalarni qo‘shish.

### ZIP nusxa (kodni o‘zgartirmoqchi bo‘lsangiz)

1. ZIP faylni oddiy papkaga oching, masalan `D:\DeutschMaster_AI`. ZIP ichidan turib ishga tushirmang.
2. `1_ORNATISH.bat` faylini oching. Python bo‘lmasa, uni o‘rnatishni taklif qiladi. Internet kerak, 2-5 daqiqa ketadi.
3. `2_ISHGA_TUSHIRISH.bat` faylini oching. Keyingi safar faqat shu fayl kerak.
4. Kod o‘zgargandan keyin yangi EXE kerak bo‘lsa, `tools/EXE_YASASH.bat` faylini oching: tayyor o‘rnatgich `dist` papkasida paydo bo‘ladi. Uni hammaga chiqarish tartibi: `docs/versiya_chiqarish.md`.

**ZIP nusxani yangilash:** ilovani yoping, yangi ZIP’ni eski papka ustiga oching (“almashtirish”ga rozi bo‘ling) va `2_ISHGA_TUSHIRISH.bat`ni bosing. Kalitlar va natijalar joyida qoladi. ZIP boshqa papkaga ochilib qolsa ham zarari yo‘q: ilova yonidagi eski papkani topib, natijalar va kalitlarni ko‘chirishni taklif qiladi.

## Har kuni qanday o‘qiladi

1. **Bosh sahifa**ni oching va **Boshlash** ni bosing. Nima qilishni ilovaning o‘zi aytadi: tepada doim bitta vazifa turadi, tugatsangiz keyingisi chiqadi. Hozir iloji bo‘lmasa (masalan, ovoz chiqarib gapira olmaysiz), “Keyinroq” uni bugungi ro‘yxatning oxiriga suradi.
2. Kun tartibi: avval **takrorlash** (muddati kelgan lug‘at, mavzular va xato savollar), keyin **yangi dars** yoki oraliq imtihon, oxirida ikkita **mashq** (suhbat videosi, gap tuzish, tarjima, ustoz, kitob, eshitish, kursning yarmidan keyin email va esse). Mashqlar har kuni almashadi.
3. **Dars** hamma mavzuda bitta tartibda ketadi. Avvalgisining eng kam talabi bajarilmasa, keyingi bosqich ochilmaydi, bir marta tugatilgan dars esa qayta yopilmaydi:
   - **Eslash:** oldingi, 3 va 7 dars oldingi mavzulardan beshta savol.
   - **Ko‘rish:** 12 ta yangi so‘z va qoida ishlatilgan qisqa matn. Qoidani avval o‘zingiz topasiz.
   - **Qoida:** video va qisqa tushuntirish.
   - **Mashq:** osonidan qiyiniga 5 xil mashq, eski mavzular bilan aralash mashq, matnni to‘ldirish, eshitish. Yozma javobda birinchi xatodan keyin to‘g‘risi emas, ishora chiqadi.
   - **O‘zim:** shu qoida bilan beshta gap tuzasiz, keyin o‘zingiz haqingizda gapirasiz yoki yozasiz.
   - **Sinov.**
   Dars, grammatika yoki suhbat videosida yangi so‘z eshitsangiz, o‘sha sahifadagi **Yangi so‘z qo‘shish** ga yozing: artikli va ma’nosini ilova topadi. So‘z “Mening so‘zlarim” ro‘yxatida mavzu lug‘ati yonida turadi, ertadan boshlab mavzusi bilan birga so‘raladi. AI kaliti bo‘lsa, shu so‘zlar bilan mashqlarga yangi savollar ham qo‘shiladi.
4. Yangi darsning so‘zlari lug‘atga, grammatikasi gap tuzishga, ovozlari eshitish o‘yinlariga o‘zi qo‘shiladi.
5. Mashqda xato qilgan savolingiz ertaga, keyin yana 3 kundan so‘ng qaytadi. Ikki marta to‘g‘ri javob bersangiz, ro‘yxatdan chiqadi.
   Vergul, undov belgisi va bosh harf xato sanalmaydi. So‘z tanib olinadigan imlo xatosi qabul qilinadi, faqat to‘g‘risi eslatiladi. Artikl, fe’l shakli va so‘z tartibi esa muhim. Ilova noto‘g‘ri rad etdi deb o‘ylasangiz, “Javobim ham to‘g‘ri” tugmasini bosing: AI qayta ko‘radi va to‘g‘ri variantingizni eslab qoladi.
6. Daraja tugagach, ilova keyingisini boshlashni taklif qiladi va har kuni imtihonning bitta bo‘limini vazifaga qo‘shadi. Imtihonni istagan paytda ham sinab ko‘rish mumkin.
7. Darajani o‘zingiz ham tanlaysiz: **Kurs** sahifasining yuqorisidagi A1, A2, B1, B2 tugmalari. Hamma bo‘lim shu darajaga o‘tadi, oldingi natijalaringiz saqlanadi.

### Keyingi dars qachon ochiladi

1. **Hamma bosqich.** Oddiy mashqda 50 %, aralash mashq, eshitish va gap tuzishda 60 %, matnni to‘ldirishda 70 % kerak. AI yoki internet bo‘lmasa ham hammasini bajarsa bo‘ladi.
2. **Dars sinovi, 70 %.** O‘tsangiz, keyingi dars ochiladi.
3. **Oraliq imtihon, 70 %.** Har 6 mavzudan keyin (17 ta): so‘z va grammatika, matn, o‘qish va eshitish, qisqa yozma ish. O‘tmaguncha undan keyingi dars ochilmaydi. Xato ko‘p chiqqan mavzular o‘sha kuniyoq takrorga qaytadi.

### Kamchiliklar, Lesen va Hören, mashqlar kitobi

- **Kamchiliklarim:** qaysi mavzu va ko‘nikma orqada qolayotganini xatolaringizdan topadi va shu mavzulardan mashq beradi. Har 10 darsdan keyin xulosa chiqadi, keyingi xulosada nima tuzalgani ko‘rinadi.
- **Lesen (o‘qish):** 60 gapdan boshlanadigan uzun matn, savollar va 8 ta bo‘sh joy. **Hören (eshitish):** uzun suhbat, lavhada 16 ta so‘z, shundan 8 tasi ortiqcha. B1 va B2 da 10 ta bo‘sh joy va 20 ta so‘z. Jami 34 ta matn, har oraliq imtihonga bir juftdan.
- **Kutubxona → Mashqlar kitobi:** oraliq imtihongacha 200 ta topshiriqli PDF, rangli va printer uchun oq-qora. Qog‘ozda ishlaysiz, javobni ilovada qo‘lda kiritasiz yoki varaqni suratga olib tekshirasiz. Suratdagi yozuvni AI o‘qiydi (kalit va internet kerak), o‘qilganini siz tasdiqlaysiz, keyin ilova kalit bilan tekshiradi. Hozircha bitta namuna bor: A1, 1–6-darslar.

### Takrorlash jadvali

| Nima | Qaysi kunlari qaytadi | Qachondan sanaladi |
|---|---|---|
| Dars lug‘ati, suhbat mavzusining lug‘ati | 1, 3, 7, 14, 30, 70-kun | so‘zlari yodlangan kundan |
| Dars mavzusi: 10 ta savol va matn | 1, 2, 7-kun | dars sinovidan o‘tilgan kundan |

- Har darsning o‘z jadvali bor. Bir kunga bir nechta darsning lug‘ati to‘g‘ri kelsa, hammasi so‘raladi. Oxirgi kunidan keyin boshqa so‘ralmaydi.
- Bir necha kun kirmasangiz, hech narsa yo‘qolmaydi: qolgan takrorlar ham shuncha kunga suriladi.
- Bilmagan so‘zingiz **xatolar banki**ga tushadi va dars jadvalidan tashqari har kuni qaytadi. 3 marta ketma-ket to‘g‘ri javob bersangiz, bankdan chiqadi.
- Jadval **Lug‘at → Jadval**da, har darsning keyingi sanasi **Kurs**da ko‘rinadi. Kunlarni **Sozlamalar → Takrorlash kunlari**da o‘zgartirasiz.
- Eski versiyada o‘tilgan darslar ham jadvalga kiradi: birdan emas, kuniga ikkitadan.

## Bepul kalitlar

Ilovada **Sozlamalar** sahifasini oching, kalitni joylang va “Saqlash va tekshirish” tugmasini bosing.

| Xizmat | Kalit olinadigan joy | Nima uchun |
|---|---|---|
| **Gemini** (asosiy) | <https://aistudio.google.com/apikey> | O‘zbekcha nutqni tushunish, jonli suhbat, topshiriq tuzish va baholash |
| Groq (zaxira) | <https://console.groq.com/keys> | Gemini’ning kunlik limiti tugaganda ishlaydi |

Gemini kalitining o‘zi yetadi. Karta raqami so‘ralmaydi. Kalitni bir marta joylaysiz: yangilanishda o‘chmaydi, Google bilan kirgan bo‘lsangiz, boshqa qurilmangizga ham o‘zi o‘tadi. U qurilmadagi `.env` faylida va o‘z Drive’ingizdagi yashirin papkada turadi, hech kimga yubormang.

**Kalitsiz ishlaydi:** 102 ta dars (ustoz bilan suhbatdan tashqari), takrorlash, lug‘at, kutubxona, gap tuzish (batafsil tahlilsiz), 12 ta eshitish o‘yini, imtihonning Hören va Lesen bo‘limlari. Tarjima, Schreiben va Sprechen’ni kalitsiz namunaga qarab o‘zingiz baholaysiz, oraliq imtihonning yozma qismi esa ballga qo‘shilmaydi.
**Internetsiz ishlaydi:** grammatika, mashqlar, takrorlash, lug‘at, matnlar, kitoblar va so‘zlarining ma’nosi, sinov va imtihon matnlari. Videolar YouTube’da ochiladi. Ovoz internetdan olinadi, bir marta eshitilgani kompyuterda saqlanib qoladi.

## Google bilan kirish (ixtiyoriy)

Natijalaringiz Google Drive’ga saqlanadi, telefonda va boshqa kompyuterda ham shu joydan davom etasiz. Bepul. Tugma **Bosh sahifa**ning tepasida va **Sozlamalar**da turadi.

**Ilovaning o‘z ulanishi bor bo‘lsa** (dastur papkasida `google_client.json` fayli turadi): **Google bilan kirish** ni bosasiz, brauzerda akkauntingizni tanlab, **Continue** yoki **Allow** ni bosasiz. Tamom. Har qurilmada shunday, fayl ko‘chirish kerak emas. Google loyihasi hali **Testing** holatida bo‘lsa, faqat [Audience](https://console.cloud.google.com/auth/audience) sahifasidagi **Test users** ro‘yxatiga qo‘shilgan akkauntlar kira oladi va har 7 kunda qayta kirish so‘raladi. **Publish app** dan keyin bu cheklovlar qolmaydi.

**Bu fayl hali bo‘lmasa,** har kim o‘ziga bir marta ulanish faylini oladi, ilova qadamlarni ekran burchagidagi kichik oynada ko‘rsatib turadi:

1. **Google bilan kirish** ni bosing va ochilgan sahifaga shaxsiy Gmail akkauntingiz bilan kiring (o‘quv yurti yoki ish akkauntida ruxsat berilmagan bo‘lishi mumkin). Shartlar (Terms of Service) katagini belgilab, **Continue**, keyin **Download JSON** ni bosing.
2. Faylni ilova Yuklamalar papkasidan o‘zi topadi va kirish sahifasini ochadi. O‘sha akkauntni tanlab, **Continue** yoki **Allow** ni bosing. Natijalar darhol saqlanadi.
3. Boshqa kompyuter uchun: **Sozlamalar → Ulanish fayli** ni saqlab, o‘zingizga yuboring (masalan, Telegram orqali). U yerda faylni yuklab oling va **Google bilan kirish** ni bosing.

### Hammaga bitta tugma qilish (ilova egasi uchun, bir marta)

1. [Yangi loyiha](https://console.cloud.google.com/projectcreate) oching va unda [Drive API](https://console.cloud.google.com/apis/library/drive.googleapis.com) ni yoqing (**Enable**).
2. [Branding](https://console.cloud.google.com/auth/branding): **Get started**, ilova nomi va emailingiz, **External**, keyin **Create**. So‘ng shu sahifada bosh sahifa, maxfiylik siyosati va shartlar havolasini hamda ularning domenini kiriting: ularsiz **Publish app** kulrang turadi. Tayyor sahifalar `docs/` papkasida, GitHub Pages ularni bepul ko‘rsatadi (repo Settings → Pages → `main`, `/docs`). Logotip yuklamang: u Google tekshiruvini talab qiladi.
3. [Audience](https://console.cloud.google.com/auth/audience): **Publish app**. Aks holda kirish 7 kunda tugaydi va faqat ro‘yxatdagi odamlar kira oladi.
4. [Clients](https://console.cloud.google.com/auth/clients): **Create client**, **Desktop app**, **Create**, **Download JSON**.
5. Faylni `google_client.json` nomi bilan dastur papkasiga (`models.json` yoniga) qo‘ying va `tools/EXE_YASASH.bat` bilan yangi EXE yasang. Android ilovasi ham shu faylni oladi: bulutdagi papka loyihaga bog‘liq, shuning uchun ikkalasida bitta fayl bo‘lsin.

Oldin shaxsiy fayl bilan ulanganlar Sozlamalarda **Qayta kirish** ni bir marta bosadi, natijalari joyida qoladi.

### Bilib qo‘ying

- Ilova Drive’da faqat o‘zining yashirin papkasini ko‘radi, boshqa fayllaringizga kira olmaydi.
- Saqlanadi: so‘zlar va takrorlash jadvali, dars, o‘yin va imtihon natijalari, xatolar, video qaydlari, tarjimalar va yozma ishlar, suhbatlar matni va AI kalitlaringiz (shu bo‘limda o‘chirib qo‘yish mumkin, unda Drive’dan ham o‘chadi). Budilnik saqlanmaydi.
- Har 10 daqiqada va ilova yopilganda o‘zi saqlaydi. Ikki kompyuterdagi natijalar qo‘shiladi, birortasi yo‘qolmaydi.
- Shaxsiy fayl bilan ulanganda Google `client_user_mismatch` xatosini ko‘rsatsa, boshqa akkaunt tanlangan: **Sahifani qayta ochish** ni bosib, fayl olingan akkauntni tanlang. Har kim o‘zi uchun alohida fayl oladi.
- `deleted_client` xatosi chiqsa (Google 6 oy ishlatilmagan faylni o‘chiradi): **Bekor qilish**, keyin **Yangi fayl bilan ulash**.
- Fayl boshqa papkaga tushgan bo‘lsa, **Faylni o‘zim ko‘rsataman** ni bosing. Ilova Yuklamalar papkasi, undagi “Telegram Desktop” va ish stolini kuzatadi.

## Bo‘limlar

| Bo‘lim | Nima qiladi |
|---|---|
| Bosh sahifa | Hozir qilinadigan bitta vazifa, bugungi reja, yo‘l xaritasi (keyingi oraliq imtihongacha), yaqin kunlardagi takrorlar, soat, sana va eslatma vaqti |
| Kurs | A1, A2, B1 va B2: 102 ta dars, 17 ta oraliq imtihon, har mavzu yana qachon kelishi, xatolarni takrorlash |
| Video darslar | **Grammatika:** Feruza O‘ralovaning 100 ta videosi ketma-ket, har biri o‘z darsiga bog‘langan, darsi yo‘g‘ining qisqa qoidasi va savollari bor. **Suhbat:** Dilfuza Latipovaning intensiv kursi, 47 ta mavzu, 480 ta so‘z, iboralar va shu mavzuda ustoz bilan suhbat. **Ochilgan darslar:** hozirgacha ochilgan hamma darslarning videosi bir joyda, bitta tugma ularni YouTube’da pleylist qilib ketma-ket ochadi. **Mening videolarim:** o‘zingiz qo‘shgan havolalar. Har videoga konspekt yozasiz |
| Ovozli ustoz | O‘zbekcha, nemischa yoki aralash gapirasiz. 6 ta ustoz, har birining o‘z fe’l-atvori bor: Temur, Jasur, Karim aka, Zarina, Lola, Nilufar opa. Ustoz bitta aniq savol beradi, har gapining o‘zbekchasi ham bor. Qiynalsangiz, yordam so‘rang yoki **Namuna** ni bosing: Temur va Zarina avval ishora beradi, qolganlari darhol namuna tuzadi. Ustoz o‘zingiz qo‘shgan, muddati kelgan va qiynalgan so‘zlaringizni suhbat ichida so‘raydi: aytganingiz takrorlangan hisoblanadi, bilmaganingiz xatolar bankiga, yangi o‘rganganingiz lug‘atga tushadi |
| Lug‘at | Kartochkalar, har darsning takrorlash jadvali, xatolar banki, so‘zlarni bittalab yoki ro‘yxat bilan qo‘shish, lug‘atni PDF qilib saqlash |
| Kutubxona | Darajangizga moslangan 18 ta kitob, o‘zingizning PDF, EPUB, FB2 va TXT kitoblaringiz, bepul manbalar. Istalgan so‘zni bosasiz: ma’nosi, artikli va shakllari chiqadi |
| Eshitish | 12 ta o‘yin: so‘z topish, o‘xshash tovushlar, harflab aytish, diktant, raqam ovi, e’lonlar, soat, dialog va boshqalar. 5 tasi boshidan ochiq, qolgani darslar bilan ochiladi |
| Gap tuzish | 797 ta tayyor gap, faqat o‘tilgan darslarning so‘zlari va grammatikasidan. Kutmasdan chiqadi, to‘g‘ri javob darhol tan olinadi. Xato bo‘lsa, AI artikl, so‘z tartibi, fe’l va kelishikni tahlil qiladi |
| Tarjima | 48 ta matn: ertak, hikoya va gazeta xabari. Gapma-gap o‘zbekchaga o‘girasiz, AI baholaydi va tushunmagan so‘zingizni ertaga so‘raydi. Matnlar darslar bilan birga ochiladi |
| Email yozish | “Qanday yoziladi” darslari (qoida, qolip, iboralar, namuna, savollar), Leitpunkte, so‘z sanagich, imtihon taymeri, 100 ballik baho |
| Esse yozish | “Qanday yoziladi” darslari, tuzilma, konnektorlar va lug‘at tahlili, 100 ballik baho |
| Imtihon | Goethe-Zertifikat A1, A2, B1 va B2 tuzilishida: A1 va A2 da 8 tadan, B1 va B2 da 3 tadan variant. Hören, Lesen, Schreiben, Sprechen. Taymer, 100 ballik natija, har darajaning rasmiy o‘tish qoidasi |

Imtihon topshiriqlari shu ilova uchun yozilgan. Rasmiy sertifikat faqat Goethe-Institut imtihonida beriladi.

## Kutubxona

- **Tayyor kitoblar.** A1, A2, B1 va B2 uchun hikoya, ertak va maqolalar. Har kitob kursning qaysi darsidan keyin oson bo‘lishi yozilgan. Bob oxirida 3 ta savol bor. Darsi o‘tilgan kitob bo‘lsa, kunlik vazifalarga “Kitobdan bir bob o‘qing” qo‘shiladi.
- **So‘zni bosing.** O‘ng tomonda ma’nosi internetsiz chiqadi. “Kartochkaga qo‘shish” uni bugungi kartochkalarga gapi bilan qo‘yadi. Kalit kiritilgan bo‘lsa, “Shu gapdagi ma’nosi” va “Tarjimasi” ham ishlaydi: javobini AI beradi.
- **Tinglash.** Matn gapma-gap ovozda o‘qiladi, o‘qilayotgan gap belgilanadi. “Sekin” tugmasi tezligini kamaytiradi. So‘zni bosib qo‘ysangiz, o‘sha gapdan boshlanadi.
- **Mening kitoblarim.** “Kitob qo‘shish” orqali PDF, EPUB, FB2 yoki TXT fayl tanlaysiz. To‘xtagan joyingiz eslab qolinadi. Fayllar faqat shu kompyuterda turadi, bulutga yuborilmaydi. Skaner qilingan PDF ochiladi, lekin ichida matn yo‘qligi uchun so‘zini bosib bo‘lmaydi. Do‘kondan olingan himoyalangan (DRM) kitoblar ochilmaydi.
- **Bepul manbalar.** Goethe-Institut Onleihe, Project Gutenberg va sodda tildagi yangiliklar havolalari.

## PDF va videolar

- **Lug‘at → PDF:** ochilgan darslar, bitta daraja, hamma so‘zlar (1700 dan ortiq), xatolar banki yoki o‘zingiz qo‘shgan so‘zlar. Har so‘z artikli, ko‘pligi yoki fe’l shakllari, tarjimasi va misoli bilan jadvalda turadi. “Ochilgan darslar” PDF’ida har darsning videosiga bosiladigan havola ham bor.
- **Videolar yuklab olinmaydi.** Ular Ibrat Farzandlari kanalida, YouTube’da turadi. [YouTube shartlari](https://www.youtube.com/static?template=terms) videoni boshqa dastur bilan yuklab olishga ruxsat bermaydi. Internetsiz ko‘rish faqat YouTube’ning o‘zidagi **Download** tugmasi bilan bo‘ladi, u [YouTube Premium](https://support.google.com/youtube/answer/11977233) obunasida ishlaydi.

## O‘z so‘z va videolaringizni qo‘shish

- **Ilovaning o‘zida:** Lug‘at → So‘z qo‘shish → “Tayyor ro‘yxatni joylash”. Har qatorda bitta so‘z, Excel’dan nusxa ham bo‘ladi:

  ```
  der Tisch, die Tische = stol
  das Wasser, - = suv
  gehen (geht, ist gegangen) = bormoq
  ```
- **Fayl orqali:** `data_seed/vocab_*.tsv` va `data_seed/videos.tsv`. Ilova keyingi ochilishda o‘zgarishni o‘zi oladi. O‘rganish natijalaringiz saqlanib qoladi.

## Budilnik

Sozlamalar → Eslatma. Vaqt, hafta kunlari va ohangni o‘zingiz tanlaysiz, bir nechta vaqt qo‘shish mumkin. Ilova yopiq bo‘lsa ham chaladi: vaqti kelganda uni Windows’ning vazifalar jadvali ochadi. Kompyuter o‘sha paytda o‘chiq bo‘lsa, yoqilgandan keyin birozdan so‘ng chaladi. Papka boshqa joyga ko‘chirilsa, ilovani bir marta oching: eslatma yangi joyga o‘zi yoziladi.

## Papkalar tuzilishi

```
DeutschMaster_AI/
├── 1_ORNATISH.bat          bir marta: Python muhiti va kutubxonalar
├── 2_ISHGA_TUSHIRISH.bat   ilovani ochish
├── main.py                 ishga tushirish nuqtasi
├── core/                   mantiq: kurs, baza, AI, ovoz, imtihon, bulut (oynaga bog‘liq emas)
├── ui/                     kompyuter oynasi, har sahifa alohida faylda
├── models.json             AI modellar ro‘yxati
├── tutors.json             6 ta ustoz: ism, xarakter, ovoz va tembr
├── prompts/                AI ko‘rsatmalari, har biri alohida faylda
├── data_seed/              darslar, so‘zlar, videolar, matnlar, kitoblar, eshitish va imtihon topshiriqlari (oddiy matn fayllari)
├── assets/                 rasmlar, belgilar, budilnik ohanglari
├── docs/                   keyingi bosqichlar rejasi
├── tools/                  o‘rnatiladigan EXE yasash (EXE_YASASH.bat)
├── tests/                  avtomatik testlar
└── data/                   sizning natijalaringiz (o‘zi yaratiladi, o‘rnatilgan EXE’da %LOCALAPPDATA% ichida)
```

## Ko‘p uchraydigan holatlar

- **Mikrofon ochilmadi:** Windows Sozlamalar → Maxfiylik va xavfsizlik → Mikrofon → “Ish stoli ilovalari”ga ruxsat bering.
- **O‘zbekcha gap noto‘g‘ri yozildi:** “Avto” o‘rniga “O‘zbekcha”ni tanlang yoki xabar ostidagi “Tuzatish”ni bosing. Gemini kaliti kiritilganini tekshiring.
- **Bepul limit tugadi:** Groq va Gemini’da kunlik limit bor. Ilova qancha kutishni aytadi, ikkinchi kalitni kiritsangiz davom etadi.
- **Model o‘chirilgan:** `models.json` faylida model nomini almashtiring, boshqa hech narsa o‘zgarmaydi.
- **Darsni qayta o‘tish:** kursda tugagan darsni oching, hamma bosqichi ochiq turadi. Sinovni qayta topshirsangiz, eng yaxshi natija qoladi.
- **Takrorlash juda ko‘p tuyulsa:** Sozlamalar → Takrorlash kunlari → kunlarni kamaytiring, masalan `1, 7, 30`. Jadval darhol qayta hisoblanadi.
- **Boshqa xato:** `xatolar.log` faylini Claude’ga yuboring. U Sozlamalar → Natijalar fayllari → Papkani ochish, `data` papkasi ichida.

Avatarni almashtirish uchun `assets/avatars/<ustoz>/` ichidagi `idle.png`, `talking.png`, `thinking.png` rasmlarini o‘z rasmingizga almashtiring. Rasm bo‘lmasa, o‘rniga oddiy belgi chiqadi.

Belgilar: [Lucide](https://lucide.dev), ISC litsenziyasi (`assets/icons/LICENSE.txt`). PDF shrifti: [Inter](https://rsms.me/inter/), SIL Open Font License (`assets/fonts/Inter-OFL.txt`). PDF sahifalari: [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) va PDFium, BSD hamda Apache litsenziyalari.
