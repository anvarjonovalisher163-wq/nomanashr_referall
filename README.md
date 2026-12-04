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

## Admin panel — Telegram Mini App

Bot ichidagi admin menyu olib tashlangan: hamma boshqaruv **veb-ilovada** (Telegram Mini App).
Adminlar chatining pastki chap burchagida **«Admin»** tugmasi paydo bo'ladi; `/admin` yoki «⚙️ Admin panel»
yozilsa ham panelni ochadigan tugma keladi. Panel faqat adminlarga ochiladi (Telegram `initData` imzosi tekshiriladi).

- **Boshqaruv** — konkurs holati va sanagacha qolgan vaqt, obunachilar, faollik (24 soat / 7 / 30 kun),
  takliflar, qozon hajmi, kanallar bo'yicha bot orqali kelganlar; foydalanuvchilar ro'yxati (Excel) botga yuboriladi.
- **Konkurs** — boshlash/to'xtatish, takliflar soni (N), kunlar soni, har kuni g'oliblar soni, sana va vaqt,
  sovg'a matni, qozon ro'yxati (CSV), g'oliblarni hozir aniqlash, g'oliblar ro'yxati («Yozish» tugmasi bilan),
  natijani kanalga e'lon qilish (avval o'zingizga ko'rish mumkin), yangi konkurs boshlash.
- **E'lon** — varonka bo'yicha: hammaga / kanallarga obuna bo'lmaganlar (yuborishdan oldin qayta tekshiriladi) /
  hech kimni taklif qilmaganlar / N ga yetmaganlar / qozondagilar. Matn (`**qalin**`, `_qiya_`), rasm va tugmalar,
  avval o'zingizga sinov, yuborish jarayoni jonli ko'rinadi.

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
- **Sozlamalar** — majburiy kanallar (`@username`, `-100...` ID, yopiq kanal: `-100... https://t.me/+havola`;
  **Instagram** havolasi — foydalanuvchi «✅ Tekshirish»ni bosgach o'tadi), botni yoqish/o'chirish,
  do'st ham obuna bo'lsin, g'olibda obunani tekshirish, natijani hammaga e'lon qilish, yangi foydalanuvchi xabari,
  log kanal, Excel avtomatik yuborish oralig'i.
- **Bot matnlari** — botdan boradigan har bir xabar, tugma va oyna matni; xabarlarga rasm va tugmalar,
  «Botda ko'rish», standartga qaytarish. `{name}`, `{count}`, `{required}` kabi o'zgaruvchilar avtomatik almashtiriladi.
- **Adminlar** — qo'shimcha adminlar qo'shish/o'chirish (faqat `.env` dagi asosiy adminlar).

### Mini App uchun HTTPS

Veb-panel bot bilan bitta jarayonda ishlaydi (`WEBAPP_HOST`:`WEBAPP_PORT`, standart `0.0.0.0:8080`).
Telegram faqat **HTTPS** manzilni ochadi, shuning uchun domen (masalan bepul DuckDNS) va Caddy/nginx kerak:

```
# /etc/caddy/Caddyfile
noma.duckdns.org {
    reverse_proxy 127.0.0.1:8080
}
```

`.env` ga `WEBAPP_URL=https://noma.duckdns.org` yozing. `WEBAPP_URL` bo'sh bo'lsa bot ishlaydi, lekin panel tugmasi chiqmaydi.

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
docker run -d --env-file .env -v $(pwd)/data:/app/data -p 127.0.0.1:8080:8080 --name referal-bot referal-bot
```

### Ishga tushirgandan keyin

1. Botni majburiy kanallarga admin qiling, «Admin» tugmasi → Sozlamalar → kanallarni qo'shing.
2. Konkurs → N, g'oliblar soni, sana va sovg'a matnini belgilang → **Boshlash**.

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
├── handlers/
│   ├── user.py            # foydalanuvchi menyusi
│   └── admin_link.py      # /admin → Mini App panelini ochish tugmasi
└── webapp/                # admin panel (aiohttp + Telegram Mini App)
    ├── server.py          # veb-server, /api/me
    ├── auth.py            # initData imzosini tekshirish
    ├── admin.py           # konkurs, kanallar, e'lon, statistika API
    ├── admin_bot.py       # bot sozlamalari, matnlar, adminlar API
    └── static/            # index.html, admin.js, app.css
```

- **Random qozon** alohida jadvalda saqlanmaydi — u `referrals` jadvalidan dinamik hisoblanadi
  (`COUNT(confirmed) >= N`). Shuning uchun N o'zgartirilsa, qozon darhol yangilanadi.
- Har bir foydalanuvchi faqat bir marta taklif qilingan bo'lishi mumkin (`referred_id` — PRIMARY KEY),
  o'zini o'zi taklif qilish mumkin emas.
- «Yangi konkurs» `contest_id` ni oshiradi — eski takliflar va g'oliblar arxivda qoladi.
- Rejalashtiruvchi har 20 soniyada sanani tekshiradi; bot qayta ishga tushsa ham sana bazada saqlanadi.
- G'olib tanlash `asyncio.Lock` bilan himoyalangan — ikki marta o'tkazilmaydi.
