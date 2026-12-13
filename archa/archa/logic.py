"""Sof qoidalar: o'yinchoqlar katalogi, matnni tekshirish, topishmoq javobini solishtirish."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta

FREE_KINDS = ("red", "gold", "blue")
PREMIUM_KINDS = ("naqsh", "kristall", "musiqa", "surat", "yurak", "salyut", "yulduz",
                 "sirli", "jamoa", "kapsula", "qor", "pochta", "bashorat", "video",
                 "atirgul", "maktub", "medalyon", "uzuk", "ikkimiz", "kaptar")
# E'londa ilova nomidan osiladigan o'yinchoqlar: faqat matn bilan to'liq ishlaydiganlari
# (muallif bilan muloqot talab qiladiganlari — maktub, uzuk, sirli, jamoa… — yo'q)
APP_KINDS = FREE_KINDS + ("naqsh", "kristall", "salyut", "qor", "atirgul", "yurak", "yulduz")
APP_AUTHOR = "«Archam» ilovasi"
ROMANTIC_KINDS = ("atirgul", "maktub", "medalyon", "uzuk", "ikkimiz", "kaptar")   # juftliklar uchun bezaklar
PREMIUM_TITLES = {
    "naqsh": "Naqshli o'yinchoq", "kristall": "Kristall o'yinchoq", "musiqa": "Musiqali o'yinchoq",
    "surat": "Suratli o'yinchoq", "yurak": "Yurakli o'yinchoq", "salyut": "Salyut o'yinchog'i", "yulduz": "Oltin yulduz",
    "sirli": "Sirli o'yinchoq", "jamoa": "Jamoaviy o'yinchoq", "kapsula": "Vaqt kapsulasi", "qor": "Qorli o'yinchoq",
    "pochta": "Pochta o'yinchog'i", "bashorat": "Bashorat o'yinchog'i", "video": "Video o'yinchoq",
    "atirgul": "Shisha atirgul", "maktub": "Sevgi maktubi", "medalyon": "Bizning tarix",
    "uzuk": "Savol uzugi", "ikkimiz": "Ikkimiz", "kaptar": "Ikki kabutar",
}
# Har bir premium o'yinchoqning imkoniyatlari. Hammasida: uzun tilak (long) va surat (photo).
# Ustiga: card — naqshli otkritka ramkasi, shine — archada yaltiraydi, audio — qo'shiq/ovozli tabrik,
#   album — 3 tagacha surat, fireworks — ochilganda salyut, top — archa tepasida, birinchi ochiladi.
# Ochilish animatsiyasi har bir o'yinchoqda o'ziga xos (app.js: EFFECTS[kind]).
BASE_PERKS = ("long", "photo")
PERKS = {
    "naqsh": BASE_PERKS + ("card",),
    "kristall": BASE_PERKS + ("shine",),
    "musiqa": BASE_PERKS + ("audio",),
    "surat": BASE_PERKS + ("album",),
    "yurak": BASE_PERKS + ("card", "shine", "audio", "album", "fireworks", "video", "mail", "fortune"),
    "salyut": BASE_PERKS + ("fireworks",),
    "yulduz": BASE_PERKS + ("card", "shine", "audio", "album", "fireworks", "video", "mail", "fortune", "top"),
    # mystery — muallif yashirin, egasi 4 ta ismdan topadi; group — do'stlar o'z qatorini qo'shadi;
    # capsule — tanlangan sanada ochiladi; shake — telefonni silkitib ochiladi; mail — 1-yanvarda xat bo'lib
    # botga keladi; fortune — tilak ostida hazil bashorat; video — 1 daqiqalik video tabrik.
    "sirli": BASE_PERKS + ("mystery",),
    "jamoa": BASE_PERKS + ("group",),
    "kapsula": BASE_PERKS + ("capsule",),
    "qor": BASE_PERKS + ("shake",),
    "pochta": BASE_PERKS + ("mail",),
    "bashorat": BASE_PERKS + ("fortune",),
    "video": BASE_PERKS + ("video",),
    # Romantik: petals — ochilganda gulbarglar; reply — egasi bir marta javob yozadi (muallif archasiga maktub
    # bo'lib osiladi); timeline — 5 tagacha surat sana va izoh bilan; question — savol va 2 javob, egasi tanlaydi;
    # duo — ikki kishi bitta tilak yozadi.
    "atirgul": BASE_PERKS + ("petals",),
    "maktub": BASE_PERKS + ("reply",),
    "medalyon": ("long", "timeline"),
    "uzuk": BASE_PERKS + ("question",),
    "ikkimiz": BASE_PERKS + ("duo",),
    # pair — 2 ta surat («sen va men»): ochilganda kabutar qanotlari ichida yonma-yon
    "kaptar": BASE_PERKS + ("pair",),
}
PERK_LABELS = {
    "naqsh": "Tilak o'zbekona naqshli otkritka bo'lib ochiladi, naqsh gullari yoyiladi",
    "kristall": "Ochilmasdan oldin ham archada yaltirab turadi, ochilganda kristall uchqunlar sochiladi",
    "musiqa": "Qo'shiq yoki ovozli tabrik yangraydi, ekranda notalar uchadi",
    "surat": "3 tagacha surat — albom bo'lib ochiladi, fotoapparat chirog'i chaqnaydi",
    "yurak": "Hammasi bor: otkritka, yaltirash, ovoz, 3 ta surat, video, xat, bashorat, salyut — yuraklar yog'iladi",
    "salyut": "Ochilganda osmonda rang-barang salyut otiladi",
    "yulduz": "Hammasi bor va archa tepasida turadi, birinchi ochiladi — oltin nur va yulduzlar yog'iladi",
    "sirli": "Ismingiz sir: do'stingiz 4 ta ismdan kim yozganini topishi kerak (3 urinish)",
    "jamoa": "Bitta tilakka do'stlar o'z qatorini qo'shadi — havolani guruhga tashlang (10 kishigacha)",
    "kapsula": "1-yanvarda emas, siz tanlagan kunda ochiladi — tug'ilgan kun, to'y yoki imtihon kuni",
    "qor": "Ochish uchun telefonni silkitish kerak — ekranni qor bo'roni qoplaydi",
    "pochta": "1-yanvar 00:00 da tilagingiz botga xat bo'lib keladi",
    "bashorat": "Tilak ostida do'stingizga 2027-yil uchun hazil bashorat chiqadi",
    "video": "1 daqiqalik video tabrik (20 MB gacha) — kino lentasi bo'lib ochiladi",
    "atirgul": "Archada qizil nur taratib turadi, ochilganda atirgul gulbarglari yog'iladi",
    "maktub": "Muhrli maktub: do'stingiz bir marta javob yozadi — javob sizning archangizga osiladi",
    "medalyon": "5 tagacha surat sana va izoh bilan — ochilganda ikkingizning tarixingiz bo'lib chiqadi",
    "uzuk": "Savol va 2 ta javob yozasiz — do'stingiz bittasini tanlaydi, javobini darhol bilasiz",
    "ikkimiz": "Ikki kishi bitta tilak yozadi — havolani juftingizga yuboring, u o'z qatorini qo'shadi",
    "kaptar": "Sevishganlar uchun: uzun tilak va 2 ta surat — «sen va men» kabutar qanotlari ichida ochiladi",
}
MAX_PHOTOS = 3


def max_photos(kind: str) -> int:
    """Nechta surat qo'shish mumkin: album — 3, pair — 2, qolganlari — 1."""
    return MAX_PHOTOS if has_perk(kind, "album") else 2 if has_perk(kind, "pair") else 1


