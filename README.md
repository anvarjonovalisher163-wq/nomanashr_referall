# Referal konkurs bot (Telegram)

Majburiy obuna + referal + random qozon + avtomatik g'olib aniqlash + to'liq admin panel.

## Qanday ishlaydi

1. Foydalanuvchi botga kiradi va **majburiy kanallarga obuna bo'ladi** (✅ Tekshirish tugmasi).
2. «🔗 Taklif havolam» orqali shaxsiy havolasini oladi: `https://t.me/<bot>?start=<user_id>`.
3. Do'sti shu havola orqali botga **birinchi marta** kirishi bilan taklif sanaladi va taklif qiluvchiga xabar boradi.
   Sozlamalarda «Taklif qilingan do'st ham kanallarga obuna bo'lishi shart» yoqilsa — taklif faqat do'st
   barcha kanallarga obuna bo'lgach sanaladi (soxta takliflarga qarshi).
4. **N ta** tasdiqlangan do'st taklif qilgan foydalanuvchi avtomatik ravishda **random qozonga** qo'shiladi.
5. Belgilangan **sana va vaqtda** bot qozondan `random.SystemRandom` yordamida **n ta g'olibni** (o'rinlarsiz, teng) tanlaydi.
   Konkursni **bir necha kunga** bo'lish mumkin (masalan, 5 kun × 4 g'olib = 20 sovg'a): har kuni shu vaqtda o'yin
   o'tadi, oldingi kunlarda yutganlar qayta tanlanmaydi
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
- **🎯 Konkurs** — boshlash/to'xtatish, takliflar soni (N), kunlar soni, har kuni g'oliblar soni, sana, sovg'a matni,
  qozon ro'yxatini CSV yuklab olish, g'oliblarni hozir aniqlash, yangi konkurs boshlash (hisoblar 0 dan).
- **📡 Majburiy kanallar** — qo'shish (`@username`, `-100...` ID, yoki forward), o'chirish.
  Yopiq kanal uchun: `-1001234567890 https://t.me/+AbCdEf`. Bot kanalda **admin** bo'lishi shart.
  **Instagram** sahifasi: `https://instagram.com/sahifa Nomi` — obunani tekshirib bo'lmagani uchun
  foydalanuvchi «✅ Tekshirish» ni bosgach bajarilgan hisoblanadi.
- **📝 Bot matnlari** — botdan foydalanuvchiga boradigan **har bir** xabar, menyu tugmasi va oyna matnini
  o'zgartirish yoki standartga qaytarish (start xabari, obuna talabi, taklif xabarlari, natijam, reyting,
  konkurs haqida, g'olib xabari va h.k.). `{name}`, `{count}`, `{required}` kabi o'zgaruvchilar avtomatik almashtiriladi.
  Alohida xabarlarga (start, obuna talabi, taklif havolasi, konkurs haqida, g'olib xabari, g'oliblar ro'yxati va h.k.)
  **media** (rasm, video, GIF, audio, fayl) va **tugmalar** (e'londagi formatda) biriktirish, «👁 Ko'rish» bilan sinab ko'rish mumkin.
- **⚙️ Bot sozlamalari** — botni yoqish/o'chirish (texnik ishlar), g'olib tanlashda obunani qayta tekshirish,
  natijani hammaga e'lon qilish.
- **👮 Adminlar** — qo'shimcha adminlar qo'shish/o'chirish (faqat `.env` dagi asosiy adminlar).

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
docker run -d --env-file .env -v $(pwd)/data:/app/data --name referal-bot referal-bot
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
│   └── buttons.py         # e'lon tugmalarini parse qilish
└── handlers/
    ├── user.py            # foydalanuvchi menyusi
    └── admin/             # panel, broadcast, channels, contest, texts, settings (+ adminlar)
```

- **Random qozon** alohida jadvalda saqlanmaydi — u `referrals` jadvalidan dinamik hisoblanadi
  (`COUNT(confirmed) >= N`). Shuning uchun N o'zgartirilsa, qozon darhol yangilanadi.
- Har bir foydalanuvchi faqat bir marta taklif qilingan bo'lishi mumkin (`referred_id` — PRIMARY KEY),
  o'zini o'zi taklif qilish mumkin emas.
- «Yangi konkurs» `contest_id` ni oshiradi — eski takliflar va g'oliblar arxivda qoladi.
- Rejalashtiruvchi har 20 soniyada sanani tekshiradi; bot qayta ishga tushsa ham sana bazada saqlanadi.
- G'olib tanlash `asyncio.Lock` bilan himoyalangan — ikki marta o'tkazilmaydi.
