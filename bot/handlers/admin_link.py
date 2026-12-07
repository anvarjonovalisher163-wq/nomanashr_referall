"""/admin — admin panel endi Mini App ichida. Bot faqat uni ochadigan tugmani yuboradi."""
from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.filters import Command, Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

import json

from bot import keyboards
from bot.db import Database
from bot.keyboards import ADMIN_BUTTON

router = Router(name="admin_link")


class IsAdmin(Filter):
    async def __call__(self, event: Any, is_admin: bool = False) -> bool:
        return is_admin


router.message.filter(IsAdmin())


@router.message(Command("admin"))
@router.message(F.text == ADMIN_BUTTON)
async def open_panel(message: Message, state: FSMContext) -> None:
    await state.clear()
    if not keyboards.WEBAPP_URL:
        await message.answer("⚠️ Mini App manzili (WEBAPP_URL) sozlanmagan — admin panel Mini App ichida ishlaydi.")
        return
    # Reply-tugmadan ochilgan Mini App initData bermaydi, shuning uchun inline tugma
    url = keyboards.WEBAPP_URL.split("#")[0] + "#admin"
    await message.answer(
        "⚙️ <b>Admin panel</b>\n\nKonkurs, e'lonlar, kanallar, bot matnlari va barcha sozlamalar — "
        "Mini App ichida. Quyidagi tugmani bosing:\n\n"
        "📣 E'lonni chiroyli shrift va emojilar bilan yubormoqchi bo'lsangiz — /elon deb yozing.",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="⚙️ Admin panelni ochish", web_app=WebAppInfo(url=url))]]
        ),
    )


# ---------------------------------------------------------------- e'lon qoralamasi
# Admin e'lonni oddiy xabar qilib botga yozadi: qalin/qiya, havolalar, spoiler, emojilar, rasm/video —
# hammasi saqlanadi va e'lon copy_message bilan aynan shu ko'rinishda boradi.
class AdDraft(StatesGroup):
    waiting = State()


def _panel_button(text: str = "📣 Admin panelda yuborish") -> InlineKeyboardMarkup | None:
    if not keyboards.WEBAPP_URL:
        return None
    url = keyboards.WEBAPP_URL.split("#")[0] + "#admin-send"
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, web_app=WebAppInfo(url=url))]])


@router.message(Command("elon"))
async def ad_start(message: Message, state: FSMContext) -> None:
    await state.set_state(AdDraft.waiting)
    await message.answer(
        "📣 <b>E'lonni shu yerga yozing</b>\n\n"
        "Qanday yozsangiz — shrift, emoji, havola, rasm yoki video bilan — foydalanuvchilarga <b>aynan shunday</b> boradi.\n\n"
        "Bekor qilish: /bekor",
    )


@router.message(AdDraft.waiting, Command("bekor"))
async def ad_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Bekor qilindi.")


def _kind(message: Message) -> str:
    for k in ("photo", "video", "animation", "document", "audio", "voice", "video_note", "sticker", "poll"):
        if getattr(message, k, None):
            return k
    return "text"


@router.message(AdDraft.waiting)
async def ad_save(message: Message, state: FSMContext, db: Database) -> None:
    if message.media_group_id:
        await message.answer("⚠️ Bir nechta rasmli albom bitta xabar qilib nusxalanmaydi. Bitta rasm yoki video bilan yozing.")
        return
    preview = (message.text or message.caption or "").strip()
    await db.set("ad_draft", json.dumps({
        "chat_id": message.chat.id, "message_id": message.message_id, "kind": _kind(message),
        "preview": preview[:300], "by": message.from_user.id if message.from_user else 0,
    }, ensure_ascii=False))
    await state.clear()
    await message.answer(
        "✅ <b>E'lon saqlandi.</b> Yuqoridagi xabaringiz foydalanuvchilarga aynan shu ko'rinishda boradi.\n\n"
        "Admin panel → E'lon bo'limida kimga yuborishni tanlang, kerak bo'lsa tugma qo'shing va yuboring. "
        "Avval «O'zimga sinab ko'rish»ni bosing.\n\n"
        "⚠️ Xabarni botdagi chatdan <b>o'chirmang</b> — e'lon shu xabardan nusxalanadi.",
        reply_markup=_panel_button(),
    )
