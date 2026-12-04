# Referal konkurs bot (Telegram)

Majburiy obuna + referal + random qozon + avtomatik g'olib aniqlash + to'liq admin panel.

## Qanday ishlaydi

1. Foydalanuvchi botga kiradi va **majburiy kanallarga obuna bo'ladi** (✅ Tekshirish tugmasi).
2. «🔗 Taklif havolam» orqali shaxsiy havolasini oladi: `https://t.me/<bot>?start=<user_id>`.
3. Do'sti shu havola orqali botga **birinchi marta** kirishi bilan taklif sanaladi va taklif qiluvchiga xabar boradi.
   Sozlamalarda «Taklif qilingan do'st ham kanallarga obuna bo'lishi shart» yoqilsa — taklif faqat do'st
   barcha kanallarga obuna bo'lgach sanaladi (soxta takliflarga qarshi).
4. **N ta** tasdiqlangan do'st taklif qilgan foydalanuvchi avtomatik ravishda **random qozonga** qo'shiladi.
5. Belgilangan **sana va vaqtda** bot qozondan `random.SystemRandom` yordamida **n ta g'olibni** (o'rinlarsiz, teng) tanlaydi
   (ixtiyoriy: tanlashda g'olibning hali ham kanallarda ekanligi qayta tekshiriladi).
6. G'oliblarga, adminlarga va (ixtiyoriy) barcha foydalanuvchilarga natija e'lon qilinadi.
   Adminlarga g'oliblar profil havolasi, @username va ID bilan, username borlariga «✍️ Yozish» tugmasi bilan keladi.

## Foydalanuvchi menyusi

| Tugma | Vazifasi |
|---|---|
| 🔗 Taklif havolam | Shaxsiy havola + «Do'stlarga ulashish» tugmasi |
| ℹ️ Konkurs haqida | Shartlar, sovg'alar, sana |
| 🎁 G'oliblar | Faqat konkurs yakunlangandan keyin ko'rinadi |

Foydalanuvchi har bir yangi do'sti qo'shilganda «Takliflaringiz: 3/5» kabi xabar oladi.

## Admin panel (`/admin` yoki «⚙️ Admin panel»)

📖 Batafsil qo'llanma: [docs/ADMIN_QOLLANMA.md](docs/ADMIN_QOLLANMA.md)

- **📊 Statistika** — foydalanuvchilar, bloklaganlar, bugungi yangi, takliflar, qozon hajmi.
- **📥 Foydalanuvchilar (Excel)** — barcha foydalanuvchilar ro'yxati (ID, ism, username, qo'shilgan vaqt,
  kim taklif qilgan, takliflar soni) CSV faylda; Excel yoki Google Sheets'da ochiladi.
- **🆕 Yangi foydalanuvchilar haqida xabar** — har 10 soniyada yangi qo'shilganlar ro'yxati adminlarga yoki
  sozlamalarda ulangan log kanalga yuboriladi.
- **📢 E'lon yuborish** — istalgan turdagi xabar (matn, rasm, video, fayl, ovoz, so'rovnoma...),
  ostiga **har xil tugmalar** qo'shish, oldindan ko'rish va tasdiqlash. Yuborish fon rejimida, ~25 xabar/s,
  botni bloklaganlar avtomatik belgilanadi.

  Tugmalar formati (har qator — klaviatura qatori, bir qatordagi tugmalar `|` bilan):
  ```
  Kanalimiz - https://t.me/kanal | Sayt - https://site.uz
  Kanal - @kanal_username
  Ilova - webapp:https://site.uz
  Ulashish - share:Zo'r bot ekan!
  Do'stlarni taklif qilish - ref      ← har bir foydalanuvchiga o'zining taklif havolasi
  Botga o'tish - bot
  Shartlar - alert:3 ta do'st taklif qiling   ← bosilganda oyna chiqadi
  ```
- **🎯 Konkurs** — boshlash/to'xtatish, takliflar soni (N), g'oliblar soni, sana, sovg'a matni,
  qozon ro'yxatini CSV yuklab olish, g'oliblarni hozir aniqlash, yangi konkurs boshlash (hisoblar 0 dan).
- **📡 Majburiy kanallar** — qo'shish (`@username`, `-100...` ID, yoki forward), o'chirish.
  Yopiq kanal uchun: `-1001234567890 https://t.me/+AbCdEf`. Bot kanalda **admin** bo'lishi shart.
