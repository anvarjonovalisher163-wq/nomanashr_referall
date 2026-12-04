# Aql chempionati — Telegram bot + Mini App

«Tanasiz aql» kitobi uchun 10 kunlik jumboq turniri. Maqsad — muallif kanaliga yangi obunachilar.
Bot: majburiy obuna, taklif havolalari (har bir do'st = 1 ishora), admin panel, e'lonlar;
o'yinning o'zi — bot ichida ochiladigan Mini App (dizayn: «Pastel kartalar»).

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
cp .env.example .env   # BOT_TOKEN, ADMIN_IDS, WEBAPP_URL ni to'ldiring
python -m bot
```

Docker bilan:

```bash
docker build -t aql-bot .
docker run -d --env-file .env -p 8080:8080 -v $(pwd)/data:/app/data --name aql-bot aql-bot
```

### Ishga tushirgandan keyin

1. @BotFather'da yangi bot yarating va tokenini `.env` ga yozing.
2. Botni muallif kanaliga admin qiling, admin paneldan (📡 Majburiy kanallar) kanalni qo'shing.
3. 🧩 Jumboqlar → jumboqlar faylini yuklang va boshlanish sanasini qo'ying.

## Foydalanuvchi menyusi

| Tugma | Vazifasi |
|---|---|
| 🧩 Aql chempionati | Mini App'ni ochadigan tugma |
| 🔗 Do'st taklif qilish | Shaxsiy havola + ulashish (do'st = 1 ishora) |
| ℹ️ Qoidalar | Ball, bonus, ishora, kun jadvali |

Barcha matn va tugma yozuvlarini admin panel → 📝 Bot matnlari orqali o'zgartirish mumkin.

## Arxitektura

```
bot/
├── __main__.py         # ishga tushirish: bot + Mini App serveri + eslatma
├── config.py           # .env sozlamalari
├── db.py               # SQLite: users, referrals, channels, puzzles, answers, hint_opens, settings
├── keyboards.py, texts.py, middlewares.py
├── services/
│   ├── game.py         # turnir: jadval, javob tekshirish, ball, ishora, reyting
│   ├── referrals.py    # taklifni tasdiqlash (+1 ishora)
│   ├── reminders.py    # 22:00 eslatma
│   ├── subscription.py, broadcast.py, rich.py, notifier.py, export.py, buttons.py
├── webapp/             # Mini App: aiohttp API (initData tekshiruvi) + static (index.html, app.css, app.js)
└── handlers/
    ├── user.py         # /start, menyu, telefon raqam (kontakt)
    └── admin/          # panel, puzzles, broadcast, channels, texts, settings
```
