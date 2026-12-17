"""Admin panel (Mini App): bot sozlamalari — matnlar, adminlar, log kanal, Excel eksport, faollik.

Avval botdagi /admin menyusida bo'lgan hamma narsa shu yerga ko'chirilgan.
"""
from __future__ import annotations

import html
from html.parser import HTMLParser
from typing import TYPE_CHECKING

from aiogram.exceptions import TelegramAPIError
from aiogram.types import FSInputFile, MenuButtonDefault, MenuButtonWebApp, WebAppInfo
from aiohttp import web

from bot import texts
from bot.keyboards import ADMIN_BUTTON
from bot.services import rich
from bot.services.buttons import ButtonParseError, parse_buttons
from bot.services.export import INTERVAL_CHOICES, build_users_file, interval_label

if TYPE_CHECKING:
    from bot.webapp.admin import AdminAPI

ALLOWED_TAGS = {"b", "strong", "i", "em", "u", "ins", "s", "strike", "del", "a", "code", "pre",
                "tg-spoiler", "span", "blockquote"}
TOGGLES = ("bot_enabled", "ref_requires_sub", "check_sub_on_draw", "announce_results", "notify_new_users", "log_actions")
GROUPS = (
    ("Asosiy xabarlar", ("welcome_text", "menu_hint", "bot_disabled", "about_text")),
    ("Obuna", ("sub_prompt", "sub_alert_required", "sub_alert_not_subscribed", "sub_alert_confirmed")),
    ("Takliflar", ("ref_link_text", "share_text", "ref_new", "ref_pool_joined", "rule_no_sub", "rule_with_sub")),
    ("Konkurs", ("prize_text", "state_active", "state_inactive", "state_drawn", "date_schedule", "date_not_set")),
    ("G'oliblar", ("winners_not_yet", "winners_header", "round_header", "winner_line", "winners_none",
                   "results_footer", "winner_dm")),
    ("Tugmalar", ("btn_ref", "btn_about", "btn_winners", "btn_channel", "btn_instagram", "btn_check_sub", "btn_share")),
)


def _ok(**data) -> web.Response:
    return web.json_response({"ok": True, **data})


def _fail(message: str, status: int = 400) -> web.Response:
    return web.json_response({"ok": False, "message": message}, status=status)


class _TagCheck(HTMLParser):
    """Telegram HTML'ini tekshiradi: faqat ruxsat etilgan teglar va ular to'g'ri yopilgan bo'lsin."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.error = ""

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            self.error = self.error or f"<{tag}> tegi ishlatib bo'lmaydi."
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.error = self.error or f"</{tag}> noto'g'ri yopilgan."
            return
        self.stack.pop()


def check_html(text: str) -> str:
    """Xato bo'lsa — o'zbekcha sababi, bo'lmasa bo'sh satr."""
    parser = _TagCheck()
    try:
        parser.feed(text)
        parser.close()
    except Exception:  # noqa: BLE001
        return "Matndagi teglar noto'g'ri."
    if parser.error:
        return parser.error
    if parser.stack:
        return f"<{parser.stack[-1]}> tegi yopilmagan."
    return ""


async def buttons_text(db, key: str) -> str:
    """Saqlangan tugmalarni qayta tahrirlash uchun «Matn - qiymat» ko'rinishiga qaytaradi."""
    rows = rich.get_buttons(db, key) or []
    lines = []
    for row in rows:
        parts = []
        for b in row:
            if b.kind == "url":
                value = b.value
            elif b.kind in ("ref", "bot"):
                value = b.kind
            elif b.kind == "alert":
                value = "alert:" + (await db.get_alert(int(b.value)) or "") if b.value.isdigit() else "alert:"
            else:
                value = f"{b.kind}:{b.value}"
            parts.append(f"{b.text} - {value}")
        lines.append(" | ".join(parts))
    return "\n".join(lines)


