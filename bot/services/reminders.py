"""Kechki eslatma: turnir kunlari belgilangan soatda (standart 22:00) bugungi asosiy jumboqni
hali yechmagan o'yinchilarga bot orqali bir marta eslatadi."""
from __future__ import annotations

import asyncio
import html
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter

from bot.config import Config
from bot.db import Database
from bot.keyboards import play_kb
from bot.services.game import Game, _hm
from bot.services.rich import send_rich

log = logging.getLogger(__name__)

CHECK_EVERY = 60  # soniya
SEND_DELAY = 0.05  # Telegram cheklovi: soniyasiga ~20 xabar


async def _targets(db: Database, puzzle_ids: list[int]) -> list[tuple[int, str]]:
    marks = ",".join("?" * len(puzzle_ids))
    async with db.conn.execute(
        "SELECT user_id, COALESCE(game_name, full_name) FROM users WHERE game_joined_at IS NOT NULL AND is_blocked = 0 "
        f"AND user_id NOT IN (SELECT user_id FROM answers WHERE puzzle_id IN ({marks}))",
        puzzle_ids,
    ) as cur:
        return [(row[0], row[1]) async for row in cur]


async def remind_once(bot: Bot, db: Database, config: Config) -> int:
    """Vaqti kelgan bo'lsa eslatmani yuboradi. Yuborilganlar sonini qaytaradi."""
    game = Game(db, config.tz)
    now = game.now()
    if game.status(now) != "running" or not db.get("game_reminder"):
        return 0
    try:
        at = _hm(db.get("game_reminder"))
    except ValueError:
        return 0
    today = now.date().isoformat()
    if now.time() < at or db.get("game_reminded") == today:
        return 0
    await db.set("game_reminded", today)  # ikki marta yuborilmasin
    day = game.day_number(now)
    open_main = [p.id for p in await game.puzzles()
                 if p.day == day and p.slot in ("main", "super") and game.puzzle_state(p, now) == "open"]
    if not open_main:
        return 0
    sent = 0
    for user_id, name in await _targets(db, open_main):
        try:
            await send_rich(bot, user_id, db, "game_reminder", reply_markup=play_kb(db), name=html.escape(name or ""))
            sent += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
        except TelegramForbiddenError:
            await db.set_blocked(user_id)
        except TelegramAPIError as exc:
            log.warning("Eslatma yuborilmadi (%s): %s", user_id, exc)
        await asyncio.sleep(SEND_DELAY)
    log.info("Kechki eslatma: %s kishiga yuborildi", sent)
    return sent


async def reminder_loop(bot: Bot, db: Database, config: Config) -> None:
    while True:
        try:
            await remind_once(bot, db, config)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 — sikl to'xtab qolmasin
            log.exception("Eslatma siklida xatolik")
        await asyncio.sleep(CHECK_EVERY)
