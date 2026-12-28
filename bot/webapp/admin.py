"""Admin panel API: /api/admin/* — boshqaruv, konkurs, kanallar, e'lon, rasm yuklash.

Faqat adminlar (ADMIN_IDS yoki bazadagi adminlar). Bot sozlamalari, matnlar va adminlar — admin_bot.py.
"""
from __future__ import annotations

import asyncio
import json
import csv
import hashlib
import html
import io
import logging
import re
import secrets
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from aiohttp import web

from bot import texts
from bot.services import subscription
from bot.services.broadcast import BroadcastResult, Pacer, _send_one, run_parallel
from bot.services.buttons import ButtonParseError, build_markup, needs_personal_markup, parse_buttons, spec_target, track_sig, tracked_spec
from bot.services.contest import (
    DATE_FORMAT, draw_at, draw_at_text, has_results, parse_date, results_text, rounds_done, rounds_total,
    announce_round, live_pick, live_state, live_test_pick, schedule_text, test_draw, total_winners,
)
from bot.services.rich import send_rich
from bot.webapp.admin_bot import BotSettingsAPI

if TYPE_CHECKING:
    from bot.webapp.server import WebApp

log = logging.getLogger(__name__)

IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_IMAGE = 5 * 1024 * 1024
SEGMENTS = {
    "all": "Hammaga",
    "unsub": "Kanallarga obuna bo'lmaganlar",
    "noref": "Obuna bo'lgan, hech kimni taklif qilmagan",
    "partial": "Taklif qilgan, lekin {n} taga yetmagan",
    "pool": "Konkurs ishtirokchilari",
}
INSTAGRAM_RE = re.compile(
    r"^(?:https?://)?(?:www\.|m\.)?(?:instagram\.com|instagr\.am)/([A-Za-z0-9._]{1,30})/?(?:\?.*)?$",
    re.IGNORECASE,
)


def _ok(**data) -> web.Response:
    return web.json_response({"ok": True, **data})


def _fail(message: str, status: int = 400) -> web.Response:
    return web.json_response({"ok": False, "message": message}, status=status)


def _format(text: str) -> str:
    """Oddiy matn -> Telegram HTML. **qalin** va _kursiv_ qo'llab-quvvatlanadi."""
    text = html.escape(text.strip())
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text, flags=re.S)
    return re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<i>\1</i>", text, flags=re.S)


def instagram_chat_id(username: str) -> int:
    """Instagram sahifasi uchun barqaror soxta ID (musbat — Telegram kanal ID lari bilan to'qnashmaydi)."""
    return int.from_bytes(hashlib.sha256(username.lower().encode()).digest()[:7], "big")


