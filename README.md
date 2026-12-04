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

**Admin panel — Mini App ichida.** Botda /admin (yoki «⚙️ Admin panel» tugmasi) panelni ochadigan tugma yuboradi;
Mini App'da adminlarga yuqorida sariq «A» tugmasi ham chiqadi.
- **Boshqaruv** — turnir holati, obunachilar, o'yinchilar, javoblar, faollik (24 soat / 7 / 30 kun), Top CSV va foydalanuvchilar Excel'i.
- **Jumboqlar** — kunlar bo'yicha ro'yxat, qo'shish/tahrirlash (rasm, bir nechta javob, ishora), JSON fayldan yuklash
  ([docs/jumboqlar_namuna.json](docs/jumboqlar_namuna.json)), har jumboq statistikasi va xato javobni «Qabul qilish».
- **E'lon** — kimga (hammaga / o'yinchilar / o'ynamaganlar / bugun javob bermaganlar), rasm, «O'ynash» va boshqa tugmalar, avval o'zingizga sinov.
- **Sozlamalar** — sana, kunlar, Top soni, bonus, jarima, eslatma, majburiy kanallar, bot yoqish/o'chirish, telefon so'rash,
  taklif sharti, log kanal, avtomatik Excel, bot matnlari (matn, rasm, tugmalar), bloggerlar (reytingda, kitob yutmaydi), adminlar.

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

Serverga (Docker + avtomatik HTTPS) — **[deploy/README.md](deploy/README.md)**: bitta skript, `bash deploy/install.sh`.

### Ishga tushirgandan keyin

1. @BotFather'da yangi bot yarating va tokenini `.env` ga yozing.
2. Botni muallif kanaliga admin qiling, admin panel → Sozlamalar → «Kanal qo'shish».
3. Jumboqlar → «Fayldan» bilan jumboqlarni yuklang, Sozlamalar'da boshlanish sanasini qo'ying.

## Foydalanuvchi menyusi

| Tugma | Vazifasi |
|---|---|
| 🧩 Aql chempionati | Mini App'ni ochadigan tugma |
| 🔗 Do'st taklif qilish | Shaxsiy havola + ulashish (do'st = 1 ishora) |
| ℹ️ Qoidalar | Ball, bonus, ishora, kun jadvali |

Barcha matn va tugma yozuvlarini admin panel → Sozlamalar → «Bot matnlari» orqali o'zgartirish mumkin.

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
├── webapp/             # Mini App: aiohttp API (initData tekshiruvi), admin API (admin.py, admin_bot.py) + static
└── handlers/
    ├── user.py         # /start, menyu, telefon raqam (kontakt)
    └── admin_link.py   # /admin — Mini App'dagi admin panelni ochadi
```
