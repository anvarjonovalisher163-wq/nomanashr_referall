"""Sof qoidalar: sharlar katalogi, matnni tekshirish, topishmoq javobini solishtirish."""
from __future__ import annotations

import re
import unicodedata

FREE_KINDS = ("red", "gold", "blue", "pink", "green", "purple", "silver")
PREMIUM_KINDS = ("naqsh", "kristall", "yulduz")
PREMIUM_TITLES = {"naqsh": "Naqshli shar", "kristall": "Kristall shar", "yulduz": "Oltin yulduz"}

ADVICE_KINDS = {
    "kino": "🎬 Kino",
    "joy": "✈️ Borish kerak bo'lgan joy",
    "qoshiq": "🎵 Qo'shiq",
    "odat": "🌱 Yangi odat",
    "kitob": "📖 Kitob",
    "maslahat": "💬 Maslahat",
}

MAX_TEXT = 300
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
