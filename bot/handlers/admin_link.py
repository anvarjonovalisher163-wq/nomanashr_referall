"""/admin — admin panel endi Mini App ichida. Bot faqat uni ochadigan tugmani yuboradi."""
from __future__ import annotations

from typing import Any

from aiogram import F, Router
from aiogram.filters import Command, Filter
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from bot import keyboards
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
        "⚙️ <b>Admin panel</b>\n\nJumboqlar, e'lonlar, kanallar, bot matnlari va barcha sozlamalar — "
        "Mini App ichida. Quyidagi tugmani bosing:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="⚙️ Admin panelni ochish", web_app=WebAppInfo(url=url))]]
        ),
    )