- **📝 Bot matnlari** — botdan foydalanuvchiga boradigan **har bir** xabar, menyu tugmasi va oyna matnini
  o'zgartirish yoki standartga qaytarish (start xabari, obuna talabi, taklif xabarlari, natijam, reyting,
  konkurs haqida, g'olib xabari va h.k.). `{name}`, `{count}`, `{required}` kabi o'zgaruvchilar avtomatik almashtiriladi.
  Alohida xabarlarga (start, obuna talabi, taklif havolasi, konkurs haqida, g'olib xabari, g'oliblar ro'yxati va h.k.)
  **media** (rasm, video, GIF, audio, fayl) va **tugmalar** (e'londagi formatda) biriktirish, «👁 Ko'rish» bilan sinab ko'rish mumkin.
- **⚙️ Bot sozlamalari** — botni yoqish/o'chirish (texnik ishlar), g'olib tanlashda obunani qayta tekshirish,
  natijani hammaga e'lon qilish.
- **👮 Adminlar** — qo'shimcha adminlar qo'shish/o'chirish (faqat `.env` dagi asosiy adminlar).

## 🧩 Aql chempionati (Telegram Mini App)

10 kunlik jumboq turniri — bot ichida ochiladigan Mini App (dizayn: «Pastel kartalar»).

**O'yinchi uchun:** «🧩 O'ynash» tugmasi (yoki chatdagi menyu tugmasi) → kanalga obuna → ism → telefon raqam
(Telegram'ning «Raqamni ulashish» oynasi) → o'yin. Ekranlar: Bugun, Jumboq, Natija, Reyting
(Umumiy / Bugun / Bloggerlar), Do'stlar, Qoidalar, Final (g'olib yetkazish manzilini yuboradi).

**Qoidalar (sozlamalar bazada):**

| | |
|---|---|
| Tezkor jumboq | 13:00–15:30, 5 ball |
| Asosiy jumboq | 20:00 – ertasi 10:00, 10 ball |
| Super jumboq (10-kun) | 20 ball |
| Tezlik bonusi | birinchi 22 ta to'g'ri javobga +3 |
| Ishora | har bir tasdiqlangan do'st = 1 ishora; ishora bilan topilsa −2 ball |
| Urinish | har jumboqqa bitta; javob faqat Mini App orqali |
| Teng ball | javoblarga kamroq vaqt sarflagan yuqorida |
| Yakun | oxirgi kunning yarim tunida; Top 22 — kitob |

Javob tekshirishda katta-kichik harf, tutuq belgisi (', ʻ, ’), tinish belgilari va ortiqcha bo'sh joylar hisobga olinmaydi.
Har kuni 22:00 da asosiy jumboqni hali yechmaganlarga bot eslatma yuboradi.

**Admin: ⚙️ Admin panel → 🧩 Jumboqlar**
1. «📄 Namuna fayl» — [docs/jumboqlar_namuna.json](docs/jumboqlar_namuna.json) (22 ta jumboq: 1–10-kun tezkor + asosiy, 10-kuni 2 ta super).
   Namunadagi jumboqlar — misol, o'zingiznikiga almashtiring.
2. «📤 Jumboqlarni yuklash» — JSON faylni yuboring (bir xil `code` bilan qayta yuklansa — yangilanadi).
3. «📅 Boshlanish sanasi» — `10.12.2026` (ixtiyoriy kunlar soni: `10.12.2026 10`).
4. «🎥 Bloggerlar» — bloggerlarning Telegram ID'lari («Bloggerlar» reytingi uchun).
5. «🏆 Top ro'yxat (CSV)» — o'rin, ism, telefon, ball, manzil (kuryer uchun).

**Ishga tushirish:** Mini App HTTPS manzil talab qiladi. Bot `WEBAPP_PORT` (8080) da veb-server ochadi —
domen/Nginx yoki tunnelni shu portga yo'naltiring va `.env` ga `WEBAPP_URL=https://...` yozing.
BotFather'da qo'shimcha sozlash shart emas: bot ishga tushganda menyu tugmasini o'zi o'rnatadi.
Mini App so'rovlari Telegram `initData` imzosi bilan tekshiriladi.

## O'rnatish

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # BOT_TOKEN va ADMIN_IDS ni to'ldiring
python -m bot
```

Docker bilan:

```bash
docker build -t referal-bot .
docker run -d --env-file .env -p 8080:8080 -v $(pwd)/data:/app/data --name referal-bot referal-bot
```

### Ishga tushirgandan keyin

1. Botni majburiy kanallarga admin qiling va admin paneldan kanallarni qo'shing.
2. 🎯 Konkurs → N, g'oliblar soni, sana va sovg'a matnini belgilang → **▶️ Boshlash**.

## Arxitektura

```
bot/
├── __main__.py            # ishga tushirish, dispatcher, rejalashtiruvchi
├── config.py              # .env sozlamalari
├── db.py                  # SQLite (aiosqlite): users, referrals, winners, channels, admins, settings, alerts
├── keyboards.py           # klaviaturalar
├── texts.py               # foydalanuvchiga boradigan barcha matnlar (admin paneldan tahrirlanadi)
├── middlewares.py         # ro'yxatga olish + referal, bot holati, majburiy obuna
├── services/
│   ├── subscription.py    # obunani tekshirish (60 s kesh)
│   ├── contest.py         # taklifni tasdiqlash, random qozon, g'olib aniqlash, scheduler
│   ├── broadcast.py       # ommaviy xabar yuborish (rate-limit, RetryAfter, blok)
│   ├── rich.py            # matnlarni media va tugmalar bilan yuborish
│   ├── buttons.py         # e'lon tugmalarini parse qilish
│   ├── game.py            # Aql chempionati: jadval, javob tekshirish, ball, ishora, reyting
│   └── reminders.py       # 22:00 eslatma
├── webapp/                # Mini App: aiohttp API (initData tekshiruvi) + static (index.html, app.css, app.js)
└── handlers/
    ├── user.py            # foydalanuvchi menyusi
    └── admin/             # panel, broadcast, channels, contest, puzzles, texts, settings (+ adminlar)
```

- **Random qozon** alohida jadvalda saqlanmaydi — u `referrals` jadvalidan dinamik hisoblanadi
  (`COUNT(confirmed) >= N`). Shuning uchun N o'zgartirilsa, qozon darhol yangilanadi.
- Har bir foydalanuvchi faqat bir marta taklif qilingan bo'lishi mumkin (`referred_id` — PRIMARY KEY),
  o'zini o'zi taklif qilish mumkin emas.
- «Yangi konkurs» `contest_id` ni oshiradi — eski takliflar va g'oliblar arxivda qoladi.
- Rejalashtiruvchi har 20 soniyada sanani tekshiradi; bot qayta ishga tushsa ham sana bazada saqlanadi.
- G'olib tanlash `asyncio.Lock` bilan himoyalangan — ikki marta o'tkazilmaydi.
