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

from archa import i18n, logic, share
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


def bg_title(bg: str, lang: str) -> str:
    row = i18n.BG_TITLES.get(bg) or {}
    return row.get(lang) or row.get("uz") or bg


def _bg_kb(premium: bool, price: int, lang: str = "uz") -> InlineKeyboardMarkup:
    free = [_btn(f"{i}. {bg_title(tid, lang)}", f"tab:bg:{tid}") for i, (tid, _t) in enumerate(logic.TABRIK_FREE, 1)]
    mark = "" if premium else "⭐ "
    paid = [_btn(f"{mark}{i}. {bg_title(tid, lang)}", f"tab:bg:{tid}", "primary")
            for i, (tid, _t) in enumerate(logic.TABRIK_PREMIUM, len(logic.TABRIK_FREE) + 1)]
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
    lang = await svc.lang(chat_id)
    t = lambda k, **kw: i18n.t(lang, k, **kw)  # noqa: E731
    caption = (t("tab_head") + "\n\n" + t("tab_intro") + "\n\n"
               + (t("tab_all") if premium else t("tab_free", price=logic.format_uzs(price)))
               + "\n\n" + t("tab_choose"))
    await svc.bot.send_photo(chat_id, FSInputFile(TAB_DIR / "preview.jpg"), caption=caption,
                             reply_markup=_bg_kb(premium, price, lang))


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
    lang = await svc.lang(user_id)
    title = bg_title(bg[0], lang)
    await call.answer(f"✅ {title}")
    data = await state.get_data()
    await state.update_data(bg=bg[0])
    if data.get("text"):   # matn bor — darhol yangi dizaynda chizamiz
        await _render(svc, user_id, state)
        return
    await state.set_state(Tab.to)
    await svc.bot.send_message(user_id, i18n.t(lang, "tab_design", name=html.escape(title)) + "\n\n"
                               + i18n.t(lang, "tab_ask_to"))


async def _offer(svc: Service, user_id: int, bg: str) -> None:
    """Premium dizayn: to'lov usullari (Click/Payme — avtomatik, karta — chek bilan)."""
    price = svc.prices[logic.TABRIK_ITEM].uzs
    lang = await svc.lang(user_id)
    t = lambda k, **kw: i18n.t(lang, k, **kw)  # noqa: E731
    text = t("prem_title", price=logic.format_uzs(price)) + "\n\n" + t("prem_desc")
    pay = getattr(svc, "payments", None)
    links = {}
    card_ok = bool(svc.card_number) and await svc.db.fake_receipts(user_id) < 2
    if not card_ok and not (pay and pay.methods()):
        await svc.send(user_id, text + "\n\n" + t("prem_off"),
                       InlineKeyboardMarkup(inline_keyboard=[[_btn(t("btn_back_free"), "tab:new")]]))
        return
    order_id = await svc.db.create_order(user_id, user_id, logic.TABRIK_ITEM, "card", price, {"bg": bg})
    if pay:
        links = pay.links(order_id, price)
    rows = [[InlineKeyboardButton(text=t("btn_pay", name=name.capitalize()), url=url)]
            for name, url in links.items()]
    if card_ok:
        rows.append([_btn(t("btn_card"), f"tab:card:{order_id}")])
    rows.append([_btn(t("btn_back_free"), "tab:new")])
    await svc.send(user_id, text + "\n\n" + t("prem_wait"),
                   InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.startswith("tab:card:"))
async def tab_card(call: CallbackQuery, svc: Service) -> None:
    raw = call.data.split(":", 2)[2]
    order = await svc.db.order(int(raw)) if raw.isdigit() else None
    lang = await svc.lang(call.from_user.id)
    if not order or order["buyer_id"] != call.from_user.id or order["status"] != "pending":
        await call.answer(i18n.t(lang, "order_old"), show_alert=True)
        return
    await call.answer()
    brand = svc.card_brand()
    await svc.send(call.from_user.id,
                   i18n.t(lang, "card_info", id=order["id"], amount=logic.format_uzs(order["amount"]),
                          brand=f" ({brand})" if brand else "", number=html.escape(svc.card_number),
                          holder=html.escape(svc.card_holder or "")),
                   InlineKeyboardMarkup(inline_keyboard=[[_btn(i18n.t(lang, "btn_cancel"), f"cancel:{order['id']}")]]))


