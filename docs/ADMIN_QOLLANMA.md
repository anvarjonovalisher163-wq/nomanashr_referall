# Admin panel bo'yicha qo'llanma

Bu qo'llanma referal konkurs botining adminlari uchun yozilgan. Unda admin paneldagi har bir bo'lim, konkursni boshidan oxirigacha o'tkazish tartibi va tez-tez uchraydigan muammolar yechimi bor.

> **Yangilanish:** admin panel endi bot ichidagi menyuda emas, **Telegram Mini App** (veb-ilova) ichida. Chat pastidagi **«Admin»** tugmasini bosing yoki `/admin` yozing. Bo'limlar: Boshqaruv, Konkurs, E'lon, Sozlamalar (kanallar, bot sozlamalari, Bot matnlari, Adminlar). Quyidagi tushuntirishlar mazmunan o'zgarmagan, faqat tugmalar veb-ilovada joylashgan. E'lon endi matn + rasm + tugmalar bilan yuboriladi.

## Mundarija

1. [Admin panelni ochish](#1-admin-panelni-ochish)
2. [Konkursni boshlash: qadamma-qadam](#2-konkursni-boshlash-qadamma-qadam)
3. [📊 Statistika](#3--statistika)
4. [📢 E'lon yuborish](#4--elon-yuborish)
5. [🎯 Konkurs](#5--konkurs)
6. [📡 Majburiy kanallar](#6--majburiy-kanallar)
7. [📝 Bot matnlari](#7--bot-matnlari)
8. [⚙️ Bot sozlamalari](#8-️-bot-sozlamalari)
9. [📥 Foydalanuvchilar (Excel)](#9--foydalanuvchilar-excel)
10. [👮 Adminlar](#10--adminlar)
11. [G'oliblar qanday aniqlanadi](#11-goliblar-qanday-aniqlanadi)
12. [Muammolar va yechimlar](#12-muammolar-va-yechimlar)
13. [Server buyruqlari](#13-server-buyruqlari)

---

## 1. Admin panelni ochish

Botga `/admin` deb yozing yoki pastki menyudagi **⚙️ Admin panel** tugmasini bosing. Panel faqat adminlarga ochiladi, oddiy foydalanuvchilar uni ko'rmaydi.

Bosh menyuda quyidagi bo'limlar bor:

| Tugma | Vazifasi |
|---|---|
| 📊 Statistika | Foydalanuvchilar, faollik, konkurs va kanallar bo'yicha raqamlar |
| 📢 E'lon yuborish | Hammaga yoki tanlangan guruhga xabar yuborish |
| 🎯 Konkurs | Konkurs shartlari, sana, g'oliblarni aniqlash |
| 📡 Majburiy kanallar | Obuna bo'lish shart bo'lgan kanallar |
| 📝 Bot matnlari | Bot yuboradigan har bir matn, rasm va tugma |
| ⚙️ Bot sozlamalari | Botni yoqish/o'chirish va boshqa sozlamalar |
| 📥 Foydalanuvchilar (Excel) | Barcha foydalanuvchilar ro'yxati faylda |
| 👮 Adminlar | Qo'shimcha adminlar |

> **Maslahat.** Biror amalni boshlab, yarim yo'lda qoldirsangiz (masalan, «Kanal qo'shish» ni bosib, hech narsa yubormasangiz), bot keyingi xabaringizni o'sha amalga javob deb qabul qiladi. Bunday paytda **❌ Bekor qilish** ni bosing yoki `/admin` deb yozing.

---

## 2. Konkursni boshlash: qadamma-qadam

1. **Botni kanallarga admin qiling.** Har bir majburiy kanalda bot admin bo'lishi shart, aks holda u obunani tekshira olmaydi.
2. **📡 Majburiy kanallar → ➕ Kanal qo'shish** orqali kanallarni qo'shing.
3. **🎯 Konkurs** bo'limida quyidagilarni kiriting:
   - **👥 Takliflar soni (N):** qozonga kirish uchun nechta do'st taklif qilish kerak;
   - **🏆 G'oliblar soni:** nechta g'olib tanlanadi;
   - **📅 Sana:** g'oliblar aniqlanadigan sana va vaqt;
   - **🎁 Sovg'a matni:** sovg'alar haqida matn.
4. **📝 Bot matnlari** bo'limida start xabarini va boshqa matnlarni o'zingizga moslang.
5. **🎯 Konkurs → ▶️ Boshlash** ni bosing.
6. Botni o'zingiz sinab ko'ring: `/start` bosing, kanallar chiqishini va taklif havolasi ishlashini tekshiring.

Shundan keyin bot hamma ishni o'zi bajaradi: takliflarni sanaydi, qozonni to'ldiradi va belgilangan sanada g'oliblarni aniqlaydi.

---

## 3. 📊 Statistika

Bu bo'limda quyidagilar ko'rinadi:

- **Foydalanuvchilar:** jami, faol, botni bloklaganlar, bugun qo'shilganlar.
- **Faol foydalanuvchilar:** oxirgi 24 soat, 7 kun va 30 kun ichida botga yozgan yoki tugma bosganlar soni.
- **Konkurs:** tasdiqlangan takliflar, obunani kutayotgan takliflar, random qozondagilar soni va g'oliblar sanasi.
- **Har bir majburiy kanal bo'yicha:**
  - **Obunachilar:** kanaldagi hozirgi obunachilar soni;
  - **(+N hisob boshlangandan beri):** kanal botga qo'shilgandan beri qancha o'sgani. Bu raqamga botdan kelmagan obunachilar ham kiradi;
  - **Bot orqali obuna bo'ldi:** bot «obuna bo'ling» degandan keyin obuna bo'lganlar soni (jami va bugun).

> «Faol foydalanuvchilar» faqat botga biror narsa yozgan yoki tugma bosganlarni sanaydi. Xabarni faqat o'qigan odam bu hisobga kirmaydi, chunki Telegram botga buni aytmaydi.

---

## 4. 📢 E'lon yuborish

### Qadamlar

1. **📢 E'lon yuborish** ni bosing.
2. Xabarni yuboring. Bu matn, rasm, video, GIF, fayl, audio, ovozli xabar, stiker yoki so'rovnoma bo'lishi mumkin.
3. **➕ Tugma qo'shish** yoki **➡️ Tugmasiz davom etish** ni tanlang.
4. Bot xabar qanday ko'rinishini oldindan ko'rsatadi.
5. **Kimga yuborishni** tanlang. Shu tugmani bosishingiz bilan yuborish boshlanadi.

> Albom (bir nechta rasm birga) yuborib bo'lmaydi. Har safar bitta rasm yoki video yuboring.

### Tugmalar formati

Har bir qator klaviaturaning bitta qatori bo'ladi. Bitta qatorga bir nechta tugma qo'yish uchun ularni `|` belgisi bilan ajrating.

| Yozilishi | Nima qiladi |
|---|---|
| `Kanalimiz - https://t.me/kanal` | Havolani ochadi |
| `Kanal - @kanal_username` | Telegram kanal yoki profilni ochadi |
| `Ilova - webapp:https://site.uz` | Web App (mini ilova) ochadi |
| `Ulashish - share:Zo'r bot ekan!` | Botni shu matn bilan ulashadi |
| `Taklif qilish - ref` | Har bir odamga **o'zining** taklif havolasini ulashish tugmasi |
| `Botga o'tish - bot` | Botni ochadi |
| `Shartlar - alert:3 ta do'st taklif qiling` | Bosilganda kichik oyna chiqaradi |

Misol:
```
Kanal - @kanal | Sayt - https://site.uz
Do'stlarni taklif qilish - ref
```

### Kimga yuborish (varonka)

| Guruh | Kimlar |
|---|---|
| 👥 Hammaga | Botni bloklamagan barcha foydalanuvchilar |
| 📡 Kanallarga obuna bo'lmaganlar | Botga kirgan, lekin kanallarga obuna bo'lmaganlar |
| 🙋 Obuna bo'lgan, hech kimni taklif qilmagan | Shartning birinchi qismini bajarganlar |
| ⏳ Taklif qilgan, lekin N taga yetmagan | Qozonga kirishiga oz qolganlar |
| 🎲 Random qozondagilar | Shartni to'liq bajarganlar |

- Qavs ichida har bir guruhdagi odamlar soni ko'rsatiladi.
- «Obuna bo'lmaganlar» soni taxminiy (~). Yuborishdan oldin bot har bir odamning obunasini qayta tekshiradi va obuna bo'lib bo'lganlarga xabar yubormaydi. Shu sababli bu guruhga yuborish biroz sekinroq ketadi.
- Adminlar «Hammaga» guruhidan boshqa guruhlarga kirmaydi.

### Yuborish tezligi

Telegram cheklovi sababli bot sekundiga taxminan 25 ta xabar yuboradi. 1 000 kishiga taxminan 40 soniya, 40 000 kishiga taxminan 27 daqiqa ketadi. Yuborish fonda bo'ladi, bot shu vaqtda ham ishlayveradi. Oxirida hisobot keladi: nechta yetkazildi, nechtasi botni bloklagan, nechtasida xato bo'lgan.

---

## 5. 🎯 Konkurs

| Tugma | Vazifasi |
|---|---|
| ▶️ Boshlash / ⏸ To'xtatish | Konkursni yoqadi yoki to'xtatadi. Boshlash uchun kelajakdagi sana belgilangan bo'lishi kerak |
| 👥 Takliflar soni (N) | Qozonga kirish uchun kerakli takliflar soni |
| 🔁 Kunlar soni | G'oliblar necha kun davomida aniqlanadi (bir martalik konkurs uchun — 1) |
| 🏆 Har kuni g'oliblar soni | Har bir o'yinda (kunda) nechta g'olib tanlanadi |
| 📅 Sana | Keyingi (birinchi) o'yin vaqti. Format: `31.12.2026 20:00` yoki `2026-12-31 20:00` (Toshkent vaqti). Keyingi o'yinlar har kuni shu vaqtda o'tadi |
| 🎁 Sovg'a matni | Sovg'alar haqida matn. «Konkurs haqida» bo'limida va g'olibga boradigan xabarda chiqadi |
| 📥 Qozon ro'yxati (CSV) | Qozondagilar ro'yxati faylda |
| 🎲 Hozir g'oliblarni aniqlash / N-o'yinni hozir o'tkazish | Sanani kutmasdan navbatdagi o'yin g'oliblarini darhol tanlaydi. **Bu amalni qaytarib bo'lmaydi** |
| 🏆 G'oliblar | G'oliblar ro'yxati: profil havolasi, @username, ID va «✍️ Yozish» tugmalari |
| 📢 Kanalga e'lon qilish | Oxirgi o'tkazilgan o'yin g'oliblarini tanlangan kanalga joylaydi |
| 🔄 Yangi konkurs boshlash | Takliflar hisobini noldan boshlaydi. N, g'oliblar soni va sovg'a matni saqlanib qoladi, sanani esa qayta belgilash kerak |

### Bir necha kun davomida g'olib aniqlash

Masalan, 20 ta sovg'ani 5 kun davomida har kuni 4 tadan berish uchun:

1. **🔁 Kunlar soni** → `5`.
2. **🏆 Har kuni g'oliblar soni** → `4`. Menyuda «jami 20» ko'rinadi.
3. **📅 Sana** → birinchi o'yin vaqti, masalan `10.12.2026 20:00`. O'yinlar 10–14-dekabr kunlari soat 20:00 da o'tadi.
4. **▶️ Boshlash**.

Qanday ishlaydi:

- Har kuni belgilangan vaqtda bot qozondan 4 ta g'olib tanlaydi va keyingi o'yin sanasini o'zi 1 kunga suradi.
- **Oldingi kunlarda yutganlar keyingi o'yinlarda qatnashmaydi**, shuning uchun bir kishi ikkita sovg'a olmaydi.
- Qozon har kuni yangilanadi: konkurs davomida N ga yetgan yangi ishtirokchilar keyingi o'yinlarda qatnashadi.
- Har o'yindan keyin g'oliblarga tabrik, adminlarga ro'yxat boradi, sozlama yoqilgan bo'lsa natija hammaga e'lon qilinadi.
- **🎁 G'oliblar** tugmasi birinchi o'yindan keyin paydo bo'ladi va g'oliblarni kunlar bo'yicha ko'rsatadi.
- Oxirgi o'yindan keyin konkurs yakunlanadi.
- O'yin vaqtini o'zgartirish uchun **📅 Sana** ga keyingi o'yin vaqtini yozing.
- Konkursni erta tugatish uchun **🔁 Kunlar soni** ga o'tkazilgan o'yinlar sonini yozing.
- Kun sarlavhasi («📅 1-kun») va «Konkurs haqida» dagi jadval matnini **📝 Bot matnlari** dan o'zgartirish mumkin.

### Taklif qachon sanaladi

- Taklif qilingan do'st botga havola orqali **birinchi marta** kirishi kerak. Botda oldin bo'lgan odam taklif sifatida sanalmaydi.
- **⚙️ Bot sozlamalari** dagi «Taklif qilingan do'st ham kanallarga obuna bo'lishi shart» sozlamasi:
  - **❌ (standart):** do'st havola orqali kirishi bilanoq taklif sanaladi;
  - **✅:** taklif do'st barcha kanallarga obuna bo'lgandan keyingina sanaladi.
- Taklif qiluvchi har bir yangi do'st uchun xabar oladi: «Takliflaringiz: 3/5».
- Konkurs davomida N ni o'zgartirsangiz, qozon darhol yangi N bo'yicha qayta hisoblanadi.

### G'oliblarni kanalga e'lon qilish

1. **📢 Kanalga e'lon qilish** ni bosing.
2. Ro'yxatdan kanalni tanlang yoki boshqa kanalning `@username`, ID raqamini yuboring yoki undan postni forward qiling.
3. Post ko'rinishini tekshiring va **✅ Joylash** ni bosing.

Bot o'sha kanalda post yozish huquqiga ega admin bo'lishi kerak. Har bir kanalga alohida joylash mumkin.

---

## 6. 📡 Majburiy kanallar

### Kanal qo'shish

1. Botni kanalga **admin** qiling.
2. **➕ Kanal qo'shish** ni bosing.
3. Quyidagilardan birini yuboring:
   - kanal `@username` i;
   - kanal ID raqami (`-100…`);
   - kanaldan istalgan postni forward qiling.

Yopiq kanal uchun ID raqamidan keyin probel qo'yib, taklif havolasini ham yozing:
```
-1001234567890 https://t.me/+AbCdEf
```

### Instagram sahifasini qo'shish

**➕ Kanal qo'shish** ni bosib, Instagram sahifa havolasini yuboring. Probeldan keyin tugmada ko'rinadigan nomni ham yozish mumkin:
```
https://instagram.com/sahifa Bizning Instagram
```

Foydalanuvchi obuna oynasida **📸 Bizning Instagram** tugmasini ko'radi.

> **Muhim.** Telegram boti Instagram obunasini tekshira olmaydi. Shuning uchun foydalanuvchi oynadagi **✅ Tekshirish** ni bosgach, Instagram sahifasi bajarilgan hisoblanadi. Telegram kanallari esa avvalgidek haqiqatan tekshiriladi. Statistikada Instagram uchun «Tekshirish» ni bosganlar soni ko'rsatiladi. Tugma yozuvini **📝 Bot matnlari → Tugma: Instagram sahifasi** dan o'zgartirasiz.

### Kanalni o'chirish

Ro'yxatdagi **🗑 Kanal nomi** tugmasini bosing. Kanal darhol o'chadi, tasdiqlash so'ralmaydi.

> Bot kanaldan chiqarib yuborilsa yoki adminlikdan olinsa, bot o'sha kanalni tekshira olmaydi va uni o'tkazib yuboradi. Foydalanuvchilar bu kanalga obuna bo'lmasdan ham o'tib ketadi.

---

## 7. 📝 Bot matnlari

Bu bo'limda botdan foydalanuvchiga boradigan **har bir** xabar va tugma yozuvini o'zgartirasiz. Ro'yxatdagi belgilar:

- ✏️ matn o'zgartirilgan;
- 🖼 matnga rasm yoki video biriktirilgan;
- 🔘 matnga tugma qo'shilgan.

### Matnni o'zgartirish

1. Kerakli matnni tanlang.
2. **✏️ Matnni o'zgartirish** ni bosing.
3. Yangi matnni yuboring. Qalin, kursiv va havola kabi formatlash saqlanadi.

Ba'zi matnlarda `{name}`, `{count}`, `{required}` kabi so'zlar bor. Bot ularni o'zi haqiqiy qiymat bilan almashtiradi. Masalan, `{name}` o'rniga foydalanuvchining ismi qo'yiladi. Har bir matnni ochganingizda unda qaysi so'zlar ishlatilishi ko'rsatiladi.

### Rasm yoki video qo'shish

Alohida xabar bo'lib boradigan matnlarga media qo'shish mumkin: start xabari, obuna talabi, taklif havolasi, konkurs haqida, g'olibga xabar, g'oliblar ro'yxati va boshqalar.

1. **🖼 Media qo'shish** ni bosing.
2. Rasm, video, GIF, audio yoki faylni yuboring, matnni esa uning **izohiga** (caption) yozing.

Faqat matn yuborsangiz, matn o'zgaradi va oldingi media saqlanib qoladi.

### Tugma qo'shish

**🔘 Tugma qo'shish** ni bosing va tugmalarni e'londagi formatda yuboring (4-bo'limga qarang).

### Boshqa tugmalar

- **👁 Ko'rish (sinov):** xabar foydalanuvchiga qanday borishini sizga yuboradi.
- **🗑 Mediani o'chirish** / **🗑 Tugmalarni o'chirish**.
- **♻️ Standartga qaytarish:** matn, media va tugmalarni boshlang'ich holatiga qaytaradi.

### Bilib qo'ying

- Menyu tugmasining nomini o'zgartirsangiz, foydalanuvchilar yangi nomni `/start` bosganda yoki botga istalgan xabar yozganda ko'radi.
- Start xabariga tugma qo'shsangiz, menyu keyingi qisqa xabar bilan keladi. Telegram bitta xabarga ham pastki menyu, ham xabar ostidagi tugmani qo'yishga ruxsat bermaydi.
- Media va matn birga 1024 belgidan oshsa, ular ikkita alohida xabar bo'lib boradi.
- Bot tokeni o'zgarsa, yuklangan rasm va videolar ishlamay qoladi va ularni qaytadan yuklash kerak bo'ladi.

---

## 8. ⚙️ Bot sozlamalari

| Sozlama | Vazifasi |
|---|---|
| 🤖 Bot ishlashi | O'chirilsa, oddiy foydalanuvchilarga «Bot vaqtincha to'xtatilgan» xabari chiqadi. Adminlar uchun bot ishlayveradi |
| 👥 Taklif qilingan do'st ham kanallarga obuna bo'lishi shart | 5-bo'limdagi «Taklif qachon sanaladi» qismiga qarang |
| 🔎 G'olibni tanlashda obunani qayta tekshirish | Yoqilgan bo'lsa, kanaldan chiqib ketgan nomzod g'olib bo'la olmaydi |
| 📣 Natijalarni barcha foydalanuvchilarga e'lon qilish | G'oliblar ro'yxati botning barcha foydalanuvchilariga yuboriladi |
| 🆕 Har bir yangi foydalanuvchi haqida xabar | Yangi qo'shilganlar ro'yxati har 10 soniyada log kanalga yoki adminlarga keladi |
| 📋 Log kanal | Xizmat xabarlari (yangi foydalanuvchilar, Excel fayllar) keladigan yopiq kanal |
| 📥 Excel avtomatik | Foydalanuvchilar fayli qanchalik tez-tez yuborilishi: o'chiq, har 15 daqiqada … kuniga 1 marta |

### Log kanalni ulash

Foydalanuvchilar ko'payganda xizmat xabarlari shaxsiy chatingizni to'ldirib yuboradi. Shuning uchun alohida log kanal ochish tavsiya qilinadi.

1. Yopiq kanal yarating va botni u yerga admin qiling.
2. **📋 Log kanal** ni bosing.
3. Kanaldan istalgan postni botga forward qiling.

Log kanal ulanmagan bo'lsa, xizmat xabarlari `.env` faylidagi asosiy adminlarga keladi.

---

## 9. 📥 Foydalanuvchilar (Excel)

Tugmani bossangiz, bot barcha foydalanuvchilar ro'yxatini fayl qilib yuboradi. Fayldagi ustunlar:

ID · Ism · Username · Qo'shilgan vaqt · Kim taklif qilgan (ID, ism, username) · Takliflari soni · Botni bloklaganmi · Oxirgi faollik

- **Excel'da:** faylni ochish kifoya.
- **Google Sheets'da:** Fayl → Import → Yuklash. «Ajratuvchi» sifatida **nuqtali vergul (;)** ni tanlang.

Fayl tugma bosilgan paytdagi holatni ko'rsatadi. Avtomatik yuborishni **⚙️ Bot sozlamalari → 📥 Excel avtomatik** da sozlaysiz.

---

## 10. 👮 Adminlar

Adminlar ikki xil bo'ladi:

- **👑 Asosiy adminlar:** serverdagi `.env` faylida (`ADMIN_IDS`) yozilgan. Ularni faqat server orqali o'zgartirish mumkin.
- **👮 Qo'shimcha adminlar:** bot ichidan qo'shiladi.

Qo'shimcha adminni faqat asosiy admin qo'sha yoki o'chira oladi:

1. **➕ Admin qo'shish** ni bosing.
2. Odamning Telegram ID raqamini yuboring yoki uning xabarini forward qiling.

Bu odam oldin botga `/start` bosgan bo'lishi kerak. Qo'shimcha admin panelning barcha bo'limlaridan foydalana oladi, faqat adminlar ro'yxatini o'zgartira olmaydi.

---

## 11. G'oliblar qanday aniqlanadi

1. **Kim qozonga tushadi:** kamida N ta tasdiqlangan do'st taklif qilganlar. Qozonda hamma teng: 5 ta taklif qilgan ham, 50 ta taklif qilgan ham bitta imkoniyatga ega.
2. **Qachon:** belgilangan sanada, agar konkurs **🟢 Faol** holatda bo'lsa. **🎲 Hozir g'oliblarni aniqlash** tugmasi bilan darhol aniqlash ham mumkin.
3. **Qanday:** qozondagilar ro'yxati tasodifiy aralashtiriladi va boshidan kerakli miqdordagi g'olib olinadi. Tasodifiylikni oldindan bilib ham, boshqarib ham bo'lmaydi. Tegishli sozlama yoqilgan bo'lsa, kanaldan chiqib ketgan nomzod o'tkazib yuboriladi.
4. **Keyin:**
   - har bir g'olibga tabrik va sovg'a matni boradi;
   - adminlarga g'oliblar ro'yxati keladi: profil havolasi, @username, ID va «✍️ Yozish» tugmalari bilan;
   - sozlama yoqilgan bo'lsa, natija botning barcha foydalanuvchilariga yuboriladi;
   - hammaning menyusida **🎁 G'oliblar** tugmasi paydo bo'ladi;
   - kanalga e'lon qilishni o'zingiz qilasiz (5-bo'limga qarang).

Bir necha kunlik konkursda shu jarayon har kuni takrorlanadi, oldingi g'oliblar qayta tanlanmaydi (5-bo'limga qarang). Bitta o'yin g'oliblarini ikkinchi marta aniqlab bo'lmaydi. Yangi konkurs o'tkazish uchun **🔄 Yangi konkurs boshlash** ni bosing.

### Sana kelishidan oldin tekshiring

- [ ] **🎯 Konkurs** da holat **🟢 Faol**.
- [ ] Sana va vaqt to'g'ri.
- [ ] **🎁 Sovg'a matni** yozilgan.
- [ ] **📝 Bot matnlari** dagi g'oliblar matnlari **👁 Ko'rish** orqali tekshirilgan.
- [ ] Server ishlayapti (13-bo'limga qarang).

---

## 12. Muammolar va yechimlar

| Muammo | Sababi va yechimi |
|---|---|
| Admin panel tugmalari ishlamayapti | Biror amal yarim qolgan. **❌ Bekor qilish** ni bosing yoki `/admin` deb yozing |
| Foydalanuvchiga kanallar chiqmayapti | Majburiy kanal qo'shilmagan yoki bot kanalda admin emas |
| Obuna bo'lgan odamga «obuna bo'lmagansiz» deyapti | Kanal noto'g'ri qo'shilgan. Kanalni o'chirib, qaytadan qo'shing |
| G'oliblar sanada aniqlanmadi | Konkurs **⏸ To'xtatilgan** holatda qolgan yoki server ishlamagan |
| Loglarda `TelegramConflictError` | Shu token bilan ikkinchi bot nusxasi ishlayapti (kompyuterda yoki boshqa serverda). Uni to'xtating |
| Menyuda eski tugmalar qolgan | Foydalanuvchi `/start` bosganda yoki botga istalgan xabar yozganda menyu yangilanadi |
| Kanalga e'lon joylanmadi | Bot kanalda admin emas yoki post yozish huquqi yo'q |

---

## 13. Server buyruqlari

Quyidagi buyruqlarda `referal-bot` botning server nomi. Falaq boti uchun uning o'rniga `falaq-bot` yozing.

Bot ishlayotganini tekshirish:
```bash
systemctl status referal-bot --no-pager | head -5
```

Oxirgi loglarni ko'rish:
```bash
journalctl -u referal-bot -n 50 --no-pager
```

Botni qayta ishga tushirish:
```bash
systemctl restart referal-bot
```

Kodni yangilash:
```bash
cd /opt/referal-bot && git pull && systemctl restart referal-bot
```

Bot tokenini yoki asosiy adminlarni o'zgartirish:
```bash
nano /opt/referal-bot/.env
```
O'zgartirgandan keyin botni qayta ishga tushiring.

Barcha ma'lumotlar `/opt/referal-bot/data/bot.db` faylida saqlanadi. Shu faylning zaxira nusxasini muntazam olib boring.
