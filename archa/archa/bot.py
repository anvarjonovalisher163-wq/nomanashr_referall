"""Bot: /start (archa havolasi va majburiy obuna), Stars to'lovi, karta cheki, admin buyruqlari."""
from __future__ import annotations

import html
import json
import logging
import re

from aiogram import Bot, F, Router
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject, CommandStart, Filter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    ChatJoinRequest,
    ChatMemberUpdated,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    PreCheckoutQuery,
    ReplyKeyboardRemove,
    WebAppInfo,
)

from archa import i18n, logic, tabrik
from archa.db import now_iso
from archa.service import Channel, Service

log = logging.getLogger(__name__)
router = Router(name="archa")
router.message.filter(F.chat.type == ChatType.PRIVATE)


def _owner_from(payload: str | None) -> int | None:
    payload = (payload or "").strip()
    if payload.startswith("t") and payload[1:].isdigit():
        return int(payload[1:])
    return None


def _sub_kb(channels: list[Channel], owner_id: int | None, lang: str = "uz") -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=f"➕ {c.title}", url=c.url)] for c in channels if c.url]
    rows.append([InlineKeyboardButton(text=i18n.t(lang, "sub_btn"), callback_data=f"chk:{owner_id or 0}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _welcome(svc: Service, user_id: int, name: str, owner_id: int | None) -> None:
    lang = await svc.lang(user_id)
    if owner_id and owner_id != user_id:
        tree = await svc.db.get_tree(owner_id)
        if tree:
            await svc.send(user_id, i18n.t(lang, "invite", title=html.escape(tree["title"])),
                           svc.app_kb(i18n.t(lang, "btn_write"), owner_id))
            return
    mine = await svc.db.get_tree(user_id)
    text = svc.text("welcome", lang, name=html.escape(name))
    await svc.send(user_id, text, svc.menu_kb(bool(mine), lang))


def _lang_kb(cur: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"{i18n.FLAGS[k]} {name}" + (" ✓" if k == cur else ""), callback_data=f"lang:set:{k}")]
        for k, name in i18n.LANGS.items()])


@router.message(Command("lang", "til", "language"))
async def lang_cmd(message: Message, svc: Service) -> None:
    lang = await svc.lang(message.from_user.id)
    await message.answer(i18n.t(lang, "lang_pick"), reply_markup=_lang_kb(lang))


@router.callback_query(F.data == "lang:menu")
async def lang_menu(call: CallbackQuery, svc: Service) -> None:
    lang = await svc.lang(call.from_user.id)
    await call.answer()
    await svc.send(call.from_user.id, i18n.t(lang, "lang_pick"), _lang_kb(lang))


@router.callback_query(F.data.startswith("lang:set:"))
async def lang_set(call: CallbackQuery, svc: Service) -> None:
    lang = i18n.norm(call.data.rsplit(":", 1)[1])
    await svc.db.set_lang(call.from_user.id, lang)
    await call.answer(i18n.t(lang, "lang_set"))
    try:
        await call.message.delete()
    except TelegramAPIError:
        pass
    await _welcome(svc, call.from_user.id, call.from_user.first_name or "", None)