MAX_TIMELINE = 5      # medalyon: suratlar soni
MAX_CAPTION = 80
MAX_ASK = 120         # uzuk: savol
MAX_ANSWER_OPT = 40   # uzuk: javob varianti
MAX_REPLY = 600       # maktubga javob
# Admin panel uchun: funksiyalar nomi va ochilish animatsiyasi tavsifi
PERK_NAMES = {
    "long": "Uzun tilak (600 belgi)", "photo": "Surat", "card": "Naqshli otkritka", "shine": "Archada yaltiraydi",
    "audio": "Qo'shiq / ovozli tabrik", "album": "3 tagacha surat (albom)", "fireworks": "Salyut",
    "top": "Archa tepasida, birinchi ochiladi", "mystery": "Sirli muallif (topish o'yini)",
    "group": "Jamoaviy tilak (10 kishigacha)", "capsule": "O'zi tanlagan kunda ochiladi", "shake": "Silkitib ochiladi",
    "mail": "Botga xat bo'lib keladi", "fortune": "Hazil bashorat", "video": "Video tabrik (1 daqiqa)",
    "petals": "Gulbarglar yog'iladi", "reply": "Bir marta javob yozish", "timeline": "5 ta surat: sana va izoh",
    "question": "Savol va 2 javob", "duo": "Ikki kishilik tilak", "pair": "2 ta surat: sen va men",
}
ANIMATIONS = {
    "naqsh": "O'zbekona naqsh gullari aylanib yoyiladi", "kristall": "Kristall uchqunlar va nur chizig'i",
    "musiqa": "Notalar pastdan uchib chiqadi", "surat": "Fotoapparat chirog'i, polaroidlar yog'iladi",
    "yurak": "Yuraklar yog'iladi + pushti salyut", "salyut": "Rang-barang salyut",
    "yulduz": "Oltin nurlar, yulduz yomg'iri + oltin salyut",
    "sirli": "Binafsha tuman ichidan so'roq belgilari suzib chiqadi", "jamoa": "Rang-barang konfetti yog'iladi",
    "kapsula": "Qum soati aylanadi, oltin qum zarralari to'kiladi", "qor": "Qalin qor bo'roni",
    "pochta": "Konvertlar uchib keladi", "bashorat": "Kosmik spiral va yulduzlar aylanadi",
    "video": "Kino lentasi o'tadi, projektor nuri yonadi",
    "atirgul": "Atirgul gulbarglari aylanib yog'iladi", "maktub": "Muhr sinadi, yuraklar ko'tariladi",
    "medalyon": "Oltin zarralar, suratlar birin-ketin chiqadi", "uzuk": "Olmos chaqnab, oltin uchqunlar sochiladi",
    "ikkimiz": "Ikki yurak bir-biriga yaqinlashib birlashadi",
    "kaptar": "Ikki kabutar ikki chetdan uchib kelib uchrashadi, oq patlar yog'iladi",
}
MAX_GROUP = 10
MAX_GROUP_LINE = 200
MYSTERY_TRIES = 3
MYSTERY_NAMES = ("Aziz", "Dilnoza", "Jasur", "Malika", "Sardor", "Nilufar", "Bekzod", "Shahzoda", "Otabek", "Madina")
FORTUNES = (
    "2027-yilda kutilmagan joydan pul topasiz — eski kurtka cho'ntagidan bo'lsa ham 😄",
    "Bu yil shunchalik ko'p sayohat qilasizki, chamadoningiz sizni tanib qoladi ✈️",
    "Sizni katta muvaffaqiyat kutyapti. U allaqachon yo'lda, faqat tirbandlikda qolgan 🚗",
    "2027-yil — siz «ertaga boshlayman» demay, bugun boshlaydigan yil 💪",
    "Yil oxirigacha kamida bitta yangi do'st, bitta yangi hobbi va bitta yaxshi kitob topasiz 📚",
    "Muzlatkichingiz bu yil hech qachon bo'sh qolmaydi 🍰",
    "Kimdir sizga juda yoqimli xabar yozmoqchi — telefoningiz zaryadini to'liq tuting 📱",
    "Bu yil sport zaliga borasiz. Kamida bir marta. Ehtimol ikki 🏋️",
    "Omadingiz shunchalik kelsinki, avtobus har doim siz bekatga yetganda kelsin 🚌",
    "2027-yilda kamroq tashvish, ko'proq kulgi — bashorat 100% aniq 😊",
    "Siz bu yil kimgadir katta yordam berasiz va buni u umr bo'yi eslaydi 🤝",
    "Yangi yilda ishlaringiz shunchalik yurishadiki, hatto Wi-Fi ham tezlashadi 📶",
    "Bu yil orzu qilgan narsangizni sotib olasiz — chegirmada! 🛍",
    "Oshxonada yangi taom kashf qilasiz. Hamma maqtaydi. Siz ham 🍲",
    "2027-yil — ertalab erta turish odatiga ega bo'ladigan yilingiz. Hech bo'lmasa bir hafta ⏰",
    "Siz uchun bu yil «ha» deyiladigan yil: imtihonlar, takliflar, orzular — hammasiga ha ✅",
    "Yangi yilda shunchalik ko'p kulasizki, qorin muskullari o'z-o'zidan chiqadi 😂",
    "Kutilmagan sayohat: rejada yo'q, lekin eng yaxshi xotiraga aylanadi 🗺",
    "Bu yil sizning eng yaxshi suratingiz olinadi — tayyor turing 📸",
    "2027-yil sizga tinchlik, sog'lik va to'la hamyon olib keladi 💰",
    "Siz bu yil biror narsani birinchi marta qilasiz va «nega oldinroq qilmagan ekanman» deysiz 🌟",
    "Do'stlaringiz bu yil sizni yanada ko'proq qadrlaydi — siz bunga loyiqsiz 💛",
    "Yangi yilda ota-onangiz siz bilan yanada ko'proq faxrlanadi 🏡",
    "Bu yil uyquga to'yasiz. Bu — eng katta mo''jiza bo'ladi 😴",
    "Sizni yaxshi yangilik kutyapti — u bahorda keladi 🌷",
    "2027-yilda maqsadlaringizdan kamida uchtasi ro'yobga chiqadi 🎯",
    "Bu yil choy ichib o'tirib, eng zo'r g'oyangizni topasiz 🍵",
    "Yilning eng baxtli kuni hali oldinda — va u siz o'ylagandan tezroq keladi ✨",
    "Bu yil hamma tug'ilgan kunlarni o'z vaqtida eslaysiz. Telefon eslatmasi yordamida 🎂",
    "Siz bu yil kimnidir ilhomlantirasiz — o'zingiz bilmagan holda 🔥",
)

