"""Oddiy foydalanuvchi uchun handlerlar."""
from __future__ import annotations

import html
from typing import Any

from aiogram import Bot, F, Router
from aiogram.filters import CommandStart, Filter
from aiogram.types import CallbackQuery, ChatJoinRequest, ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Message
from aiogram.enums import ChatMemberStatus, ChatType
from aiogram.exceptions import TelegramAPIError

from bot import texts
from bot.config import Config
from bot.db import Database
from bot.keyboards import main_menu, subscribe_kb
from bot.services import actlog, subscription
from bot.services.buttons import ref_link, share_url
from bot.services.rich import send_rich
from bot.services.contest import has_results, on_user_verified, schedule_text, total_winners, winners_text

router = Router(name="user")


class MenuButton(Filter):
    """Menyu tugmasini admin o'zgartirgan joriy yozuvi (yoki standart yozuvi) bo'yicha taniydi."""

    def __init__(self, key: str) -> None:
        self.key = key

    async def __call__(self, message: Message, db: Database, **_: Any) -> bool:
        return message.text is not None and message.text in (
            texts.get(db, self.key),
            texts.TEXTS[self.key].default,
        )


async def send_welcome(bot: Bot, chat_id: int, db: Database, is_admin: bool, name: str) -> None:
    await send_rich(bot, chat_id, db, "welcome_text", reply_markup=main_menu(db, is_admin), name=html.escape(name))


def contest_state(db: Database) -> str:
    if db.get_bool("contest_drawn"):
        return texts.get(db, "state_drawn")
    if db.get_bool("contest_active"):
        return texts.get(db, "state_active")
    return texts.get(db, "state_inactive")


@router.message(CommandStart())
async def cmd_start(message: Message, bot: Bot, db: Database, is_admin: bool) -> None:
    # Oddiy foydalanuvchi obuna bo'lmagan bo'lsa, middleware faqat kanallarni ko'rsatadi va bu yerga kelmaydi.
    # Admin bloklanmaydi, lekin foydalanuvchi nimani ko'rishini bilishi uchun unga ham avval kanallar ko'rsatiladi.
    if is_admin:
        missing = await subscription.unsubscribed_channels(bot, db, message.from_user.id)
        if missing:
            await send_rich(bot, message.chat.id, db, "sub_prompt", reply_markup=subscribe_kb(db, missing))
            return
    await send_welcome(bot, message.chat.id, db, is_admin, message.from_user.full_name)


@router.callback_query(F.data == "check_sub")
async def check_sub(call: CallbackQuery, bot: Bot, db: Database, is_admin: bool) -> None:
    subscription.invalidate(call.from_user.id)
    # Instagram sahifalarini tekshirib bo'lmaydi — «Tekshirish» bosilgani bajarilgan deb hisoblanadi
    await db.mark_joined(call.from_user.id, [ch.chat_id for ch in await db.channels() if ch.is_instagram])
    missing = await subscription.unsubscribed_channels(bot, db, call.from_user.id, use_cache=False)
    if not is_admin:
        await db.track_subscriptions(call.from_user.id, {ch.chat_id for ch in missing})
        actlog.act(db, call.from_user, "🔎 «Tekshirish» — " + ("hali obuna emas: " + ", ".join(html.escape(ch.title) for ch in missing)
                                                              if missing else "✅ hamma kanalga obuna"))
    if missing:
        await call.answer(texts.get(db, "sub_alert_not_subscribed"), show_alert=True)
        try:
            await call.message.edit_reply_markup(reply_markup=subscribe_kb(db, missing))
        except Exception:  # noqa: BLE001 — klaviatura o'zgarmagan bo'lishi mumkin
            pass
        return
    await call.answer(texts.get(db, "sub_alert_confirmed"))
    try:
        await call.message.delete()
    except Exception:  # noqa: BLE001
        pass
    await on_user_verified(bot, db, call.from_user.id)
    # Salomlashuv faqat obuna tasdiqlangandan keyin keladi
    await send_welcome(bot, call.from_user.id, db, is_admin, call.from_user.full_name)


@router.callback_query(F.data.startswith("alert:"))
async def alert_button(call: CallbackQuery, db: Database) -> None:
    parts = call.data.split(":")
    alert_id = parts[1] if len(parts) > 1 else ""
    text = await db.get_alert(int(alert_id)) if alert_id.isdigit() else None
    if len(parts) == 4 and parts[2].isdigit() and parts[3].isdigit():   # e'lon tugmasi — statistika
        await db.bc_click(int(parts[2]), call.from_user.id, int(parts[3]))
    await call.answer(text or "—", show_alert=True)


@router.message(MenuButton("btn_ref"))
async def my_link(message: Message, bot: Bot, db: Database, bot_username: str) -> None:
    link = ref_link(bot_username, message.from_user.id)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(
                text=texts.get(db, "btn_share"),
                url=share_url(link, texts.get(db, "share_text")),
            )
        ]]
    )
    await send_rich(
        bot, message.chat.id, db, "ref_link_text", reply_markup=kb,
        link=link, required=db.get_int("required_refs"), rule=texts.ref_rule(db),
    )


