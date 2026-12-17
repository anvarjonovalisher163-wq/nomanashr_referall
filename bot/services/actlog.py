"""Foydalanuvchilar harakatlari — log kanalga (faqat log kanal ulangan bo'lsa).

Har bir harakat navbatga tushadi; har 4 soniyada bitta xabar bo'lib yuboriladi
(Telegram bitta chatga daqiqasiga ~20 xabardan ko'p yuborishga ruxsat bermaydi).
"""
from __future__ import annotations

import asyncio
import html
import logging
from datetime import datetime

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter

from bot.config import Config
from bot.db import Database

log = logging.getLogger(__name__)

INTERVAL = 4
MAX_CHARS = 3800
MAX_QUEUE = 3000

_queue: list[str] = []
_dropped = 0
_tz = None


def who(user_id: int, name: str | None, username: str | None) -> str:
    text = f'<a href="tg://user?id={user_id}">{html.escape((name or str(user_id))[:40])}</a>'
    if username:
        text += f" @{html.escape(username)}"
    return text


def act(db: Database, user, line: str) -> None:
    """user — aiogram User (yoki .id/.full_name/.username bor obyekt). line — HTML."""
    global _dropped
    if not db.get_bool("log_actions") or not (db.get("log_chat_id") or "").lstrip("-").isdigit():
        return
    t = datetime.now(_tz) if _tz else datetime.now()
    _queue.append(f"<code>{t:%H:%M:%S}</code> {who(user.id, getattr(user, 'full_name', None), getattr(user, 'username', None))} — {line}")
    if len(_queue) > MAX_QUEUE:
        _dropped += len(_queue) - MAX_QUEUE
        del _queue[: len(_queue) - MAX_QUEUE]


def short(text: str | None, n: int = 60) -> str:
    text = (text or "").replace("\n", " ").strip()
    return html.escape(text[:n] + ("…" if len(text) > n else ""))


async def actlog_loop(bot: Bot, db: Database, config: Config) -> None:
    global _tz, _dropped
    _tz = config.tz
    while True:
        await asyncio.sleep(INTERVAL)
        if not _queue:
            continue
        raw = db.get("log_chat_id") or ""
        if not raw.lstrip("-").isdigit():
            _queue.clear()
            continue
        lines, size = [], 0
        while _queue and size + len(_queue[0]) + 1 < MAX_CHARS:
            size += len(_queue[0]) + 1
            lines.append(_queue.pop(0))
        if not lines:   # bitta qator juda uzun
            lines.append(_queue.pop(0)[:MAX_CHARS])
        head = f"📋 <b>Harakatlar: {len(lines)}</b>"
        if _dropped:
            head += f" (⚠️ {_dropped} tasi ko'pligidan tushib qoldi)"
            _dropped = 0
        try:
            await bot.send_message(int(raw), head + "\n" + "\n".join(lines), disable_web_page_preview=True)
        except TelegramRetryAfter as exc:
            _queue[:0] = lines
            await asyncio.sleep(exc.retry_after)
        except TelegramAPIError as exc:
            log.warning("Harakatlar logi yuborilmadi: %s", exc)