class AdminAPI:
    def __init__(self, webapp: "WebApp") -> None:
        self.w = webapp
        self.bot, self.db, self.config = webapp.bot, webapp.db, webapp.config
        self.uploads = Path(self.config.db_path).resolve().parent / "uploads"
        self.job: dict | None = None
        self._tasks: set[asyncio.Task] = set()
        self._avatars: dict[int, bytes | None] = {}  # profil rasmlari keshi

    def routes(self, app: web.Application) -> None:
        r = app.router
        r.add_get("/media/{name:[A-Za-z0-9_-]+\\.(?:jpg|png|webp)}", self.media)
        r.add_get("/api/admin/overview", self.overview)
        r.add_get("/api/admin/contest", self.contest)
        r.add_post("/api/admin/contest", self.save_contest)
        r.add_post("/api/admin/contest/toggle", self.toggle_contest)
        r.add_post("/api/admin/contest/test-draw", self.test_draw)
        r.add_get("/api/admin/contest/live", self.live)
        r.add_post("/api/admin/contest/live-pick", self.live_pick)
        r.add_post("/api/admin/contest/live-test-pick", self.live_test_pick)
        r.add_get("/api/admin/avatar/{uid:\\d+}", self.avatar)
        r.add_post("/api/admin/contest/new", self.new_contest)
        r.add_post("/api/admin/contest/export-pool", self.export_pool)
        r.add_post("/api/admin/contest/post", self.post_results)
        r.add_get("/api/admin/channels", self.channels)
        r.add_post("/api/admin/channel", self.add_channel)
        r.add_post("/api/admin/channel/{id:\\d+}/delete", self.delete_channel)
        r.add_post("/api/admin/upload", self.upload)
        r.add_get("/api/admin/audiences", self.audiences)
        r.add_get("/api/admin/broadcast", self.broadcast_status)
        r.add_post("/api/admin/broadcast", self.broadcast)
        r.add_post("/api/admin/broadcast/stop", self.broadcast_stop)
        r.add_get("/api/admin/ad-draft", self.ad_draft)
        r.add_get("/api/admin/broadcasts", self.bc_list)
        r.add_get("/api/admin/broadcasts/{id:\\d+}", self.bc_detail)
        r.add_get("/r/{bid:\\d+}/{btn:\\d+}/{uid:\\d+}/{sig:[0-9a-f]+}", self.bc_redirect)
        r.add_post("/api/admin/ad-draft/delete", self.ad_draft_delete)
        BotSettingsAPI(self).routes(app)

    # ------------------------------------------------------------------ himoya
    async def _admin(self, request: web.Request):
        user = await self.w._user(request)
        if not user:
            return None, _fail("Panelni Telegram ichidan oching.", 401)
        if not self.w._is_admin(user.id):
            return None, _fail("Bu bo'lim faqat adminlar uchun.", 403)
        return user, None

    def _spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _status(self) -> str:
        if self.db.get_bool("contest_drawn"):
            return "drawn"
        return "active" if self.db.get_bool("contest_active") else "paused"

    # --------------------------------------------------------------- boshqaruv
    async def overview(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        s = await self.db.stats()
        when = draw_at(self.db, self.config)
        return _ok(
            contest_id=self.db.contest_id, status=self._status(),
            draw_at=when.isoformat() if when and not self.db.get_bool("contest_drawn") else None,
            rounds=rounds_total(self.db), done=rounds_done(self.db), required=self.db.get_int("required_refs"),
            users=s["users"], today=s["today"], active=s["active"], dau=s["dau"],
            refs=s["refs_total"], refs_pending=s["refs_pending"], pool=s["pool"],
        )

    # ----------------------------------------------------------------- konkurs
    async def _contest_data(self) -> dict:
        db = self.db
        required = db.get_int("required_refs")
        pool = await db.pool(db.contest_id, required)
        rows = await db.winners(db.contest_id)
        won = {r["user_id"] for r in rows}
        when = draw_at(db, self.config)
        channels = [{"chat_id": ch.chat_id, "title": ch.title} for ch in await db.channels() if not ch.is_instagram]
        return {
            "id": db.contest_id, "status": self._status(), "required": required,
            "rounds": rounds_total(db), "done": rounds_done(db), "winners_count": max(db.get_int("winners_count"), 1),
            "total_winners": total_winners(db),
            "draw_at": when.strftime("%Y-%m-%dT%H:%M") if when else "",
            "draw_at_iso": when.isoformat() if when else None,
            "draw_at_text": draw_at_text(db, self.config), "schedule": schedule_text(db, self.config),
            "pool": len(pool), "pool_left": len([u for u in pool if u not in won]),
            "has_results": has_results(db), "last_pool": db.get_int("last_pool_size"),
            "prize_text": texts.get(db, "prize_text"),
            "winners": [{"round": r["round"], "id": r["user_id"], "name": r["full_name"] or str(r["user_id"]),
                         "username": r["username"]} for r in rows],
            "channels": channels,
        }

    async def contest(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        return _ok(**await self._contest_data())

    async def save_contest(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        db, data = self.db, await self.w._json(request)

        def number(key: str, lo: int, hi: int) -> int | None:
            try:
                value = int(data[key])
            except (TypeError, ValueError):
                raise ValueError("Son kiriting.") from None
            if not lo <= value <= hi:
                raise ValueError(f"Qiymat {lo}–{hi} oralig'ida bo'lsin.")
            return value

        note = ""
        try:
            if "required" in data:
                await db.set("required_refs", number("required", 1, 10_000))
            if "winners_count" in data:
                await db.set("winners_count", number("winners_count", 1, 1000))
            if "rounds" in data:
                done = rounds_done(db)
                value = number("rounds", max(done, 1), 365)
                await db.set("rounds", value)
                if done and value == done and not db.get_bool("contest_drawn"):
                    await db.set("contest_drawn", True)
                    await db.set("contest_active", False)
                    note = "Barcha o'yinlar o'tkazilgan — konkurs yakunlandi."
        except ValueError as exc:
            return _fail(str(exc))
        if "draw_at" in data:
            raw = str(data["draw_at"] or "").replace("T", " ")
            when = parse_date(raw, self.config)
            if when is None:
                return _fail("Sana noto'g'ri.")
            if when <= datetime.now(self.config.tz):
                return _fail("Sana kelajakda bo'lishi kerak.")
            await db.set("draw_at", when.strftime(DATE_FORMAT))
        return _ok(note=note, **await self._contest_data())

    async def toggle_contest(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        if self.db.get_bool("contest_drawn"):
            return _fail("Konkurs yakunlangan. Yangi konkurs boshlang.")
        activate = bool((await self.w._json(request)).get("active"))
        if activate:
            when = draw_at(self.db, self.config)
            if not when or when <= datetime.now(self.config.tz):
                return _fail("Avval kelajakdagi sanani belgilang.")
        await self.db.set("contest_active", activate)
        return _ok(**await self._contest_data())

    async def test_draw(self, request: web.Request) -> web.Response:
        """Sinov o'yini: hech narsa saqlanmaydi, xabarlar faqat shu adminga keladi."""
        user, err = await self._admin(request)
        if err:
            return err
        data = await self.w._json(request)
        winners = None
        if isinstance(data.get("winners"), list):
            try:
                winners = [int(x) for x in data["winners"]][:1000]
            except (TypeError, ValueError):
                return _fail("So'rov noto'g'ri.")
        try:
            res = await test_draw(self.bot, self.db, self.config, user.id, winners)
        except TelegramAPIError:
            return _fail("Bot sizga yoza olmadi — botga /start bosing.")
        return _ok(**res)

    async def live(self, request: web.Request) -> web.Response:
        """Jonli o'yin ekrani: joriy kun, tanlanganlar, baraban uchun ismlar."""
        _, err = await self._admin(request)
        if err:
            return err
        return _ok(**await live_state(self.db))

    async def live_pick(self, request: web.Request) -> web.Response:
        """Jonli o'yin: bitta g'olib. Kunning oxirgi g'olibidan keyin e'lon fon rejimida ketadi."""
        _, err = await self._admin(request)
        if err:
            return err
        data = await self.w._json(request)
        try:
            round_no, index = int(data.get("round")), int(data.get("index"))
        except (TypeError, ValueError):
            return _fail("So'rov noto'g'ri.")
        res = await live_pick(self.bot, self.db, self.config, round_no, index)
        if res["status"] == "stale":
            return _fail("Bu g'olib allaqachon tanlangan — sahifa yangilandi.")
        if res["status"] == "empty":
            return _fail("Tanlash uchun ishtirokchi qolmadi.")
        if res.get("finished"):
            self._spawn(announce_round(self.bot, self.db, self.config, res["round"], res["pool"]))
        return _ok(**res)

    async def live_test_pick(self, request: web.Request) -> web.Response:
        """Sinov g'ildiragi: bitta nomzod, hech narsa saqlanmaydi."""
        _, err = await self._admin(request)
        if err:
            return err
        data = await self.w._json(request)
        try:
            exclude = [int(x) for x in data.get("exclude") or []][:1000]
        except (TypeError, ValueError):
            return _fail("So'rov noto'g'ri.")
        res = await live_test_pick(self.bot, self.db, exclude)
        if res["status"] == "empty":
            return _fail("Tanlash uchun ishtirokchi qolmadi.")
        return _ok(**res)

    async def avatar(self, request: web.Request) -> web.Response:
        """Foydalanuvchining Telegram profil rasmi (kichik o'lcham). Rasm yo'q bo'lsa — 404."""
        _, err = await self._admin(request)
        if err:
            return err
        uid = int(request.match_info["uid"])
        if uid not in self._avatars:
            data = None
            try:
                photos = await self.bot.get_user_profile_photos(uid, limit=1)
                if photos.photos:
                    sizes = photos.photos[0]
                    size = next((p for p in sizes if p.width >= 160), sizes[-1])
                    data = (await self.bot.download(size.file_id)).getvalue()
            except TelegramAPIError:
                data = None
            if len(self._avatars) > 3000:
                self._avatars.clear()
            self._avatars[uid] = data
        data = self._avatars[uid]
        if not data:
            raise web.HTTPNotFound()
        return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})

    async def new_contest(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        db = self.db
        await db.set("contest_id", db.contest_id + 1)
        await db.set("contest_active", False)
        await db.set("contest_drawn", False)
        await db.set("round_done", 0)
        await db.set("draw_at", "")
        return _ok(**await self._contest_data())

    async def export_pool(self, request: web.Request) -> web.Response:
        user, err = await self._admin(request)
        if err:
            return err
        rows = await self.db.pool_details(self.db.contest_id, self.db.get_int("required_refs"))
        if not rows:
            return _fail("Hozircha konkurs ishtirokchilari yo'q.")
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=";")
        writer.writerow(["ID", "Ism", "Username", "Takliflar"])
        for r in rows:
            writer.writerow([r["user_id"], r["full_name"], f"@{r['username']}" if r["username"] else "", r["cnt"]])
        file = BufferedInputFile(buffer.getvalue().encode("utf-8-sig"), filename=f"ishtirokchilar_konkurs_{self.db.contest_id}.csv")
        try:
            await self.bot.send_document(user.id, file, caption=f"👥 Konkurs ishtirokchilari: {len(rows)} kishi")
        except TelegramAPIError:
            return _fail("Botga fayl yuborib bo'lmadi. Avval botga /start yozing.")
        return _ok(total=len(rows))

    async def post_results(self, request: web.Request) -> web.Response:
        user, err = await self._admin(request)
        if err:
            return err
        if not has_results(self.db):
            return _fail("G'oliblar hali aniqlanmagan.")
        data = await self.w._json(request)
        text = await results_text(self.db, self.db.contest_id, round_no=rounds_done(self.db) or None)
        if data.get("preview"):
            target: int | str = user.id
        else:
            raw = str(data.get("chat", "")).strip()
            if raw.startswith("https://t.me/") and "+" not in raw:
                raw = "@" + raw.removeprefix("https://t.me/").strip("/")
            if not (raw.lstrip("-").isdigit() or raw.startswith("@")) or len(raw) > 50:
                return _fail("Kanalni tanlang yoki @username / ID yozing.")
            target = int(raw) if raw.lstrip("-").isdigit() else raw
        try:
            await send_rich(self.bot, target, self.db, "winners_header", text=text)
        except TelegramAPIError:
            if data.get("preview"):
                return _fail("Yuborib bo'lmadi — botga /start bosganingizni tekshiring.")
            return _fail("Joylab bo'lmadi — bot kanalda admin va post yozish huquqiga ega ekanini tekshiring.")
        return _ok()

    # ----------------------------------------------------------------- kanallar
    async def channels(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        joins = await self.db.join_stats()
        items = []
        for ch in await self.db.channels():
            admin = members = None
            if not ch.is_instagram:
                try:
                    me = await self.bot.get_chat_member(ch.chat_id, self.bot.id)
                    admin = me.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
                    members = await self.bot.get_chat_member_count(ch.chat_id)
                except TelegramAPIError:
                    admin = False
            total, today = joins.get(ch.chat_id, (0, 0))
            items.append({"id": ch.id, "title": ch.title, "link": ch.invite_link, "instagram": ch.is_instagram,
                          "admin": admin, "members": members, "joined": total, "joined_today": today})
        return _ok(items=items)

    async def add_channel(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        data = await self.w._json(request)
        parts = str(data.get("ref", "")).split()
        if not parts:
            return _fail("Kanal @username'ini, ID sini yoki Instagram havolasini yozing.")
        raw = parts[0].strip()
        extra = " ".join(parts[1:]).strip()

        insta = INSTAGRAM_RE.match(raw)
        if insta and insta.group(1).lower() not in ("p", "reel", "reels", "stories", "explore", "accounts"):
            username = insta.group(1)
            title = (str(data.get("title") or "").strip() or extra or f"Instagram @{username}")[:100]
            await self.db.add_channel(instagram_chat_id(username), title,
                                      f"https://www.instagram.com/{username}/", None, kind="instagram")
            return _ok(title=title)
        if "instagram.com" in raw.lower() or "instagr.am" in raw.lower():
            return _fail("Instagram sahifa havolasi noto'g'ri. Misol: https://instagram.com/sahifa")

        # «https://t.me/+… -100…» tartibida yozilsa ham qabul qilamiz
        if raw.startswith("https://") and extra.lstrip("-").isdigit():
            raw, extra = extra, raw
        if re.match(r"^(https?://)?t\.me/(\+|joinchat/)", raw):
            return _fail("Yopiq kanalni faqat havola bilan topib bo'lmaydi. Botni kanalga admin qiling — bot sizga "
                         "kanal ID sini yuboradi. Keyin shunday yozing: -1001234567890 " + raw)
        custom_link = extra if extra.startswith("https://") else None
        if raw.startswith("https://t.me/") and "+" not in raw:
            raw = "@" + raw.removeprefix("https://t.me/").strip("/")
        if not raw.lstrip("-").isdigit() and not raw.startswith("@"):
            raw = "@" + raw
        ref: int | str = int(raw) if raw.lstrip("-").isdigit() else raw
        try:
            chat = await self.bot.get_chat(ref)
            me = await self.bot.get_chat_member(chat.id, self.bot.id)
        except TelegramAPIError:
            return _fail("Kanal topilmadi yoki bot unga qo'shilmagan.")
        if me.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            return _fail("Bot bu kanalda admin emas. Avval botni kanalga admin qiling.")
        link = custom_link or (f"https://t.me/{chat.username}" if chat.username else chat.invite_link)
        if not link:
            try:
                link = await self.bot.export_chat_invite_link(chat.id)
            except TelegramAPIError:
                return _fail("Taklif havolasini olib bo'lmadi. ID dan keyin havolani ham yozing: -100… https://t.me/+…")
        try:
            base = await self.bot.get_chat_member_count(chat.id)
        except TelegramAPIError:
            base = None
        await self.db.add_channel(chat.id, chat.title or str(chat.id), link, base)
        return _ok(title=chat.title)

    async def delete_channel(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        await self.db.remove_channel(int(request.match_info["id"]))
        return _ok()

    # ----------------------------------------------------------------- rasmlar
    async def upload(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        reader = await request.multipart()
        part = await reader.next()
        if part is None or part.name != "file":
            return _fail("Rasm topilmadi.")
        ext = IMAGE_TYPES.get((part.headers.get("Content-Type") or "").split(";")[0].strip())
        if not ext:
            return _fail("Faqat JPG, PNG yoki WEBP rasm.")
        data = bytearray()
        while chunk := await part.read_chunk(64 * 1024):
            data.extend(chunk)
            if len(data) > MAX_IMAGE:
                return _fail("Rasm 5 MB dan katta.")
        self.uploads.mkdir(parents=True, exist_ok=True)
        name = f"{secrets.token_urlsafe(12)}.{ext}"
        (self.uploads / name).write_bytes(bytes(data))
        return _ok(url=f"/media/{name}")

    async def media(self, request: web.Request) -> web.StreamResponse:
        path = self.uploads / request.match_info["name"]
        if not path.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(path, headers={"Cache-Control": "public, max-age=86400"})

    def _media_path(self, url: str) -> Path | None:
        m = re.fullmatch(r"/media/([A-Za-z0-9_-]+\.(?:jpg|png|webp))", url or "")
        path = self.uploads / m.group(1) if m else None
        return path if path and path.is_file() else None

    # ------------------------------------------------------------------- e'lon
    def _label(self, key: str) -> str:
        return SEGMENTS[key].replace("{n}", str(self.db.get_int("required_refs")))

    async def audiences(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        return _ok(items=[{"key": k, "label": self._label(k), "count": len(await self.db.segment_user_ids(k)),
                           "approx": k == "unsub"} for k in SEGMENTS])

    def _job_view(self) -> dict | None:
        return None if not self.job else {k: v for k, v in self.job.items() if not k.startswith("_")}

    async def broadcast_status(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        return _ok(job=self._job_view())

    async def broadcast(self, request: web.Request) -> web.Response:
        user, err = await self._admin(request)
        if err:
            return err
        if self.job and not self.job["done"]:
            return _fail("Oldingi e'lon hali yuborilmoqda.")
        data = await self.w._json(request)
        segment = data.get("segment")
        if segment not in SEGMENTS:
            return _fail("Kimga yuborishni tanlang.")
        draft = None
        text, image = "", None
        if data.get("source") == "bot":
            draft = self._draft()
            if not draft:
                return _fail("Avval botga /elon deb yozib, e'lon xabarini yuboring.")
        else:
            text = _format(str(data.get("text", "")))
            image = self._media_path(str(data.get("image") or ""))
            if not text and not image:
                return _fail("Xabar matnini yozing.")
            if len(text) > (1000 if image else 3800):
                return _fail("Xabar juda uzun." + (" Rasm bilan 1000 belgigacha." if image else ""))
        rows = None
        if str(data.get("buttons") or "").strip():
            try:
                rows = await parse_buttons(str(data["buttons"]), self.db)
            except ButtonParseError as exc:
                return _fail(f"Tugmalar: {exc}")
        test = bool(data.get("test"))
        ids = [user.id] if test else await self.db.segment_user_ids(segment)
        if not ids:
            return _fail("Bu guruhda hech kim yo'q.")
        self.job = {"segment": self._label(segment), "total": len(ids), "sent": 0, "failed": 0, "blocked": 0,
                    "skipped": 0, "done": False, "test": test, "started": datetime.now().isoformat()}
        recheck = segment == "unsub" and not test
        bid = None
        if not test:
            kind = (draft or {}).get("kind", "text") if draft else ("photo" if image else "text")
            preview = (draft or {}).get("preview", "") if draft else re.sub(r"<[^>]+>", "", text)
            flat = [{"text": b.text, "kind": b.kind, "value": b.value, **await self._btn_chat(b)} for row in (rows or []) for b in row]
            bid = await self.db.bc_create(self._label(segment), kind, preview, flat, len(ids))
        self.job["bid"] = bid
        self._spawn(self._run(ids, text, image, rows, recheck, draft, bid))
        return _ok(job=self._job_view())

    def _draft(self) -> dict | None:
        """Admin botga /elon bilan yozgan xabar (copy_message bilan aynan nusxalanadi)."""
        try:
            d = json.loads(self.db.get("ad_draft") or "null")
        except ValueError:
            return None
        return d if isinstance(d, dict) and d.get("chat_id") and d.get("message_id") else None

    async def ad_draft(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        d = self._draft()
        return _ok(draft={"kind": d.get("kind", "text"), "preview": d.get("preview", ""), "kb": d.get("kb", []),
                          "lost": d.get("lost", 0), "via": d.get("via", "")} if d else None)

    async def ad_draft_delete(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        await self.db.set("ad_draft", "")
        return _ok()

    # ------------------------------------------------------------ e'lon statistikasi
    async def _btn_chat(self, b) -> dict:
        """Tugma Telegram kanaliga olib borsa — kanal ID si (qo'shilganlarni sanash uchun)."""
        if b.kind != "url":
            return {}
        v = b.value.strip()
        m = re.match(r"^https?://t\.me/([A-Za-z0-9_]{4,})/?$", v)
        for ch in await self.db.channels():
            if not ch.is_instagram and ch.invite_link.rstrip("/") == v.rstrip("/"):
                return {"chat": ch.chat_id, "chatTitle": ch.title}
        if m:
            try:
                chat = await self.bot.get_chat("@" + m.group(1))
                if chat.type in ("channel", "supergroup"):
                    me = await self.bot.get_chat_member(chat.id, self.bot.id)
                    return {"chat": chat.id, "chatTitle": chat.title or "",
                            "chatAdmin": me.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)}
            except TelegramAPIError:
                pass
        return {}

    async def bc_redirect(self, request: web.Request) -> web.Response:
        """E'lon tugmasi: bosishni sanaydi va asl manzilga yo'naltiradi."""
        bid, btn, uid = (int(request.match_info[k]) for k in ("bid", "btn", "uid"))
        if not secrets.compare_digest(request.match_info["sig"], track_sig(self.config.bot_token, bid, btn, uid)):
            raise web.HTTPNotFound()
        b = await self.db.bc_get(bid)
        specs = json.loads(b["buttons"]) if b else []
        if not (0 <= btn < len(specs)):
            raise web.HTTPNotFound()
        sp = specs[btn]
        from bot.services.buttons import ButtonSpec
        target = spec_target(ButtonSpec(sp["text"], sp["kind"], sp.get("value", "")), self.w.bot_username, uid)
        if not target.startswith(("https://", "http://", "tg://")):
            raise web.HTTPNotFound()
        try:
            await self.db.bc_click(bid, uid, btn)
        except Exception:  # noqa: BLE001
            log.exception("Bosish saqlanmadi")
        raise web.HTTPFound(target)

    async def bc_list(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        out = []
        for b in await self.db.bc_list():
            chats = {sp["chat"] for sp in json.loads(b["buttons"] or "[]") if sp.get("chat")}
            joined_ids: set[int] = set()
            for c in chats:
                joined_ids |= (await self.db.bc_joined(b["id"], c, b["started_at"]))[0]
            out.append({"joined": len(joined_ids) if chats else None,"id": b["id"], "segment": b["segment"], "kind": b["kind"], "preview": b["preview"][:160],
                        "total": b["total"], "sent": b["sent"], "blocked": b["blocked"], "failed": b["failed"],
                        "skipped": b["skipped"], "stopped": bool(b["stopped"]), "started": b["started_at"],
                        "finished": b["finished_at"], "buttons": len(json.loads(b["buttons"] or "[]")),
                        "clickers": b["clickers"], "clicks": b["clicks"]})
        return _ok(items=out, tracking=bool(self._track_base()))

    async def bc_detail(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        bid = int(request.match_info["id"])
        b = await self.db.bc_get(bid)
        if not b:
            return _fail("E'lon topilmadi.", 404)
        specs = json.loads(b["buttons"] or "[]")
        from bot.services.buttons import ButtonSpec
        st = {r["btn"]: (r["users"], r["clicks"]) for r in await self.db.bc_btn_stats(bid)}
        names = {i: sp["text"] for i, sp in enumerate(specs)}
        raw_clicks = await self.db.bc_clickers(bid)
        by_btn: dict[int, set[int]] = {}
        for r in raw_clicks:
            by_btn.setdefault(r["btn"], set()).add(r["user_id"])
        joined: dict[int, dict] = {}       # tugma -> {all, clicked, ids}
        joined_by_chat: dict[int, set[int]] = {}
        for i, sp in enumerate(specs):
            if sp.get("chat"):
                if sp["chat"] not in joined_by_chat:
                    joined_by_chat[sp["chat"]] = (await self.db.bc_joined(bid, sp["chat"], b["started_at"]))[0]
                ids = joined_by_chat[sp["chat"]]
                joined[i] = {"all": len(ids), "clicked": len(ids & by_btn.get(i, set()))}
        joined_any = set().union(*joined_by_chat.values()) if joined_by_chat else set()
        def person(r):
            return {"id": r["user_id"], "name": r["full_name"] or str(r["user_id"]), "user": r["username"]}
        clickers = [{**person(r), "btn": names.get(r["btn"], f"#{r['btn'] + 1}"), "n": r["n"], "when": r["clicked_at"],
                     "joined": r["user_id"] in joined_by_chat.get(specs[r["btn"]].get("chat") if r["btn"] < len(specs) else None, set())}
                    for r in raw_clicks]
        return _ok(
            item={"id": bid, "segment": b["segment"], "kind": b["kind"], "preview": b["preview"], "total": b["total"],
                  "sent": b["sent"], "blocked": b["blocked"], "failed": b["failed"], "skipped": b["skipped"],
                  "stopped": bool(b["stopped"]), "started": b["started_at"], "finished": b["finished_at"],
                  "leftAfter": await self.db.bc_left_after(bid), "joined": len(joined_any),
                  "hasChannels": bool(joined_by_chat)},
            buttons=[{"text": sp["text"], "kind": sp["kind"],
                      "tracked": tracked_spec(ButtonSpec(sp["text"], sp["kind"], sp.get("value", "")), self.w.bot_username),
                      "users": st.get(i, (0, 0))[0], "clicks": st.get(i, (0, 0))[1],
                      "chat": sp.get("chatTitle") if sp.get("chat") else None, "chatAdmin": sp.get("chatAdmin", True),
                      "joined": joined.get(i, {}).get("all"), "joinedClick": joined.get(i, {}).get("clicked")}
                     for i, sp in enumerate(specs)],
            clickers=clickers,
            blockedUsers=[person(r) for r in await self.db.bc_by_status(bid, "blocked")],
        )

    async def broadcast_stop(self, request: web.Request) -> web.Response:
        """Yuborilayotgan e'lonni to'xtatish: navbatdagi odamdan oldin to'xtaydi, yuborilganlar qoladi."""
        _, err = await self._admin(request)
        if err:
            return err
        if not self.job or self.job["done"]:
            return _fail("Hozir yuborilayotgan e'lon yo'q.")
        self.job["_stop"] = True
        self.job["stopping"] = True
        return _ok(job=self._job_view())

    def _track_base(self) -> str:
        return (self.config.webapp_url or "").split("#")[0].rstrip("/")

    async def _run(self, ids: list[int], text: str, image: Path | None, rows, recheck: bool,
                   draft: dict | None = None, bid: int | None = None) -> None:
        result, job = BroadcastResult(total=len(ids)), self.job
        file_id: list[str] = []
        fixed: InlineKeyboardMarkup | None = None
        track = (bid, self._track_base(), self.config.bot_token) if bid and rows and self._track_base() else None
        if rows and not track and not needs_personal_markup(rows):
            fixed = build_markup(rows, self.w.bot_username)
        log_rows: list[tuple[int, str]] = []
        up_lock = asyncio.Lock()
        pacer = Pacer()

        post_rows = [[InlineKeyboardButton(text=b["text"], url=b["url"], style=b.get("style"),
                                           icon_custom_emoji_id=b.get("icon")) for b in row]
                     for row in (draft or {}).get("kb", [])]

        async def send(uid: int):
            markup = fixed if fixed or not rows else build_markup(rows, self.w.bot_username, uid, track)
            if draft:   # botga yozilgan xabar — shrift, emoji, media bilan aynan nusxa
                if post_rows:   # PostBot posti: o'z tugmalari (ranglari bilan) + panelda qo'shilganlari ostidan
                    markup = InlineKeyboardMarkup(inline_keyboard=post_rows + (markup.inline_keyboard if markup else []))
                await self.bot.copy_message(uid, draft["chat_id"], draft["message_id"], reply_markup=markup)
            elif image:
                if not file_id:   # rasm bir marta yuklanadi, qolganlarga file_id bilan ketadi
                    async with up_lock:
                        if not file_id:
                            msg = await self.bot.send_photo(uid, FSInputFile(image), caption=text or None, reply_markup=markup)
                            if msg.photo:
                                file_id.append(msg.photo[-1].file_id)
                            return
                await self.bot.send_photo(uid, file_id[0], caption=text or None, reply_markup=markup)
            else:
                await self.bot.send_message(uid, text, reply_markup=markup, disable_web_page_preview=True)

        async def flush():
            nonlocal log_rows
            chunk, log_rows = log_rows, []
            if chunk:
                await self.db.bc_sends(bid, chunk)

        async def handle(uid: int):
            if recheck:
                # «Obuna bo'lmaganlar»: yuborishdan oldin qayta tekshiriladi
                missing = await subscription.unsubscribed_channels(self.bot, self.db, uid, use_cache=False)
                await self.db.set_sub_ok(uid, not missing)
                if not missing:
                    result.skipped += 1
                    job.update(skipped=result.skipped)
                    return
            status = await _send_one(self.bot, send, uid, self.db, result, pacer)
            if bid:
                log_rows.append((uid, status))
                if len(log_rows) >= 300:
                    await flush()
            job.update(sent=result.sent, failed=result.failed, blocked=result.blocked)

        def stop() -> bool:
            if job.get("_stop"):
                job["stopped"] = True
                return True
            return False

        try:
            await run_parallel(ids, handle, stop)
        except Exception:  # noqa: BLE001
            log.exception("E'lon yuborishda xatolik")
        finally:
            job["done"] = True
            if bid:
                try:
                    await flush()
                    await self.db.bc_finish(bid, result.sent, result.blocked, result.failed, result.skipped, bool(job.get("stopped")))
                except Exception:  # noqa: BLE001
                    log.exception("E'lon statistikasi saqlanmadi")