# Archa bezaklari: fon va archa ko'rinishi. Bepullari hammaga ochiq, premiumi bir marta sotib olinadi.
# Buyurtma turi: "bg:<id>" yoki "tree:<id>" (narxlari PREMIUM o'yinchoqlar bilan bir joyda, admin o'zgartiradi).
THEMES = {
    "bg": (("xona", "Iliq xona", False), ("oq", "Oq xona", False), ("kamin", "Kaminli zal", True),
           ("kutubxona", "Kutubxona", True), ("mehmonxona", "O'zbek mehmonxonasi", True)),
    "tree": (("tuvak", "Tuvakdagi archa", False), ("klassik", "Klassik archa", False), ("kumush", "Kumush archa", True),
             ("atlas", "Atlas archa", True), ("nurli", "Nurli archa", True), ("qorli", "Qorli archa", True),
             ("sehrli", "Sehrli archa", True), ("oltin", "Oltin archa", True), ("kristall", "Kristall archa", True),
             ("shoh", "Shoh archa", True)),
}
# Archa sig'imi: shuncha o'yinchoq ko'rinadi, ortig'i «joy kutadi» (tilak yo'qolmaydi, kattaroq archada chiqadi).
TREE_CAP = {"tuvak": 15, "klassik": 25, "kumush": 30, "atlas": 35, "nurli": 40, "qorli": 45,
            "sehrli": 50, "oltin": 60, "kristall": 80, "shoh": 100}