@router.message(CommandStart())
async def start(message: Message, command: CommandObject, svc: Service, state: FSMContext) -> None:
    user = message.from_user
    await state.clear()
    owner_id = _owner_from(command.args)
    quiz_owner = int(command.args.strip()[1:]) if re.fullmatch(r"\s*m\d+\s*", command.args or "") else None
    owner_id = owner_id or quiz_owner
    referrer = owner_id if owner_id and await svc.db.get_tree(owner_id) else None
    source = logic.ad_source(command.args) or logic.card_source(command.args) or logic.quiz_source(command.args)
    card = await svc.db.card(source) if source and source.startswith("q") else None
    if card and not referrer:
        referrer = card["owner_id"]
    status = await svc.db.upsert_user(user.id, user.full_name, user.username, referrer, source)
    await svc.db.set_lang(user.id, i18n.detect(user.language_code), only_empty=True)   # birinchi marta — Telegram tilidan
    lang = await svc.lang(user.id)
    how = ("bot · tabrik qutisi" if card else "bot · test havolasi" if source.startswith("m")
           else f"bot · reklama #{source[2:]}") if source else "bot"
    await svc.log_joined(user.id, status, how if status == "new" else "bot")
    missing = await svc.missing_channels(user.id, fresh=True)
    if missing:
        await message.answer(i18n.t(lang, "sub_need"), reply_markup=_sub_kb(missing, owner_id, lang))
        return
    if (command.args or "").strip() == "tab":   # forward qilingan tabriknomadagi «Sen ham tabriknoma yasa»
        await tabrik.begin(svc, user.id, state)
        return
    gift = (command.args or "").strip()
    if card:   # tabrik qutisi havolasi bot orqali ochildi — qutini ilovada ochish tugmasi
        await svc.send(user.id, i18n.t(lang, "card_in"), svc.app_kb(i18n.t(lang, "card_btn"), gift=gift))
        return
    if quiz_owner and await svc.db.quiz(quiz_owner):   # «Meni qanchalik bilasan?» havolasi
        tree = await svc.db.get_tree(quiz_owner)
        await svc.send(user.id, i18n.t(lang, "quiz_in", title=html.escape(tree["title"] if tree else "")),
                       InlineKeyboardMarkup(inline_keyboard=[[svc.app_button(i18n.t(lang, "quiz_btn"), f"m{quiz_owner}")]]))
        return
    if len(gift) == 13 and gift.startswith("g"):   # botda yo'q do'stga oldindan yozilgan tilak
        await svc.send(user.id, i18n.t(lang, "gift_in"), svc.app_kb(i18n.t(lang, "gift_btn"), gift=gift))
        return
    if len(gift) == 11 and gift.startswith("s"):   # Secret Santa davrasiga taklif
        g = await svc.db.santa_group(gift[1:])
        if g:
            await svc.send(user.id, f"🎅 Sizni <b>«{html.escape(g['title'])}»</b> Secret Santa davrasiga chaqirishdi!\n"
                           "Qo'shiling — taqdir sizga kimni tanlashini bilib oling.",
                           InlineKeyboardMarkup(inline_keyboard=[[svc.app_button("🎅 Davraga qo'shilish", gift)]]))
            return
    if len(gift) == 13 and gift.startswith("j"):   # jamoaviy tilakka qo'shilish
        await svc.send(user.id, i18n.t(lang, "group_in"), svc.app_kb(i18n.t(lang, "group_btn"), gift=gift))
        return
    await _welcome(svc, user.id, user.first_name or user.full_name, owner_id)


@router.message(F.chat_shared)
async def chat_shared(message: Message, svc: Service) -> None:
    """Kanal/guruh tanlandi — archa posti joylanadi."""
    shared = message.chat_shared
    if shared.request_id == svc.LOG_REQ:   # log kanal: bot admin bo'ldi — darhol ulaymiz
        if not svc.is_admin(message.from_user.id):
            return
        err = await svc.set_log_channel(str(shared.chat_id))
        await message.answer(err or f"✅ <b>{html.escape(shared.title or 'Kanal')}</b> log kanal sifatida ulandi.",
                             reply_markup=ReplyKeyboardRemove())
        return
    if shared.request_id == svc.NEWS_REQ:   # yangiliklar kanali: bot endi u yerda admin
        await message.answer(f"✅ <b>{html.escape(shared.title or 'Kanal')}</b> — endi postlarni joylay olaman. "
                             "Admin paneldagi «Kanal postlari»ga qayting.", reply_markup=ReplyKeyboardRemove())
        return
    if shared.request_id not in (svc.CH_REQ, svc.GR_REQ):
        return
    owner = message.from_user.id
    photo = None
    if svc.share_file:
        try:
            path = await svc.share_file(owner)
            photo = path.read_bytes() if path else None
        except Exception:  # noqa: BLE001
            log.exception("Kanal posti uchun rasm chizilmadi")
    res = await svc.post_tree(owner, shared.chat_id, photo)
    where = html.escape(shared.title or ("kanal" if shared.request_id == svc.CH_REQ else "guruh"))
    if res == "ok":
        text = (f"✅ <b>Joylandi</b> · {where}\n\nPostdagi «Tilak yozish» tugmasi to'g'ridan-to'g'ri archangizga olib "
                "keladi. Har 10 ta yangi tilakda postdagi raqam yangilanadi.")
    elif res == "notree":
        text = "Avval archangizni yarating 🎄"
    elif res == "forbidden":
        text = (f"⚠️ <b>{where}</b> ga yozolmadim. Meni u yerda admin qiling (post joylash huquqi bilan) "
                "va qayta urinib ko'ring.")
    else:
        text = "⚠️ Joylab bo'lmadi, birozdan keyin qayta urinib ko'ring."
    await message.answer(text, reply_markup=ReplyKeyboardRemove())
    if res == "ok":
        await svc.send(owner, "🎄 Archangiz:", svc.app_kb("🎄 Archamni ochish"))


