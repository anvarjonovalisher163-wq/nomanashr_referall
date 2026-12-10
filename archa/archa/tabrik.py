"""Tabriknoma — botning o'zida yasaladi (Mini App'siz).

Qadamlar: dizayn tanlash → kimga (ism) → tabrik matni (yoki tayyori) → imzo → rasm.
Tayyor rasm tagida faqat havola tugmalari bor: rasm do'stga forward qilinganda ham ishlaydi
(«Sen ham tabriknoma yasa» → botning /start tab). Premium dizaynlar bir marta to'lanadi.
"""
from __future__ import annotations

import asyncio
import html
import logging

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from archa import logic, share
from archa.service import Service

log = logging.getLogger(__name__)
router = Router(name="tabrik")
router.message.filter(F.chat.type == ChatType.PRIVATE)

TAB_DIR = share.STATIC / "tabrik"
NOT_CMD = F.func(lambda m: not (m.text or "").startswith("/"))   # /start va boshqa buyruqlar o'tib ketsin


class Tab(StatesGroup):
    to = State()
    text = State()
    sign = State()


def _btn(text: str, data: str, style: str | None = None) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data, style=style)


def tab_link(svc: Service) -> str:
    return f"https://t.me/{svc.bot_username}?start=tab"


async def has_premium(svc: Service, user_id: int) -> bool:
    return svc.is_admin(user_id) or logic.TABRIK_ITEM in await svc.db.owned_themes(user_id)


def _bg_kb(premium: bool, price: int) -> InlineKeyboardMarkup:
    free = [_btn(f"{i}. {t}", f"tab:bg:{tid}") for i, (tid, t) in enumerate(logic.TABRIK_FREE, 1)]
    mark = "" if premium else "⭐ "
    paid = [_btn(f"{mark}{i}. {t}", f"tab:bg:{tid}", "primary")
            for i, (tid, t) in enumerate(logic.TABRIK_PREMIUM, len(logic.TABRIK_FREE) + 1)]
    rows = [free, paid[:2], paid[2:4], paid[4:6], paid[6:]]
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r])


async def begin(svc: Service, chat_id: int, state: FSMContext, keep: bool = False) -> None:
    """Dizayn tanlash oynasi. keep=True — matn saqlanadi (faqat dizayn almashtiriladi)."""
    if keep:
        await state.set_state(None)
    else:
        await state.clear()
    premium = await has_premium(svc, chat_id)
    price = svc.prices[logic.TABRIK_ITEM].uzs
    caption = ("🎁 <b>Tabriknoma yasash</b>\n\n"
               "Yaqinlaringizga Yangi yil tabriknomasini 1 daqiqada yasang — rasm tayyor bo'ladi, "
               "uni do'stingizga yuborasiz.\n\n"
               + ("Barcha 10 ta dizayn siz uchun ochiq ✨" if premium else
                  f"1–3 oddiy dizayn <b>bepul</b>, 4–10 — <b>premium</b> ({logic.format_uzs(price)} so'm, bir marta "
                  "to'lanadi — keyin hammasi doim ochiq)")
               + "\n\nDizaynni tanlang 👇")
    await svc.bot.send_photo(chat_id, FSInputFile(TAB_DIR / "preview.jpg"), caption=caption,
                             reply_markup=_bg_kb(premium, price))


@router.callback_query(F.data == "tab:new")
async def tab_new(call: CallbackQuery, state: FSMContext, svc: Service) -> None:
    await call.answer()
    await begin(svc, call.from_user.id, state)


@router.callback_query(F.data == "tab:re")
async def tab_redesign(call: CallbackQuery, state: FSMContext, svc: Service) -> None:
    data = await state.get_data()
    await call.answer()
    await begin(svc, call.from_user.id, state, keep=bool(data.get("text")))


@router.callback_query(F.data.startswith("tab:bg:"))
async def tab_bg(call: CallbackQuery, state: FSMContext, svc: Service) -> None:
    bg = logic.tabrik_bg(call.data.split(":", 2)[2])
    if not bg:
        await call.answer()
        return
    user_id = call.from_user.id
    if bg[2] and not await has_premium(svc, user_id):
        await call.answer()
        await _offer(svc, user_id, bg[0])
        return
    await call.answer(f"✅ {bg[1]}")
    data = await state.get_data()
    await state.update_data(bg=bg[0])
    if data.get("text"):   # matn bor — darhol yangi dizaynda chizamiz
        await _render(svc, user_id, state)
        return
    await state.set_state(Tab.to)
    await svc.bot.send_message(user_id, f"🎨 Dizayn: <b>{html.escape(bg[1])}</b>\n\n"
                               "✍️ Tabriknoma <b>kimga</b>? Ismini yozing.\n"
                               "<i>Masalan: Onajon, Malika, Do'stim Sardor</i>")


