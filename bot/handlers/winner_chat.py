"""G'olib <-> admin yozishmasi bot ichida (tugma bosilgach keyingi xabar yuboriladi)."""
from __future__ import annotations

import html

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import Config
from bot.db import Database
from bot.services import winner_chat as wc
from bot.services.game import Game

router = Router(name="winner_chat")


class Chat(StatesGroup):
    winner = State()   # g'olib adminga yozmoqda
    admin = State()    # admin g'olibga javob yozmoqda


def _text_of(message: Message) -> str:
    if message.text:
        return message.text
    kind = message.content_type.replace("_", " ")
    return (message.caption or "").strip() or f"[{kind}]"


@router.callback_query(F.data == "wmsg")
async def winner_start(call: CallbackQuery, state: FSMContext, db: Database, config: Config) -> None:
    if not await wc.can_write(Game(db, config.tz), db, call.from_user.id):
        await call.answer("Bu imkoniyat faqat g'oliblar uchun.", show_alert=True)
        return
    await state.set_state(Chat.winner)
    await call.answer()
    await call.message.answer("✍️ Xabaringizni yozing — u adminlarga yetkaziladi.\n\nBekor qilish: /cancel")


@router.callback_query(F.data.startswith("wrep:"))
async def admin_start(call: CallbackQuery, state: FSMContext, is_admin: bool, db: Database) -> None:
    if not is_admin:
        await call.answer()
        return
    uid = int(call.data.split(":", 1)[1])
    await state.set_state(Chat.admin)
    await state.update_data(to=uid)
    await call.answer()
    await call.message.answer("↩️ G'olibga javobingizni yozing — matn, rasm (izohi bilan), video yoki fayl.\n\nBekor qilish: /cancel")


@router.message(StateFilter(Chat.winner, Chat.admin), F.text == "/cancel")
async def cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Bekor qilindi.")


@router.message(StateFilter(Chat.winner))
async def winner_send(message: Message, state: FSMContext, bot: Bot, db: Database, config: Config) -> None:
    await state.clear()
    await wc.from_winner(bot, db, Game(db, config.tz), message.from_user.id, _text_of(message), message)
    await message.answer("✅ Xabaringiz adminlarga yuborildi. Javob shu yerga keladi.", reply_markup=wc.reply_kb())


@router.message(StateFilter(Chat.admin))
async def admin_send(message: Message, state: FSMContext, bot: Bot, db: Database, is_admin: bool) -> None:
    uid = (await state.get_data()).get("to")
    await state.clear()
    if not is_admin or not uid:
        return
    if message.text:
        ok = await wc.to_winner(bot, db, uid, message.text, message.from_user.id)
    else:   # rasm, video, fayl, ovozli xabar — izohi bilan nusxalanadi
        ok = await wc.media_to_winner(bot, db, uid, message, message.from_user.id)
    await message.answer("✅ Yuborildi." if ok else "⚠️ Yetib bormadi — g'olib botni bloklagan bo'lishi mumkin.")