@router.callback_query(F.data.startswith("chk:"))
async def check_sub(call: CallbackQuery, svc: Service) -> None:
    owner_raw = call.data.split(":", 1)[1]
    owner_id = int(owner_raw) if owner_raw.isdigit() and owner_raw != "0" else None
    missing = await svc.missing_channels(call.from_user.id, fresh=True)
    lang = await svc.lang(call.from_user.id)
    if missing:
        await call.answer(i18n.t(lang, "sub_not"), show_alert=True)
        return
    await call.answer(i18n.t(lang, "sub_ok"))
    try:
        await call.message.delete()
    except TelegramAPIError:
        pass
    await _welcome(svc, call.from_user.id, call.from_user.first_name or "", owner_id)


@router.callback_query(F.data == "menu:ch")
async def menu_channel(call: CallbackQuery, svc: Service) -> None:
    """/start menyusidan: archani guruh yoki kanalga joylash."""
    if not await svc.db.get_tree(call.from_user.id):
        await call.answer(i18n.t(await svc.lang(call.from_user.id), "need_tree"), show_alert=True)
        return
    await call.answer()
    await svc.ask_channel(call.from_user.id)


# --------------------------------------------------------------------- Stars
@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery, svc: Service) -> None:
    order_id = _order_from_payload(query.invoice_payload)
    order = await svc.db.order(order_id) if order_id else None
    if (not order or order["status"] != "pending" or order["method"] != "stars"
            or order["buyer_id"] != query.from_user.id or order["amount"] != query.total_amount):
        await query.answer(ok=False, error_message="Buyurtma eskirgan. Ilovada qaytadan urinib ko'ring.")
        return
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def paid(message: Message, svc: Service) -> None:
    payment = message.successful_payment
    order_id = _order_from_payload(payment.invoice_payload)
    if not order_id:
        return
    claimed = await svc.db.claim_order(
        order_id, ("pending", "cancelled"), status="paid", paid_at=now_iso(),
        charge_id=payment.telegram_payment_charge_id,
    )
    if not claimed:
        return
    order = await svc.db.order(order_id)
    if logic.theme_item(order["kind"]):
        await svc.fulfil(order_id)   # o'zi xabar yuboradi
        return
    await _hang_paid(svc, order_id)
    await message.answer("✅ To'lov qabul qilindi! O'yinchog'ingiz archaga osildi 🎄")


def _order_from_payload(payload: str) -> int | None:
    if payload.startswith("o:") and payload[2:].isdigit():
        return int(payload[2:])
    return None


async def _hang_paid(svc: Service, order_id: int) -> None:
    order = await svc.db.order(order_id)
    wish_id = await svc.hang_wish(order["owner_id"], order["buyer_id"], json.loads(order["draft"]))
    await svc.db.set_order(order_id, wish_id=wish_id)


# ---------------------------------------------------------------------- karta
def _after(order) -> str:
    """Chek tasdiqlangach nima bo'lishi — buyurtma turiga qarab."""
    if order["kind"] == logic.TABRIK_ITEM:
        return "premium tabriknoma dizaynlari ochiladi"
    if order["kind"] == "tq":
        return "tabrik qutingiz havolasi shu yerga keladi"
    if logic.theme_item(order["kind"]):
        return "yangi bezak archangizga qo'yiladi"
    if order["pack_qty"]:
        return "paketingiz faollashadi"
    return "o'yinchoq archaga osiladi"


class AdminPost(Filter):
    """Admin botga PostBot (yoki boshqa inline bot) orqali post qo'ydi yoki kanaldan post forward qildi."""

    async def __call__(self, message: Message, svc: Service) -> bool:
        return bool(message.from_user and svc.is_admin(message.from_user.id)
                    and (message.via_bot or message.forward_origin))


class PostCodeText(Filter):
    """Admin PostBot kodini oddiy matn qilib yuborib qo'ydi (masalan «@PostBot 40599u1my7extx1»)."""

    async def __call__(self, message: Message, svc: Service) -> bool:
        return bool(message.text and not message.via_bot and message.from_user and svc.is_admin(message.from_user.id)
                    and re.search(r"@\w*post\w*bot\s+\S{6,}", message.text, re.I))