@router.message(StateFilter(Tab.to), F.text, NOT_CMD)
async def got_to(message: Message, state: FSMContext, svc: Service) -> None:
    name = logic.clean_text(message.text, logic.TABRIK_NAME)
    lang = await svc.lang(message.from_user.id)
    if not name or logic.has_bad_words(name):
        await message.answer(i18n.t(lang, "tab_bad_name"))
        return
    await state.update_data(to=name)
    await state.set_state(Tab.text)
    rows, row = [], []
    for key, item in i18n.READY.items():
        row.append(_btn(item["label"].get(lang) or item["label"]["uz"], f"tab:tx:{key}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    await message.answer(i18n.t(lang, "tab_ask_text", name=html.escape(name), n=logic.TABRIK_TEXT),
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


async def _ask_sign(message_or_id, state: FSMContext, svc: Service, first: str) -> None:
    await state.set_state(Tab.sign)
    lang = await svc.lang(message_or_id)
    rows = []
    if first:
        rows.append([_btn(f"✍️ {first}", "tab:sg:me")])
    rows.append([_btn(i18n.t(lang, "tab_nosign"), "tab:sg:none")])
    await svc.send(message_or_id, i18n.t(lang, "tab_ask_sign"),
                   InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(StateFilter(Tab.text), F.data.startswith("tab:tx:"))
async def ready_text(call: CallbackQuery, state: FSMContext, svc: Service) -> None:
    item = i18n.READY.get(call.data.split(":", 2)[2])
    if not item:
        await call.answer()
        return
    lang = await svc.lang(call.from_user.id)
    await call.answer(item["label"].get(lang) or item["label"]["uz"])
    await state.update_data(text=item.get(lang) or item["uz"])
    await _ask_sign(call.from_user.id, state, svc, logic.clean_text(call.from_user.first_name, logic.TABRIK_SIGN))


@router.message(StateFilter(Tab.text), F.text, NOT_CMD)
async def got_text(message: Message, state: FSMContext, svc: Service) -> None:
    text = logic.clean_text(message.text, logic.TABRIK_TEXT)
    lang = await svc.lang(message.from_user.id)
    if not text:
        await message.answer(i18n.t(lang, "tab_need_text"))
        return
    if logic.has_bad_words(text):
        await message.answer(i18n.t(lang, "tab_bad_text"))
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
        await message.answer(i18n.t(await svc.lang(message.from_user.id), "tab_bad_sign"))
        return
    await state.update_data(sign=sign)
    await _render(svc, message.from_user.id, state)


@router.message(StateFilter(Tab.to, Tab.text, Tab.sign), NOT_CMD)
async def not_text(message: Message, svc: Service) -> None:
    await message.answer(i18n.t(await svc.lang(message.from_user.id), "tab_only_text"))


async def _render(svc: Service, user_id: int, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(None)   # ma'lumot qoladi — «Boshqa dizayn» uchun
    bg = logic.tabrik_bg(data.get("bg", "")) or logic.tabrik_bg("sodda_yashil")
    if bg[2] and not await has_premium(svc, user_id):
        bg = logic.tabrik_bg("sodda_yashil")
    lang = await svc.lang(user_id)
    t = lambda k, **kw: i18n.t(lang, k, **kw)  # noqa: E731
    try:
        jpg = await asyncio.to_thread(share.render_tabrik, TAB_DIR / f"{bg[0]}.jpg", bg[0], data.get("to", ""),
                                      data.get("text", ""), data.get("sign", ""), svc.bot_username,
                                      svc.open_at.astimezone(svc.config.tz).year, lang)
    except Exception:  # noqa: BLE001
        log.exception("Tabriknoma chizilmadi")
        await svc.send(user_id, t("tab_fail"))
        return
    to = html.escape(data.get("to") or "")
    card_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t("tab_btn_make"), url=tab_link(svc), style="success")],
        [InlineKeyboardButton(text=t("tab_btn_tree"), url=svc.own_link(), style="primary")],
    ])
    try:
        await svc.bot.send_photo(user_id, BufferedInputFile(jpg, "tabriknoma.jpg"),
                                 caption=t("tab_caption", name=to) if to else t("tab_caption0"),
                                 reply_markup=card_kb)
    except TelegramAPIError as exc:
        log.warning("Tabriknoma yuborilmadi (%s): %s", user_id, exc)
        return
    await svc.send(user_id, t("tab_done"),
                   InlineKeyboardMarkup(inline_keyboard=[
                       [_btn(t("tab_btn_re"), "tab:re"), _btn(t("tab_btn_new"), "tab:new")],
                   ]))
    try:
        await svc.db.track(user_id, "tabrik", bg[0], svc.today())
    except Exception:  # noqa: BLE001
        pass
