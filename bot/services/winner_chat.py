"""G'oliblar bilan yozishma: admin (panel yoki bot) <-> g'olib (bot yoki Mini App)."""
from __future__ import annotations

import html
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.db import Database
from bot.services.game import Game

log = logging.getLogger(__name__)

MAX_LEN = 2000


def reply_kb() -> InlineKeyboardMarkup:
    """G'olibga: adminga javob yozish tugmasi."""
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✍️ Javob yozish", callback_data="wmsg")]])


def admin_kb(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="↩️ Javob yozish", callback_data=f"wrep:{user_id}")]])


async def winner_row(game: Game, user_id: int) -> dict | None:
    """Turnir tugagan bo'lsa va odam kitob yutgan bo'lsa — uning reyting qatori."""
    if game.status() != "finished":
        return None
    for row in await game.standings():
        if row["user_id"] == user_id:
            return row if row["prize"] and (row["points"] or 0) > 0 else None
    return None


async def can_write(game: Game, db: Database, user_id: int) -> bool:
    """G'olib yoki admin o'zi yozgan odam adminga yoza oladi."""
    return bool(await winner_row(game, user_id)) or await db.wm_has_admin_msg(user_id)


async def from_winner(bot: Bot, db: Database, game: Game, user_id: int, text: str, src: Message | None = None) -> None:
    """G'olib xabari: bazaga yoziladi va hamma adminlarga yuboriladi."""
    text = text.strip()[:MAX_LEN]
    await db.wm_add(user_id, False, text)
    pl = await game.player(user_id)
    row = await winner_row(game, user_id)
    who = html.escape((pl["game_name"] or pl["full_name"]) if pl else str(user_id))
    head = (f"💬 <b>G'olibdan xabar</b>" + (f" · {row['place']}-o'rin" if row else "") + "\n"
            f"<a href=\"tg://user?id={user_id}\">{who}</a>"
            + (f" · @{html.escape(pl['username'])}" if pl and pl["username"] else "")
            + (f"\n📞 {html.escape(pl['phone'])}" if pl and pl["phone"] else ""))
    for admin_id in db.super_admins | db.db_admins:
        try:
            if src is not None and not src.text:
                await bot.send_message(admin_id, head)
                await bot.copy_message(admin_id, src.chat.id, src.message_id, reply_markup=admin_kb(user_id))
            else:
                await bot.send_message(admin_id, f"{head}\n\n{html.escape(text)}", reply_markup=admin_kb(user_id))
        except TelegramAPIError:
            pass


async def to_winner(bot: Bot, db: Database, user_id: int, text: str, admin_id: int | None) -> bool:
    """Admin xabari g'olibga bot orqali boradi. Yetib bormasa False."""
    text = text.strip()[:MAX_LEN]
    try:
        await bot.send_message(user_id, f"✉️ <b>Aql chempionati jamoasidan</b>\n\n{html.escape(text)}", reply_markup=reply_kb())
    except TelegramAPIError as exc:
        log.info("G'olibga xabar bormadi %s: %s", user_id, exc)
        return False
    await db.wm_add(user_id, True, text, admin_id)
    return True


async def media_to_winner(bot: Bot, db: Database, user_id: int, src: Message, admin_id: int | None) -> bool:
    """Admin botda rasm/fayl bilan javob berdi: nusxasi g'olibga boradi (izoh bilan)."""
    try:
        await bot.send_message(user_id, "✉️ <b>Aql chempionati jamoasidan</b>")
        await bot.copy_message(user_id, src.chat.id, src.message_id, reply_markup=reply_kb())
    except TelegramAPIError as exc:
        log.info("G'olibga fayl bormadi %s: %s", user_id, exc)
        return False
    label = {"photo": "🖼 Rasm", "video": "🎬 Video", "document": "📎 Fayl", "voice": "🎤 Ovozli xabar",
             "audio": "🎵 Audio", "video_note": "🎥 Video xabar", "sticker": "Stiker", "animation": "GIF"}.get(src.content_type, "📎 Fayl")
    caption = (src.caption or "").strip()
    await db.wm_add(user_id, True, f"{label}" + (f": {caption}" if caption else ""), admin_id)
    return True
