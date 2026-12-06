"""Sof qoidalar: sharlar katalogi, matnni tekshirish, topishmoq javobini solishtirish."""
from __future__ import annotations

import re
import unicodedata

FREE_KINDS = ("red", "gold", "blue")
PREMIUM_KINDS = ("naqsh", "kristall", "musiqa", "surat", "yurak", "salyut", "yulduz")
PREMIUM_TITLES = {
    "naqsh": "Naqshli shar", "kristall": "Kristall shar", "musiqa": "Musiqali shar",
    "surat": "Suratli shar", "yurak": "Yurakli shar", "salyut": "Salyut shari", "yulduz": "Oltin yulduz",
}
# Har bir premium sharning haqiqiy imkoniyatlari:
#   long — uzun tilak (MAX_LONG), shine — archada yaltiraydi, audio — qo'shiq/ovozli tabrik,
#   photo — ichida surat, hearts — ochilganda yuraklar yog'iladi, fireworks — ochilganda salyut, top — archa tepasida, birinchi ochiladi
PERKS = {
    "naqsh": ("long",),
    "kristall": ("long", "shine"),
    "musiqa": ("audio",),
    "surat": ("photo",),
    "yurak": ("long", "hearts"),
    "salyut": ("fireworks",),
    "yulduz": ("long", "shine", "audio", "photo", "fireworks", "top"),
}
PERK_LABELS = {
    "naqsh": "Uzun tilak (600 belgi) va o'zbekona naqsh",
    "kristall": "Archada yaltirab turadi, uzun tilak",
    "musiqa": "Qo'shiq yoki ovozli tabrik — ochilganda yangraydi",
    "surat": "Shar ichida suratingiz turadi",
    "yurak": "Sevgan insoningizga: ochilganda ekranga yuraklar yog'iladi, uzun tilak",
    "salyut": "Ochilganda ekranda salyut otiladi",
    "yulduz": "Hammasi birga: musiqa + surat + salyut, archa tepasida, birinchi ochiladi",
}

# Archa bezaklari: fon va archa ko'rinishi. Bepullari hammaga ochiq, premiumi bir marta sotib olinadi.
# Buyurtma turi: "bg:<id>" yoki "tree:<id>" (narxlari PREMIUM sharlar bilan bir joyda, admin o'zgartiradi).
THEMES = {
    "bg": (("xona", "Iliq xona", False), ("oq", "Oq xona", False), ("kamin", "Kaminli zal", True),
           ("kutubxona", "Kutubxona", True), ("mehmonxona", "O'zbek mehmonxonasi", True)),
    "tree": (("klassik", "Klassik archa", False), ("tuvak", "Tuvakdagi archa", False), ("nurli", "Nurli archa", True),
             ("sehrli", "Sehrli archa", True), ("atlas", "Atlas archa", True)),
}
DEFAULT_THEME = {"bg": "xona", "tree": "klassik"}
THEME_PREMIUM = tuple(f"{part}:{tid}" for part, items in THEMES.items() for tid, _, paid in items if paid)
for _part, _items in THEMES.items():
    for _tid, _title, _paid in _items:
        PREMIUM_TITLES[f"{_part}:{_tid}"] = ("Fon" if _part == "bg" else "Archa") + f": {_title}"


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


def text_limit(kind: str) -> int:
    return MAX_LONG if has_perk(kind, "long") else MAX_TEXT
