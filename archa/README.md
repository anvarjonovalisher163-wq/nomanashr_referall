# 🎄 Mening Yangi yil archam

Alohida Telegram bot + Mini App. Asosiy `bot/` ga tegmaydi, o'z bazasi (`data/archa.db`) va o'z porti (8090) bor.

**G'oya:** foydalanuvchi archa yaratadi va havolani (`t.me/<bot>?start=t<id>`) do'stlariga yuboradi.
Do'stlar kanalga obuna bo'lib, archaga shisha sharda tilak osadi. Tilaklar **1-yanvar 2027, 00:00 (Toshkent)** gacha
muzlagan — keyin bot hamma egalarga «Archangiz ochildi!» xabarini yuboradi.

- Har tilakka ixtiyoriy **2027 uchun tavsiya** (kino, joy, qo'shiq, odat, kitob, maslahat).
- **Topishmoqli shar** — egasi 3 urinishda topsa, tilakni oldinroq o'qiydi.
- Ism yoki «Anonim».
- Har kishi bir archaga **1 ta bepul shar** osadi; ko'prog'i — **premium shar**:
  naqsh (25⭐ / 6 000 so'm), kristall (50⭐ / 12 000), yulduz (150⭐ / 35 000).
- To'lov: **Telegram Stars** (ilova ichida) yoki **karta** (bot chatida chek rasmi → admin tasdiqlaydi).
- Referal: archa egasi orqali kelganlar `referrer_id` bilan yoziladi; `/stats` da eng ko'p odam olib kelganlar.

## O'rnatish

1. @BotFather da **yangi bot** yarating, Mini App domenini ulang (`/setdomain` yoki Bot Settings → Configure Mini App).
2. Botni majburiy obuna kanaliga **admin** qilib qo'shing (a'zolarni tekshirishi uchun).
3. Serverda `archa/.env.example` dan `archa/.env` yarating va to'ldiring. Token faqat serverdagi `.env` da turadi.
4. HTTPS domen (masalan Caddy): `archa.domen.uz { reverse_proxy 127.0.0.1:8090 }` va `.env` da `WEBAPP_URL=https://archa.domen.uz`.
5. Ishga tushirish:
   ```bash
   cd archa
   docker build -t archa . && docker run -d --name archa --restart unless-stopped \
     --env-file .env -p 127.0.0.1:8090:8090 -v archa-data:/app/data archa
   ```
   yoki `pip install -r requirements.txt && python -m archa`.

Stars uchun qo'shimcha sozlama shart emas. Yig'ilgan Stars'ni @BotFather → Bot → Balance orqali yechib olasiz.

## Admin buyruqlari (`ADMIN_IDS` dagilar uchun)

- `/stats` — foydalanuvchilar, archalar, tilaklar, daromad, top taklif qilganlar
- `/hide <tilak_id>` — shikoyat bo'lgan tilakni yashirish
- `/refund <buyurtma_id>` — Stars to'lovini qaytarish
- Karta cheklari adminlarga ✅/❌ tugmalari bilan keladi.

## Lokal sinov

```bash
cd archa
ARCHA_DEV=1 DB_PATH=/tmp/archa.db python -m archa      # http://localhost:8090/?dev=1&name=Ali
python -m pytest -q tests
```
DEV rejimda bot ishlamaydi: obuna tekshirilmaydi, to'lov oynasi ochilmaydi.
