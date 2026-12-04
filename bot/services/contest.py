"""Konkurs mantiqi: taklifni tasdiqlash, random qozon, g'oliblarni aniqlash va rejalashtiruvchi."""
from __future__ import annotations

import asyncio
import html
import logging
import random
from datetime import datetime, timedelta

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from bot import texts
from bot.config import Config
from bot.db import Database
from bot import keyboards
from bot.keyboards import main_menu
from bot.services.rich import send_rich
from bot.services import subscription
from bot.services.broadcast import broadcast_text

log = logging.getLogger(__name__)

DATE_FORMAT = "%Y-%m-%d %H:%M"
_draw_lock = asyncio.Lock()


# ------------------------------------------------------------------ vaqt
def parse_date(text: str, config: Config) -> datetime | None:
    text = text.strip()
    for fmt in (DATE_FORMAT, "%d.%m.%Y %H:%M", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=config.tz)
        except ValueError:
            continue
    return None


def draw_at(db: Database, config: Config) -> datetime | None:
    raw = db.get("draw_at")
    if not raw:
        return None
    try:
        return datetime.strptime(raw, DATE_FORMAT).replace(tzinfo=config.tz)
    except ValueError:
        return None


def draw_at_text(db: Database, config: Config) -> str:
    """Keyingi o'yin sanasi."""
    dt = draw_at(db, config)
    return dt.strftime("%d.%m.%Y %H:%M") if dt else html.escape(texts.get(db, "date_not_set"))


# ------------------------------------------------------------- o'yinlar (kunlar)
def rounds_total(db: Database) -> int:
    return max(db.get_int("rounds"), 1)


def rounds_done(db: Database) -> int:
    return max(db.get_int("round_done"), 0)


def has_results(db: Database) -> bool:
    """Kamida bitta o'yin o'tkazilganmi (foydalanuvchilarga «G'oliblar» tugmasi ko'rinadi)."""
    return db.get_bool("contest_drawn") or rounds_done(db) > 0


def total_winners(db: Database) -> int:
    return max(db.get_int("winners_count"), 1) * rounds_total(db)


def schedule_text(db: Database, config: Config) -> str:
    """Foydalanuvchilar uchun: qolgan o'yinlar jadvali («03.12 – 07.12.2026, har kuni 20:00 da»)."""
    remaining = rounds_total(db) - rounds_done(db)
    first = draw_at(db, config)
    if remaining <= 1 or first is None:
        return draw_at_text(db, config)
    last = first + timedelta(days=remaining - 1)
    return html.escape(texts.render(
        db, "date_schedule",
        first=first.strftime("%d.%m.%Y"), last=last.strftime("%d.%m.%Y"), time=first.strftime("%H:%M"),
        days=remaining, per_round=max(db.get_int("winners_count"), 1),
    ), quote=False)


def user_mention(user_id: int, full_name: str | None, username: str | None = None) -> str:
    name = html.escape(full_name or str(user_id))
    suffix = f" (@{html.escape(username)})" if username else ""
    return f'<a href="tg://user?id={user_id}">{name}</a>{suffix}'


# ------------------------------------------------------------ takliflar
async def on_user_verified(bot: Bot, db: Database, user_id: int) -> None:
    """Foydalanuvchi barcha kanallarga obuna bo'lgach chaqiriladi: taklifni tasdiqlaydi."""
    referrer_id = await db.confirm_referral(user_id)
    if not referrer_id:
        return
    count = await db.ref_count(referrer_id)
    required = db.get_int("required_refs")
    contest_open = db.get_bool("contest_active") and not db.get_bool("contest_drawn")
    user = await db.get_user(user_id)
    name = html.escape(user.full_name) if user else str(user_id)

    text = texts.render(db, "ref_new", name=name, count=count, required=required)
    if contest_open and count == required:
        text += "\n\n" + texts.get(db, "ref_pool_joined")
    try:
        await send_rich(bot, referrer_id, db, "ref_new", text=text)
    except TelegramAPIError:
        pass