async def _offer(svc: Service, user_id: int, bg: str) -> None:
    """Premium dizayn: to'lov usullari (Click/Payme — avtomatik, karta — chek bilan)."""
    price = svc.prices[logic.TABRIK_ITEM].uzs
    text = (f"⭐ <b>Premium tabriknoma</b> — {logic.format_uzs(price)} so'm\n\n"
            "Bir marta to'laysiz — 7 ta premium dizayn (oltin archa, qizil baxmal, mushakbozlik, oltin konfetti, "
            "shimol yog'dusi, sovg'alar va boshqalar) doim siz uchun ochiq, xohlagancha tabriknoma yasaysiz.")
    pay = getattr(svc, "payments", None)
    links = {}
    card_ok = bool(svc.card_number) and await svc.db.fake_receipts(user_id) < 2
    if not card_ok and not (pay and pay.methods()):
        await svc.send(user_id, text + "\n\nTo'lov hozircha yoqilmagan. Bepul dizaynlardan foydalaning 🎄",
                       InlineKeyboardMarkup(inline_keyboard=[[_btn("⬅️ Bepul dizaynlar", "tab:new")]]))
        return
    order_id = await svc.db.create_order(user_id, user_id, logic.TABRIK_ITEM, "card", price, {"bg": bg})
    if pay:
        links = pay.links(order_id, price)
    rows = [[InlineKeyboardButton(text=f"💳 {name.capitalize()} orqali to'lash", url=url)]
            for name, url in links.items()]
    if card_ok:
        rows.append([_btn("🧾 Kartaga o'tkazib, chek yuborish", f"tab:card:{order_id}")])
    rows.append([_btn("⬅️ Bepul dizaynlar", "tab:new")])
    await svc.send(user_id, text + "\n\nTo'lov o'tishi bilan dizaynlar ochiladi va sizga xabar keladi.",
                   InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.startswith("tab:card:"))
async def tab_card(call: CallbackQuery, svc: Service) -> None:
    raw = call.data.split(":", 2)[2]
    order = await svc.db.order(int(raw)) if raw.isdigit() else None
    if not order or order["buyer_id"] != call.from_user.id or order["status"] != "pending":
        await call.answer("Bu buyurtma eskirgan — qaytadan tanlang.", show_alert=True)
        return
    await call.answer()
    brand = svc.card_brand()
    await svc.send(call.from_user.id,
                   f"🧾 <b>Buyurtma #{order['id']}</b> — {logic.format_uzs(order['amount'])} so'm\n\n"
                   f"Karta{f' ({brand})' if brand else ''}: <code>{html.escape(svc.card_number)}</code>\n"
                   f"Egasi: {html.escape(svc.card_holder or '')}\n\n"
                   "To'lov qilib, <b>chek rasmini shu yerga yuboring</b>. Tekshirilgach premium dizaynlar ochiladi.",
                   InlineKeyboardMarkup(inline_keyboard=[[_btn("❌ Bekor qilish", f"cancel:{order['id']}")]]))


