"""Barcha foydalanuvchilarga e'lon yuborish (Telegram limitlariga rioya qilgan holda)."""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter, TelegramAPIError

from bot.db import Database
from bot.services.buttons import ButtonSpec, build_markup, needs_personal_markup
from bot.services.rich import send_rich

log = logging.getLogger(__name__)

SEND_DELAY = 1 / 25  # ~25 xabar/soniya
RATE = 29      # Telegram: bir botdan ~30 xabar/soniya — undan oshsa Telegram botni kutishga majburlaydi
WORKERS = 20   # bir vaqtda kutilayotgan so'rovlar (javobni kutib turib bo'sh turmaslik uchun)


class Pacer:
    """Yuborishlarni soniyasiga RATE tadan oshirmaydi; Telegram «kut» desa hammasi birga kutadi."""

    def __init__(self, rate: int = RATE) -> None:
        self.gap = 1 / rate
        self.next = 0.0
        self.until = 0.0
        self.lock = asyncio.Lock()

    async def wait(self) -> None:
        loop = asyncio.get_running_loop()
        async with self.lock:
            now = loop.time()
            at = max(now, self.next, self.until)
            self.next = at + self.gap
        if at > now:
            await asyncio.sleep(at - now)

    def pause(self, seconds: float) -> None:
        self.until = max(self.until, asyncio.get_running_loop().time() + seconds)


async def run_parallel(ids, handle, stop=None, workers: int = WORKERS) -> None:
    """`handle(uid)` ni bir nechta ishchi bilan parallel chaqiradi; `stop()` True bo'lsa yangisini olmaydi."""
    it = iter(ids)

    async def worker():
        for uid in it:   # bitta iterator — har bir uid faqat bir marta olinadi
            if stop and stop():
                return
            try:
                await handle(uid)
            except Exception:  # noqa: BLE001
                log.exception("E'lon: %s ga yuborishda kutilmagan xato", uid)

    await asyncio.gather(*(worker() for _ in range(max(1, workers))))


@dataclass
class BroadcastResult:
    total: int = 0
    sent: int = 0
    failed: int = 0
    blocked: int = 0
    skipped: int = 0


async def _send_one(bot: Bot, send, user_id: int, db: Database, result: BroadcastResult,
                    pacer: Pacer | None = None) -> str:
    """Natija: "sent" / "blocked" / "failed"."""
    for _ in range(4):
        if pacer:
            await pacer.wait()
        try:
            await send(user_id)
            result.sent += 1
            return "sent"
        except TelegramRetryAfter as exc:
            if pacer:
                pacer.pause(exc.retry_after + 1)
            else:
                await asyncio.sleep(exc.retry_after + 1)
        except TelegramForbiddenError:
            await db.set_blocked(user_id)
            result.blocked += 1
            return "blocked"
        except TelegramAPIError as exc:
            log.info("Xabar yuborilmadi %s: %s", user_id, exc)
            result.failed += 1
            return "failed"
    result.failed += 1
    return "failed"


async def broadcast_copy(
    bot: Bot,
    db: Database,
    from_chat_id: int,
    message_id: int,
    buttons: list[list[ButtonSpec]] | None,
    bot_username: str,
    progress=None,
    user_ids: list[int] | None = None,
    should_send=None,
) -> BroadcastResult:
    """Admin yuborgan xabarni (har qanday turdagi) foydalanuvchilarga nusxalaydi.

    `user_ids` berilmasa — hammaga. `should_send(uid)` False qaytarsa, o'sha foydalanuvchi o'tkazib yuboriladi.
    """
    if user_ids is None:
        user_ids = await db.all_user_ids()
    result = BroadcastResult(total=len(user_ids))
    personal = needs_personal_markup(buttons or [])
    common_markup = None if personal else build_markup(buttons, bot_username)

    async def send(uid: int):
        markup = build_markup(buttons, bot_username, uid) if personal else common_markup
        await bot.copy_message(uid, from_chat_id, message_id, reply_markup=markup)

    pacer, done = Pacer(), [0]

    async def handle(uid: int):
        if should_send is not None and not await should_send(uid):
            result.skipped += 1
        else:
            await _send_one(bot, send, uid, db, result, pacer)
        done[0] += 1
        if progress and done[0] % 200 == 0:
            await progress(result, done[0])

    await run_parallel(user_ids, handle)
    return result


async def broadcast_text(
    bot: Bot, db: Database, key: str, text: str, exclude: set[int] | None = None, reply_markup=None
) -> BroadcastResult:
    """`key` matnining media va tugmalari bilan birga tayyor `text` ni hammaga yuboradi."""
    user_ids = [u for u in await db.all_user_ids() if u not in (exclude or set())]
    result = BroadcastResult(total=len(user_ids))

    async def send(uid: int):
        await send_rich(bot, uid, db, key, text=text, reply_markup=reply_markup)

    pacer = Pacer()
    await run_parallel(user_ids, lambda uid: _send_one(bot, send, uid, db, result, pacer))
    return result
