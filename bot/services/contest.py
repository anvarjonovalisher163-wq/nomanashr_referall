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
        # Jonli o'yinda shu kunning bir qismi qo'lda tanlangan bo'lishi mumkin — qolganini to'ldiramiz
        partial = await db.winners(contest_id, round_no)
        need = max(db.get_int("winners_count"), 1) - len(partial)
        winners, skipped, pool_size = await _pick(bot, db, contest_id, need)
        for uid in skipped:
            log.info("Nomzod %s kanallardan chiqib ketgan — o'tkazib yuborildi", uid)

        await db.add_winners(contest_id, round_no, winners)
        pool_size += len(partial)
        winners = [r["user_id"] for r in partial] + winners
        await _close_round(db, config, round_no, pool_size)

    log.info(
        "Konkurs #%s, %s-o'yin: qozonda %s, g'oliblar: %s", contest_id, round_no, pool_size, winners
    )
    await _announce(bot, db, config, contest_id, round_no, pool_size, winners)
    return winners


async def _close_round(db: Database, config: Config, round_no: int, pool_size: int) -> None:
    """O'yin (kun) yopiladi: hisob oshadi, keyingi sana ertaga, oxirgisi bo'lsa konkurs yakunlanadi."""
    await db.set("round_done", round_no)
    await db.set("last_pool_size", pool_size)
    if round_no >= rounds_total(db):
        await db.set("contest_drawn", True)
        await db.set("contest_active", False)
    else:
        when = draw_at(db, config)
        if when is not None:
            # Keyingi o'yin — o'tkazilgan kundan keyingi kun shu vaqtda (jonli o'yin kechiksa ham)
            nxt = when + timedelta(days=1)
            while nxt <= datetime.now(config.tz):
                nxt += timedelta(days=1)
            await db.set("draw_at", nxt.strftime(DATE_FORMAT))


async def _pick(
    bot: Bot, db: Database, contest_id: int, need: int | None = None
) -> tuple[list[int], list[int], int]:
    """Navbatdagi o'yin nomzodlarini tasodifiy tanlaydi (bazaga yozmaydi).
    -> (g'oliblar, kanaldan chiqib ketgani uchun o'tkazib yuborilganlar, qozondagi yutmaganlar soni)"""
    required = db.get_int("required_refs")
    winners_count = max(db.get_int("winners_count"), 1) if need is None else max(need, 0)
    already = {r["user_id"] for r in await db.winners(contest_id)}
    candidates = [uid for uid in await db.pool(contest_id, required) if uid not in already]
    random.SystemRandom().shuffle(candidates)
    check_sub = db.get_bool("check_sub_on_draw")
    winners: list[int] = []
    skipped: list[int] = []
    for uid in candidates:
        if len(winners) >= winners_count:
            break
        if check_sub and await subscription.unsubscribed_channels(bot, db, uid, use_cache=False):
            skipped.append(uid)
            continue
        winners.append(uid)
    return winners, skipped, len(candidates)


async def test_draw(bot: Bot, db: Database, config: Config, admin_id: int) -> dict:
    """SINOV: g'oliblarni xuddi haqiqiy o'yindagidek tanlaydi, lekin hech narsani saqlamaydi va hech kimga
    yubormaydi. Haqiqiy o'yinda ketadigan 3 xabar faqat shu adminga keladi."""
    contest_id = db.contest_id
    round_no = rounds_done(db) + 1
    winners, skipped, pool_size = await _pick(bot, db, contest_id)
    users = [await db.get_user(uid) for uid in winners]
    multi = rounds_total(db) > 1
    head = (f"🧪 <b>SINOV O'YINI</b>" + (f" — {round_no}-o'yin" if multi else "") + "\n\n"
            "Hech narsa saqlanmadi, g'oliblarga va foydalanuvchilarga hech narsa yuborilmadi. "
            "Haqiqiy o'yinda ketadigan xabarlar quyida — faqat sizga.\n\n"
            f"🎲 Qozonda (hali yutmaganlar): <b>{pool_size}</b> kishi")
    if skipped:
        head += f"\n🚪 Kanaldan chiqib ketgani uchun o'tkazib yuborildi: <b>{len(skipped)}</b> kishi"
    await bot.send_message(admin_id, head)
    if not winners:
        await bot.send_message(admin_id, "😔 Qozon bo'sh — haqiqiy o'yinda ham g'olib aniqlanmas edi.")
        return {"pool": pool_size, "winners": 0, "skipped": len(skipped)}

    await bot.send_message(admin_id, "1️⃣ <b>G'olibga boradigan xabar</b> (har bir g'olibga):")
    await send_rich(bot, admin_id, db, "winner_dm", prize=texts.get(db, "prize_text"))

    header = texts.get(db, "winners_header")
    if multi:
        header += "\n" + _round_title(db, round_no)
    lines = [texts.render(db, "winner_line", user=user_mention(u.user_id, u.full_name, u.username))
             for u in users if u]
    result = header + "\n\n" + "\n".join(lines) + "\n\n" + texts.render(db, "results_footer", pool=pool_size)
    on = db.get_bool("announce_results")
    await bot.send_message(admin_id, "2️⃣ <b>Hammaga e'lon</b>" + ("" if on else " — <i>sozlamada o'chirilgan, haqiqiy o'yinda ketmaydi</i>") + ":")
    await send_rich(bot, admin_id, db, "winners_header", text=result)

    admin_lines = []
    for i, u in enumerate(users, start=1):
        if not u:
            continue
        line = f'{i}. <a href="tg://user?id={u.user_id}">{html.escape(u.full_name or str(u.user_id))}</a>'
        line += f" — @{html.escape(u.username)}" if u.username else " — <i>username yo'q</i>"
        admin_lines.append(line + f"\n    ID: <code>{u.user_id}</code>")
    await bot.send_message(admin_id, "3️⃣ <b>Adminlarga</b>:\n\n🔔 <b>G'oliblar aniqlandi</b>\n\n" + "\n".join(admin_lines)
                           + f"\n\n🎲 Qozonda: <b>{pool_size}</b> kishi")
    log.info("Sinov o'yini (admin %s): qozonda %s, tanlandi %s", admin_id, pool_size, winners)
    return {"pool": pool_size, "winners": len(winners), "skipped": len(skipped)}