@router.message(StateFilter(Tab.to), F.text, NOT_CMD)
async def got_to(message: Message, state: FSMContext, svc: Service) -> None:
    name = logic.clean_text(message.text, logic.TABRIK_NAME)
    if not name or logic.has_bad_words(name):
        await message.answer("Ismni qaytadan yozing 🙂")
        return
    await state.update_data(to=name)
    await state.set_state(Tab.text)
    rows, row = [], []
    for key, (label, _t) in logic.TABRIK_READY.items():
        row.append(_btn(label, f"tab:tx:{key}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    await message.answer(f"💌 <b>{html.escape(name)}</b> uchun tabrik matnini yozing "
                         f"({logic.TABRIK_TEXT} belgigacha) yoki tayyoridan tanlang 👇",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


async def _ask_sign(message_or_id, state: FSMContext, svc: Service, first: str) -> None:
    await state.set_state(Tab.sign)
    rows = []
    if first:
        rows.append([_btn(f"✍️ {first}", "tab:sg:me")])
    rows.append([_btn("🤫 Imzosiz", "tab:sg:none")])
    await svc.send(message_or_id, "🖋 Tabriknomaga kim nomidan? Imzoingizni yozing yoki tanlang:",
                   InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(StateFilter(Tab.text), F.data.startswith("tab:tx:"))
async def ready_text(call: CallbackQuery, state: FSMContext, svc: Service) -> None:
    item = logic.TABRIK_READY.get(call.data.split(":", 2)[2])
    if not item:
        await call.answer()
        return
    await call.answer(item[0])
    await state.update_data(text=item[1])
    await _ask_sign(call.from_user.id, state, svc, logic.clean_text(call.from_user.first_name, logic.TABRIK_SIGN))


@router.message(StateFilter(Tab.text), F.text, NOT_CMD)
async def got_text(message: Message, state: FSMContext, svc: Service) -> None:
    text = logic.clean_text(message.text, logic.TABRIK_TEXT)
    if not text:
        await message.answer("Tabrik matnini yozing ✍️")
        return
    if logic.has_bad_words(text):
        await message.answer("Matnda nojo'ya so'z bor — boshqacha yozib ko'ring 🙂")
        return
    await state.update_data(text=text)
    await _ask_sign(message.from_user.id, state, svc, logic.clean_text(message.from_user.first_name, logic.TABRIK_SIGN))


@router.callback_query(StateFilter(Tab.sign), F.data.startswith("tab:sg:"))
async def sign_pick(call: CallbackQuery, state: FSMContext, svc: Service) -> None:
    me = call.data.endswith(":me")
    await call.answer()
    await state.update_data(sign=logic.clean_text(call.from_user.first_name, logic.TABRIK_SIGN) if me else "")
    await _render(svc, call.from_user.id, state)


@router.message(StateFilter(Tab.sign), F.text, NOT_CMD)
async def got_sign(message: Message, state: FSMContext, svc: Service) -> None:
    sign = logic.clean_text(message.text, logic.TABRIK_SIGN)
    if logic.has_bad_words(sign):
        await message.answer("Imzoni boshqacha yozib ko'ring 🙂")
        return
    await state.update_data(sign=sign)
    await _render(svc, message.from_user.id, state)


@router.message(StateFilter(Tab.to, Tab.text, Tab.sign), NOT_CMD)
async def not_text(message: Message) -> None:
    await message.answer("Iltimos, matn ko'rinishida yozing ✍️")


async def _render(svc: Service, user_id: int, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(None)   # ma'lumot qoladi — «Boshqa dizayn» uchun
    bg = logic.tabrik_bg(data.get("bg", "")) or logic.tabrik_bg("sodda_yashil")
    if bg[2] and not await has_premium(svc, user_id):
        bg = logic.tabrik_bg("sodda_yashil")
    try:
        jpg = await asyncio.to_thread(share.render_tabrik, TAB_DIR / f"{bg[0]}.jpg", bg[0], data.get("to", ""),
                                      data.get("text", ""), data.get("sign", ""), svc.bot_username,
                                      svc.open_at.astimezone(svc.config.tz).year)
    except Exception:  # noqa: BLE001
        log.exception("Tabriknoma chizilmadi")
        await svc.send(user_id, "⚠️ Rasmni chizib bo'lmadi, birozdan keyin qayta urinib ko'ring.")
        return
    to = html.escape(data.get("to") or "")
    card_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 Sen ham tabriknoma yasa", url=tab_link(svc), style="success")],
        [InlineKeyboardButton(text="🎄 Yangi yil archangni yarat", url=svc.own_link(), style="primary")],
    ])
    try:
        await svc.bot.send_photo(user_id, BufferedInputFile(jpg, "tabriknoma.jpg"),
                                 caption=f"🎄 <b>{to}</b>, Yangi yilingiz bilan!" if to else "🎄 Yangi yilingiz bilan!",
                                 reply_markup=card_kb)
    except TelegramAPIError as exc:
        log.warning("Tabriknoma yuborilmadi (%s): %s", user_id, exc)
        return
    await svc.send(user_id, "✅ <b>Tabriknoma tayyor!</b>\n\nYuqoridagi rasmni do'stingizga <b>yuboring (forward)</b> — "
                            "u ham tugma orqali o'z tabriknomasini yasay oladi.",
                   InlineKeyboardMarkup(inline_keyboard=[
                       [_btn("🎨 Boshqa dizaynda", "tab:re"), _btn("✏️ Yangi tabriknoma", "tab:new")],
                   ]))
    try:
        await svc.db.track(user_id, "tabrik", bg[0], svc.today())
    except Exception:  # noqa: BLE001
        pass