CUSTOM_CAP = 40
DEFAULT_THEME = {"bg": "xona", "tree": "klassik"}
THEME_PREMIUM = tuple(f"{part}:{tid}" for part, items in THEMES.items() for tid, _, paid in items if paid)
for _part, _items in THEMES.items():
    for _tid, _title, _paid in _items:
        PREMIUM_TITLES[f"{_part}:{_tid}"] = ("Fon" if _part == "bg" else "Archa") + f": {_title}"


# Tabriknoma (botning o'zida yasaladi): 3 ta oddiy bepul fon; premium — bir marta to'lanadi, 7 ta dizayn doim ochiq.
TABRIK_FREE = (("sodda_yashil", "Oddiy yashil"), ("sodda_krem", "Oddiy krem"), ("sodda_kok", "Oddiy ko'k"))
TABRIK_PREMIUM = (("yashil", "Oltin archa"), ("krem", "Oltin naqsh"), ("qizil", "Qizil baxmal"),
                  ("salyut", "Mushakbozlik"), ("oltin", "Oltin konfetti"), ("shimol", "Shimol yog'dusi"),
                  ("sovga", "Sovg'alar"))
TABRIK_ITEM = "tab:premium"
PREMIUM_TITLES[TABRIK_ITEM] = "Premium tabriknoma"
TABRIK_NAME, TABRIK_TEXT, TABRIK_SIGN = 40, 350, 30
# tayyor tabrik matnlari va dizayn nomlari tarjimalari — i18n.READY, i18n.BG_TITLES


def tabrik_bg(bg: str) -> tuple[str, str, bool] | None:
    """"salyut" -> ("salyut", "Mushakbozlik", premium) yoki None."""
    for items, paid in ((TABRIK_FREE, False), (TABRIK_PREMIUM, True)):
        for tid, title in items:
            if tid == bg:
                return tid, title, paid
    return None


CUSTOM_THEMES: dict[str, tuple] = {"bg": (), "tree": ()}   # admin panelidan yuklanganlar


