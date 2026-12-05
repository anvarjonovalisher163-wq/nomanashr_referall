"""Bot va veb-API uchun umumiy amallar: obuna, tilak osish, xabarnomalar, 1-yanvardagi ochilish."""
from __future__ import annotations

import asyncio
import html
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from archa.config import Config
from archa.db import Database, now_iso as _now
from archa.logic import PREMIUM_TITLES

log = logging.getLogger(__name__)

_NOT_MEMBER = {ChatMemberStatus.LEFT, ChatMemberStatus.KICKED}
_SUB_TTL = 90  # soniya


@dataclass
class Channel:
    ref: str
    title: str
    url: str


_SETTINGS = {"card_number": "card_number", "card_holder": "card_holder", "channels": "channel_refs"}


def _split_channels(raw: str) -> tuple[str, ...]:
    return tuple(c.strip() for c in raw.replace("\n", ",").split(",") if c.strip())


class Service:
    def __init__(self, bot: Bot | None, db: Database, config: Config, bot_username: str) -> None:
        self.bot = bot
        self.db = db
        self.config = config
        self.bot_username = bot_username
        self._sub_cache: dict[int, float] = {}
        self._channels: list[Channel] | None = None
        # Admin panelidan o'zgaradigan sozlamalar (.env dagilar boshlang'ich qiymat)
        self.card_number = config.card_number
        self.card_holder = config.card_holder
        self.channel_refs: tuple[str, ...] = config.channels

    async def load_settings(self) -> None:
        for key, attr in _SETTINGS.items():
            value = await self.db.get_setting(key, None)
            if value is not None:
                setattr(self, attr, value)
        if isinstance(self.channel_refs, str):
            self.channel_refs = _split_channels(self.channel_refs)

    async def save_settings(self, card_number: str, card_holder: str, channels: str) -> None:
        self.card_number, self.card_holder = card_number, card_holder
        self.channel_refs = _split_channels(channels)
        await self.db.set_setting("card_number", card_number)
        await self.db.set_setting("card_holder", card_holder)
        await self.db.set_setting("channels", ",".join(self.channel_refs))
        self._channels = None
        self._sub_cache.clear()

    def settings(self) -> dict:
        return {"card": self.card_number, "holder": self.card_holder, "channels": ", ".join(self.channel_refs)}

    # ---------------------------------------------------------------- helpers
    def is_admin(self, user_id: int) -> bool:
        return user_id in self.config.admin_ids

    def opened(self, now: datetime | None = None) -> bool:
        return (now or datetime.now(timezone.utc)) >= self.config.open_at

    def tree_link(self, owner_id: int) -> str:
        if self.config.app_name:   # Mini App to'g'ridan-to'g'ri ochiladi (bot chatiga kirmasdan)
            return f"https://t.me/{self.bot_username}/{self.config.app_name}?startapp=t{owner_id}"
        return f"https://t.me/{self.bot_username}?start=t{owner_id}"

    def app_url(self, owner_id: int | None = None) -> str:
        base = self.config.webapp_url + "/"
        return base + (f"?t={owner_id}" if owner_id else "")

    def app_kb(self, text: str, owner_id: int | None = None) -> InlineKeyboardMarkup | None:
        if not self.config.webapp_url:
            return None
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=text, web_app=WebAppInfo(url=self.app_url(owner_id)))
        ]])

    async def send(self, user_id: int, text: str, markup: InlineKeyboardMarkup | None = None) -> bool:
        if self.bot is None:
            log.info("[dev] -> %s: %s", user_id, text)
            return True
        for _ in range(3):
            try:
                await self.bot.send_message(user_id, text, reply_markup=markup)
                return True
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after + 0.5)
            except TelegramForbiddenError:
                await self.db.set_blocked(user_id)
                return False
            except TelegramAPIError as exc:
                log.warning("Xabar yuborilmadi (%s): %s", user_id, exc)
                return False
        return False

    async def send_photo(self, user_id: int, photo: bytes, caption: str,
                         markup: InlineKeyboardMarkup | None = None) -> bool:
        if self.bot is None:
            log.info("[dev] photo -> %s: %s", user_id, caption)
            return True
        try:
            await self.bot.send_photo(user_id, BufferedInputFile(photo, "chek.jpg"), caption=caption, reply_markup=markup)
            return True
        except TelegramAPIError as exc:
            log.warning("Rasm yuborilmadi (%s): %s", user_id, exc)
            return False

    # ------------------------------------------------------------ obuna
    async def channels(self) -> list[Channel]:
        if self._channels is not None:
            return self._channels
        result: list[Channel] = []
        for ref in self.channel_refs:
            title, url = ref, f"https://t.me/{ref.lstrip('@')}" if ref.startswith("@") else ""
            if self.bot is not None:
                try:
                    chat = await self.bot.get_chat(ref)
                    title = chat.title or title
                    if chat.username:
                        url = f"https://t.me/{chat.username}"
                    elif chat.invite_link:
                        url = chat.invite_link
                except TelegramAPIError as exc:
                    log.warning("Kanal ma'lumoti olinmadi (%s): %s", ref, exc)
            result.append(Channel(ref, title, url))
        self._channels = result
        return result

    async def missing_channels(self, user_id: int, fresh: bool = False) -> list[Channel]:
        """Foydalanuvchi obuna bo'lmagan kanallar. Bot kanalda admin bo'lmasa — bloklamaymiz."""
        if self.bot is None or not self.channel_refs or self.is_admin(user_id):
            return []
        if not fresh and time.monotonic() - self._sub_cache.get(user_id, 0) < _SUB_TTL:
            return []
        missing = []
        for ch in await self.channels():
            try:
                member = await self.bot.get_chat_member(ch.ref, user_id)
            except TelegramAPIError as exc:
                log.warning("Obunani tekshirib bo'lmadi (%s): %s", ch.ref, exc)
                continue
            if member.status in _NOT_MEMBER or (
                member.status == ChatMemberStatus.RESTRICTED and not getattr(member, "is_member", True)
            ):
                missing.append(ch)
        if missing:
            self._sub_cache.pop(user_id, None)
        else:
            if len(self._sub_cache) > 50_000:
                self._sub_cache.clear()
            self._sub_cache[user_id] = time.monotonic()
            user = await self.db.get_user(user_id)
            if user and not user["subscribed"]:
                await self.db.set_subscribed(user_id, True)
                await self._notify_referrer(user)
        return missing

    async def _notify_referrer(self, user) -> None:
        ref = user["referrer_id"]
        if not ref:
            return
        name = html.escape(user["full_name"] or "Do'stingiz")
        await self.send(ref, f"🎉 <b>{name}</b> sizning havolangiz orqali qo'shildi!")

    # ------------------------------------------------------------- tilaklar
    async def hang_wish(self, owner_id: int, author_id: int, draft: dict) -> int:
        wish_id = await self.db.add_wish(owner_id, author_id, draft)
        count = await self.db.wish_count(owner_id)
        if draft.get("premium"):
            title = PREMIUM_TITLES.get(draft["kind"], "Premium shar")
            text = (f"✨ Archangizga <b>{title}</b> osildi! Bu tilak 1-yanvarda birinchilardan bo'lib ochiladi.\n"
                    f"Jami tilaklar: <b>{count}</b>")
        else:
            text = f"🎁 Archangizga yangi tilak osildi! Jami: <b>{count}</b>\nUlar 1-yanvar 00:00 da ochiladi."
        if draft.get("riddle_q"):
            text += "\n🔒 Bu tilak topishmoq bilan qulflangan — yechsangiz, hozir o'qiysiz."
        await self.send(owner_id, text, self.app_kb("🎄 Archamni ko'rish"))
        return wish_id

    async def approve_order(self, order_id: int) -> bool:
        """Karta to'lovi tasdiqlandi: shar archaga osiladi, xaridorga xabar."""
        if not await self.db.claim_order(order_id, ("review", "pending"), status="paid", paid_at=_now()):
            return False
        order = await self.db.order(order_id)
        if order["pack_qty"]:
            await self.db.add_credits(order["buyer_id"], order["kind"], order["pack_qty"])
            title = PREMIUM_TITLES.get(order["kind"], "premium shar")
            await self.send(order["buyer_id"],
                            f"✅ Paketingiz faollashdi: <b>{order['pack_qty']} ta {title.lower()}</b>!\n"
                            "Ularni istalgan do'stingiz archasiga osishingiz mumkin — to'lovsiz, darhol.",
                            self.app_kb("🎄 Archani ochish"))
            return True
        wish_id = await self.hang_wish(order["owner_id"], order["buyer_id"], json.loads(order["draft"]))
        await self.db.set_order(order_id, wish_id=wish_id)
        await self.send(order["buyer_id"], "✅ To'lovingiz tasdiqlandi! Sharingiz archaga osildi 🎄",
                        self.app_kb("🎄 Archani ko'rish", order["owner_id"]))
        return True

    async def reject_order(self, order_id: int) -> bool:
        if not await self.db.claim_order(order_id, ("review", "pending"), status="rejected"):
            return False
        order = await self.db.order(order_id)
        await self.send(order["buyer_id"],
                        f"❌ Buyurtma #{order_id} bo'yicha to'lov tasdiqlanmadi. Savol bo'lsa, adminga yozing.")
        return True

    # --------------------------------------------------------------- ochilish
    async def opener_loop(self) -> None:
        """1-yanvar 00:00 da barcha archa egalariga «Archangiz ochildi!» xabari (bir marta)."""
        while True:
            try:
                if self.opened() and await self.db.get_setting("opened_sent") != "1":
                    await self.db.set_setting("opened_sent", "1")
                    await self._broadcast_open()
            except Exception:  # noqa: BLE001
                log.exception("Ochilish xabarida xato")
            await asyncio.sleep(15)

    async def _broadcast_open(self) -> None:
        owners = await self.db.tree_owner_ids()
        log.info("Archalar ochildi: %d ta egaga xabar", len(owners))
        kb = self.app_kb("🎆 Tilaklarni o'qish")
        for i, owner in enumerate(owners):
            count = await self.db.wish_count(owner)
            if count:
                text = f"🎆 <b>Yangi yil muborak!</b>\n\nArchangiz ochildi — sizni <b>{count}</b> ta tilak kutmoqda."
            else:
                text = "🎆 <b>Yangi yil muborak!</b>\n\nArchangiz ochildi. Yangi yilda barcha orzularingiz ushalsin!"
            await self.send(owner, text, kb)
            if i % 25 == 24:
                await asyncio.sleep(1.1)  # Telegram cheklovi: ~30 xabar/soniya
