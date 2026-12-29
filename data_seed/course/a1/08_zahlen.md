# 8 | Sonlar | Die Zahlen
video: -7a-Uu4_voE
stage: A1.1
topic: XA
grammar: Zahlen von 0 bis 1000
goal: 0 dan 1000 gacha sonlarni aytasiz va eshitib tushunasiz.
goal: Narx, telefon raqami va yoshni aytasiz.

## Grammatika
### 0 dan 12 gacha: yodlanadi
null, eins, zwei, drei, vier, fünf, sechs, sieben, acht, neun, zehn, **elf**, **zwölf**
### 13 dan 19 gacha: son + zehn
drei**zehn**, vier**zehn**, fünf**zehn**, **sech**zehn, **sieb**zehn, acht**zehn**, neun**zehn**
> 16 va 17 da harf tushib qoladi: sech**s**zehn emas, **sechzehn**; sieb**en**zehn emas, **siebzehn**. 60 va 70 da ham shunday: **sechzig**, **siebzig**.
### O‘nliklar
| Son | Yozilishi | Son | Yozilishi |
| 20 | zwan**zig** | 60 | sech**zig** |
| 30 | drei**ßig** | 70 | sieb**zig** |
| 40 | vier**zig** | 80 | acht**zig** |
| 50 | fünf**zig** | 90 | neun**zig** |
### 21 dan 99 gacha: avval birlik, keyin o‘nlik
Nemischada ikki xonali son **teskari** o‘qiladi: 25 = “besh va yigirma” = fünf**und**zwanzig. Hammasi qo‘shib yoziladi.
= einundzwanzig = 21 (“eins” ning “s” harfi tushadi)
= siebenunddreißig = 37
= vierundachtzig = 84
### 100 dan yuqori
Yuzlikdan keyin odatdagidek davom etadi: 100 (ein)hundert, 145 hundertfünfundvierzig, 300 dreihundert, 1000 (ein)tausend.
### Narx
= Das kostet zwölf Euro fünfzig. = Bu 12,50 yevro turadi.
= Was kosten die Äpfel? = Olmalar qancha turadi?
! Telefon raqamini yozib olayotganda shoshmang: “vierundsechzig” eshitilsa, 46 emas, **64** yoziladi.

## So‘zlar
n|die|Zahl|Zahlen|son|Die Zahl ist groß.|Son katta.
n|die|Nummer|Nummern|raqam|Wie ist Ihre Nummer?|Raqamingiz qanday?
n|das|Telefon|Telefone|telefon|Das Telefon ist neu.|Telefon yangi.
n|der|Preis|Preise|narx|Der Preis ist gut.|Narxi yaxshi.
n|der|Euro|Euros|yevro|Das kostet zehn Euro.|Bu o‘n yevro turadi.
n|das|Geld|Gelder|pul|Ich habe kein Geld.|Pulim yo‘q.
n|der|Apfel|Äpfel|olma|Der Apfel kostet einen Euro.|Olma bir yevro turadi.
v||kaufen|kauft, hat gekauft|sotib olmoq|Ich kaufe Brot.|Men non sotib olyapman.
v||bezahlen|bezahlt, hat bezahlt|to‘lamoq|Wir bezahlen zusammen.|Biz birga to‘laymiz.
a||teuer||qimmat|Das Hotel ist teuer.|Mehmonxona qimmat.
a||billig||arzon|Der Tee ist billig.|Choy arzon.
d||zusammen||birga, jami|Zusammen zwanzig Euro.|Jami yigirma yevro.

## Mashq: match | Sonni yozilishi bilan juftlang
sechzehn = 16
sechzig = 60
siebzehn = 17
siebzig = 70

## Mashq: choice | Qaysi son?
vierundsechzig = *64 / 46 / 604 # Avval birlik: vier, keyin o‘nlik: sechzig.
dreiunddreißig = *33 / 30 / 303 # drei + und + dreißig.
hundertfünf = *105 / 150 / 500 # hundert + fünf.
neunundvierzig = *49 / 94 / 409 # neun, keyin vierzig.

## Mashq: fill | Sonni so‘z bilan yozing
Ich bin ___ Jahre alt. (20) = zwanzig
Das Brot kostet ___ Euro. (3) = drei
Das Buch kostet ___ Euro. (12) = zwölf
Das Buch kostet ___ Euro. (11) = elf

## Mashq: truefalse | To‘g‘ri yozilganmi?
21 = einundzwanzig = + # “eins” ning “s” harfi tushib qoladi.
17 = siebenzehn = - # To‘g‘risi: siebzehn.
30 = dreizig = - # Yagona istisno: dreißig, ß bilan.
58 = achtundfünfzig = + # acht + und + fünfzig.

## Mashq: dictation | Tinglang, sonni so‘z bilan yozing
Das kostet fünfzehn Euro. = Bu 15 yevro turadi.
Ich bin dreißig Jahre alt. = Men 30 yoshdaman.
Zusammen zwanzig Euro. = Jami 20 yevro.
Die Äpfel kosten vier Euro. = Olmalar 4 yevro turadi.

## Eshitish | Bozorda | Xaridor meva sotuvchisi bilan gaplashyapti.
Verkäuferin (f): Guten Tag! Was möchten Sie?
Herr Omar (m): Guten Tag! Was kosten die Äpfel?
Verkäuferin (f): Ein Kilo kostet zwei Euro fünfzig.
Herr Omar (m): Gut, ich nehme zwei Kilo. Und ein Brot, bitte.
Verkäuferin (f): Das Brot kostet drei Euro. Zusammen acht Euro, bitte.
Herr Omar (m): Hier sind zehn Euro.
? Was kostet ein Kilo Äpfel? = *2,50 Euro / 5,20 Euro / 2,15 Euro # “zwei Euro fünfzig”.
? Wie viel Kilo Äpfel nimmt der Mann? = *zwei / drei / zehn # “ich nehme zwei Kilo”.
? Was kostet alles zusammen? = *8 Euro / 10 Euro / 3 Euro # “Zusammen acht Euro”.

## Suhbat
Do‘kondagi suhbat: ustoz sotuvchi, siz xaridor. Narxini so‘rang, ikki narsa sotib oling va qancha to‘lashni ayting. Oxirida telefon raqamingizni nemischa ayting (o‘ylab topilgan raqam bo‘lsin).