@router.message(PostCodeText())
async def post_code_hint(message: Message) -> None:
    m = re.search(r"(@\w+)\s+(\S{6,})", message.text)
    code = f"{m.group(1)} {m.group(2)}" if m else "@PostBot KOD"
    await message.reply(
        "ℹ️ Kod matn bo'lib keldi — post emas.\n\n"
        f"Yozish maydoniga <code>{html.escape(code)}</code> ni yozing va <b>yubormang</b>: "
        "bir soniyada tepada postning o'zi (rasm va tugmalari bilan) chiqadi — <b>o'shani bosing</b>. "
        "Post shu chatga tushadi va bot uni e'lon uchun saqlaydi.")


@router.message(AdminPost())
async def admin_post(message: Message, svc: Service) -> None:
    """Post e'lon uchun saqlanadi: keyin admin paneldan aynan shu ko'rinishda (matn, rasm, tugmalar) yuboriladi."""
    draft = await svc.save_post_draft(message)
    btns = sum(len(r) for r in draft["kb"])
    lost = draft["lost"]
    await message.reply(
        "✅ <b>Post e'lon uchun saqlandi</b>\n\n"
        + (f"Tugmalar: {btns} ta" + (f" ({lost} tasi ko'chmaydi — faqat havolali tugmalar ishlaydi)" if lost else "") + "\n" if btns or lost else "Tugmasiz post\n")
        + "\nAdmin panel → <b>E'lon</b> → «Postbot posti» ni tanlab, auditoriyaga yuboring.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[svc.app_button("📣 E'lon bo'limini ochish", "admin")]])
        if svc.config.webapp_url else None,
    )


@router.message(F.photo | F.document)
async def receipt(message: Message, bot: Bot, svc: Service) -> None:
    order = await svc.db.latest_card_order(message.from_user.id)
    if not order:
        await message.answer("Hozir chek kutilayotgan buyurtma yo'q. Premium o'yinchoqni ilovada tanlang 🎄")
        return
    file_id = message.photo[-1].file_id if message.photo else message.document.file_id
    if not await svc.db.claim_order(order["id"], ("pending",), status="review", receipt=file_id):
        return
    await message.answer(f"🧾 Chek qabul qilindi. Tekshirilgach, {_after(order)} va sizga xabar beramiz.")
    who = html.escape(message.from_user.full_name)
    if message.from_user.username:
        who += f" (@{message.from_user.username})"
    caption = (
        f"💳 <b>Buyurtma #{order['id']}</b>\n{who} · <code>{message.from_user.id}</code>\n"
        f"{logic.PREMIUM_TITLES.get(order['kind'], order['kind'])} — <b>{logic.format_uzs(order['amount'])}</b>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"cpay:ok:{order['id']}"),
        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"cpay:no:{order['id']}"),
    ]])
    for admin in sorted(svc.config.admin_ids):   # cheklar faqat bosh adminlarga
        try:
            if message.photo:
                await bot.send_photo(admin, file_id, caption=caption, reply_markup=kb)
            else:
                await bot.send_document(admin, file_id, caption=caption, reply_markup=kb)
        except TelegramAPIError as exc:
            log.warning("Adminga chek yuborilmadi (%s): %s", admin, exc)


@router.callback_query(F.data.startswith("cpay:"))
async def card_decision(call: CallbackQuery, svc: Service) -> None:
    if not svc.is_boss(call.from_user.id):
        await call.answer()
        return
    _, decision, raw = call.data.split(":")
    order_id = int(raw)
    done = await (svc.approve_order(order_id) if decision == "ok" else svc.reject_order(order_id))
    if not done:
        await call.answer("Bu buyurtma allaqachon ko'rib chiqilgan.", show_alert=True)
        return
    status = "✅ Tasdiqlandi" if decision == "ok" else "❌ Rad etildi"
    await call.answer(status)
    try:
        await call.message.edit_caption(
            caption=(call.message.caption or "") + f"\n\n{status} — {html.escape(call.from_user.first_name)}",
            reply_markup=None,
        )
    except TelegramAPIError:
        pass


@router.callback_query(F.data.startswith("cancel:"))
async def cancel_order(call: CallbackQuery, svc: Service) -> None:
    raw = call.data.split(":", 1)[1]
    order = await svc.db.order(int(raw)) if raw.isdigit() else None
    if not order or order["buyer_id"] != call.from_user.id:
        await call.answer()
        return
    if await svc.db.claim_order(order["id"], ("pending",), status="cancelled"):
        await call.answer("Buyurtma bekor qilindi.")
        try:
            await call.message.edit_reply_markup(reply_markup=None)
        except TelegramAPIError:
            pass
    else:
        await call.answer("Bu buyurtmani endi bekor qilib bo'lmaydi.", show_alert=True)