def set_custom_themes(items: dict[str, list]) -> None:
    for part in ("bg", "tree"):
        CUSTOM_THEMES[part] = tuple(items.get(part, ()))
        for tid, title, _paid in CUSTOM_THEMES[part]:
            PREMIUM_TITLES[f"{part}:{tid}"] = ("Fon" if part == "bg" else "Archa") + f": {title}"


def all_themes() -> dict[str, tuple]:
    return {part: THEMES[part] + CUSTOM_THEMES[part] for part in THEMES}


def theme_premium() -> tuple[str, ...]:
    return tuple(f"{part}:{tid}" for part, items in all_themes().items() for tid, _, paid in items if paid)


def tree_cap(tid: str, slots: int | None = None) -> int:
    cap = TREE_CAP.get(tid, CUSTOM_CAP)
    return min(cap, slots) if slots else cap


def shown_wishes(wishes: list[dict], cap: int) -> list[dict]:
    """Archada ko'rinadiganlari: joy yetmasa — avval premium, keyin eng birinchi osilganlar (id tartibida)."""
    if len(wishes) <= cap:
        return list(wishes)
    pick = sorted(wishes, key=lambda w: (w["kind"] not in PREMIUM_KINDS, w["id"]))[:cap]
    return sorted(pick, key=lambda w: w["id"])


def theme_item(item: str) -> tuple[str, str, bool] | None:
    """"bg:kamin" -> ("bg", "kamin", premium) yoki None."""
    part, _, tid = str(item).partition(":")
    for t, _title, paid in all_themes().get(part, ()):
        if t == tid:
            return part, tid, paid
    return None


ADVICE_KINDS = {
    "kino": "🎬 Kino",
    "joy": "✈️ Borish kerak bo'lgan joy",
    "qoshiq": "🎵 Qo'shiq",
    "odat": "🌱 Yangi odat",
    "kitob": "📖 Kitob",
    "maslahat": "💬 Maslahat",
}

MAX_TEXT = 300
MAX_LONG = 600
MAX_ADVICE = 120
MAX_RIDDLE = 120
MAX_ANSWER = 40
MAX_TITLE = 40
RIDDLE_TRIES = 3

# So'kinish ildizlari (lotin va kirill). Ro'yxat ataylab qisqa — noto'g'ri bloklashdan ko'ra
# egasi tilakni yashira olishi ishonchliroq. Kerak bo'lsa BAD_WORDS muhit o'zgaruvchisi bilan to'ldiriladi.
BAD_ROOTS = (
    "jalab", "qanjiq", "qo'taq", "qotaq", "dalbayob", "gandon", "pidor", "pidar",
    "blya", "suka", "xuy", "huy", "pizd", "yeban", "ebat", "eban", "mudak", "shlyuh",
    "сука", "бля", "хуй", "пизд", "ебат", "ебан", "мудак", "пидор", "шлюх", "гандон",
)
_WORD = re.compile(r"[\w'ʻʼ‘’`]+", re.UNICODE)
_APOS = str.maketrans({"ʻ": "'", "ʼ": "'", "‘": "'", "’": "'", "`": "'"})


def clean_text(value: object, limit: int) -> str:
    """Bo'shliqlarni tozalaydi, boshqaruv belgilarini olib tashlaydi va uzunlikni cheklaydi."""
    text = str(value or "")
    text = "".join(ch for ch in text if ch in "\n" or unicodedata.category(ch)[0] != "C")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text[:limit]


def has_bad_words(text: str, extra: tuple[str, ...] = ()) -> bool:
    roots = BAD_ROOTS + extra
    for word in _WORD.findall(text.lower().translate(_APOS)):
        for root in roots:
            # Qisqa ildizlar (sik, ske...) faqat so'z boshida — «baliq», «eske» kabi so'zlar o'tib ketadi
            if len(root) <= 4 and word.startswith(root) and len(word) <= len(root) + 4:
                return True
            if len(root) > 4 and root in word:
                return True
    return False