# -------------------------------------------------------------- g'oliblar
async def run_draw(
    bot: Bot, db: Database, config: Config, expected_round: int | None = None
) -> list[int] | None:
    """Navbatdagi o'yin g'oliblarini tasodifiy tanlaydi.

    Konkurs yakunlangan bo'lsa (yoki `expected_round` navbatdagi o'yin bo'lmasa — masalan, tugma
    ikki marta bosilganda) None qaytaradi. Oldingi o'yinlarda yutganlar qayta tanlanmaydi.
    """
    async with _draw_lock:
        if db.get_bool("contest_drawn"):
            return None
        round_no = rounds_done(db) + 1
        if expected_round is not None and expected_round != round_no:
            return None

        contest_id = db.contest_id
        required = db.get_int("required_refs")
        winners_count = max(db.get_int("winners_count"), 1)
        already = {r["user_id"] for r in await db.winners(contest_id)}
        candidates = [uid for uid in await db.pool(contest_id, required) if uid not in already]

        rng = random.SystemRandom()
        rng.shuffle(candidates)

        check_sub = db.get_bool("check_sub_on_draw")
        winners: list[int] = []
        for uid in candidates:
            if len(winners) >= winners_count:
                break
            if check_sub and await subscription.unsubscribed_channels(bot, db, uid, use_cache=False):
                log.info("Nomzod %s kanallardan chiqib ketgan — o'tkazib yuborildi", uid)
                continue
            winners.append(uid)

        await db.add_winners(contest_id, round_no, winners)
        await db.set("round_done", round_no)
        await db.set("last_pool_size", len(candidates))
        if round_no >= rounds_total(db):
            await db.set("contest_drawn", True)
            await db.set("contest_active", False)
        else:
            # Keyingi o'yin — ertasi kuni shu vaqtda
            when = draw_at(db, config)
            if when is not None:
                await db.set("draw_at", (when + timedelta(days=1)).strftime(DATE_FORMAT))

    log.info(
        "Konkurs #%s, %s-o'yin: qozonda %s, g'oliblar: %s", contest_id, round_no, len(candidates), winners
    )
    await _announce(bot, db, config, contest_id, round_no, len(candidates), winners)
    return winners


def _round_title(db: Database, round_no: int) -> str:
    return texts.render(db, "round_header", round=round_no, rounds=rounds_total(db))


async def winners_text(db: Database, contest_id: int, round_no: int | None = None) -> str:
    """G'oliblar ro'yxati. `round_no` berilsa — faqat o'sha o'yin, aks holda hammasi (kunlar bo'yicha)."""
    rows = await db.winners(contest_id, round_no)
    if not rows:
        return texts.get(db, "winners_none")
    multi = rounds_total(db) > 1 or any(r["round"] > 1 for r in rows)
    header = texts.get(db, "winners_header")
    if multi and round_no is not None:
        header += "\n" + _round_title(db, round_no)
    lines: list[str] = []
    current = None
    for r in rows:
        if multi and round_no is None and r["round"] != current:
            current = r["round"]
            lines.append(("\n" if lines else "") + _round_title(db, current))
        lines.append(
            texts.render(db, "winner_line", user=user_mention(r["user_id"], r["full_name"], r["username"]))
        )
    return header + "\n\n" + "\n".join(lines)


async def _announce(
    bot: Bot, db: Database, config: Config, contest_id: int, round_no: int, pool_size: int, winners: list[int]
) -> None:
    result_text = await results_text(db, contest_id, pool_size, round_no)

    # Foydalanuvchilarga "G'oliblar" tugmasi bor yangi menyu yuboriladi
    admins = config.admin_ids | db.db_admins
    for uid in winners:
        try:
            await send_rich(
                bot, uid, db, "winner_dm", reply_markup=main_menu(db, uid in admins),
                prize=texts.get(db, "prize_text"),
            )
        except TelegramAPIError:
            pass

    admin_text, admin_kb = await admin_winners_message(db, contest_id, pool_size, round_no)
    for admin_id in admins:
        try:
            await bot.send_message(admin_id, admin_text, reply_markup=admin_kb)
        except TelegramAPIError:
            pass

    if db.get_bool("announce_results"):
        await broadcast_text(
            bot, db, "winners_header", result_text,
            exclude=set(winners) | admins, reply_markup=main_menu(db, False),
        )