# ---------------------------------------------------------------------- admin
@router.message(Command("admin"))
async def admin_panel(message: Message, svc: Service) -> None:
    if not svc.is_admin(message.from_user.id) or not svc.config.webapp_url:
        return
    await message.answer("⚙️ Admin panel", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
        svc.app_button("⚙️ Admin panelni ochish", "admin")
    ]]))


@router.message(Command("stats"))
async def stats(message: Message, svc: Service) -> None:
    if not svc.is_admin(message.from_user.id):
        return
    s = await svc.db.stats()
    lines = [
        "📊 <b>Archa statistikasi</b>",
        f"Foydalanuvchilar: <b>{s['users']}</b> (obuna: {s['subscribed']})",
        f"Archalar: <b>{s['trees']}</b>",
        f"Tilaklar: <b>{s['wishes']}</b> (premium: {s['premium']})",
        f"Daromad: <b>{s['stars']} ⭐</b> + <b>{logic.format_uzs(s['uzs'])}</b>",
        f"Tekshiruvdagi cheklar: <b>{s['review']}</b>",
        "",
        "🏆 <b>Eng ko'p odam olib kelganlar</b>",
    ]
    for i, row in enumerate(await svc.db.top_inviters(), 1):
        name = html.escape(row["full_name"] or str(row["user_id"]))
        tag = f" @{row['username']}" if row["username"] else ""
        lines.append(f"{i}. {name}{tag} — {row['n']}")
    await message.answer("\n".join(lines))


@router.message(Command("hide"))
async def hide(message: Message, command: CommandObject, svc: Service) -> None:
    """Shikoyat bo'lsa: /hide <tilak_id> — tilakni archadan olib tashlaydi."""
    if not svc.is_admin(message.from_user.id):
        return
    raw = (command.args or "").strip()
    if not raw.isdigit() or not await svc.db.wish(int(raw)):
        await message.answer("Foydalanish: /hide <tilak raqami>")
        return
    await svc.db.hide_wish(int(raw))
    await message.answer(f"Tilak #{raw} yashirildi.")


@router.message(Command("refund"))
async def refund(message: Message, command: CommandObject, bot: Bot, svc: Service) -> None:
    """/refund <buyurtma_id> — Stars to'lovini qaytaradi (o'yinchoq archada qoladi, kerak bo'lsa /hide)."""
    if not svc.is_admin(message.from_user.id):
        return
    raw = (command.args or "").strip()
    order = await svc.db.order(int(raw)) if raw.isdigit() else None
    if not order or order["method"] != "stars" or order["status"] != "paid" or not order["charge_id"]:
        await message.answer("Foydalanish: /refund <Stars bilan to'langan buyurtma raqami>")
        return
    try:
        await bot.refund_star_payment(order["buyer_id"], order["charge_id"])
    except TelegramAPIError as exc:
        await message.answer(f"Qaytarib bo'lmadi: {html.escape(str(exc))}")
        return
    await svc.db.set_order(order["id"], status="refunded")
    await message.answer(f"Buyurtma #{order['id']} uchun {order['amount']} ⭐ qaytarildi.")


@router.message()
async def fallback(message: Message, svc: Service) -> None:
    user = message.from_user
    await svc.db.upsert_user(user.id, user.full_name, user.username)
    await _welcome(svc, user.id, user.first_name or user.full_name, None)


@router.chat_join_request()
async def join_request(req: ChatJoinRequest, svc: Service) -> None:
    """Yopiq (zayavkali) majburiy kanalga so'rov yuborildi — a'zo hisoblanadi."""
    await svc.join_requested(req.chat.id, req.chat.username, req.from_user.id)


@router.my_chat_member(F.chat.type == ChatType.PRIVATE)
async def bot_status(event: ChatMemberUpdated, svc: Service) -> None:
    """Foydalanuvchi botni blokladi yoki blokdan chiqardi (faqat o'z bot rejimida keladi)."""
    user = event.from_user
    status = event.new_chat_member.status
    if status in (ChatMemberStatus.KICKED, ChatMemberStatus.LEFT):
        await svc.mark_blocked(user.id)
    elif status == ChatMemberStatus.MEMBER:
        await svc.log_joined(user.id, await svc.db.upsert_user(user.id, user.full_name, user.username), "bot")