def normalize_answer(value: str) -> str:
    text = value.lower().translate(_APOS)
    text = text.replace("'", "").replace("-", " ")
    text = re.sub(r"[^\w ]+", "", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def answer_matches(given: str, expected_normalized: str) -> bool:
    got = normalize_answer(given)
    if not got or not expected_normalized:
        return False
    if got == expected_normalized:
        return True
    # Bitta harf xatosi kechiriladi (uzun javoblarda)
    if len(expected_normalized) >= 6 and _distance(got, expected_normalized) <= 1:
        return True
    return False


def _distance(a: str, b: str) -> int:
    if abs(len(a) - len(b)) > 1:
        return 2
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def format_uzs(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " so'm"


def has_perk(kind: str, perk: str) -> bool:
    return perk in PERKS.get(kind, ())


def group_max(kind: str) -> int:
    """Jamoaviy tilakka nechta kishi qo'shila oladi: «Ikkimiz» — faqat juftingiz."""
    return 1 if has_perk(kind, "duo") else MAX_GROUP


def fortune(wish_id: int) -> str:
    return FORTUNES[(wish_id * 7) % len(FORTUNES)]


def text_limit(kind: str) -> int:
    return MAX_LONG if has_perk(kind, "long") else MAX_TEXT


# ---------------------------------------------------------------- karta turi
CARD_BRANDS = ("uzcard", "humo")


def card_brand(number: str, forced: str = "auto") -> str:
    """Karta turi: admin tanlagan bo'lsa o'sha, aks holda raqam boshidan (8600/5614 — Uzcard, 9860 — Humo)."""
    if forced in CARD_BRANDS:
        return forced
    digits = "".join(ch for ch in (number or "") if ch.isdigit())
    if digits.startswith("9860"):
        return "humo"
    if digits.startswith(("8600", "5614")):
        return "uzcard"
    return ""


# ---------------------------------------------------------- aralash to'plamlar
DEFAULT_BUNDLES = (
    ("dost", "Do'stlar to'plami", {"naqsh": 2, "kristall": 2, "musiqa": 1}, 0.67),
    ("katta", "Katta to'plam", {k: 1 for k in ("naqsh", "kristall", "musiqa", "surat", "yurak", "salyut", "yulduz")}, 0.62),
)


def clean_bundle_items(items) -> dict[str, int]:
    """{tur: soni} — faqat premium o'yinchoqlar, har biri 1–50."""
    out: dict[str, int] = {}
    if not isinstance(items, dict):
        return out
    for k, q in items.items():
        try:
            q = int(q)
        except (TypeError, ValueError):
            continue
        if k in PREMIUM_KINDS and 1 <= q <= 50:
            out[k] = q
    return out


# ----------------------------------------------------------- bezak to'plamlari
THEME_BUNDLES = {"tree": "Barcha archalar", "bg": "Barcha fonlar", "all": "Hammasi birga"}
THEME_BUNDLE_PCT = {"tree": 30, "bg": 30, "all": 45}   # standart chegirma, foiz


def theme_bundle_items(which: str, owned) -> list[str]:
    """To'plamga kiradigan, odamda hali yo'q premium bezaklar."""
    parts = ("tree", "bg") if which == "all" else (which,)
    have = set(owned)
    return [x for x in theme_premium() if x.split(":", 1)[0] in parts and x not in have]


def bundle_price(full: int, pct: int) -> int:
    return max(1000, int(full * (100 - pct) / 100000 + 0.5) * 1000) if full else 0


# ------------------------------------------------------------ do'st chaqirish
REF_GOAL = 10                                          # shuncha do'st archa ochsa — 1 premium o'yinchoq
REF_KINDS = ("kristall", "naqsh", "musiqa", "salyut")  # sovg'a sifatida tanlanadigan o'yinchoqlar

# --------------------------------------------------------- viloyatlar bellashuvi
REGIONS = (
    ("toshkent-sh", "Toshkent sh."), ("toshkent", "Toshkent vil."), ("samarqand", "Samarqand"),
    ("andijon", "Andijon"), ("fargona", "Farg'ona"), ("namangan", "Namangan"), ("buxoro", "Buxoro"),
    ("xorazm", "Xorazm"), ("qashqadaryo", "Qashqadaryo"), ("surxondaryo", "Surxondaryo"), ("jizzax", "Jizzax"),
    ("sirdaryo", "Sirdaryo"), ("navoiy", "Navoiy"), ("qoraqalpogiston", "Qoraqalpog'iston"), ("chet", "Chet elda"),
)
REGION_NAMES = dict(REGIONS)
REGION_PREMIUM_PTS = 5   # premium o'yinchoq shuncha ochko


# ------------------------------------------------------- shaxslar bellashuvi
FREE_PTS = 1           # bepul o'yinchoq
PTS_PER_UZS = 2000     # premium: har 2 000 so'mga 1 ochko (yaxlitlanadi)


def wish_points(uzs: int) -> int:
    """Premium o'yinchoq ochkosi narxidan: 9 900 → 5, 14 900 → 7, 19 900 → 10, 24 900 → 12, 29 900 → 15."""
    return max(FREE_PTS + 1, int(uzs / PTS_PER_UZS + 0.5))


def short_name(full: str | None) -> str:
    """Reyting uchun: «Dilnoza Rahimova» → «Dilnoza R.» (to'liq familiya hammaga ko'rinmasin)."""
    parts = (full or "").split()
    if not parts:
        return "Anonim"
    first = parts[0][:16]
    return f"{first} {parts[1][0].upper()}." if len(parts) > 1 and parts[1][:1].isalpha() else first


def region_board(points: dict[str, int]) -> list[dict]:
    """Reyting: barcha viloyatlar (chet eldan tashqari), ochko bo'yicha kamayish tartibida."""
    rows = [{"id": k, "name": n, "points": int(points.get(k, 0))} for k, n in REGIONS if k != "chet"]
    rows.sort(key=lambda r: -r["points"])
    for i, r in enumerate(rows):
        r["place"] = i + 1
    return rows


# ------------------------------------------------------------- o'zimga maktub
MAX_LETTER = 2000


def letter_deliver_at(open_at: datetime, now: datetime, tz) -> datetime:
    """Xat kelasi yangi yil arafasida (00:00 dan bir daqiqa oldin) keladi.
    Archalar hali ochilmagan bo'lsa — keyingi yilning oxirida (bir yil o'tib), ochilgan bo'lsa — joriy yil oxirida."""
    local_now = now.astimezone(tz)
    year = open_at.astimezone(tz).year + 1 if now < open_at else local_now.year + 1
    return datetime(year, 1, 1, tzinfo=tz) - timedelta(minutes=1)

MONTHS = ("yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr")


# ---------------------------------------------------------------- moliya
EXPENSE_CATS = {"reklama": "Reklama", "bloger": "Bloger", "server": "Server", "dizayn": "Dizayn", "boshqa": "Boshqa"}
AD_CATS = ("reklama", "bloger")   # kuzatish havolasi beriladi


def ad_source(param: str | None) -> str | None:
    """Reklama havolasining start parametri: "ad7" -> "ad7", boshqasi -> None."""
    p = (param or "").strip()
    return p if p.startswith("ad") and p[2:].isdigit() and 0 < len(p) <= 11 else None


def card_source(param: str | None) -> str | None:
    """Tabrik qutisi havolasi (startapp=q1a2b3c4d): yangi odam manbasi sifatida yoziladi."""
    p = (param or "").strip()
    return p if re.fullmatch(r"q[0-9a-f]{8}", p) else None


def quiz_source(param: str | None) -> str | None:
    """«Meni qanchalik bilasan?» havolasi (startapp=m<egasi>): yangi odam manbasi sifatida yoziladi."""
    p = (param or "").strip()
    return p if re.fullmatch(r"m\d{1,15}", p) else None


def ad_roi(spent: int, revenue: int) -> int | None:
    """Reklama o'zini oqladimi: (tushum − sarf) / sarf, foizda."""
    return round((revenue - spent) * 100 / spent) if spent > 0 else None


# ------------------------------------------------------------------ sovg'a qutilari
# Do'st archa tagiga o'ralgan quti qo'yadi; ichidagi sovg'a (rasm) 1-yanvarda ochiladi.
# Qutining rangi narxiga qarab: t1 oq-qizil lenta … t5 qora-oltin (porlaydi).
BOX_TIERS = {   # daraja → (narx so'm, qutining ko'rinishi)
    "t1": (4900, "Oq quti, qizil lenta"),
    "t2": (9900, "Qizil quti, oltin lenta"),
    "t3": (19900, "Yashil quti, oltin lenta"),
    "t4": (39900, "To'q ko'k quti, kumush lenta"),
    "t5": (79900, "Qora quti, oltin lenta"),
}
# (id, nomi, daraja, rasm bormi) — rasmi yo'qlari «tez kunda» bo'lib turadi
GIFTS = [
    (0, "Shokolad", "t1", True), (1, "Atirgul guldastasi", "t1", True), (2, "Qahva", "t1", True),
    (3, "Tort", "t1", True), (4, "Ayiqcha", "t1", True), (5, "Sharf", "t1", True),
    (6, "Atir", "t2", True), (7, "Krossovka", "t2", True), (8, "Quloqchin", "t2", True),
    (9, "Sumka", "t2", True), (10, "Smartfon", "t2", True), (11, "Qo'l soati", "t2", True),
    (12, "Oltin uzuk", "t3", True), (13, "Oltin marjon", "t3", True), (14, "Noutbuk", "t3", True),
    (15, "O'yin pristavkasi", "t3", True), (16, "Fotoapparat", "t3", True), (17, "Elektr samokat", "t3", True),
    (18, "Velosiped", "t4", True), (19, "Motosikl", "t4", True), (20, "Sport mashina", "t4", True),
    (21, "Qora jip", "t4", False), (22, "Elektromobil", "t4", True), (23, "Kvartira kaliti", "t4", False),
    (24, "Hovli-uy", "t5", True), (25, "Yaxta", "t5", True), (26, "Vertolyot", "t5", False),
    (27, "Shaxsiy samolyot", "t5", False), (28, "Oltin quyma", "t5", False), (29, "Shaxsiy orol", "t5", False),
]
GIFT_BY_ID = {g[0]: g for g in GIFTS}
BOX_NOTE_MAX = 200


def box_gift(gift_id) -> tuple | None:
    """Sotuvdagi sovg'a (rasmi bor) yoki None."""
    try:
        g = GIFT_BY_ID.get(int(gift_id))
    except (TypeError, ValueError):
        return None
    return g if g and g[3] else None


def box_price(gift_id) -> int:
    g = GIFT_BY_ID.get(int(gift_id))
    return BOX_TIERS[g[2]][0] if g else 0


def box_points(gift_id) -> int:
    """Bellashuv ochkosi: premium o'yinchoq bilan bir xil hisob (narxidan)."""
    return wish_points(box_price(gift_id))


# «Profilimni bezash»: Telegram profil rasmi uchun yangi yil ramkalari (static/img/frames/fNN.webp)
FRAMES = [
    (1, "Qorbobo", False), (2, "Bug'u shoxlari", False), (3, "Qorqiz", False), (4, "Uchar chana", False),
    (5, "Qorbola", False), (6, "Shirinliklar", False), (7, "Oy va chana", False), (8, "Salyut", False),
    (9, "Yarim tun", False), (10, "Sovg'alar", False), (11, "Retro chiroqlar", True), (12, "Qor shari", False),
    (13, "Qishloq", True), (14, "O'rmon jonivorlari", False), (15, "Shinam sharf", False), (16, "O'zbek naqshi", False),
    (17, "Qirovli deraza", True), (18, "Qo'ng'iroqlar", False), (19, "Shimol shafag'i", False),
    (20, "Qorbobo va Qorqiz", False),
]
FRAME_BY_ID = {f[0]: f for f in FRAMES}


# ------------------------------------------------------------ tabrik qutisi
# Havolani ochgan odam quti ochadi: otashin, ismi oltin harflarda, tabrik matni
CARD_TPLS = {
    "oila": "Yangi yil uyingizga xotirjamlik va baraka olib kirsin. Dasturxoningiz to'kin, yaqinlaringiz doim yoningizda bo'lsin.",
    "sevgi": "Bu yil ham sen bilan birga kutib olayotganimdan baxtliman. Har kuning kulgi bilan boshlansin, orzularing birin-ketin ushalsin.",
    "dost": "Yangi yilda omad sendan bir qadam ham uzoqlashmasin. Birga kulgan kunlarimiz yana ko'p bo'lsin!",
    "hamkasb": "Birga ishlagan bir yil uchun rahmat. Yangi yil yangi g'oyalar, katta natijalar va tinch dam olish kunlari olib kelsin.",
    "mijoz": "Bizni tanlaganingiz uchun rahmat. Yangi yilda ishlaringiz rivoj topsin, xonadoningizdan baraka arimasin.",
}
CARD_BOXES = ("konvert", "quti", "shar", "raketa")  # eski t1–t5 qutilar bazadagi tabriklarda ochilaveradi
# «Kattalashtir» tabrik: qo'l mitti xatni ushlab turadi, oluvchi ekranni kattalashtirib o'qiydi
CARD_HANDS = ("ayiq", "qorbobo", "yeti")
MAX_CARD_CALL, MAX_CARD_TINY, MAX_CARD_SIGN, MAX_CARD_BIG = 20, 60, 30, 18
CARD_BIG = "KATTALASHTIR!"
# narxi admin paneldagi «Narxlar»da (svc.prices[CARD_ITEM]); har kimning 1-qutisi bepul,
# keyingi har biri — istalgan sovg'a («Kattalashtir» ham), ovozli tabrik va surat shu narxda
CARD_ITEM = "tq:card"
PREMIUM_TITLES[CARD_ITEM] = "Tabrik qutisi"
MAX_CARD_TEXT = 400