async def admin_winners_message(db: Database, contest_id: int, pool_size: int, round_no: int | None = None):
    """Adminlar uchun: g'oliblarga yozish uchun havola, username va ID bilan.

    `round_no` berilsa — faqat o'sha o'yin g'oliblari, aks holda barcha o'yinlarniki.
    """
    rows = await db.winners(contest_id, round_no)
    multi = rounds_total(db) > 1 or any(r["round"] > 1 for r in rows)
    title = "🔔 <b>G'oliblar aniqlandi</b>"
    if multi and round_no is not None:
        title += f" — <b>{round_no}-o'yin</b> ({round_no}/{rounds_total(db)})"
    if not rows:
        return title.replace("aniqlandi", "aniqlanmadi") + "\n\nQozon bo'sh edi (yoki hamma allaqachon yutgan).", None
    lines = []
    buttons = []
    for i, r in enumerate(rows, start=1):
        name = html.escape(r["full_name"] or str(r["user_id"]))
        username = r["username"]
        prefix = f"[{r['round']}-kun] " if multi and round_no is None else ""
        line = f'{i}. {prefix}<a href="tg://user?id={r["user_id"]}">{name}</a>'
        if username:
            line += f" — @{html.escape(username)}"
            buttons.append([InlineKeyboardButton(text=f"✍️ {r['full_name'] or username}"[:60], url=f"https://t.me/{username}")])
        else:
            line += " — <i>username yo'q</i>"
        line += f"\n    ID: <code>{r['user_id']}</code>"
        lines.append(line)
    text = title + "\n\n" + "\n".join(lines)
    if round_no is not None:
        text += f"\n\n🎲 Qozonda: <b>{pool_size}</b> kishi"
        if multi:
            left = rounds_total(db) - round_no
            text += f"\n🔁 Qolgan o'yinlar: <b>{left}</b>" if left > 0 else "\n🏁 Bu oxirgi o'yin edi — konkurs yakunlandi."
    text += (
        "\n\nℹ️ Ism ustiga bosib profilni ochishingiz va yozishingiz mumkin. "
        "Username bor g'oliblarga quyidagi tugma orqali to'g'ridan-to'g'ri yozasiz."
    )
    if keyboards.WEBAPP_URL:
        # Kanalga e'lon qilish va boshqa amallar — admin panelda (Mini App)
        url = keyboards.WEBAPP_URL.split("#")[0] + "#contest"
        buttons.append([InlineKeyboardButton(text="⚙️ Admin panelda ochish", web_app=WebAppInfo(url=url))])
    return text, InlineKeyboardMarkup(inline_keyboard=buttons)


async def results_text(
    db: Database, contest_id: int, pool_size: int | None = None, round_no: int | None = None
) -> str:
    """G'oliblar ro'yxati + qozondagilar soni (foydalanuvchilar va kanal uchun)."""
    if pool_size is None:
        pool_size = db.get_int("last_pool_size")
    return (
        await winners_text(db, contest_id, round_no) + "\n\n" + texts.render(db, "results_footer", pool=pool_size)
    )


async def scheduler_loop(bot: Bot, db: Database, config: Config, interval: int = 20) -> None:
    """Belgilangan sanada g'oliblarni avtomatik aniqlaydi."""
    while True:
        try:
            when = draw_at(db, config)
            if (
                when
                and db.get_bool("contest_active")
                and not db.get_bool("contest_drawn")
                and datetime.now(config.tz) >= when
            ):
                await run_draw(bot, db, config)
        except Exception:  # noqa: BLE001 — rejalashtiruvchi to'xtab qolmasligi kerak
            log.exception("Rejalashtiruvchida xato")
        await asyncio.sleep(interval)