class BotSettingsAPI:
    def __init__(self, api: "AdminAPI") -> None:
        self.api = api
        self.bot, self.db, self.config = api.bot, api.db, api.config

    def routes(self, app: web.Application) -> None:
        r = app.router
        r.add_get("/api/admin/activity", self.activity)
        r.add_post("/api/admin/export-users", self.export_users)
        r.add_get("/api/admin/bot", self.bot_settings)
        r.add_post("/api/admin/bot", self.save_bot_settings)
        r.add_post("/api/admin/log-chat", self.set_log_chat)
        r.add_post("/api/admin/log-chat/delete", self.delete_log_chat)
        r.add_post("/api/admin/admins", self.add_admin)
        r.add_post("/api/admin/admins/{id:\\d+}/delete", self.delete_admin)
        r.add_get("/api/admin/texts", self.text_list)
        r.add_get("/api/admin/text/{key:[a-z_]+}", self.text_get)
        r.add_post("/api/admin/text/{key:[a-z_]+}", self.text_save)
        r.add_post("/api/admin/text/{key:[a-z_]+}/reset", self.text_reset)
        r.add_post("/api/admin/text/{key:[a-z_]+}/preview", self.text_preview)

    # --------------------------------------------------------------- faollik
    async def activity(self, request: web.Request) -> web.Response:
        _, err = await self.api._admin(request)
        if err:
            return err
        s = await self.db.stats()
        joins = await self.db.join_stats()
        channels = []
        for ch in await self.db.channels():
            members = None
            if not ch.is_instagram:
                try:
                    members = await self.bot.get_chat_member_count(ch.chat_id)
                except TelegramAPIError:
                    members = None
            total, today = joins.get(ch.chat_id, (0, 0))
            channels.append({"title": ch.title, "members": members, "joined": total, "joined_today": today,
                             "instagram": ch.is_instagram})
        return _ok(
            users=s["users"], active=s["active"], blocked=s["blocked"], today=s["today"],
            dau=s["dau"], wau=s["wau"], mau=s["mau"],
            refs=s["refs_total"], refs_pending=s["refs_pending"], pool=s["pool"], channels=channels,
        )

    async def export_users(self, request: web.Request) -> web.Response:
        user, err = await self.api._admin(request)
        if err:
            return err
        file, total = await build_users_file(self.db, self.config)
        try:
            await self.bot.send_document(
                user.id, file, caption=f"👥 Jami: {total} ta foydalanuvchi\n\nExcel yoki Google Sheets'da ochiladi."
            )
        except TelegramAPIError:
            return _fail("Botga fayl yuborib bo'lmadi. Avval botga /start yozing.")
        return _ok(total=total)

    # ------------------------------------------------------------ sozlamalar
    async def bot_settings(self, request: web.Request) -> web.Response:
        user, err = await self.api._admin(request)
        if err:
            return err
        main = set(self.config.admin_ids)
        admins = []
        for uid in sorted(main) + sorted(self.db.db_admins - main):
            u = await self.db.get_user(uid)
            admins.append({"id": uid, "name": u.full_name if u else "", "username": u.username if u else None,
                           "main": uid in main, "me": uid == user.id})
        log_chat, log_title = self.db.get("log_chat_id"), ""
        if log_chat:
            try:
                log_title = (await self.bot.get_chat(int(log_chat))).title or ""
            except (TelegramAPIError, ValueError):
                log_title = ""
        return _ok(
            toggles={k: self.db.get_bool(k) for k in TOGGLES},
            log_chat=log_chat, log_title=log_title,
            export_interval=self.db.get_int("export_interval"),
            intervals=[{"value": m, "label": interval_label(m)} for m in INTERVAL_CHOICES],
            admins=admins, can_manage=user.id in main,
        )

    async def save_bot_settings(self, request: web.Request) -> web.Response:
        _, err = await self.api._admin(request)
        if err:
            return err
        data = await self.api.w._json(request)
        for key in TOGGLES:
            if key in data:
                await self.db.set(key, bool(data[key]))
        if "export_interval" in data:
            try:
                minutes = int(data["export_interval"])
            except (TypeError, ValueError):
                return _fail("Noto'g'ri qiymat.")
            if minutes not in INTERVAL_CHOICES:
                return _fail("Noto'g'ri qiymat.")
            await self.db.set("export_interval", minutes)
            await self.db.set("export_last_at", "")  # yangi oraliq darhol kuchga kiradi
        return _ok()

    async def set_log_chat(self, request: web.Request) -> web.Response:
        _, err = await self.api._admin(request)
        if err:
            return err
        raw = str((await self.api.w._json(request)).get("ref", "")).strip()
        if raw.startswith("https://t.me/") and "+" not in raw:
            raw = "@" + raw.removeprefix("https://t.me/").strip("/")
        if not raw.lstrip("-").isdigit() and not raw.startswith("@"):
            return _fail("Kanal ID sini (-100...) yoki @username'ini yozing.")
        try:
            sent = await self.bot.send_message(int(raw) if raw.lstrip("-").isdigit() else raw, "✅ Log kanal ulandi.")
        except TelegramAPIError:
            return _fail("Bot bu chatga yoza olmadi — botni u yerga admin qiling.")
        await self.db.set("log_chat_id", sent.chat.id)
        return _ok(title=sent.chat.title or str(sent.chat.id))

    async def delete_log_chat(self, request: web.Request) -> web.Response:
        _, err = await self.api._admin(request)
        if err:
            return err
        await self.db.set("log_chat_id", "")
        return _ok()

    async def add_admin(self, request: web.Request) -> web.Response:
        user, err = await self.api._admin(request)
        if err:
            return err
        if user.id not in self.config.admin_ids:
            return _fail("Adminlarni faqat asosiy adminlar boshqaradi.", 403)
        raw = str((await self.api.w._json(request)).get("id", "")).strip()
        if not raw.isdigit():
            return _fail("Telegram ID raqamini yozing.")
        target = await self.db.get_user(int(raw))
        if not target:
            return _fail("Bu foydalanuvchi botda topilmadi — u avval botga /start bossin.")
        await self.db.add_admin(target.user_id)
        if self.config.webapp_url:
            try:  # yangi adminning chatida «Admin» tugmasi
                await self.bot.set_chat_menu_button(chat_id=target.user_id, menu_button=MenuButtonWebApp(
                    text="Admin", web_app=WebAppInfo(url=self.config.webapp_url + "/#admin")))
            except TelegramAPIError:
                pass
        return _ok(name=target.full_name)

    async def delete_admin(self, request: web.Request) -> web.Response:
        user, err = await self.api._admin(request)
        if err:
            return err
        if user.id not in self.config.admin_ids:
            return _fail("Adminlarni faqat asosiy adminlar boshqaradi.", 403)
        uid = int(request.match_info["id"])
        if uid in self.config.admin_ids:
            return _fail("Asosiy admin .env faylida belgilangan, uni bu yerdan olib bo'lmaydi.")
        await self.db.remove_admin(uid)
        try:
            await self.bot.set_chat_menu_button(chat_id=uid, menu_button=MenuButtonDefault())
        except TelegramAPIError:
            pass
        return _ok()

    # ---------------------------------------------------------------- matnlar
    def _item(self, key: str) -> dict:
        d = texts.TEXTS[key]
        return {"key": key, "title": d.title, "kind": d.kind, "custom": texts.is_custom(self.db, key),
                "media": bool(rich.get_media(self.db, key)), "buttons": bool(rich.get_buttons(self.db, key))}

    async def text_list(self, request: web.Request) -> web.Response:
        _, err = await self.api._admin(request)
        if err:
            return err
        seen: set[str] = set()
        groups = []
        for title, keys in GROUPS:
            items = [self._item(k) for k in keys if k in texts.TEXTS]
            seen.update(k for k in keys)
            groups.append({"title": title, "items": items})
        rest = [self._item(k) for k in texts.ORDER if k not in seen]
        if rest:
            groups.append({"title": "Boshqa", "items": rest})
        return _ok(groups=groups)

    def _key(self, request: web.Request) -> str | None:
        key = request.match_info["key"]
        return key if key in texts.TEXTS else None

    async def text_get(self, request: web.Request) -> web.Response:
        _, err = await self.api._admin(request)
        if err:
            return err
        key = self._key(request)
        if not key:
            return _fail("Matn topilmadi.", 404)
        d = texts.TEXTS[key]
        media = rich.get_media(self.db, key)
        return _ok(
            **self._item(key), text=texts.get(self.db, key), default=d.default, placeholders=list(d.placeholders),
            rich=d.rich, limit=texts.LIMITS[d.kind], media_kind=rich.MEDIA_NAMES[media[0]] if media else "",
            buttons_text=await buttons_text(self.db, key),
        )

    async def text_save(self, request: web.Request) -> web.Response:
        user, err = await self.api._admin(request)
        if err:
            return err
        key = self._key(request)
        if not key:
            return _fail("Matn topilmadi.", 404)
        d = texts.TEXTS[key]
        data = await self.api.w._json(request)
        value = str(data.get("text", "")).strip()
        limit = texts.LIMITS[d.kind]
        if not value or len(value) > limit:
            return _fail(f"Matn 1–{limit} belgi bo'lishi kerak.")
        if d.kind == "html":
            problem = check_html(value)
            if problem:
                return _fail(problem)
        if d.kind == "button":
            if "\n" in value:
                return _fail("Tugma yozuvi bitta qatorda bo'lishi kerak.")
            if key in texts.MENU_BUTTONS:
                others = {texts.get(self.db, k) for k in texts.MENU_BUTTONS if k != key} | {ADMIN_BUTTON}
                if value in others:
                    return _fail("Bu yozuv boshqa menyu tugmasida bor. Boshqasini yozing.")

        buttons = None
        if d.rich and "buttons" in data:
            raw_buttons = str(data.get("buttons") or "").strip()
            if raw_buttons:
                try:
                    buttons = rich.dump_buttons(await parse_buttons(raw_buttons, self.db))
                except ButtonParseError as exc:
                    return _fail(f"Tugmalar: {exc}")
            else:
                buttons = ""

        media = None
        if d.rich and data.get("image"):
            path = self.api._media_path(str(data["image"]))
            if not path:
                return _fail("Rasm topilmadi, qaytadan yuklang.")
            # Rasm Telegram'ga bir marta yuklanadi (adminning o'ziga), keyin file_id bilan yuboriladi
            try:
                msg = await self.bot.send_photo(user.id, FSInputFile(path), caption="🖼 Rasm saqlandi: " + d.title)
            except TelegramAPIError:
                return _fail("Rasmni Telegram'ga yuklab bo'lmadi. Avval botga /start yozing.")
            media = f"photo:{msg.photo[-1].file_id}"

        await self.db.set(key, value)
        if buttons is not None:
            if buttons:
                await self.db.set(rich.buttons_key(key), buttons)
            else:
                await self.db.delete_setting(rich.buttons_key(key))
        if media:
            await self.db.set(rich.media_key(key), media)
        elif d.rich and data.get("remove_media"):
            await self.db.delete_setting(rich.media_key(key))

        notes = []
        missing = [p for p in d.placeholders if "{" + p + "}" not in value]
        if missing:
            notes.append("Ishlatilmagan o'zgaruvchilar: " + ", ".join("{" + p + "}" for p in missing))
        if rich.get_media(self.db, key) and len(value) > rich.CAPTION_LIMIT:
            notes.append(f"Matn {rich.CAPTION_LIMIT} belgidan uzun — rasm va matn alohida xabar bo'lib boradi.")
        if key in texts.MENU_BUTTONS:
            notes.append("Foydalanuvchilar yangi tugmani /start bosganda ko'radi.")
        return _ok(note=" ".join(notes))

    async def text_reset(self, request: web.Request) -> web.Response:
        _, err = await self.api._admin(request)
        if err:
            return err
        key = self._key(request)
        if not key:
            return _fail("Matn topilmadi.", 404)
        for k in (key, rich.media_key(key), rich.buttons_key(key)):
            await self.db.delete_setting(k)
        return _ok()

    async def text_preview(self, request: web.Request) -> web.Response:
        user, err = await self.api._admin(request)
        if err:
            return err
        key = self._key(request)
        if not key:
            return _fail("Matn topilmadi.", 404)
        d = texts.TEXTS[key]
        try:
            if d.rich:
                await rich.send_rich(self.bot, user.id, self.db, key)
            else:
                body = texts.get(self.db, key)
                await self.bot.send_message(user.id, body if d.kind == "html" else html.escape(body))
        except TelegramAPIError as exc:
            return _fail(f"Yuborib bo'lmadi: {exc}")
        return _ok()