@router.message(MenuButton("btn_about"))
async def about(message: Message, bot: Bot, db: Database, config: Config) -> None:
    await send_rich(
        bot,
        message.chat.id,
        db,
        "about_text",
        status=contest_state(db),
        required=db.get_int("required_refs"),
        winners=total_winners(db),
        date=schedule_text(db, config),
        prize=texts.get(db, "prize_text"),
        rule=texts.ref_rule(db),
    )


@router.message(MenuButton("btn_winners"))
async def winners(message: Message, bot: Bot, db: Database, is_admin: bool) -> None:
    if not has_results(db):
        # Eski klaviaturada qolgan tugma bosilsa — menyuni yangilab yuboramiz
        await send_rich(bot, message.chat.id, db, "winners_not_yet", reply_markup=main_menu(db, is_admin))
        return
    await send_rich(bot, message.chat.id, db, "winners_header", text=await winners_text(db, db.contest_id))


@router.message()
async def fallback(message: Message, bot: Bot, db: Database, is_admin: bool) -> None:
    """Noma'lum xabar: menyuni (yangilangan tugma yozuvlari bilan) qayta yuboradi."""
    await send_rich(bot, message.chat.id, db, "menu_hint", reply_markup=main_menu(db, is_admin))


# ------------------------------------------------------------ yopiq kanallar
@router.chat_join_request()
async def join_request(req: ChatJoinRequest, db: Database) -> None:
    """Majburiy kanal «so'rov bilan qo'shilish» bo'lsa: so'rov yuborgan odam obuna bo'lgan hisoblanadi
    (so'rovni admin keyin o'zi qabul qiladi yoki qilmaydi)."""
    if any(ch.chat_id == req.chat.id for ch in await db.channels()):
        await db.add_join_request(req.from_user.id, req.chat.id)
        subscription.invalidate(req.from_user.id)
        actlog.act(db, req.from_user, f"📨 yopiq kanalga so'rov yubordi: {html.escape(req.chat.title or '')}")


@router.my_chat_member()
async def bot_added(upd: ChatMemberUpdated, bot: Bot, db: Database, config: Config) -> None:
    """Bot kanalga admin qilinganda — adminlarga kanal ID sini yuboradi (yopiq kanalni qo'shish oson bo'lsin).
    Shaxsiy chatda: foydalanuvchi botni bloklagan / qayta yoqqan."""
    if upd.chat.type == ChatType.PRIVATE:
        if upd.new_chat_member.status == ChatMemberStatus.KICKED:
            actlog.act(db, upd.from_user, "⛔️ botni blokladi")
        elif upd.old_chat_member.status == ChatMemberStatus.KICKED:
            actlog.act(db, upd.from_user, "🔓 botni qayta yoqdi")
        return
    if upd.chat.type not in (ChatType.CHANNEL, ChatType.SUPERGROUP):
        return
    if upd.new_chat_member.status != ChatMemberStatus.ADMINISTRATOR or upd.old_chat_member.status == ChatMemberStatus.ADMINISTRATOR:
        return
    if any(ch.chat_id == upd.chat.id for ch in await db.channels()):
        return
    kind = "ochiq" if upd.chat.username else "yopiq"
    text = (f"📢 Bot <b>{html.escape(upd.chat.title or '')}</b> ({kind}) kanalga admin qilindi.\n\n"
            f"Majburiy obunaga qo'shish uchun admin panel → Kanallar bo'limiga shuni yozing:\n"
            f"<code>{upd.chat.id}</code>")
    if not upd.chat.username:
        text += ("\n\nYopiq kanal uchun ID dan keyin o'z taklif havolangizni ham yozish mumkin:\n"
                 f"<code>{upd.chat.id} https://t.me/+...</code>")
    for admin_id in set(config.admin_ids) | db.db_admins:
        try:
            await bot.send_message(admin_id, text)
        except TelegramAPIError:
            pass


@router.chat_member()
async def channel_member(upd: ChatMemberUpdated, db: Database, config: Config) -> None:
    """Kanalga qo'shildi / kanaldan chiqdi (bot kanalda admin bo'lsa keladi). Har qanday kanalga qo'shilish
    e'lon statistikasi uchun yoziladi; logga — faqat majburiy kanallar."""
    u = upd.new_chat_member.user
    if u.is_bot or u.id in config.admin_ids or not await db.get_user(u.id):
        return   # faqat bot foydalanuvchilari
    out = (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED)
    old, new = upd.old_chat_member.status, upd.new_chat_member.status
    if old in out and new not in out:
        await db.chan_join(u.id, upd.chat.id)
    if not any(ch.chat_id == upd.chat.id for ch in await db.channels()):
        return
    title = html.escape(upd.chat.title or "")
    if new in out and old not in out:
        subscription.invalidate(u.id)
        actlog.act(db, u, f"🚪 kanaldan chiqdi: {title}")
    elif old in out and new not in out:
        actlog.act(db, u, f"➕ kanalga qo'shildi: {title}")