# ------------------------------------------------------------- jonli o'yin
# Admin panelda har bosishda bitta g'olib tanlanadi; kunning oxirgi g'olibidan keyin e'lon ketadi.
_live_skipped: dict[tuple[int, int], set[int]] = {}


def live_mode(db: Database) -> bool:
    return db.get_bool("live_draw")


async def live_state(db: Database) -> dict:
    """Jonli o'yin ekrani uchun: joriy kun, tanlanganlar va baraban uchun ismlar."""
    contest_id = db.contest_id
    round_no = rounds_done(db) + 1
    all_rows = await db.winners(contest_id)
    won = {r["user_id"] for r in all_rows}
    skipped = _live_skipped.get((contest_id, round_no), set())
    left = [r for r in await db.pool_details(contest_id, db.get_int("required_refs"))
            if r["user_id"] not in won and r["user_id"] not in skipped]
    sample = random.sample(left, min(len(left), 80))
    return {
        "round": round_no, "rounds": rounds_total(db), "per_round": max(db.get_int("winners_count"), 1),
        "drawn": db.get_bool("contest_drawn"), "total_picked": len(all_rows),
        "days": [len([r for r in all_rows if r["round"] == n]) for n in range(1, rounds_total(db) + 1)],
        "picked": [_person(r, None) for r in all_rows if r["round"] == round_no],
        "pool_left": len(left), "names": [(r["full_name"] or "")[:40] or str(r["user_id"]) for r in sample],
    }


def _person(row, refs: int | None) -> dict:
    return {"id": row["user_id"], "name": row["full_name"] or str(row["user_id"]),
            "username": row["username"], "refs": refs}


async def live_pick(bot: Bot, db: Database, config: Config, round_no: int, index: int) -> dict:
    """Bitta g'olib tanlaydi va saqlaydi. `round_no`/`index` — ikki marta bosilishdan himoya.

    -> {"status": "ok"|"skipped"|"empty"|"stale", "user": {...}, "finished": bool, "pool": int}
    Kanaldan chiqib ketgan nomzod saqlanmaydi ("skipped") — admin barabanni qayta aylantiradi."""
    async with _draw_lock:
        if db.get_bool("contest_drawn") or round_no != rounds_done(db) + 1:
            return {"status": "stale"}
        contest_id = db.contest_id
        per_round = max(db.get_int("winners_count"), 1)
        current = await db.winners(contest_id, round_no)
        if index != len(current) + 1 or len(current) >= per_round:
            return {"status": "stale"}
        won = {r["user_id"] for r in await db.winners(contest_id)}
        skipped = _live_skipped.setdefault((contest_id, round_no), set())
        candidates = [u for u in await db.pool(contest_id, db.get_int("required_refs"))
                      if u not in won and u not in skipped]
        if not candidates:
            return {"status": "empty"}
        uid = random.SystemRandom().choice(candidates)
        user = await db.get_user(uid)
        row = {"user_id": uid, "full_name": user.full_name if user else None, "username": user.username if user else None}
        person = _person(row, await db.ref_count(uid, contest_id))
        if db.get_bool("check_sub_on_draw") and await subscription.unsubscribed_channels(bot, db, uid, use_cache=False):
            skipped.add(uid)
            log.info("Jonli o'yin: nomzod %s kanaldan chiqib ketgan — qayta aylantiriladi", uid)
            return {"status": "skipped", "user": person, "pool": len(candidates) - 1}
        await db.add_winners(contest_id, round_no, [uid])
        finished = len(current) + 1 >= per_round
        pool_size = len(candidates) + len(current)  # kun boshidagi qozon
        if finished:
            await _close_round(db, config, round_no, pool_size)
            _live_skipped.pop((contest_id, round_no), None)
    log.info("Jonli o'yin #%s, %s-kun, %s-g'olib: %s", contest_id, round_no, index, uid)
    return {"status": "ok", "user": person, "finished": finished, "pool": pool_size, "round": round_no}


async def announce_round(bot: Bot, db: Database, config: Config, round_no: int, pool_size: int) -> None:
    """Jonli o'yin kuni yopilgach: g'oliblarga tabrik, adminlarga ro'yxat, hammaga e'lon."""
    contest_id = db.contest_id
    winners = [r["user_id"] for r in await db.winners(contest_id, round_no)]
    await _announce(bot, db, config, contest_id, round_no, pool_size, winners)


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
                and not live_mode(db)  # jonli o'yinda g'oliblar admin panelda qo'lda tanlanadi
                and datetime.now(config.tz) >= when
            ):
                await run_draw(bot, db, config)
        except Exception:  # noqa: BLE001 — rejalashtiruvchi to'xtab qolmasligi kerak
            log.exception("Rejalashtiruvchida xato")
        await asyncio.sleep(interval)
