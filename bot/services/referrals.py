"""Taklif (referal) tasdiqlash: do'st kanallarga obuna bo'lgach taklif qiluvchiga 1 ishora."""
from __future__ import annotations

import html

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from bot.db import Database
from bot.services.rich import send_rich


async def on_user_verified(bot: Bot, db: Database, user_id: int) -> None:
    """Foydalanuvchi barcha kanallarga obuna bo'lgach chaqiriladi: taklifni tasdiqlaydi."""
    referrer_id = await db.confirm_referral(user_id)
    if not referrer_id:
        return
    count = await db.ref_count(referrer_id)
    user = await db.get_user(user_id)
    name = html.escape(user.full_name) if user else str(user_id)
    try:
        await send_rich(bot, referrer_id, db, "ref_new", name=name, count=count)
    except TelegramAPIError:
        pass
