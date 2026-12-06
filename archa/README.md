# 🎄 Mening Yangi yil archam

Alohida Telegram bot + Mini App. Asosiy `bot/` ga tegmaydi, o'z bazasi (`data/archa.db`) va o'z porti (8090) bor.

**G'oya:** foydalanuvchi archa yaratadi va havolani (`t.me/<bot>?start=t<id>`) do'stlariga yuboradi.
Do'stlar kanalga obuna bo'lib, archaga shisha sharda tilak osadi. Tilaklar **1-yanvar 2027, 00:00 (Toshkent)** gacha
muzlagan — keyin bot hamma egalarga «Archangiz ochildi!» xabarini yuboradi.

- Har tilakka ixtiyoriy **2027 uchun tavsiya** (kino, joy, qo'shiq, odat, kitob, maslahat).
- **Topishmoqli shar** — egasi 3 urinishda topsa, tilakni oldinroq o'qiydi.
- Ism yoki «Anonim».
- Har kishi bir archaga **1 ta bepul shar** osadi; ko'prog'i — **premium shar**:
  Hamma premium sharda: uzun tilak (600 belgi) va surat. Ustiga: naqshli (otkritka ramkasi, 6 000 so'm), kristall (archada yaltiraydi, 12 000), musiqali (qo'shiq/ovozli tabrik, 15 000), suratli (3 talik albom, 15 000), yurakli (hammasi, 15 000), salyut (25 000), oltin yulduz (hammasi + archa tepasida, 35 000). Yangi sharlar: sirli (muallif yashirin, egasi 4 ta ismdan topadi, 12 000), jamoaviy (havola orqali 10 tagacha do'st o'z qatorini qo'shadi, 20 000), vaqt kapsulasi (egasi tanlagan kunda ochiladi, bot xabar beradi, 15 000), qorli (telefonni silkitib ochiladi, 10 000), pochta (1-yanvarda tilak botga xat bo'lib keladi, 12 000), bashorat (hazil bashorat, 8 000), video (1 daqiqalik video tabrik, 20 MB, 25 000). Yurak va yulduzda video, xat va bashorat ham bor. Har birining ochilish animatsiyasi o'ziga xos (`static/effects.js`); admin panelda «Sharlar» bo'limida ko'rsa bo'ladi.
- **Shar paketlari:** masalan 3 ta kristall 30 000 so'm (bittalab 36 000). Paket bir marta to'lanadi, sharlar
  istalgan do'stlarning archalariga istalgan paytda, to'lovsiz va darhol osiladi (`PACKS` sozlamasi).
- To'lov: **Click va Payme** — avtomatik, to'lov o'tishi bilan shar osiladi (admin kutilmaydi). Qo'shimcha ravishda **karta** — odam chek rasmini ilovada yuklaydi, admin tasdiqlaydi.
- Zaxira: har kuni 04:00 da va 1-yanvar ochilishidan oldin baza nusxasi `data/backups/` ga va asosiy adminlarga Telegram fayli sifatida.
- Admin panelidan yangi fon va archa yuklash (archa — shaffof PNG; shar joylari avtomatik hisoblanadi).
- «Do'stlarga yuborish» — archa rasmi va «✍️ Tilak yozish» tugmasi bilan (yangi Telegram versiyalarida).
- **Sovg'a tilak** — botda hali yo'q do'stga oldindan tilak yoziladi va havola beriladi; do'st havolani ochib archa yaratishi bilan tilak osiladi, muallifga xabar boradi. Ochilmaguncha muallif o'chira oladi (paket shari qaytadi). Premium shar faqat paketdan, ochilmagan sovg'alar — ko'pi bilan 10 ta.
- Tilak yozishdan oldin bot foydalanuvchiga xabar yoza olishi shart (ilovada ruxsat yoki botda /start).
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

## Click va Payme ulash

Kalitlar faqat serverdagi `.env` ga yoziladi (chatga yoki kodga emas), keyin `systemctl restart archa`:

```
CLICK_SERVICE_ID=...
CLICK_MERCHANT_ID=...
CLICK_SECRET_KEY=...
PAYME_MERCHANT_ID=...
PAYME_KEY=...          # avval sinov kaliti bilan PAYME_TEST=1, tekshirib bo'lgach — asl kalit va PAYME_TEST=0
```

Kassa kabinetlariga yoziladigan manzillar (admin panel → Sozlamalar → «Click va Payme» da ham ko'rinadi):

- Click: Prepare `https://<domen>/pay/click/prepare`, Complete `https://<domen>/pay/click/complete`
- Payme: Endpoint `https://<domen>/pay/payme`, hisob (account) maydoni — `order_id`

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
