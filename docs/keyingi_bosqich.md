# Keyingi bosqichlar rejasi

Bu fayl yangi suhbatda ishni davom ettirish uchun. Kod xaritasi CLAUDE.md da.

## Kurs matnlari

102 ta dars, har darsning matni, 17 ta oraliq imtihon, hamma darsning qoidadan oldingi matni, 17 tadan Lesen va Hören matni (A1 da beshtadan, qolgan darajalarda to‘rttadan), bitta mashqlar kitobi, 48 ta tarjima matni, 47 ta suhbat mavzusi, 22 ta imtihon varianti va 15 ta “Qanday yoziladi” darsi tayyor. Qolgan ishlar:

1. **Nemis tili o‘qituvchisi ko‘rib chiqsin.** Matnlar AI yordamida yozilgan, avtomatik testlar faqat tuzilishini va o‘tilmagan so‘zlarni tekshiradi.
2. **Videolarni ko‘rib solishtirish.** Videolar darslarga YouTube’dagi nomi bo‘yicha bog‘langan, ichini hech kim ko‘rib chiqmagan. Bog‘lanishlar: `data_seed/video/darslar.tsv` va `grammatika.tsv`. Noto‘g‘risini topsangiz, shu ikki faylni va dars faylidagi `video:` qatorini o‘zgartiring, `tests/test_videos.py` uchalasi bir xilligini tekshiradi.
3. **Videosi yo‘q 11 ta dars:** A2: 9, 18. B1: 3, 23, 24. B2: 17, 18, 20, 22, 23, 24. Kursda bu mavzuda video yo‘q, dars maqsadlar bilan boshlanadi. O‘quvchi darsning o‘zida havola biriktira oladi.
4. **B1 va B2 ga ham 8 tadan imtihon varianti.** Har darajaning tuzilishi `core/exam_formats.py` da, variantlar `data_seed/exam/<daraja>/` da. Yangi fayl qo‘shilsa, kod o‘zgarmaydi.

5. **Uzun matnlarni nemis tili o‘qituvchisiga ko‘rsatish:** Lesen va Hören matnlarini AI yozgan, dastur faqat tuzilishini tekshiradi. Yangi matn qo‘shish: `data_seed/{lesen,hoeren}/<daraja>/<dars>.md`.
6. **Mashqlar kitoblari:** hozir faqat namuna (A1, 1–6-darslar). Egasi ma’qullasa, qolgan oraliqlarga ham tuziladi, keyin grammatika kitobi. Fayllari `data_seed/books/` da, formati `core/workbooks.py` da, PDF ni `tools/kitob/build.py` yasaydi.

Kutubxona: har darajada 4–5 ta kitob bor. Yangisi `data_seed/library/<daraja>/` ga fayl bo‘lib qo‘shiladi. `tests/test_library.py` kitobdagi har so‘z lug‘atda topilishini tekshiradi, topilmaganini `## So‘zlar` bo‘limiga yozing. Tarjima matnlari ham shunday (`tests/test_texts.py`).

Manbalar: Feruza O‘ralova, “Nemis tilini 0 dan o‘rganish” ([pleylist](https://youtube.com/playlist?list=PLkREkayoYCyJWJqU-mecKaouuLIEDRTZv)) va Dilfuza Latipovaning intensiv kursi, ikkalasi ham Ibrat Farzandlari kanalida.

## Android

- `core/` o‘zgarmaydi: kurs, tekshirish, takrorlash jadvali, kunlik reja, o‘yinlar, imtihonlar, baza, AI va bulutda birlashtirish shu yerda. Faqat `ui/` o‘rniga yangi interfeys yoziladi.
- Qayta yoziladigan joylar: mikrofon va ijro (`ui/audio.py`), budilnik (`core/reminders.py` Windows vazifalar jadvaliga tayanadi), Google bilan kirish (`GoogleAccount.connect` kompyuter brauzeriga mo‘ljallangan; telefon ham o‘sha mijozdan foydalanadi: ilova ildizidagi `google_client.json`, u bo‘lmasa, kompyuterdagi “Ulanish fayli” tugmasi bergan fayl).
- Bulutdagi nusxa umumiy: telefon va kompyuter `core/merge.py` orqali bir xil natijani ko‘radi.
- `google_client.json` hali qo‘yilmagan bo‘lsa, har kim shaxsiy (“Personal mode”) mijoz oladi. Hammaga bitta tugma uchun “External”, “In production” holatidagi loyiha kerak, qadamlari README’da. `drive.appdata` sezgir ruxsat emas, shuning uchun qo‘shimcha tekshiruv so‘ralmaydi.
