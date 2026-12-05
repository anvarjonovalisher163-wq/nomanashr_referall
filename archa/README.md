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
- **Shar paketlari:** masalan 3 ta kristall 30 000 so'm (bittalab 36 000). Paket bir marta to'lanadi, sharlar
  istalgan do'stlarning archalariga istalgan paytda, to'lovsiz va darhol osiladi (`PACKS` sozlamasi).
- To'lov: **karta** — rekvizitlar ilova ichida, odam chek rasmini shu yerda yuklaydi, adminlar ilovadagi «Admin» sahifasida tasdiqlaydi (Telegram Stars faqat `BOT_MODE=own` da).
- Referal: archa egasi orqali kelganlar `referrer_id` bilan yoziladi; `/stats` da eng ko'p odam olib kelganlar.

## O'rnatish (Aql chempionati boti bilan)

Archa **Aql chempionati botining** (shu repodagi `bot/`) tokeni va serveridan foydalanadi, lekin uning
kodiga, buyruqlariga va menyu tugmasiga tegmaydi: yangilanishlarni olmaydi, faqat xabar yuboradi va
kanal obunasini tekshiradi. Alohida jarayon, alohida port (8090), alohida baza (`archa/data/archa.db`).

1. **Mini App ro'yxatdan o'tkazish:** @BotFather → `/newapp` → Aql chempionati botini tanlang →
   nom, tavsif, rasm (640×360) → URL: `https://archa.<domeningiz>` → qisqa nom: `archa`.
   Ulashish havolasi: `https://t.me/<aql_boti>/archa?startapp=t<id>` — bosilganda archa darhol ochiladi.
2. **DNS:** `archa.<domeningiz>` server IP siga qarasin (DuckDNS'da `archa.noma.duckdns.org` o'zi ishlaydi).
3. Bot majburiy obuna kanalida **admin** bo'lsin (Aql boti uchun allaqachon shunday bo'lsa, tayyor).
4. Serverda, repo papkasida:
   ```bash
   git pull
   sudo bash archa/deploy/install.sh archa.noma.duckdns.org
   ```
   Skript tokenni Aql botining `.env` faylidan o'zi oladi (chatga yozish shart emas), Mini App qisqa
   nomini so'raydi (karta raqami va kanal keyin ilovadagi «Admin» → «To'lov va obuna sozlamalari» da kiritiladi), `archa` systemd xizmatini va Caddy HTTPS ni sozlaydi.
5. Yangilash: `sudo bash archa/deploy/update.sh`

## Admin (`ADMIN_IDS` dagilar uchun)

Yangi chek kelganda adminlarga bot orqali rasm va «🧾 Ko'rib chiqish» tugmasi keladi. U ilovadagi
**Admin** sahifasini ochadi (o'z archangiz pastida ham «⚙️ Admin» havolasi bor):
statistika va daromad, tekshiruvdagi cheklar (✅ tasdiqlash / ❌ rad etish), tilakni yashirish,
eng ko'p odam olib kelganlar. `BOT_MODE=own` da `/stats`, `/hide`, `/refund` buyruqlari ham ishlaydi.

## Lokal sinov

```bash
cd archa
ARCHA_DEV=1 DB_PATH=/tmp/archa.db python -m archa      # http://localhost:8090/?dev=1&name=Ali
python -m pytest -q tests
```
DEV rejimda bot ishlamaydi: obuna tekshirilmaydi, to'lov oynasi ochilmaydi.
