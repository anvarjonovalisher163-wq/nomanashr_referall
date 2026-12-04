"""Foydalanuvchiga boradigan barcha matnlar va tugmalar.

Har bir matnni admin panel (📝 Matnlar) orqali o'zgartirish mumkin. O'zgartirilgan qiymat
`settings` jadvalida shu kalit bilan saqlanadi, aks holda standart qiymat ishlatiladi.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass

from bot.db import Database

# Matn turlari:
#   html   — oddiy xabar (qalin, kursiv, havola saqlanadi)
#   plain  — formatlashsiz matn (masalan, ulashish matni)
#   button — tugma yozuvi (64 belgigacha)
#   alert  — tugma bosilganda chiqadigan oyna (200 belgigacha)
LIMITS = {"html": 3500, "plain": 1000, "button": 64, "alert": 200}


@dataclass(frozen=True)
class TextDef:
    key: str
    title: str
    default: str
    kind: str = "html"
    placeholders: tuple[str, ...] = ()
    rich: bool = False  # alohida xabar sifatida yuboriladi — media va tugma biriktirish mumkin


_DEFS: list[TextDef] = [
    # ------------------------------------------------------------ menyu tugmalari
    TextDef("btn_play_menu", "Tugma: o'ynash (pastki menyu)", "🧩 Aql chempionati", "button"),
    TextDef("btn_ref", "Tugma: do'st taklif qilish", "🔗 Do'st taklif qilish", "button"),
    TextDef("btn_about", "Tugma: qoidalar", "ℹ️ Qoidalar", "button"),
    TextDef("btn_channel", "Tugma: kanalga obuna", "➕ {title}", "button", ("title",)),
    TextDef("btn_check_sub", "Tugma: obunani tekshirish", "✅ Tekshirish", "button"),
    TextDef("btn_share", "Tugma: do'stlarga ulashish", "📤 Do'stlarga ulashish", "button"),
    TextDef("btn_play", "Tugma: Mini App (o'ynash)", "🧩 O'ynash", "button"),
    # ---------------------------------------------------------------- asosiy xabarlar
    TextDef(
        "welcome_text",
        "Start xabari",
        "👋 Assalomu alaykum, {name}!\n\n"
        "Bu — <b>Aql chempionati</b>: «Tanasiz aql» kitobi bo'yicha 10 kunlik jumboq turniri. "
        "Har kuni 13:00 va 20:00 da yangi ish, eng aqlli 22 kishiga — kitob. 📚",
        placeholders=("name",), rich=True),
    TextDef(
        "play_text",
        "Aql chempionati taklifi (Mini App tugmasi bilan)",
        "🧩 <b>Aql chempionati</b> — 10 kun, har kuni jumboq.\n"
        "Javoblar faqat bot orqali qabul qilinadi. Eng aqlli 22 kishiga kitob!",
        rich=True),
    TextDef("game_soon", "Mini App hali ulanmaganda", "⏳ O'yin tez orada ochiladi. Kanalni kuzatib boring!", rich=True),
    TextDef(
        "contact_saved",
        "Telefon raqami saqlanganda",
        "✅ Raqamingiz saqlandi. Mini App'ga qayting — o'yin boshlandi!",
        rich=True),
    TextDef(
        "game_reminder",
        "Kechki eslatma (asosiy jumboq yechilmagan bo'lsa)",
        "⏰ {name}, bugungi asosiy jumboq hali sizni kutyapti! Yechish uchun vaqt oz qoldi.",
        placeholders=("name",), rich=True),
    TextDef("menu_hint", "Noma'lum xabarga javob", "👇 Quyidagi menyudan foydalaning.", rich=True),
    TextDef("bot_disabled", "Bot o'chirilganda", "🛠 Bot vaqtincha texnik ishlar sababli to'xtatilgan. Keyinroq urinib ko'ring.", rich=True),
    # ------------------------------------------------------------------- obuna
    TextDef(
        "sub_prompt",
        "Obuna bo'lish talabi",
        "❗️ Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling, so'ng «✅ Tekshirish» tugmasini bosing:", rich=True),
    TextDef("sub_alert_required", "Oyna: avval obuna bo'ling", "Avval kanallarga obuna bo'ling!", "alert"),
    TextDef("sub_alert_not_subscribed", "Oyna: obuna to'liq emas", "❌ Siz hali barcha kanallarga obuna bo'lmadingiz!", "alert"),
    TextDef("sub_alert_confirmed", "Oyna: obuna tasdiqlandi", "✅ Rahmat! Obuna tasdiqlandi.", "alert"),
    # ---------------------------------------------------------------- takliflar
    TextDef(
        "ref_link_text",
        "Taklif havolasi xabari",
        "🔗 <b>Sizning shaxsiy havolangiz:</b>\n<code>{link}</code>\n\n"
        "Har bir do'stingiz shu havola orqali kirsa — sizga <b>1 ishora</b> 💡\n"
        "Ishora bilan topilgan javob 2 ball kam yoziladi.\n\n{rule}",
        placeholders=("link", "rule"), rich=True),
    TextDef("share_text", "Ulashish matni", "Isomdek fikrlay olasizmi? «Tanasiz aql» jumboq turniri — qo'shiling! 🧩", "plain"),
    TextDef(
        "ref_new",
        "Yangi do'st qo'shilganda",
        "🎉 Havolangiz orqali <b>{name}</b> qo'shildi — sizga <b>+1 ishora</b> 💡\n👥 Jami do'stlar: <b>{count}</b>",
        placeholders=("name", "count"), rich=True),
    TextDef(
        "about_text",
        "Qoidalar",
        "ℹ️ <b>Aql chempionati qoidalari</b>\n\n"
        "🧩 13:00 — tezkor jumboq, <b>5 ball</b> (15:30 gacha)\n"
        "🗂 20:00 — asosiy jumboq, <b>10 ball</b> (ertasi 10:00 gacha)\n"
        "⚡️ Birinchi 22 ta to'g'ri javob — <b>+3 ball</b>\n"
        "💡 Har bir taklif qilingan do'st — 1 ishora (topilsa −2 ball)\n"
        "☝️ Har jumboqqa bitta urinish, javob faqat bot orqali\n"
        "⏱ Ball teng bo'lsa — tezroq javob bergan yuqorida\n"
        "🏁 10-kuni 2 ta super jumboq (20 balldan), yarim tunda yakun\n\n"
        "📚 Top 22 — «Tanasiz aql» kitobi, kuryer orqali.",
        rich=True),
    TextDef(
        "rule_no_sub",
        "Shart: faqat havola orqali kirish",
        "❗️ Do'stingiz botga havolangiz orqali birinchi marta kirgan bo'lishi kerak.",
    ),
    TextDef(
        "rule_with_sub",
        "Shart: kirish + kanallarga obuna",
        "❗️ Do'stingiz botga havolangiz orqali birinchi marta kirgan va barcha majburiy kanallarga "
        "obuna bo'lgan bo'lishi kerak.",
    ),
]

TEXTS: dict[str, TextDef] = {d.key: d for d in _DEFS}
ORDER: list[str] = [d.key for d in _DEFS]
MENU_BUTTONS = ("btn_play_menu", "btn_ref", "btn_about")


def get(db: Database, key: str) -> str:
    value = db.get(key)
    return value if value else TEXTS[key].default


def render(db: Database, key: str, **values: object) -> str:
    """Matnni oladi va {placeholder} larni almashtiradi.

    Foydalanuvchi kiritgan qiymatlar (ism va h.k.) chaqiruvchi tomonidan html.escape qilinishi kerak.
    """
    text = get(db, key)
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def is_custom(db: Database, key: str) -> bool:
    value = db.get(key)
    return (bool(value) and value != TEXTS[key].default) or bool(
        db.get(f"{key}__media") or db.get(f"{key}__buttons")
    )


def strip_html(text: str) -> str:
    """HTML teglarni olib tashlaydi (alert oynalari uchun)."""
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def ref_rule(db: Database) -> str:
    """Taklif qachon sanalishi haqidagi shart (sozlamaga qarab)."""
    return get(db, "rule_with_sub" if db.get_bool("ref_requires_sub") else "rule_no_sub")
