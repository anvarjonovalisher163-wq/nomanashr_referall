"""Mini App: statik sahifa va JSON API (/api/*). Har so'rovda Telegram initData imzosi tekshiriladi."""
from __future__ import annotations

import asyncio
import html
import hashlib
import json
import random
import logging
import re
import secrets
import shutil
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from aiohttp import web

from archa import i18n, logic, quiz
from archa.auth import WebAppUser, validate_init_data
from archa.admin import AdminApi
from archa.payments import Payments
from archa.santa import SantaApi
from archa.service import Service

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"
_RENDER: asyncio.Semaphore | None = None
_RENDER_LOCKS: dict[str, asyncio.Lock] = {}


async def render_limited(fn, *args):
    """Og'ir rasm chizish (PIL) bir vaqtda 2 tadan oshmaydi — ko'p odam kirganda CPU/xotira to'lib, server qotmasin."""
    global _RENDER
    if _RENDER is None:
        _RENDER = asyncio.Semaphore(2)
    async with _RENDER:
        return await asyncio.to_thread(fn, *args)


def render_lock(key: str) -> asyncio.Lock:
    """Bitta rasmni bir vaqtda bir necha kishi so'rasa, faqat bir marta chiziladi."""
    if len(_RENDER_LOCKS) > 5000:
        for k in [k for k, v in _RENDER_LOCKS.items() if not v.locked()]:
            _RENDER_LOCKS.pop(k, None)
    return _RENDER_LOCKS.setdefault(key, asyncio.Lock())
WISHES_PER_HOUR = 30
AUDIO_MAX = 10 * 1024 * 1024
PHOTO_MAX = 6 * 1024 * 1024
VIDEO_MAX = 20 * 1024 * 1024
VIDEO_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}


AUDIO_TYPES = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".webm": "audio/webm"}


async def to_mp3(path: Path) -> Path:
    """Har qanday yozuvni (iPhone mp4, Android webm/ogg) MP3 ga o'giradi — hamma telefonda ijro bo'ladi.
    ffmpeg bo'lmasa yoki xato bo'lsa — asl fayl qaytadi."""
    if path.suffix == ".mp3" or not shutil.which("ffmpeg"):
        return path
    target = path.with_suffix(".mp3")
    if target.is_file():
        return target
    tmp = path.with_suffix(".tmp.mp3")
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vn", "-codec:a", "libmp3lame", "-q:a", "4", str(tmp),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        if await asyncio.wait_for(proc.wait(), 90) == 0 and tmp.is_file() and tmp.stat().st_size > 0:
            tmp.replace(target)
            return target
    except Exception:  # noqa: BLE001
        log.warning("Audio MP3 ga o'girilmadi: %s", path.name)
    tmp.unlink(missing_ok=True)
    return path


def sniff(data: bytes, what: str) -> str | None:
    """Fayl turini «sehrli baytlar»dan aniqlaydi (kengaytmaga ishonilmaydi)."""
    if what == "video":
        if data[4:8] == b"ftyp":
            return "mov" if data[8:10] == b"qt" else "mp4"
        return "webm" if data.startswith(b"\x1a\x45\xdf\xa3") else None
    if what == "photo":
        for magic, ext in ((b"\xff\xd8\xff", "jpg"), (b"\x89PNG", "png")):
            if data.startswith(magic):
                return ext
        return "webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else None
    if data.startswith(b"ID3") or (len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0):
        return "mp3"
    if data[4:8] == b"ftyp":
        return "m4a"
    if data.startswith(b"OggS"):
        return "ogg"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    return None


def ok(**data) -> web.Response:
    return web.json_response({"ok": True, **data})


def fail(code: str, message: str, status: int = 400, **data) -> web.Response:
    return web.json_response({"ok": False, "code": code, "message": message, **data}, status=status)


def order_title(kind: str, pack_qty: int = 0, draft: str | None = None) -> str:
    if kind == "box":
        try:
            g = logic.GIFT_BY_ID.get(int(json.loads(draft or "{}").get("gift")))
        except (TypeError, ValueError):
            g = None
        return f"Sovg'a qutisi: {g[1]}" if g else "Sovg'a qutisi"
    if kind == "tq":
        return "Tabrik qutisi"
    if kind in ("bundle", "tbundle"):   # to'plam — nomi buyurtma ichida
        try:
            return json.loads(draft or "{}").get("title") or "To'plam"
        except ValueError:
            return "To'plam"
    title = logic.PREMIUM_TITLES.get(kind, kind)
    return f"Paket: {pack_qty} × {title.lower()}" if pack_qty else title


GIFT_RE = re.compile(r"g[0-9a-f]{12}")
GROUP_RE = re.compile(r"j[0-9a-f]{12}")
MAX_PENDING_GIFTS = 10


class Api:
    def __init__(self, svc: Service) -> None:
        self.svc = svc
        self.db = svc.db
        self.config = svc.config
        self._rate: dict[int, deque[float]] = defaultdict(deque)
        self.pay = Payments(svc)
        svc.payments = self.pay   # bot (tabriknoma) ham Click/Payme havolalarini oladi
        svc.share_file = self._share_file   # bot kanalga joylashda archa rasmini shu yerdan oladi

    def app(self) -> web.Application:
        app = web.Application(middlewares=[self._headers], client_max_size=22 * 1024 * 1024)
        app.router.add_get("/", self.index)
        app.router.add_static("/static/", STATIC, show_index=False)
        app.router.add_get("/api/state", self.state)
        app.router.add_post("/api/check-sub", self.check_sub)
        app.router.add_post("/api/tree", self.create_tree)
        app.router.add_post("/api/tree/title", self.rename_tree)
        app.router.add_post("/api/tree/delete", self.delete_tree)
        app.router.add_get("/api/card", self.card_state)
        app.router.add_get("/api/quiz/bank", self.quiz_bank)
        app.router.add_get("/api/quiz", self.quiz_state)
        app.router.add_post("/api/quiz", self.quiz_create)
        app.router.add_post("/api/quiz/delete", self.quiz_delete)
        app.router.add_post("/api/quiz/answer", self.quiz_answer)
        app.router.add_post("/api/card", self.card_create)
        app.router.add_post("/api/card/open", self.card_open)
        app.router.add_post("/api/card/toy", self.card_toy)
        app.router.add_get("/api/card/media/{what:audio|photo}", self.card_media)
        app.router.add_get("/api/cards", self.cards_mine)
        app.router.add_get("/api/promo", self.promo_state)
        app.router.add_post("/api/promo", self.promo_claim)
        app.router.add_post("/api/tree/want", self.set_want)
        app.router.add_post("/api/track", self.track)
        app.router.add_post("/api/ping", self.ping)
        app.router.add_post("/api/lang", self.set_lang)
        app.router.add_post("/api/wish", self.create_wish)
        app.router.add_post("/api/write-access", self.write_access)
        app.router.add_post("/api/gift", self.create_gift)
        app.router.add_post("/api/gift/claim", self.claim_gift)
        app.router.add_post("/api/gift/delete", self.delete_gift)
        app.router.add_post("/api/pack", self.buy_pack)
        app.router.add_post("/api/theme", self.theme)
        app.router.add_post("/api/box", self.send_box)
        app.router.add_post("/api/box/{id:\\d+}/open", self.open_box)
        app.router.add_post("/api/wish/{id:\\d+}/riddle", self.riddle)
        app.router.add_post("/api/wish/{id:\\d+}/guess", self.guess)
        app.router.add_post("/api/wish/{id:\\d+}/reply", self.reply)
        app.router.add_post("/api/wish/{id:\\d+}/pick", self.pick)
        app.router.add_post("/api/group/join", self.join_group)
        app.router.add_post("/api/wish/{id:\\d+}/hide", self.hide)
        app.router.add_post("/api/wish/{id:\\d+}/delete", self.delete_own)
        app.router.add_post("/api/media", self.upload_media)
        app.router.add_get("/api/wish/{id:\\d+}/media/{what:audio|photo|video}", self.wish_media)
        app.router.add_get("/api/order/{id:\\d+}", self.order_status)
        app.router.add_post("/api/order/{id:\\d+}/receipt", self.receipt)
        app.router.add_post("/api/order/{id:\\d+}/cancel", self.cancel_order)
        app.router.add_get("/api/admin", self.admin_state)
        app.router.add_get("/api/admin/receipt/{id:\\d+}", self.admin_receipt)
        app.router.add_post("/api/admin/order/{id:\\d+}", self.admin_decide)
        app.router.add_post("/api/admin/wish/{id:\\d+}/hide", self.admin_hide)
        app.router.add_get("/healthz", self.health)
        app.router.add_get("/api/public/stats", self.public_stats)
        app.router.add_get("/themes/{name}", self.theme_file)
        app.router.add_get("/share/{owner:\\d+}.jpg", self.share_image)
        app.router.add_get("/story/{owner:\\d+}.jpg", self.story_image)
        app.router.add_get("/card/{owner:\\d+}.jpg", self.card_image)
        app.router.add_post("/api/share", self.share_prepare)
        app.router.add_post("/api/share/link", self.share_link)
        app.router.add_get("/api/ref", self.ref_state)
        app.router.add_post("/api/ref/claim", self.ref_claim)
        app.router.add_post("/api/region", self.set_region)
        app.router.add_get("/api/regions", self.regions)
        app.router.add_get("/api/contest", self.contest)
        app.router.add_post("/api/letter", self.save_letter)
        app.router.add_post("/api/channel", self.channel_start)
        app.router.add_get("/api/profile", self.profile_state)
        app.router.add_get("/api/profile/photo", self.profile_photo)
        app.router.add_post("/api/profile/photo", self.profile_upload)
        app.router.add_post("/api/profile/frame", self.profile_frame)
        app.router.add_get("/framed/{name}", self.framed_file)
        AdminApi(self).routes(app)
        SantaApi(self).routes(app)
        self.pay.routes(app)
        app.on_startup.append(self._load)
        return app

    async def _load(self, _app: web.Application) -> None:
        await self.svc.load_settings()

    @web.middleware
    async def _headers(self, request: web.Request, handler):
        response = await handler(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif request.path.startswith("/static/img/"):
            response.headers["Cache-Control"] = "public, max-age=604800"
        return response

    async def theme_file(self, request: web.Request) -> web.StreamResponse:
        from archa.custom_themes import FILE_RE
        name = request.match_info["name"]
        path = self.svc.custom.dir() / name
        if not FILE_RE.match(name) or not path.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(path, headers={"Cache-Control": "public, max-age=2592000, immutable"})

    # ------------------------------------------------------------- ulashish
    async def _share_file(self, owner_id: int) -> Path | None:
        """Archa rasmi (kesh: holat o'zgarmasa qayta chizilmaydi)."""
        from archa import share
        tree = await self.db.get_tree(owner_id)
        if not tree:
            return None
        th = self._theme_of(tree)
        live = [dict(w) for w in await self.db.wishes(owner_id) if not w["hidden"]]
        cap = self.svc.tree_cap(th["tree"])
        kinds = [w["kind"] for w in logic.shown_wishes(live, cap)]
        name = f"{owner_id}-{share.key(th['bg'], th['tree'], kinds)}.jpg"
        d = Path(self.config.db_path).resolve().parent / "share"
        d.mkdir(parents=True, exist_ok=True)
        path = d / name
        if path.is_file():
            return path
        async with render_lock(str(path)):
            if path.is_file():
                return path
            return await self._share_render(owner_id, th, kinds, cap, d, path)

    async def _share_render(self, owner_id: int, th: dict, kinds: list[str], cap: int, d: Path, path: Path) -> Path:
        from archa import share
        custom = self.svc.custom

        def src(part: str, tid: str) -> Path:
            return (custom.dir() if custom.catalog_extra(part, tid) else STATIC / "img" / "themes") / f"{part}-{tid}.webp"
        extra = custom.catalog_extra("tree", th["tree"])
        meta = extra.get("meta") or share._builtin_meta()["trees"].get(th["tree"], {"slots": []})
        data = await render_limited(share.render, src("bg", th["bg"]), src("tree", th["tree"]), meta["slots"][:cap], kinds)
        for old in d.glob(f"{owner_id}-*.jpg"):
            old.unlink(missing_ok=True)
        path.write_bytes(data)
        return path

    async def share_image(self, request: web.Request) -> web.StreamResponse:
        path = await self._share_file(int(request.match_info["owner"]))
        if not path:
            raise web.HTTPNotFound()
        return web.FileResponse(path, headers={"Cache-Control": "public, max-age=300"})

    async def _story_file(self, owner_id: int) -> Path | None:
        """Story rasmi (9:16) — archa rasmi, nom yoki bot o'zgarmasa keshdan."""
        from archa import share
        base = await self._share_file(owner_id)
        tree = await self.db.get_tree(owner_id)
        if not base or not tree:
            return None
        count = len([w for w in await self.db.wishes(owner_id) if not w["hidden"]])
        year = self.svc.open_at.astimezone(self.config.tz).year
        tag = hashlib.sha1(f"s1|{base.stem}|{tree['title']}|{count}|{self.svc.bot_username}|{year}".encode()).hexdigest()[:10]
        d = Path(self.config.db_path).resolve().parent / "story"
        d.mkdir(parents=True, exist_ok=True)
        path = d / f"{owner_id}-{tag}.jpg"
        if path.is_file():
            return path
        data = await render_limited(share.render_story, base, tree["title"] or "", count, self.svc.bot_username, year)
        for old in d.glob(f"{owner_id}-*.jpg"):
            old.unlink(missing_ok=True)
        path.write_bytes(data)
        return path

    async def _card_file(self, owner_id: int) -> Path | None:
        """«Do'stlarga yuborish» rasmi — archa rasmi + tilaklar soni; holat o'zgarmasa keshdan."""
        from archa import share
        base = await self._share_file(owner_id)
        if not base:
            return None
        count = len([w for w in await self.db.wishes(owner_id) if not w["hidden"]])
        tag = hashlib.sha1(f"c1|{base.stem}|{count}|{self.svc.bot_username}".encode()).hexdigest()[:10]
        d = Path(self.config.db_path).resolve().parent / "card"
        d.mkdir(parents=True, exist_ok=True)
        path = d / f"{owner_id}-{tag}.jpg"
        if path.is_file():
            return path
        data = await render_limited(share.render_card, base, count, self.svc.bot_username)
        for old in d.glob(f"{owner_id}-*.jpg"):
            old.unlink(missing_ok=True)
        path.write_bytes(data)
        return path

    async def card_image(self, request: web.Request) -> web.StreamResponse:
        path = await self._card_file(int(request.match_info["owner"]))
        if not path:
            raise web.HTTPNotFound()
        return web.FileResponse(path, headers={"Cache-Control": "public, max-age=300"})

    async def story_image(self, request: web.Request) -> web.StreamResponse:
        path = await self._story_file(int(request.match_info["owner"]))
        if not path:
            raise web.HTTPNotFound()
        return web.FileResponse(path, headers={"Cache-Control": "public, max-age=300"})

    async def share_prepare(self, request: web.Request) -> web.Response:
        """Telegram «tayyor xabar»: archa rasmi + «Tilak yozish» tugmasi (WebApp.shareMessage uchun id)."""
        from aiogram.types import InlineQueryResultPhoto
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if self.svc.bot is None or not self.config.webapp_url:
            return fail("share", "Ulashish rasmi mavjud emas.")
        from archa import share
        path = await self._card_file(user.id)
        tree = await self.db.get_tree(user.id)
        if not path or not tree:
            return fail("tree", "Avval archangizni yarating.")
        url = f"{self.config.webapp_url}/card/{user.id}.jpg?v={path.stem.split('-')[-1]}"
        head = share.story_title(tree["title"] or user.first_name or "")
        head = head.replace(" archasi", " Yangi yil archasi") if head.endswith(" archasi") else head
        result = InlineQueryResultPhoto(
            id=f"t{user.id}-{secrets.token_hex(3)}", photo_url=url, thumbnail_url=url,
            caption=f"<b>{html.escape(head)}</b> 🎄\n\n{html.escape(self.svc.text('share'))}", parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✍️ Tilak yozish", url=self.svc.tree_link(user.id), style="success")],
                [InlineKeyboardButton(text="🎄 O'zimga ham archa yaratish", url=self.svc.own_link(), style="primary")],
            ]),
        )
        try:
            msg = await self.svc.bot.save_prepared_inline_message(
                user_id=user.id, result=result, allow_user_chats=True, allow_group_chats=True,
                allow_channel_chats=True)
        except Exception as exc:  # noqa: BLE001 — eski usul (havola) bilan davom etadi
            log.warning("Tayyor xabar saqlanmadi: %s", exc)
            return fail("share", "Ulashish rasmi tayyorlanmadi.")
        return ok(id=msg.id)

    # havola turi (startapp prefiksi) → tugma yozuvi
    _SHARE_BTN = (("g", "🎁 Tilakni ochish"), ("q", "🎁 Qutini ochish"), ("p", "🎁 Sovg'ani olish"),
                  ("j", "✍️ Qo'shilish"), ("t", "✍️ Tilak yozish"))

    async def share_link(self, request: web.Request) -> web.Response:
        """Havolani bot nomidan «tayyor xabar» qilib ulashish (WebApp.shareMessage).
        Telegram'ning ba'zi klonlari (masalan iMe) foydalanuvchi yuborgan t.me havolalarini o'z domeniga
        almashtiradi; bot yaratgan xabar matni va tugmasiga ular tegolmaydi — havola doim t.me bo'lib qoladi."""
        from aiogram.types import InlineQueryResultArticle, InputTextMessageContent, LinkPreviewOptions
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if self.svc.bot is None or not self.svc.bot_username:
            return fail("share", "Ulashib bo'lmadi.")
        try:
            b = await request.json()
        except Exception:  # noqa: BLE001
            b = {}
        link = str(b.get("link") or "").strip()
        text = str(b.get("text") or "").strip()[:400]
        base = f"https://t.me/{self.svc.bot_username}"
        if not (link == base or link.startswith(base + "/") or link.startswith(base + "?")) or len(link) > 200 \
                or any(c in link for c in " <>\"'\n"):
            return fail("link", "Havola noto'g'ri.")
        param = link.split("start=", 1)[1] if "start=" in link else link.split("startapp=", 1)[1] if "startapp=" in link else ""
        btn = next((t for k, t in self._SHARE_BTN if param.startswith(k)), "🎄 Ochish")
        body = (html.escape(text) + "\n\n" if text else "") + html.escape(link)
        result = InlineQueryResultArticle(
            id=f"l{user.id}-{secrets.token_hex(4)}", title=text[:60] or "Archam",
            input_message_content=InputTextMessageContent(
                message_text=body, parse_mode="HTML", link_preview_options=LinkPreviewOptions(is_disabled=True)),
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=btn, url=link)]]),
        )
        try:
            msg = await self.svc.bot.save_prepared_inline_message(
                user_id=user.id, result=result, allow_user_chats=True, allow_group_chats=True,
                allow_channel_chats=True)
        except Exception as exc:  # noqa: BLE001 — frontend oddiy havola bilan davom etadi
            log.warning("Tayyor xabar (havola) saqlanmadi: %s", exc)
            return fail("share", "Ulashib bo'lmadi.")
        return ok(id=msg.id)

    # ------------------------------------------------------ profilimni bezash
    def _pf_dir(self) -> Path:
        d = Path(self.config.db_path).resolve().parent / "profile"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _pf_limited(self, user_id: int) -> bool:
        """Ramka/rasm uchun alohida cheklov (tilak cheklovini yemasin): soatiga 40 ta."""
        if not hasattr(self, "_pf_rate"):
            self._pf_rate: dict[int, deque] = defaultdict(deque)
        q, now = self._pf_rate[user_id], time.monotonic()
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= 40:
            return True
        q.append(now)
        return False

    async def _frames_open(self, user_id: int) -> bool:
        return self.svc.is_admin(user_id) or await self.db.has_paid_premium(user_id)

    BIO_HEADS = {
        "uz": ("🎄 Archamga tilak yozing: ", "🎄 Archamga tilak: "),
        "ru": ("🎄 Напишите пожелание на мою ёлку: ", "🎄 Пожелание на мою ёлку: "),
        "kk": ("🎄 Шыршама тілек жазыңыз: ", "🎄 Шыршама тілек: "),
        "ky": ("🎄 Балатыма каалоо жазыңыз: ", "🎄 Балатыма каалоо: "),
        "kaa": ("🎄 Archama tilek jazıń: ", "🎄 Archama tilek: "),
    }

    def _bio(self, user_id: int, lang: str | None = None) -> str:
        """Bio matni foydalanuvchi tilida; Telegram bio chegarasi — 70 belgi."""
        link = self.svc.tree_link(user_id).removeprefix("https://")
        for head in (*self.BIO_HEADS.get(lang or "uz", self.BIO_HEADS["uz"]), "🎄 "):
            if len(head + link) <= 70:
                return head + link
        return link

    async def _pf_source(self, user_id: int) -> Path | None:
        """Rasm manbai: o'zi yuklagan rasm yoki Telegram profil rasmi (kunda bir marta yangilanadi)."""
        up = self._pf_dir() / f"{user_id}-up.jpg"
        if up.is_file():
            return up
        tg = self._pf_dir() / f"{user_id}-tg.jpg"
        if tg.is_file() and time.time() - tg.stat().st_mtime < 86400:
            return tg
        if self.svc.bot is None:
            return tg if tg.is_file() else None
        try:
            photos = await self.svc.bot.get_user_profile_photos(user_id, limit=1)
            if not photos.total_count or not photos.photos:
                return tg if tg.is_file() else None
            buf = await self.svc.bot.download(photos.photos[0][-1].file_id)
            tg.write_bytes(buf.read())
            return tg
        except Exception as exc:  # noqa: BLE001 — rasm yo'q yoki maxfiy: odam o'zi yuklaydi
            log.info("Profil rasmi olinmadi (%s): %s", user_id, exc)
            return tg if tg.is_file() else None

    async def profile_state(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        src = await self._pf_source(user.id)
        n = await self.db._scalar("SELECT COUNT(DISTINCT user_id) FROM events WHERE event = 'frame'")
        return ok(frames=[{"id": f[0], "title": f[1], "free": f[2]} for f in logic.FRAMES],
                  open=await self._frames_open(user.id), bio=self._bio(user.id, await self.db.get_lang(user.id)), photo=bool(src),
                  uploaded=bool(src and src.name.endswith("-up.jpg")), count=n)

    async def profile_photo(self, request: web.Request) -> web.StreamResponse:
        user = await self._user(request)
        if not user:
            raise web.HTTPUnauthorized()
        src = await self._pf_source(user.id)
        if not src:
            raise web.HTTPNotFound()
        return web.FileResponse(src, headers={"Cache-Control": "no-store"})

    async def profile_upload(self, request: web.Request) -> web.Response:
        """O'z rasmini yuklash (ilova kvadrat qilib kesib, JPEG base64 yuboradi). Bo'sh — o'chirish."""
        import base64
        import io
        from PIL import Image
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if self._pf_limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        data = str((await self._body(request)).get("data") or "")
        up = self._pf_dir() / f"{user.id}-up.jpg"
        if not data:
            up.unlink(missing_ok=True)
            return ok()
        try:
            raw = base64.b64decode(data.split(",", 1)[-1], validate=False)
            if len(raw) > 6_000_000:
                return fail("big", "Rasm juda katta.")
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            w, h = im.size
            side = min(w, h)
            im = im.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2)).resize((800, 800))
            im.save(up, "JPEG", quality=90)
        except Exception:  # noqa: BLE001
            return fail("bad", "Rasmni o'qib bo'lmadi — boshqa rasm tanlang.")
        return ok()

    async def profile_frame(self, request: web.Request) -> web.Response:
        """Tanlangan ramka bilan profil rasmini tayyorlaydi — havola (Telegram downloadFile uchun)."""
        from PIL import Image
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        try:
            frame = logic.FRAME_BY_ID[int((await self._body(request)).get("frame"))]
        except (TypeError, ValueError, KeyError):
            return fail("frame", "Ramka topilmadi.")
        if not frame[2] and not await self._frames_open(user.id):
            return fail("locked", "Bu ramka premium.")
        if self._pf_limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        src = await self._pf_source(user.id)
        if not src:
            return fail("nophoto", "Profil rasmingiz topilmadi — rasm yuklang.")
        fpath = Path(__file__).parent / "static" / "img" / "frames" / f"f{frame[0]:02d}.webp"
        token = secrets.token_hex(6)
        out = self._pf_dir() / f"{user.id}-{token}.jpg"

        def compose() -> None:
            for old in self._pf_dir().glob(f"{user.id}-*.jpg"):
                if not old.name.endswith(("-up.jpg", "-tg.jpg")):
                    old.unlink(missing_ok=True)
            base = Image.open(src).convert("RGB")
            w, h = base.size
            side = min(w, h)
            base = base.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2)).resize((800, 800))
            canvas = base.convert("RGBA")
            canvas.alpha_composite(Image.open(fpath).convert("RGBA").resize((800, 800)))
            canvas.convert("RGB").save(out, "JPEG", quality=92)

        await asyncio.to_thread(compose)
        await self.db.track(user.id, "frame", str(frame[0]), self._day())
        base_url = self.config.webapp_url or ""
        return ok(url=f"{base_url}/framed/{user.id}-{token}.jpg")

    async def framed_file(self, request: web.Request) -> web.StreamResponse:
        name = request.match_info["name"]
        if not re.fullmatch(r"\d+-[0-9a-f]{12}\.jpg", name):
            raise web.HTTPNotFound()
        path = self._pf_dir() / name
        if not path.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(path, headers={"Cache-Control": "public, max-age=3600",
                                               "Content-Disposition": "attachment; filename=archa-profil.jpg"})

    async def health(self, _: web.Request) -> web.Response:
        return web.Response(text="ok")

    async def index(self, _: web.Request) -> web.Response:
        return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    # ------------------------------------------------------------------ auth
    async def _user(self, request: web.Request, referrer: int | None = None, start: str | None = None) -> WebAppUser | None:
        header = request.headers.get("Authorization", "")
        user = None
        if self.config.dev and header.startswith("dev "):
            uid, _, name = header[4:].partition(":")
            if uid.isdigit():
                user = WebAppUser(int(uid), name or f"User {uid}", "", None, request.headers.get("X-Dev-Start", ""))
        else:
            init_data = header[4:] if header.startswith("tma ") else ""
            user = validate_init_data(init_data, self.config.bot_token)
        if user:
            self.svc.touch(user.id, "app")
            await self._remember(user, referrer, start)
        return user

    async def _remember(self, user: WebAppUser, referrer: int | None, start: str | None = None) -> None:
        """Foydalanuvchini bazaga yozadi — faqat yangi bo'lsa yoki ismi o'zgargan bo'lsa (har so'rovda emas):
        yangi yil kechasi minglab so'rovda SQLite yozuvlari navbatga tizilib qolmasin."""
        key = (user.full_name, user.username)
        if self.svc.seen.get(user.id) == key:
            return
        sp = user.start_param or start or ""
        source = logic.ad_source(sp) or logic.card_source(sp) or logic.quiz_source(sp)
        if source and source.startswith("q") and not referrer:   # tabrik qutisi: taklif qilgan — quti egasi
            card = await self.db.card(source)
            referrer = card["owner_id"] if card else None
        status = await self.db.upsert_user(user.id, user.full_name, user.username, referrer, source)
        if status:
            how = ("ilova · tabrik qutisi" if source.startswith("q") else "ilova · test havolasi" if source.startswith("m")
                   else f"ilova · reklama #{source[2:]}") if source else "ilova"
            await self.svc.log_joined(user.id, status, how if status == "new" else "ilova")
        if len(self.svc.seen) > 200_000:
            self.svc.seen.clear()
        self.svc.seen[user.id] = key

    async def _body(self, request: web.Request) -> dict:
        try:
            data = await request.json()
        except Exception:  # noqa: BLE001
            return {}
        return data if isinstance(data, dict) else {}

    def _limited(self, user_id: int) -> bool:
        q = self._rate[user_id]
        now = time.monotonic()
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= WISHES_PER_HOUR:
            return True
        q.append(now)
        return False

    async def _sub_error(self, user_id: int) -> web.Response | None:
        missing = await self.svc.missing_channels(user_id)
        if not missing:
            return None
        return fail("sub", "Avval kanalga obuna bo'ling", status=403,
                    channels=[{"title": c.title, "url": c.url} for c in missing])

    # ----------------------------------------------------------------- state
    def _catalog(self) -> dict:
        prices = self.svc.prices
        return {
            "free": list(logic.FREE_KINDS),
            "premium": [
                {"kind": k, "title": logic.PREMIUM_TITLES[k], "stars": prices[k].stars, "uzs": prices[k].uzs,
                 "perks": list(logic.PERKS[k]), "about": logic.PERK_LABELS[k]}
                for k in sorted(logic.PREMIUM_KINDS, key=lambda k: prices[k].uzs)   # arzonidan qimmatiga
            ],
            "advice": [{"kind": k, "label": v} for k, v in logic.ADVICE_KINDS.items()],
            "card": self.can_pay(),          # biror to'lov usuli bor
            "online": self.pay.methods(),    # click | payme — avtomatik
            "packs": [
                {"id": p.id, "kind": p.kind, "title": logic.PREMIUM_TITLES[p.kind], "qty": p.qty, "uzs": p.uzs,
                 "full": p.qty * prices[p.kind].uzs}
                for p in self.svc.packs
            ] if self.can_pay() else [],
            "bundles": [
                {"id": b["id"], "title": b["title"], "uzs": b["uzs"], "full": self.svc.bundle_full(b["items"]),
                 "qty": sum(b["items"].values()),
                 "items": [{"kind": k, "qty": q, "title": logic.PREMIUM_TITLES[k]} for k, q in b["items"].items()]}
                for b in self.svc.get_bundles()
            ] if self.can_pay() else [],
            "themeBundles": self.svc.theme_bundle_pct() if self.can_pay() else {},
            "boxes": {
                "tiers": [{"id": t, "uzs": u, "look": look, "pts": logic.wish_points(u)}
                          for t, (u, look) in logic.BOX_TIERS.items()],
                "gifts": [{"id": i, "title": n, "tier": t, "ok": a} for i, n, t, a in logic.GIFTS],
            } if self.can_pay() else None,
            "stars": False,   # Telegram Stars o'chirilgan — to'lov faqat karta orqali
            "themes": {
                part: [{"id": tid, "title": title, "premium": paid, **self.svc.custom.catalog_extra(part, tid),
                        **({"cap": self.svc.tree_cap(tid)} if part == "tree" else {}),
                        **({"stars": prices[f"{part}:{tid}"].stars, "uzs": prices[f"{part}:{tid}"].uzs} if paid else {})}
                       for tid, title, paid in items]
                for part, items in logic.all_themes().items()
            },
        }

    async def _tree_view(self, owner_id: int, viewer_id: int, preview: bool = False) -> dict | None:
        tree = await self.db.get_tree(owner_id)
        if not tree:
            return None
        is_owner = owner_id == viewer_id
        items = []
        # Tilaklarni ochib o'qish uchun majburiy kanallar (00:00 dan keyin): obuna bo'lmaguncha matn berilmaydi
        read_sub = await self.svc.missing_channels(viewer_id, scope="read") if is_owner and not preview else []
        for w in await self.db.wishes(owner_id):
            if w["hidden"]:
                continue
            visible = is_owner and self.svc.wish_open(w, preview)
            if visible and read_sub:
                visible = False
                sub_lock = True
            else:
                sub_lock = False
            item = {
                "id": w["id"], "kind": w["kind"], "premium": bool(w["premium"]),
                "riddle": bool(w["riddle_q"]) and not w["unlocked_at"], "mine": w["author_id"] == viewer_id,
                "open": visible, "perks": list(logic.PERKS.get(w["kind"], ())),
            }
            if sub_lock:
                item["subLock"] = True
            if w["open_on"]:
                item["openOn"] = w["open_on"]
            if w["author_id"] == viewer_id and not is_owner:   # muallif o'z tilagini ko'radi va o'chira oladi
                item["text"] = w["text"]
                if w["group_code"]:
                    item["groupLink"] = self.svc.group_link(w["group_code"])
                    item["groupCount"] = len(await self.db.group_lines(w["id"]))
                if w["ask"] and w["pick"]:   # uzuk: do'sti qaysi javobni tanlagani
                    item["picked"] = json.loads(w["ask"])["a"][w["pick"] - 1]
            if is_owner and w["riddle_q"] and not visible:
                item["riddleQ"] = w["riddle_q"]
                item["triesLeft"] = max(0, logic.RIDDLE_TRIES - w["riddle_tries"])
            if visible:
                item.update(
                    text=w["text"], author=w["author_name"],
                    advice={"kind": w["advice_kind"], "label": logic.ADVICE_KINDS.get(w["advice_kind"] or "", ""),
                            "text": w["advice_text"]} if w["advice_text"] else None,
                    audio=bool(w["audio"]), photo=bool(w["photo"]),
                    photos=len(w["photo"].split(",")) if w["photo"] else 0, video=bool(w["video"]),
                )
                await self._extras(w, item)
            items.append(item)
        proof = None
        if not is_owner:   # ijtimoiy isbot: nechta premium o'yinchoq osilgan, oxirgisi qachon
            n, last = await self.db.premium_proof(owner_id)
            proof = {"premium": n, "last": last} if n else None
        reviewing = [] if is_owner else [logic.PREMIUM_TITLES.get(k, "Sovg'a qutingiz" if k == "box" else k)
                                         for k in await self.db.reviewing(viewer_id, owner_id)]
        boxes = [self._box_view(b, viewer_id, is_owner, preview) for b in await self.db.boxes(owner_id)]
        return {
            "reviewing": reviewing,
            "want": tree["want"] if tree["want"] in logic.PREMIUM_KINDS else None, "proof": proof,
            "readSub": [{"title": c.title, "url": c.url} for c in read_sub],
            "owner": owner_id, "title": tree["title"], "isMine": is_owner, "count": len(items),
            "link": self.svc.tree_link(owner_id), "ornaments": items,
            "theme": self._theme_of(tree), "boxes": boxes,
            "quiz": await self._quiz_summary(owner_id, viewer_id),
        }

    def _box_view(self, b, viewer_id: int, is_owner: bool, preview: bool = False) -> dict:
        """Quti: hamma ko'radi (rangi — narxi); kimdan ekani — egasi va yuboruvchiga;
        ichidagi sovg'a — yuboruvchiga darhol, egasiga ochilgandan keyin."""
        mine = b["sender_id"] == viewer_id and not is_owner
        item = {"id": b["id"], "tier": b["tier"], "mine": mine, "opened": bool(b["opened_at"]),
                "canOpen": is_owner and not b["opened_at"] and (self.svc.opened() or preview)}
        if is_owner or mine:
            item["from"] = b["sender_name"] or "Do'stingiz"
        if mine or (is_owner and b["opened_at"]):
            g = logic.GIFT_BY_ID.get(b["gift"])
            item.update(gift=b["gift"], title=g[1] if g else "Sovg'a", note=b["note"])
        return item

    async def _extras(self, w, item: dict) -> None:
        """Ochilgan tilakning yangi o'yinchoq imkoniyatlari: sirli muallif, jamoa qatorlari, bashorat."""
        kind = w["kind"]
        if logic.has_perk(kind, "fortune"):
            item["fortune"] = logic.fortune(w["id"])
        if w["group_code"]:
            item["group"] = [{"name": g["name"], "text": g["text"]} for g in await self.db.group_lines(w["id"])]
        if w["story"]:   # medalyon: har bir surat sanasi va izohi
            item["story"] = json.loads(w["story"])
        if w["ask"]:
            ask = json.loads(w["ask"])
            item["ask"] = {"q": ask["q"], "a": ask["a"], "pick": w["pick"]}
        if logic.has_perk(kind, "reply"):
            item["reply"] = w["reply"]
            item["canReply"] = not w["reply"] and not w["reply_of"]
        if w["reply_of"]:
            item["isReply"] = True
        if logic.has_perk(kind, "mystery") and w["author_name"]:
            left = max(0, logic.MYSTERY_TRIES - w["guess_tries"])
            if w["guessed"] or not left:
                item["mystery"] = {"done": True, "guessed": bool(w["guessed"])}
            else:
                item["author"] = None
                item["mystery"] = {"done": False, "triesLeft": left, "options": await self._mystery_options(w)}

    async def _mystery_options(self, w) -> list[str]:
        real = w["author_name"]
        rnd = random.Random(w["id"])
        pool = [n for n in await self.db.tree_author_names(w["owner_id"]) if n and n != real]
        rnd.shuffle(pool)
        extra = [n for n in await self.db.recent_names() if n and n != real and n not in pool]
        rnd.shuffle(extra)
        names = []
        for n in pool + extra + list(logic.MYSTERY_NAMES):
            n = n[:40]
            if n != real and n not in names:
                names.append(n)
            if len(names) == 3:
                break
        names.append(real)
        rnd.shuffle(names)
        return names

    async def guess(self, request: web.Request) -> web.Response:
        """Sirli o'yinchoq: egasi kim yozganini topadi (3 urinish)."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        wish = await self._own_wish(request, user)
        if not wish or not logic.has_perk(wish["kind"], "mystery") or not self.svc.wish_open(wish):
            return fail("wish", "Tilak topilmadi.", status=404)
        left = logic.MYSTERY_TRIES - wish["guess_tries"]
        if wish["guessed"] or left <= 0:
            return ok(correct=bool(wish["guessed"]), triesLeft=0, author=wish["author_name"])
        name = str((await self._body(request)).get("name", ""))
        correct = name == wish["author_name"]
        await self.db.guess(wish["id"], correct)
        left = 0 if correct else left - 1
        return ok(correct=correct, triesLeft=left, author=wish["author_name"] if correct or not left else None)

    async def reply(self, request: web.Request) -> web.Response:
        """Sevgi maktubi: egasi bir marta javob yozadi. Muallifning archasi bo'lsa — unga maktub bo'lib osiladi
        (bepul), bo'lmasa bot orqali xat bo'lib boradi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        wish = await self._own_wish(request, user)
        if not wish or wish["hidden"] or not logic.has_perk(wish["kind"], "reply") or not self.svc.wish_open(wish):
            return fail("wish", "Tilak topilmadi.", status=404)
        if wish["reply"] or wish["reply_of"]:
            return fail("done", "Bu maktubga javob yozilgan.")
        text = logic.clean_text((await self._body(request)).get("text"), logic.MAX_REPLY)
        if len(text) < 3:
            return fail("text", "Javobingizni yozing.")
        if logic.has_bad_words(text):
            return fail("bad", "Matnda nojo'ya so'z bor. Iltimos, samimiy yozing 🙂")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin urinib ko'ring.", status=429)
        if not await self.db.set_reply(wish["id"], text):
            return fail("done", "Bu maktubga javob yozilgan.")
        name = (user.first_name or user.full_name)[:40]
        author = wish["author_id"]
        hung = False
        if await self.db.get_tree(author):
            await self.db.add_wish(author, user.id, {
                "author_name": name, "kind": "maktub", "premium": True, "text": text, "reply_of": wish["id"]})
            hung = True
            await self.svc.log(f"💌 <b>Maktubga javob:</b> {await self.svc.who(user.id)} → {await self.svc.who(author)}"
                               + self.svc.wish_quote({"text": text}))
            await self.svc.send(author, f"💌 <b>{html.escape(name)}</b> maktubingizga javob yozdi — "
                                        "javob archangizga maktub bo'lib osildi!", self.svc.app_kb("💌 Javobni o'qish"))
        else:
            await self.svc.send(author, f"💌 <b>{html.escape(name)}</b> maktubingizga javob yozdi:\n\n"
                                        f"<i>{html.escape(text)}</i>", self.svc.app_kb("🎄 Archa yaratish"))
        return ok(reply=text, hung=hung)

    async def pick(self, request: web.Request) -> web.Response:
        """Savol uzugi: egasi ikki javobdan birini tanlaydi, muallifga darhol xabar boradi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        wish = await self._own_wish(request, user)
        if not wish or wish["hidden"] or not wish["ask"] or not self.svc.wish_open(wish):
            return fail("wish", "Tilak topilmadi.", status=404)
        try:
            n = int((await self._body(request)).get("n"))
        except (TypeError, ValueError):
            n = 0
        if n not in (1, 2):
            return fail("pick", "Javobni tanlang.")
        if wish["pick"] or not await self.db.set_pick(wish["id"], n):
            return fail("done", "Javob allaqachon tanlangan.")
        ask = json.loads(wish["ask"])
        name = (user.first_name or user.full_name)[:40]
        await self.svc.send(wish["author_id"],
                            f"💍 <b>{html.escape(name)}</b> savolingizga javob berdi!\n\n"
                            f"❓ {html.escape(ask['q'])}\n💬 <b>{html.escape(ask['a'][n - 1])}</b>",
                            self.svc.app_kb("🎄 Archani ochish"))
        return ok(pick=n)

    # ------------------------------------------------------------------ jamoa
    async def _group_info(self, code: str, user_id: int) -> dict | None:
        if not GROUP_RE.fullmatch(code):
            return None
        wish = await self.db.wish_by_group(code)
        if not wish or wish["hidden"]:
            return None
        tree = await self.db.get_tree(wish["owner_id"])
        lines = await self.db.group_lines(wish["id"])
        mine = next((g["text"] for g in lines if g["user_id"] == user_id), None)
        return {"code": code, "link": self.svc.group_link(code), "kind": wish["kind"], "to": tree["title"] if tree else "", "owner": wish["owner_id"],
                "author": wish["author_name"] or "Do'stingiz", "count": len(lines), "max": logic.group_max(wish["kind"]),
                "duo": logic.has_perk(wish["kind"], "duo"),
                "mine": mine, "isAuthor": wish["author_id"] == user_id, "isOwner": wish["owner_id"] == user_id,
                "closed": self.svc.opened() or len(lines) >= logic.group_max(wish["kind"])}

    async def join_group(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        code = str(body.get("code", ""))
        wish = await self.db.wish_by_group(code) if GROUP_RE.fullmatch(code) else None
        if not wish or wish["hidden"]:
            return fail("group", "Jamoaviy tilak topilmadi.", status=404)
        if wish["owner_id"] == user.id:
            return fail("owner", "Bu tilak sizga atalgan — 1-yanvargacha sabr qiling 🙂")
        if wish["author_id"] == user.id:
            return fail("author", "Siz bu tilakning muallifisiz — havolani do'stlaringizga yuboring.")
        if self.svc.opened():
            return fail("closed", "Archalar ochildi — endi qo'shib bo'lmaydi.")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin urinib ko'ring.", status=429)
        text = logic.clean_text(body.get("text"), logic.MAX_GROUP_LINE)
        if len(text) < 3:
            return fail("text", "Bir-ikki og'iz tilak yozing.")
        if logic.has_bad_words(text):
            return fail("bad", "Matnda nojo'ya so'z bor. Iltimos, tilakni samimiy yozing 🙂")
        most = logic.group_max(wish["kind"])
        if len(await self.db.group_lines(wish["id"])) >= most:
            return fail("full", "Bu tilakka juftingiz allaqachon qo'shilgan." if most == 1
                        else f"Bu tilakka allaqachon {most} kishi qo'shilgan.")
        if not await self.db.add_group_line(wish["id"], user.id, (user.first_name or user.full_name)[:40], text):
            return fail("joined", "Siz allaqachon qo'shilgansiz.")
        await self.svc.log(f"👥 <b>Guruh tilagiga qo'shildi:</b> {await self.svc.who(user.id)} → "
                           f"{await self.svc.who(wish['owner_id'])} archasi" + self.svc.wish_quote({"text": text}))
        return ok(group=await self._group_info(code, user.id))

    @staticmethod
    def _theme_of(tree) -> dict:
        out = dict(logic.DEFAULT_THEME)
        for part, col in (("bg", "bg"), ("tree", "style")):
            if tree[col] and logic.theme_item(f"{part}:{tree[col]}"):
                out[part] = tree[col]
        return out

    async def state(self, request: web.Request) -> web.Response:
        target = request.query.get("t", "")
        target_id = int(target) if target.isdigit() else None
        # Kimning archasi orqali kelgan bo'lsa — o'sha taklif qilgan (faqat yangi foydalanuvchiga yoziladi)
        if not target_id and (m := request.query.get("m", "")).isdigit():   # test havolasi orqali kelgan
            target_id = int(m)
        referrer = target_id if target_id and await self.db.get_tree(target_id) else None
        if not referrer and (qc := self._card_code(request.query.get("q"))):   # tabrik qutisi orqali kelgan
            card = await self.db.card(qc)
            referrer = card["owner_id"] if card else None
        quiz_src = f"m{request.query['m']}" if request.query.get("m", "").isdigit() else None
        user = await self._user(request, referrer, request.query.get("q") or quiz_src)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        # Majburiy kanal: obuna bo'lmaguncha ilovaning hech narsasi ko'rinmaydi (archalar ham)
        if missing := await self.svc.missing_channels(user.id):
            tree = await self.db.get_tree(target_id) if target_id and target_id != user.id else None
            return ok(sub={"channels": [{"title": c.title, "url": c.url} for c in missing],
                           "tree": tree["title"] if tree else None},
                      me={"id": user.id, "name": user.first_name or user.full_name, "admin": False},
                      bot=self.svc.bot_username)
        # Sinov: admin o'z archasini 1-yanvardagidek ochilgan holda ko'radi (boshqalarga ta'sir qilmaydi)
        preview = request.query.get("preview") == "1" and self.svc.is_admin(user.id)
        my_tree = await self._tree_view(user.id, user.id, preview)
        view = await self._tree_view(target_id, user.id) if target_id and target_id != user.id else None
        if view:
            await self.db.visit(user.id, target_id)
        free_used = bool(view) and await self.db.free_wish_exists(target_id, user.id)
        gift = await self._gift_info(request.query.get("g", ""), user.id) if request.query.get("g") else None
        group = await self._group_info(request.query.get("j", ""), user.id) if request.query.get("j") else None
        sale = await self.svc.sale_for(user.id)
        total = await self._total_wishes()
        return ok(
            total=total if self.svc.total_on and total >= self.total_min else None,
            sale={"pct": sale, "until": self.svc.sale_until.isoformat() if self.svc.sale_until else None,
                  "first": self.svc.sale_first} if sale else None,
            gift=gift, group=group, capsule=self.svc.capsule_range(), gifts=await self._gifts(user.id),
            me={"id": user.id, "name": user.first_name or user.full_name, "admin": self.svc.is_admin(user.id),
                "poster": user.id in self.svc.posters and not self.svc.is_admin(user.id),
                "credits": await self.db.credits(user.id), "themes": sorted(await self.db.owned_themes(user.id)),
                "free": self.svc.is_admin(user.id), "lang": await self.db.get_lang(user.id),
                "langAsked": await self.db.lang_asked(user.id),
                **await self._me_extra(user.id)},
            now=datetime.now(timezone.utc).isoformat(), openAt=self.svc.open_at.isoformat(), shareText=self.svc.text("share"),
            music={"tracks": ["/music?v=" + t["f"] for t in self.svc.music_tracks],
                   "volume": self.svc.music_volume} if self.svc.music_on else None,
            opened=self.svc.opened() or (preview and not view), preview=preview, myTree=my_tree, view=view, freeUsed=free_used,
            catalog=self._catalog(), bot=self.svc.bot_username,
            friends=[{"id": r["owner_id"], "title": r["title"], "n": r["n"], "mine": bool(r["mine"])}
                     for r in await self.db.visited_trees(user.id)],
        )

    async def check_sub(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        scope = "read" if (await self._body(request)).get("scope") == "read" else "app"
        missing = await self.svc.missing_channels(user.id, fresh=True, scope=scope)
        return ok(channels=[{"title": c.title, "url": c.url} for c in missing])

    # ------------------------------------------------------------------ tree
    async def create_tree(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if err := await self._sub_error(user.id):
            return err
        body = await self._body(request)
        title = logic.clean_text(body.get("title"), logic.MAX_TITLE) or (user.first_name or "Mening")
        if logic.has_bad_words(title):
            return fail("bad", "Ismda nojo'ya so'z bor.")
        new = not await self.db.get_tree(user.id)
        await self.db.create_tree(user.id, title)
        if new:
            await self.svc.tree_created(user.id)
        return ok(tree=await self._tree_view(user.id, user.id))

    # ------------------------------------------------------------------ «Meni qanchalik bilasan?»
    async def quiz_bank(self, request: web.Request) -> web.Response:
        return web.json_response({"ok": True, **quiz.bank(request.query.get("lang"))},
                                 headers={"Cache-Control": "public, max-age=3600"})

    async def _quiz_summary(self, owner_id: int, viewer_id: int) -> dict | None:
        """Archa sahifasi uchun: girlyanda chiroqlari, nechta do'st o'ynagan, eng yaxshisi, ko'ruvchining natijasi."""
        row = await self.db.quiz(owner_id)
        if not row:
            return None
        items = json.loads(row["items"])
        board = await self.db.quiz_board(owner_id)
        out = {"n": len(items), "plays": len(board),
               "best": {"name": board[0]["name"], "score": board[0]["score"]} if board else None,
               # girlyanda: har do'st — bitta chiroq (yechgan tartibida)
               "players": [{"name": r["name"], "score": r["score"], "at": r["done_at"], "badge": quiz.badge(r["score"], len(items)),
                            "me": r["player_id"] == viewer_id}
                           for r in sorted(board, key=lambda r: r["done_at"] or "")]}
        if viewer_id == owner_id:
            out["link"] = self.svc.quiz_link(owner_id)
        if viewer_id != owner_id:
            play = await self.db.quiz_play(owner_id, viewer_id)
            out["mine"] = {"done": bool(play["done"]), "score": play["score"]} if play else None
        return out

    def _quiz_board(self, board: list, viewer_id: int) -> list[dict]:
        return [{"rank": i + 1, "name": r["name"], "score": r["score"], "me": r["player_id"] == viewer_id}
                for i, r in enumerate(board)]

    async def _quiz_result(self, owner_id: int, viewer_id: int, n: int) -> dict:
        board = await self.db.quiz_board(owner_id)
        mine = next((i for i, r in enumerate(board) if r["player_id"] == viewer_id), None)
        score = board[mine]["score"] if mine is not None else 0
        ahead = board[mine - 1] if mine else None
        return {"score": score, "n": n, "rank": (mine or 0) + 1, "total": len(board), "badge": quiz.badge(score, n),
                "avg": round(sum(r["score"] for r in board) / len(board), 1) if board else 0,
                "ahead": {"name": ahead["name"], "gap": ahead["score"] - score} if ahead else None,
                "board": self._quiz_board(board[:10], viewer_id)}

    async def quiz_state(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        o = request.query.get("o", "")
        owner_id = int(o) if o.isdigit() else user.id
        tree = await self.db.get_tree(owner_id)
        row = await self.db.quiz(owner_id)
        title = tree["title"] if tree else (user.first_name if owner_id == user.id else "")
        if owner_id == user.id:   # egasi: savollar javoblari bilan va kim qancha topgani
            if not row:
                return ok(mine=True, title=title, quiz=None)
            items = json.loads(row["items"])
            board = await self.db.quiz_board(owner_id)
            return ok(mine=True, title=title, link=self.svc.quiz_link(owner_id),
                      quiz={"theme": row["theme"], "themeTitle": quiz.TITLES.get(row["theme"], ""), "items": items},
                      lit=quiz.lit(items, board), board=self._quiz_board(board, user.id), hits=quiz.hits(items, board),
                      avg=round(sum(r["score"] for r in board) / len(board), 1) if board else 0)
        if not row or not tree:
            return fail("noquiz", "Bu test topilmadi — egasi uni o'chirgan bo'lishi mumkin.", status=404)
        items = json.loads(row["items"])
        play = await self.db.quiz_play(owner_id, user.id)
        picks = json.loads(play["picks"]) if play else [-1] * len(items)
        board = await self.db.quiz_board(owner_id)
        out = {"mine": False, "owner": owner_id, "title": title, "themeTitle": quiz.TITLES.get(row["theme"], ""),
               "items": [{"tag": it["tag"], "q": it["q"], "a": it["a"],
                          **({"pick": picks[i], "ans": it["ans"]} if picks[i] != -1 else {})}
                         for i, it in enumerate(items)],
               "score": play["score"] if play else 0, "done": bool(play and play["done"]),
               "plays": len(board), "avg": round(sum(r["score"] for r in board) / len(board), 1) if board else 0}
        if out["done"]:
            out["result"] = await self._quiz_result(owner_id, user.id, len(items))
        return ok(**out)

    async def quiz_create(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if not await self.db.get_tree(user.id):
            return fail("notree", "Avval archangizni yarating.")
        if self._pf_limited(user.id):
            return fail("limit", "Biroz kuting va qayta urinib ko'ring.", status=429)
        body = await self._body(request)
        res = quiz.validate(body.get("theme"), body.get("items"))
        if isinstance(res, str):
            return fail("bad", res)
        theme, items = res
        again = bool(await self.db.quiz(user.id))
        await self.db.quiz_save(user.id, theme, items)
        g = await self.db.quiz_growth()
        played = await self.db.quiz_play_any(user.id)
        await self.svc.log(f"🎯 <b>Test {'yangilandi' if again else 'yaratildi'}:</b> {await self.svc.who(user.id)} "
                           f"· {html.escape(quiz.TITLES[theme])}"
                           + (f"\n   ↳ avval {await self.svc.who(played)} testini yechgan" if played and not again else "")
                           + f"\n   ↳ jami testlar: {g['quizzes']} · bugun {g['quizzes_today']}")
        return ok(link=self.svc.quiz_link(user.id))

    async def quiz_delete(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        await self.db.quiz_delete(user.id)
        return ok()

    async def quiz_answer(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        try:
            owner_id, i, pick = int(body.get("o")), int(body.get("i")), int(body.get("pick"))
        except (TypeError, ValueError):
            return fail("bad", "Noto'g'ri so'rov.")
        if owner_id == user.id:
            return fail("own", "O'z testingizni yecha olmaysiz — havolani do'stlaringizga yuboring.")
        row = await self.db.quiz(owner_id)
        if not row:
            return fail("noquiz", "Bu test topilmadi — egasi uni o'chirgan bo'lishi mumkin.", status=404)
        items = json.loads(row["items"])
        if not 0 <= i < len(items) or not 0 <= pick < 4:
            return fail("bad", "Noto'g'ri so'rov.")
        right = items[i]["ans"]
        name = logic.clean_text(user.first_name or user.full_name, logic.MAX_TITLE) or "Do'st"
        play = await self.db.quiz_answer(owner_id, user.id, name, len(items), i, pick, pick == right)
        if not play:
            play = await self.db.quiz_play(owner_id, user.id)
            if not play:
                return fail("bad", "Noto'g'ri so'rov.")
            return ok(ans=right, again=True, score=play["score"], done=bool(play["done"]))
        out = {"ans": right, "score": play["score"], "done": bool(play["done"])}
        if play["done"]:
            out["result"] = await self._quiz_result(owner_id, user.id, len(items))
            asyncio.get_running_loop().create_task(
                self.svc.quiz_done(owner_id, user.id, play["score"], len(items), out["result"]))
        return ok(**out)

    # ------------------------------------------------------------------ tabrik qutisi
    @staticmethod
    def _card_code(v: object) -> str | None:
        code = str(v or "")
        return code if re.fullmatch(r"q[0-9a-f]{8}", code) else None

    async def card_create(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if not await self.db.get_tree(user.id):
            return fail("notree", "Avval archangizni yarating.")
        if self._pf_limited(user.id):
            return fail("limit", "Biroz kuting va qayta urinib ko'ring.", status=429)
        body = await self._body(request)
        mode = "one" if body.get("mode") == "one" else "all"
        to_name = logic.clean_text(body.get("to"), logic.MAX_TITLE) if mode == "one" else ""
        if mode == "one" and not to_name:
            return fail("to", "Kimga ekanini yozing.")
        tpl = str(body.get("tpl") or "")
        if tpl in logic.CARD_TPLS:
            text = logic.CARD_TPLS[tpl]
        else:
            tpl, text = "", logic.clean_text(body.get("text"), logic.MAX_CARD_TEXT)
        if not text:
            return fail("text", "Tabrik matnini yozing.")
        box = str(body.get("box") or "")
        if box not in logic.CARD_BOXES + logic.CARD_HANDS:
            box = logic.CARD_BOXES[0]
        call = tiny = sign = big = None
        if box in logic.CARD_HANDS:   # «Kattalashtir»: murojaat, mitti xat va imzo
            call = logic.clean_text(body.get("call"), logic.MAX_CARD_CALL) or "do'stim"
            tiny = logic.clean_text(body.get("tiny"), logic.MAX_CARD_TINY)
            sign = logic.clean_text(body.get("sign"), logic.MAX_CARD_SIGN)
            big = logic.clean_text(body.get("big"), logic.MAX_CARD_BIG) or logic.CARD_BIG
            if not tiny:
                return fail("tiny", "Mitti xatni yozing.")
        if logic.has_bad_words(" ".join((text, to_name, call or "", tiny or "", sign or "", big or ""))):
            return fail("bad", "Matnda nojo'ya so'z bor.")
        audio, photo = str(body.get("audio") or "") or None, str(body.get("photo") or "") or None
        if audio or photo:
            if (audio and not (self._media_ok(audio, user.id) and audio.rsplit(".", 1)[1] in ("mp3", "m4a", "ogg", "webm"))) \
                    or (photo and not (self._media_ok(photo, user.id) and photo.rsplit(".", 1)[1] in ("jpg", "png", "webp"))):
                return fail("media", "Fayl topilmadi — qayta yuklang.")
        toy = str(body.get("toy") or "") or None
        if toy and (mode != "one" or (await self.db.credits(user.id)).get(toy, 0) < 1):
            return fail("toy", "Hisobingizda bunday o'yinchoq yo'q.")
        code = "q" + secrets.token_hex(4)
        draft = {"code": code, "mode": mode, "to": to_name, "tpl": tpl, "text": text, "box": box,
                 "toy": toy, "audio": audio, "photo": photo, "call": call, "tiny": tiny, "sign": sign, "big": big}
        if not await self._card_free(user.id):   # 1-quti bepul, keyingilari pullik: to'langach svc.fulfil yaratadi
            res = await self._checkout(user.id, user.id, "tq", self.svc.prices[logic.CARD_ITEM].uzs, "Tabrik qutisi", draft)
            if res.status == 200:
                data = json.loads(res.text)
                data.update(cardCode=code, cardLink=self.svc.gift_link(code))
                return web.json_response(data)
            return res
        await self.svc.make_card(user.id, draft)
        return ok(code=code, link=self.svc.gift_link(code), credits=await self.db.credits(user.id))

    async def _card_free(self, user_id: int) -> bool:
        """Har kimning birinchi tabrik qutisi bepul (admin uchun hammasi)."""
        return self.svc.is_admin(user_id) or not await self.db.has_card(user_id)

    async def card_state(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        code = self._card_code(request.query.get("code"))
        card = await self.db.card(code) if code else None
        if not card:
            return fail("none", "Tabrik qutisi topilmadi.")
        mine = card["owner_id"] == user.id
        data = dict(code=code, owner=card["owner_id"], sender=card["owner_title"] or "Do'stingiz", mode=card["mode"],
                    to=card["to_name"], tpl=card["tpl"], text=card["text"], box=card["box"], mine=mine,
                    opened=await self.db.card_opened(code, user.id), toy=card["toy_kind"],
                    toyFree=bool(card["toy_kind"]) and card["toy_taken_by"] is None,
                    toyMine=card["toy_taken_by"] == user.id, tree=bool(await self.db.get_tree(user.id)),
                    audio=bool(card["audio"]), photo=bool(card["photo"]),
                    call=card["call"], tiny=card["tiny"], sign=card["sign"], big=card["big"])
        if mine:
            data["stats"] = await self.db.card_totals(code)
            data["link"] = self.svc.gift_link(code)
        return ok(**data)

    async def card_open(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        code = self._card_code(body.get("code"))
        card = await self.db.card(code) if code else None
        if not card:
            return fail("none", "Tabrik qutisi topilmadi.")
        name = card["to_name"] if card["mode"] == "one" else logic.clean_text(body.get("name"), logic.MAX_TITLE)
        if not name:
            return fail("name", "Ismingizni yozing.")
        if logic.has_bad_words(name):
            return fail("bad", "Ismda nojo'ya so'z bor.")
        if card["owner_id"] != user.id:
            await self.db.card_open(code, user.id, name)
        return ok(name=name)

    async def card_media(self, request: web.Request) -> web.StreamResponse:
        """Quti ichidagi ovozli tabrik / surat: egasi yoki qutini ochgan odam ko'radi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        code = self._card_code(request.query.get("code"))
        card = await self.db.card(code) if code else None
        what = request.match_info["what"]
        name = card[what] if card else None
        if not name or not (card["owner_id"] == user.id or await self.db.card_opened(code, user.id)
                            or self.svc.is_admin(user.id)):
            return fail("file", "Topilmadi.", status=404)
        path = self._media_dir() / name
        if not path.is_file():
            return fail("file", "Topilmadi.", status=404)
        headers = {"Cache-Control": "private, max-age=3600"}
        if what == "audio":
            path = await to_mp3(path)
            headers["Content-Type"] = AUDIO_TYPES.get(path.suffix, "audio/mpeg")
        return web.FileResponse(path, headers=headers)

    async def card_toy(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        code = self._card_code((await self._body(request)).get("code"))
        if not code or not await self.db.get_tree(user.id):
            return fail("notree", "Avval archangizni yarating.")
        if not await self.db.card_opened(code, user.id):
            return fail("none", "Avval qutini oching.")
        kind = await self.db.card_take_toy(code, user.id)
        if not kind:
            return fail("taken", "Bu o'yinchoq allaqachon olingan.")
        return ok(kind=kind, credits=await self.db.credits(user.id))

    async def cards_mine(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        items = []
        for c in await self.db.cards_of(user.id):
            item = {"code": c["code"], "mode": c["mode"], "to": c["to_name"], "box": c["box"],
                    "link": self.svc.gift_link(c["code"]), "created": c["created_at"], "opens": c["opens"]}
            if len(items) < 5:
                item.update(await self.db.card_totals(c["code"]))
                item["people"] = [{"name": o["name"], "tree": bool(o["tree"]), "replied": bool(o["replied"])}
                                  for o in await self.db.card_openers(c["code"], 30)]
            items.append(item)
        return ok(items=items, open=await self._frames_open(user.id), credits=await self.db.credits(user.id),
                  tpls=list(logic.CARD_TPLS), boxes=list(logic.CARD_BOXES), hands=list(logic.CARD_HANDS),
                  free=list(logic.CARD_BOXES + logic.CARD_HANDS),
                  price=0 if await self._card_free(user.id) else self.svc.prices[logic.CARD_ITEM].uzs, firstFree=not items)

    PROMO_MSG = {"taken": "Bu sovg'ani allaqachon olgansiz 🎁", "over": "Afsus, bu sovg'alar tugadi 🎄",
                 "none": "Sovg'a havolasi topilmadi.", "kind": "O'yinchoqni tanlang."}

    async def promo_state(self, request: web.Request) -> web.Response:
        """Post sovg'asi havolasi (startapp=p…): olsa bo'ladimi va qaysi o'yinchoqlardan tanlanadi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        code = request.query.get("code", "")
        if not re.fullmatch(r"p[0-9a-f]{8}", code):
            return fail("none", self.PROMO_MSG["none"])
        st = await self.svc.promo_status(code, user.id)
        return ok(status=st, kinds=list(logic.REF_KINDS), tree=bool(await self.db.get_tree(user.id)))

    async def promo_claim(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        code, kind = str(body.get("code", "")), str(body.get("kind", ""))
        if not re.fullmatch(r"p[0-9a-f]{8}", code):
            return fail("none", self.PROMO_MSG["none"])
        if not await self.db.get_tree(user.id):
            return fail("notree", "Avval archangizni yarating.")
        st = await self.svc.promo_claim(code, user.id, kind)
        if st != "ok":
            return fail(st, self.PROMO_MSG[st])
        return ok(credits=await self.db.credits(user.id))

    async def rename_tree(self, request: web.Request) -> web.Response:
        """Archadagi ismni o'zgartirish (majburiy obuna tekshirilmaydi — archa allaqachon bor)."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if not await self.db.get_tree(user.id):
            return fail("notree", "Avval archangizni yarating.")
        if self._pf_limited(user.id):
            return fail("limit", "Biroz kuting va qayta urinib ko'ring.", status=429)
        title = logic.clean_text((await self._body(request)).get("title"), logic.MAX_TITLE)
        if not title:
            return fail("empty", "Ismni yozing.")
        if logic.has_bad_words(title):
            return fail("bad", "Ismda nojo'ya so'z bor.")
        await self.db.create_tree(user.id, title)
        return ok(tree=await self._tree_view(user.id, user.id))

    async def delete_tree(self, request: web.Request) -> web.Response:
        """Archani butunlay o'chirish — keyin foydalanuvchi yangisini noldan ochadi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        tree = await self.db.get_tree(user.id)
        if not tree:
            return fail("notree", "Archangiz yo'q.")
        if (await self._body(request)).get("confirm") != "delete":
            return fail("confirm", "O'chirishni tasdiqlang.")
        if self._pf_limited(user.id):
            return fail("limit", "Biroz kuting va qayta urinib ko'ring.", status=429)
        n = await self.db.delete_tree(user.id)
        asyncio.create_task(self.svc.log(
            f"🗑 Archa o'chirildi: {html.escape(tree['title'])} (id {user.id}) · "
            f"{n['wishes']} tilak, {n['boxes']} quti bilan"))
        return ok(**n)

    # ------------------------------------------------------------------ wish
    def _start_error(self) -> web.Response:
        return fail("start", "Tilak yozish uchun botga xabar yuborishga ruxsat bering.", status=403,
                    link=f"https://t.me/{self.svc.bot_username}" if self.svc.bot_username else "")

    async def write_access(self, request: web.Request) -> web.Response:
        """Tilak yozishdan oldin: bot foydalanuvchiga yoza oladimi. Ilovada yangi ruxsat berilgan bo'lsa
        (fresh) — bot chatida archa havolasi bilan birinchi xabar yuboriladi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        known = user.id in self.svc.writable
        if not await self.svc.can_write(user.id):
            return self._start_error()
        if body.get("fresh") and not known:
            try:
                owner_id = int(body.get("owner"))
            except (TypeError, ValueError):
                owner_id = 0
            tree = await self.db.get_tree(owner_id) if owner_id and owner_id != user.id else None
            if tree:
                await self.svc.send(
                    user.id,
                    f"🎄 <b>{html.escape(tree['title'])}</b>ning archasiga tilak yozyapsiz!\n\n"
                    "Tilaklar 1-yanvar soat 00:00 da ochiladi — o'zingiz ham archa yaratib, "
                    "do'stlaringizdan tilak yig'ing ✨",
                    self.svc.app_kb("✍️ Tilak yozish", owner_id),
                )
        return ok()

    def _draft(self, user: WebAppUser, body: dict) -> tuple[dict | None, web.Response | None]:
        """Tilak formasini tekshiradi -> (draft, None) yoki (None, xato javobi)."""
        kind = str(body.get("kind", ""))
        premium = kind in logic.PREMIUM_KINDS
        if kind not in logic.FREE_KINDS and not premium:
            return None, fail("kind", "O'yinchoqni tanlang.")
        text = logic.clean_text(body.get("text"), logic.text_limit(kind))
        if len(text) < 3:
            return None, fail("text", "Tilakni yozing.")
        advice_kind = str(body.get("adviceKind") or "")
        advice_text = logic.clean_text(body.get("adviceText"), logic.MAX_ADVICE)
        if advice_text and advice_kind not in logic.ADVICE_KINDS:
            return None, fail("advice", "Tavsiya turini tanlang.")
        riddle_q = logic.clean_text(body.get("riddleQ"), logic.MAX_RIDDLE)
        riddle_a = logic.normalize_answer(logic.clean_text(body.get("riddleA"), logic.MAX_ANSWER))
        if logic.has_perk(kind, "capsule"):   # kapsula o'z sanasida ochiladi — topishmoq kerak emas
            riddle_q = riddle_a = ""
        if bool(riddle_q) != bool(riddle_a):
            return None, fail("riddle", "Topishmoq uchun savol va javobni yozing.")
        if any(logic.has_bad_words(x) for x in (text, advice_text, riddle_q)):
            return None, fail("bad", "Matnda nojo'ya so'z bor. Iltimos, tilakni samimiy yozing 🙂")

        media = {}
        name = str(body.get("audio") or "")
        if name:
            if not logic.has_perk(kind, "audio") or not self._media_ok(name, user.id):
                return None, fail("media", "Fayl topilmadi — qayta yuklang.")
            media["audio"] = name
        photos = body.get("photos")
        if not isinstance(photos, list):
            photos = [body.get("photo")] if body.get("photo") else []
        photos = [str(x) for x in photos if x]
        if photos:
            most = logic.max_photos(kind)
            if not logic.has_perk(kind, "photo") or len(photos) > most or len(set(photos)) != len(photos) \
                    or not all(self._media_ok(x, user.id) for x in photos):
                return None, fail("media", "Fayl topilmadi — qayta yuklang.")
            media["photo"] = ",".join(photos)
        name = str(body.get("video") or "")
        if name:
            if not logic.has_perk(kind, "video") or not self._media_ok(name, user.id):
                return None, fail("media", "Fayl topilmadi — qayta yuklang.")
            media["video"] = name
        if logic.has_perk(kind, "capsule"):
            first, last = self.svc.capsule_range()
            day = str(body.get("openOn") or "")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or not first <= day <= last:
                return None, fail("date", f"Kapsula ochiladigan sanani tanlang ({first} — {last}).")
            media["open_on"] = day
        if logic.has_perk(kind, "timeline"):
            story, err = self._timeline(body.get("timeline"), user.id)
            if err:
                return None, err
            media["photo"] = ",".join(x["p"] for x in story)
            media["story"] = json.dumps([{"d": x["d"], "c": x["c"]} for x in story], ensure_ascii=False)
        if logic.has_perk(kind, "question"):
            q = logic.clean_text(body.get("askQ"), logic.MAX_ASK)
            opts = body.get("askA") if isinstance(body.get("askA"), list) else []
            opts = [logic.clean_text(x, logic.MAX_ANSWER_OPT) for x in opts[:2]]
            if len(q) < 3 or len(opts) != 2 or not all(opts) or opts[0] == opts[1]:
                return None, fail("ask", "Savolni va ikkita turli javobni yozing.")
            if any(logic.has_bad_words(x) for x in (q, *opts)):
                return None, fail("bad", "Matnda nojo'ya so'z bor. Iltimos, samimiy yozing 🙂")
            media["ask"] = json.dumps({"q": q, "a": opts}, ensure_ascii=False)
        if logic.has_perk(kind, "group") or logic.has_perk(kind, "duo"):
            media["group_code"] = "j" + secrets.token_hex(6)
        show_name = body.get("showName", True) or logic.has_perk(kind, "mystery")   # sirli: ism topish uchun kerak
        draft = {
            "author_name": (user.first_name or user.full_name)[:40] if show_name else None,
            "kind": kind, "premium": premium, "text": text,
            "advice_kind": advice_kind if advice_text else None, "advice_text": advice_text or None,
            "riddle_q": riddle_q or None, "riddle_a": riddle_a or None, **media,
        }
        return draft, None

    def _timeline(self, raw, user_id: int) -> tuple[list[dict], web.Response | None]:
        """Medalyon: [{photo, date, caption}] -> [{p, d, c}] (1..5 ta)."""
        bad = fail("media", "Fayl topilmadi — qayta yuklang.")
        if not isinstance(raw, list) or not raw:
            return [], fail("timeline", "Kamida bitta surat qo'shing 📸")
        if len(raw) > logic.MAX_TIMELINE:
            return [], fail("timeline", f"{logic.MAX_TIMELINE} tagacha surat qo'shish mumkin.")
        out = []
        for x in raw:
            if not isinstance(x, dict):
                return [], bad
            name = str(x.get("photo") or "")
            if not name or not self._media_ok(name, user_id) or any(o["p"] == name for o in out):
                return [], bad
            day = str(x.get("date") or "")
            if day and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                return [], fail("date", "Sanani to'g'ri tanlang.")
            cap = logic.clean_text(x.get("caption"), logic.MAX_CAPTION)
            if logic.has_bad_words(cap):
                return [], fail("bad", "Matnda nojo'ya so'z bor. Iltimos, samimiy yozing 🙂")
            out.append({"p": name, "d": day, "c": cap})
        return out, None

    async def create_wish(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        try:
            owner_id = int(body.get("owner"))
        except (TypeError, ValueError):
            return fail("owner", "Archa topilmadi.")
        if owner_id == user.id:
            return fail("self", "O'z archangizga tilak osa olmaysiz — havolani do'stlaringizga yuboring.")
        tree = await self.db.get_tree(owner_id)
        if not tree:
            return fail("owner", "Archa topilmadi.")
        if self.svc.opened():
            return fail("closed", "Archalar ochildi — yangi tilaklar qabul qilinmaydi.")
        if not self.svc.accepting:
            return fail("paused", "Tilak yozish vaqtincha to'xtatilgan. Birozdan keyin urinib ko'ring.")
        if err := await self._sub_error(user.id):
            return err
        if not await self.svc.can_write(user.id):
            return self._start_error()

        draft, err = self._draft(user, body)
        if err:
            return err
        kind, premium = draft["kind"], draft["premium"]
        if not premium and await self.db.free_wish_exists(owner_id, user.id):
            return fail("free_used", "Bu archaga bepul o'yinchog'ingizni osgansiz. Yana tilak uchun premium o'yinchoq tanlang.")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p tilak. Birozdan keyin urinib ko'ring.", status=429)
        group = self.svc.group_link(draft["group_code"]) if draft.get("group_code") else None
        if not premium or self.svc.is_admin(user.id):   # bepul o'yinchoq; admin uchun hammasi tekin
            wish_id = await self.svc.hang_wish(owner_id, user.id, draft)
            return ok(wish=wish_id, group=group)
        if body.get("pay") == "credit":   # paketdan: to'lovsiz, darhol osiladi
            if not await self.db.use_credit(user.id, kind):
                return fail("credit", "Paketingizda bu turdagi o'yinchoq qolmagan.")
            wish_id = await self.svc.hang_wish(owner_id, user.id, draft)
            return ok(wish=wish_id, group=group, credits=await self.db.credits(user.id))
        return await self._premium(user, owner_id, tree["title"], kind, draft, "card")

    # ------------------------------------------------------------------ gift
    async def _gifts(self, user_id: int) -> list[dict]:
        out = []
        for g in await self.db.gifts_of(user_id):
            d = json.loads(g["draft"])
            out.append({"code": g["code"], "kind": d["kind"], "text": d["text"][:60], "link": self.svc.gift_link(g["code"]),
                        "claimed": bool(g["claimed_by"]), "to": g["owner_title"], "owner": g["claimed_by"]})
        return out

    async def create_gift(self, request: web.Request) -> web.Response:
        """Botda hali yo'q do'stga tilak: havola beriladi, do'st archa yaratganda tilak osiladi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if self.svc.opened():
            return fail("closed", "Archalar ochildi — yangi tilaklar qabul qilinmaydi.")
        if not self.svc.accepting:
            return fail("paused", "Tilak yozish vaqtincha to'xtatilgan. Birozdan keyin urinib ko'ring.")
        if err := await self._sub_error(user.id):
            return err
        if not await self.svc.can_write(user.id):
            return self._start_error()
        body = await self._body(request)
        draft, err = self._draft(user, body)
        if err:
            return err
        if await self.db.pending_gifts(user.id) >= MAX_PENDING_GIFTS:
            return fail("gift_limit", f"Ochilmagan sovg'alaringiz ko'p ({MAX_PENDING_GIFTS} ta). "
                                      "Do'stlaringiz havolani ochishini kuting yoki keraksizini o'chiring.")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p tilak. Birozdan keyin urinib ko'ring.", status=429)
        paid_with = None
        if draft["premium"]:
            if self.svc.is_admin(user.id):
                paid_with = "admin"
            elif await self.db.use_credit(user.id, draft["kind"]):
                paid_with = "credit"
            else:
                return fail("gift_premium", "Sovg'a tilakda premium o'yinchoq faqat paketdan osiladi. "
                                            "Bepul o'yinchoq tanlang yoki o'yinchoq paketini oling.")
        code = "g" + secrets.token_hex(6)
        await self.db.add_gift(code, user.id, draft, paid_with)
        return ok(code=code, link=self.svc.gift_link(code), credits=await self.db.credits(user.id),
                  gifts=await self._gifts(user.id))

    async def claim_gift(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        code = str((await self._body(request)).get("code") or "")
        if not GIFT_RE.fullmatch(code):
            return fail("gift", "Sovg'a topilmadi.")
        gift = await self.db.gift(code)
        if not gift:
            return fail("gift", "Sovg'a topilmadi — muallif uni o'chirgan bo'lishi mumkin.")
        if gift["author_id"] == user.id:
            return fail("gift_own", "Bu o'zingiz yozgan sovg'a — havolani do'stingizga yuboring 🎁")
        if gift["claimed_by"]:
            return fail("gift_taken", "Bu sovg'a allaqachon olingan.")
        if not await self.db.get_tree(user.id):
            return fail("gift_tree", "Avval archangizni yarating.")
        res = await self.svc.claim_gift(code, user.id)
        if not res:
            return fail("gift_taken", "Bu sovg'a allaqachon olingan.")
        return ok(**res)

    async def delete_gift(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        code = str((await self._body(request)).get("code") or "")
        row = await self.db.delete_gift(code, user.id)
        if not row:
            return fail("gift", "Sovg'a topilmadi yoki do'stingiz uni allaqachon olgan.")
        if row["paid_with"] == "credit":   # paketdan olingan o'yinchoq qaytariladi
            await self.db.add_credits(user.id, json.loads(row["draft"])["kind"], 1)
        return ok(gifts=await self._gifts(user.id), credits=await self.db.credits(user.id))

    async def _gift_info(self, code: str, user_id: int) -> dict | None:
        if not GIFT_RE.fullmatch(code):
            return None
        g = await self.db.gift(code)
        if not g:
            return {"code": code, "status": "missing"}
        d = json.loads(g["draft"])
        status = "own" if g["author_id"] == user_id else "taken" if g["claimed_by"] else "ok"
        return {"code": code, "status": status, "from": d.get("author_name") or "", "kind": d["kind"]}

    def can_pay(self) -> bool:
        return bool(self.svc.card_number or self.pay.methods())

    async def _checkout(self, user_id: int, owner_id: int, kind: str, amount: int, title: str,
                        draft: dict, pack_qty: int = 0) -> web.Response:
        """Buyurtma yaratadi: Click/Payme havolalari (avtomatik) va/yoki karta (chek bilan)."""
        if not self.can_pay():
            return fail("card", "To'lov hozircha yoqilmagan.")
        # Ikki marta chek o'rniga boshqa rasm yuborgan odamga kartaga to'lov bir kunga yopiladi (Click/Payme qoladi)
        card_ok = bool(self.svc.card_number) and await self.db.fake_receipts(user_id) < 2
        if not card_ok and not self.pay.methods():
            return fail("card", "Kartaga to'lov sizga vaqtincha yopiq: chek o'rniga boshqa rasm yuborilgan. "
                                "24 soatdan keyin qayta urinib ko'ring.")
        order_id = await self.db.create_order(user_id, owner_id, kind, "card", amount, draft, pack_qty=pack_qty)
        card = {"number": self.svc.card_number, "holder": self.svc.card_holder,
                "brand": self.svc.card_brand()} if card_ok else None
        return ok(order=order_id, method="card", amount=amount, title=title,
                  links=self.pay.links(order_id, amount),
                  card={**card, "amount": amount, "title": title} if card else None)

    async def _premium(self, user: WebAppUser, owner_id: int, title: str, kind: str, draft: dict,
                       method: str = "card") -> web.Response:
        """Premium o'yinchoq: faqat karta orqali (chek ilova ichida yuklanadi, admin tasdiqlaydi)."""
        price = self.svc.prices[kind]
        amount = self.svc.discounted(price.uzs, await self.svc.sale_for(user.id))
        await self.db.track(user.id, "checkout", kind, self._day())
        return await self._checkout(user.id, owner_id, kind, amount, logic.PREMIUM_TITLES[kind], draft)

    total_min = 500          # shundan kam bo'lsa «jami tilaklar» ko'rsatilmaydi (kichik son teskari ta'sir qiladi)
    total_cache = {"at": 0.0, "n": 0}

    async def _total_wishes(self) -> int:
        """Ilovadagi jami tilaklar — har so'rovda sanamaslik uchun 30 soniya keshlanadi."""
        c = self.total_cache
        if not c["at"] or time.monotonic() - c["at"] > 30:
            c.update(n=await self.db.total_wishes(), at=time.monotonic())
        return c["n"]

    # --------------------------------------------- do'st, viloyat, maktub, kanal
    async def _me_extra(self, user_id: int) -> dict:
        row = await self.db.get_user(user_id)
        letter = await self.db.letter(user_id)
        return {
            "ref": await self.svc.ref_info(user_id),
            "region": (row["region"] if row else None) if self.svc.regions_on else None,
            "regions": [{"id": k, "name": n} for k, n in logic.REGIONS] if self.svc.regions_on else None,
            "contest": self.svc.regions_on,
            "letter": {"at": letter["deliver_at"], "sent": bool(letter["sent"])} if letter else None,
            "letterAt": self.svc.letter_time().isoformat(),
            "channel": self.svc.news_channel or None,
            "support": self.svc.support or None,
        }

    async def ref_state(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        info = await self.svc.ref_info(user.id, friends=True)
        return ok(ref=info, link=self.svc.tree_link(user.id))

    async def ref_claim(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        kind = str((await self._body(request)).get("kind", ""))
        if not await self.svc.claim_ref(user.id, kind):
            return fail("ref", "Sovg'a hali tayyor emas.")
        return ok(ref=await self.svc.ref_info(user.id, friends=True), credits=await self.db.credits(user.id))

    async def set_region(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        region = str((await self._body(request)).get("region", ""))
        if region and region not in logic.REGION_NAMES:
            return fail("region", "Bunday viloyat yo'q.")
        await self.db.set_region(user.id, region or None)
        self.svc._board = None
        return ok(region=region or None)

    async def regions(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if not self.svc.regions_on:
            return fail("off", "Konkurs o'chirilgan.")
        row = await self.db.get_user(user.id)
        return ok(board=await self.svc.region_board(), region=row["region"] if row else None,
                  mine=await self.db.tree_points(user.id, logic.REGION_PREMIUM_PTS),
                  premiumPts=logic.REGION_PREMIUM_PTS, openAt=self.svc.open_at.isoformat())

    async def contest(self, request: web.Request) -> web.Response:
        """Shaxslar bellashuvi: hamma o'rinlar (50 tadan), o'z o'rni va keyingi o'ringacha qancha ochko yetmayapti."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if not self.svc.regions_on:
            return fail("off", "Konkurs o'chirilgan.")
        board, rank = await self.svc.contest_board()
        me = None
        if user.id in rank:
            i = rank[user.id]
            me = {**board[i], "gap": board[i - 1]["points"] - board[i]["points"] + 1 if i else 0}
        tiers = sorted({(p.uzs, logic.wish_points(p.uzs)) for k, p in self.svc.prices.items()
                        if k in logic.PREMIUM_TITLES and ":" not in k})
        # hamma o'rinlar: sahifalab (50 tadan) — «Yana ko'rsatish»
        try:
            offset = max(0, int(request.query.get("offset", 0)))
        except ValueError:
            offset = 0
        page = board[offset:offset + 50]
        return ok(top=[{**b, "me": b["id"] == user.id} for b in page], offset=offset, me=me, total=len(board),
                  tiers=[{"uzs": u, "pts": p} for u, p in tiers], free=logic.FREE_PTS,
                  prizes=self.svc.contest_prizes, openAt=self.svc.open_at.isoformat())

    async def save_letter(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        text = logic.clean_text((await self._body(request)).get("text"), logic.MAX_LETTER)
        if len(text) < 10:
            return fail("short", "Xat juda qisqa — kamida bir-ikki gap yozing.")
        if not await self.svc.can_write(user.id):
            return self._start_error()
        at = self.svc.letter_time().astimezone(timezone.utc).isoformat(timespec="seconds")
        if not await self.db.add_letter(user.id, text, at):
            return fail("exists", "Xatingiz allaqachon muhrlangan.")
        return ok(letter={"at": at, "sent": False})

    async def channel_start(self, request: web.Request) -> web.Response:
        """Kanalga joylash: bot chatiga Telegram'ning «kanal/guruh tanlash» tugmalari yuboriladi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if not await self.db.get_tree(user.id):
            return fail("tree", "Avval archangizni yarating.")
        if not await self.svc.can_write(user.id):
            return self._start_error()
        await self.svc.ask_channel(user.id)
        return ok(link=f"https://t.me/{self.svc.bot_username}" if self.svc.bot_username else "")

    @staticmethod
    def _day() -> str:
        return datetime.now(timezone.utc).date().isoformat()

    async def set_lang(self, request: web.Request) -> web.Response:
        """Ilova tili (bot bilan bitta). auto — birinchi ochilishda Telegram tilidan: tanlangan tilni bosib ketmaydi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        lang = str(body.get("lang", ""))
        if lang not in i18n.LANGS:
            return fail("lang", "Bunday til yo'q.")
        await self.db.set_lang(user.id, lang, only_empty=bool(body.get("auto")))
        return ok(lang=await self.db.get_lang(user.id))

    async def ping(self, request: web.Request) -> web.Response:
        """Ilova ochiq turganda har daqiqada — «hozir onlayn» hisobi uchun (bazaga yozmaydi)."""
        user = await self._user(request)
        return ok() if user else fail("auth", "Ilovani Telegram ichidan oching.", status=401)

    async def track(self, request: web.Request) -> web.Response:
        """Savdo voronkasi: forma ochildi / premium tanlandi / «qanday ko'radi» bosildi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        ev, kind = str(body.get("event", "")), str(body.get("kind", ""))
        if ev in ("form", "pick", "preview", "story", "shelf", "zoom") and (not kind or kind in logic.PREMIUM_KINDS):
            await self.db.track(user.id, ev, kind, self._day())
        return ok()

    async def set_want(self, request: web.Request) -> web.Response:
        """Archa egasi do'stlaridan qanday o'yinchoq xohlashini belgilaydi (bo'sh — farqi yo'q)."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        kind = str((await self._body(request)).get("kind") or "")
        if kind and kind not in logic.PREMIUM_KINDS:
            return fail("kind", "O'yinchoqni tanlang.")
        if not await self.db.get_tree(user.id):
            return fail("owner", "Archa topilmadi.")
        await self.db.set_want(user.id, kind or None)
        return ok(want=kind or None)

    async def theme(self, request: web.Request) -> web.Response:
        """Fon yoki archani tanlash: bepul / sotib olingan — darhol, premium — karta orqali to'lov."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        item = str(body.get("item", ""))
        if item.startswith("all:"):
            return await self._theme_bundle(user, item[4:], body.get("apply"))
        theme = logic.theme_item(item)
        if not theme:
            return fail("theme", "Bezak topilmadi.")
        if not await self.db.get_tree(user.id):
            return fail("tree", "Avval archangizni yarating.")
        part, tid, paid = theme
        if self.svc.is_admin(user.id) and paid:   # admin uchun tekin — darhol o'ziniki
            await self.db.own_theme(user.id, item)
        if not paid or item in await self.db.owned_themes(user.id):
            await self.db.set_theme(user.id, part, tid)
            return ok(tree=await self._tree_view(user.id, user.id))
        if self._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        price = self.svc.prices[item]
        return await self._checkout(user.id, user.id, item, price.uzs, logic.PREMIUM_TITLES[item], {})

    async def send_box(self, request: web.Request) -> web.Response:
        """Do'st archasi tagiga sovg'a qutisi: karta / Click / Payme orqali to'lov, tasdiqlangach qo'yiladi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        body = await self._body(request)
        try:
            owner_id = int(body.get("owner"))
        except (TypeError, ValueError):
            return fail("owner", "Archa topilmadi.")
        if owner_id == user.id:
            return fail("self", "O'z archangizga quti qo'ya olmaysiz — havolani do'stlaringizga yuboring.")
        tree = await self.db.get_tree(owner_id)
        if not tree:
            return fail("owner", "Archa topilmadi.")
        gift = logic.box_gift(body.get("gift"))
        if not gift:
            return fail("gift", "Bu sovg'a hozircha yo'q — boshqasini tanlang.")
        if self.svc.opened():
            return fail("closed", "Archalar ochildi — yangi qutilar qabul qilinmaydi.")
        if not self.svc.accepting:
            return fail("paused", "Vaqtincha to'xtatilgan. Birozdan keyin urinib ko'ring.")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        note = logic.clean_text(body.get("note"), logic.BOX_NOTE_MAX)
        draft = {"gift": gift[0], "note": note, "name": (user.first_name or user.full_name or "")[:40]}
        price = logic.BOX_TIERS[gift[2]][0]
        title = f"Sovg'a qutisi: {gift[1]}"
        await self.db.track(user.id, "checkout", "box", self._day())
        if self.svc.is_admin(user.id):   # admin uchun tekin — darhol qo'yiladi (sinov)
            box_id = await self.db.add_box(owner_id, user.id, draft["name"], gift[0], gift[2], note)
            self.svc._people = None
            return ok(box=box_id, tree=await self._tree_view(owner_id, user.id))
        return await self._checkout(user.id, owner_id, "box", price, title, draft)

    async def open_box(self, request: web.Request) -> web.Response:
        """Egasi qutini ochadi — faqat 1-yanvardan keyin (yoki sinov rejimida, ochilgan deb belgilanmaydi)."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        box = await self.db.box(int(request.match_info["id"]))
        if not box or box["owner_id"] != user.id or box["hidden"]:
            return fail("box", "Quti topilmadi.", status=404)
        preview = request.query.get("preview") == "1" and self.svc.is_admin(user.id)
        if not self.svc.opened() and not preview:
            return fail("early", "Qutilar 1-yanvar 00:00 da ochiladi ✨")
        if not preview and await self.db.open_box(box["id"]):
            try:
                await self.svc.log(f"🎉 <b>Quti ochildi:</b> {await self.svc.who(user.id)} · "
                                   f"{html.escape(logic.GIFT_BY_ID[box['gift']][1])}")
            except Exception:  # noqa: BLE001
                pass
        g = logic.GIFT_BY_ID.get(box["gift"])
        return ok(box={"id": box["id"], "tier": box["tier"], "gift": box["gift"], "title": g[1] if g else "Sovg'a",
                       "note": box["note"], "from": box["sender_name"] or "Do'stingiz", "opened": True})

    async def _theme_bundle(self, user: WebAppUser, which: str, apply) -> web.Response:
        """Bezak to'plami: barcha archalar / fonlar / hammasi — faqat odamda yo'qlari, chegirma bilan."""
        if which not in logic.THEME_BUNDLES or not self.can_pay():
            return fail("theme", "To'plam topilmadi.")
        if not await self.db.get_tree(user.id):
            return fail("tree", "Avval archangizni yarating.")
        items = logic.theme_bundle_items(which, await self.db.owned_themes(user.id))
        if not items:
            return fail("owned", "Bu bezaklarning hammasi allaqachon sizniki.")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        full = sum(self.svc.prices[x].uzs for x in items)
        amount = logic.bundle_price(full, self.svc.theme_bundle_pct()[which])
        apply = [x for x in (apply if isinstance(apply, list) else [])[:2] if x in items]
        title = logic.THEME_BUNDLES[which]
        draft = {"themes": items, "apply": apply, "title": title}
        return await self._checkout(user.id, user.id, "tbundle", amount, title, draft, pack_qty=len(items))

    async def buy_pack(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        pack_id = str((await self._body(request)).get("pack"))
        pack = next((p for p in self.svc.packs if p.id == pack_id), None)
        bundle = next((b for b in self.svc.get_bundles() if "b-" + b["id"] == pack_id), None)
        if not (pack or bundle) or not self.can_pay():
            return fail("pack", "Paket topilmadi.")
        if self.svc.opened():
            return fail("closed", "Archalar ochildi — yangi tilaklar qabul qilinmaydi.")
        if not self.svc.accepting:
            return fail("paused", "Tilak yozish vaqtincha to'xtatilgan. Birozdan keyin urinib ko'ring.")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        if bundle:
            draft = {"bundle": bundle["id"], "title": bundle["title"], "items": bundle["items"]}
            return await self._checkout(user.id, user.id, "bundle", bundle["uzs"], bundle["title"], draft,
                                        pack_qty=sum(bundle["items"].values()))
        title = order_title(pack.kind, pack.qty)
        return await self._checkout(user.id, user.id, pack.kind, pack.uzs, title, {}, pack_qty=pack.qty)

    async def order_status(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        order = await self.db.order(int(request.match_info["id"]))
        if not order or order["buyer_id"] != user.id:
            return fail("order", "Buyurtma topilmadi.", status=404)
        return ok(status=order["status"])

    def _receipts_dir(self) -> Path:
        d = Path(self.config.db_path).resolve().parent / "receipts"
        d.mkdir(parents=True, exist_ok=True)
        return d

    async def receipt(self, request: web.Request) -> web.Response:
        """Karta to'lovi cheki (rasm) — ilova ichidan yuklanadi, adminlarga yuboriladi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        order = await self.db.order(int(request.match_info["id"]))
        if not order or order["buyer_id"] != user.id or order["method"] != "card":
            return fail("order", "Buyurtma topilmadi.", status=404)
        if order["status"] != "pending":
            return fail("state", "Chek allaqachon yuborilgan.", status=409)
        if await self.db.fake_receipts(user.id) >= 2:
            return fail("blocked", "Kartaga to'lov sizga vaqtincha yopiq: chek o'rniga boshqa rasm yuborilgan. "
                                   "24 soatdan keyin qayta urinib ko'ring.")
        data = b""
        try:
            reader = await request.multipart()
            part = await reader.next()
            while part is not None and getattr(part, "name", None) != "file":
                part = await reader.next()
            if part is not None:
                data = await part.read(decode=False)
        except Exception:  # noqa: BLE001
            data = b""
        kinds = {b"\xff\xd8\xff": "jpg", b"\x89PNG": "png", b"RIFF": "webp"}
        ext = next((v for k, v in kinds.items() if data.startswith(k)), None)
        if not ext or len(data) > 6 * 1024 * 1024:
            return fail("file", "Chek rasmini yuklang (JPG yoki PNG, 6 MB gacha).")
        path = self._receipts_dir() / f"{order['id']}.{ext}"
        path.write_bytes(data)
        if not await self.db.claim_order(order["id"], ("pending",), status="review", receipt=str(path)):
            return fail("state", "Chek allaqachon yuborilgan.", status=409)
        await self._notify_admins(order, user, data)
        await self.svc.send(user.id, "🧾 <b>Chekingiz qabul qilindi!</b>\n\n"
                            "To'lov tez orada tasdiqlanadi — odatda bir necha daqiqa, ba'zan biroz ko'proq. "
                            "Tasdiqlangach shu yerga xabar keladi. Ilovani yopib qo'yishingiz mumkin 🙂")
        return ok(status="review")

    async def _notify_admins(self, order, user: WebAppUser, photo: bytes) -> None:
        who = html.escape(user.full_name) + (f" (@{user.username})" if user.username else "")
        caption = (f"💳 <b>Buyurtma #{order['id']}</b> — {order_title(order['kind'], order['pack_qty'], order['draft'])}\n"
                   f"{who} · <code>{user.id}</code>\nSumma: <b>{logic.format_uzs(order['amount'])}</b>")
        kb = None
        if self.config.webapp_url:
            kb = InlineKeyboardMarkup(inline_keyboard=[[self.svc.app_button("🧾 Ko'rib chiqish", "admin")]])
        for admin in sorted(self.svc.config.admin_ids):   # cheklar faqat bosh adminlarga
            await self.svc.send_photo(admin, photo, caption, kb)

    async def cancel_order(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        order = await self.db.order(int(request.match_info["id"]))
        if not order or order["buyer_id"] != user.id:
            return fail("order", "Buyurtma topilmadi.", status=404)
        if not await self.db.payme_active(order["id"]):   # Payme'da to'lov boshlangan bo'lsa — bekor qilmaymiz
            await self.db.claim_order(order["id"], ("pending",), status="cancelled")
        return ok()

    # ----------------------------------------------------------------- admin
    async def _admin(self, request: web.Request) -> WebAppUser | None:
        user = await self._user(request)
        return user if user and self.svc.is_admin(user.id) else None

    async def _boss(self, request: web.Request) -> WebAppUser | None:
        user = await self._user(request)
        return user if user and self.svc.is_boss(user.id) else None

    async def admin_state(self, request: web.Request) -> web.Response:
        if not await self._boss(request):
            return fail("forbidden", "Faqat bosh admin uchun.", status=403)
        orders = [{
            "id": o["id"], "kind": o["kind"], "title": order_title(o["kind"], o["pack_qty"], o["draft"]), "pack": o["pack_qty"],
            "amount": o["amount"], "buyer": o["buyer_name"] or str(o["buyer_id"]), "buyerId": o["buyer_id"],
            "username": o["buyer_username"], "tree": o["tree_title"], "created": o["created_at"],
        } for o in await self.db.orders_for_review()]
        top = [{"name": r["full_name"] or str(r["user_id"]), "username": r["username"], "n": r["n"]}
               for r in await self.db.top_inviters()]
        return ok(stats=await self.db.stats(), orders=orders, top=top)

    async def admin_receipt(self, request: web.Request) -> web.StreamResponse:
        if not await self._boss(request):
            return fail("forbidden", "Cheklarni faqat bosh admin ko'radi.", status=403)
        order = await self.db.order(int(request.match_info["id"]))
        path = Path(order["receipt"]) if order and order["receipt"] else None
        if not path or not path.is_file() or path.parent != self._receipts_dir():
            return fail("file", "Chek topilmadi.", status=404)
        return web.FileResponse(path, headers={"Cache-Control": "no-store"})

    async def public_stats(self, request: web.Request) -> web.Response:
        """Vidjet uchun ochiq, faqat o'qiladigan sonlar (pul, ism va cheklarsiz). 1 daqiqa keshlanadi."""
        from datetime import timedelta
        now = asyncio.get_running_loop().time()
        cached = getattr(self, "_pub", None)
        if cached and now - cached[0] < 60:
            return web.json_response(cached[1], headers={"Cache-Control": "public, max-age=60"})
        st = await self.db.stats()
        daily = await self.db.users_daily(7)
        today = datetime.now(self.svc.config.tz).date()
        days = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
        data = {"ok": True, "users": st["users"], "usersToday": st["users_today"], "trees": st["trees"],
                "treesToday": st["trees_today"], "wishes": st["wishes"], "wishesToday": st["wishes_today"],
                "premium": st["premium"], "langs": await self.db.lang_counts(),
                "week": [{"day": d, "n": daily.get(d, 0)} for d in days], "online": self.svc.online_now()["total"]}
        self._pub = (now, data)
        return web.json_response(data, headers={"Cache-Control": "public, max-age=60"})

    async def admin_decide(self, request: web.Request) -> web.Response:
        if not await self._boss(request):
            return fail("forbidden", "Cheklarni faqat bosh admin tasdiqlaydi.", status=403)
        order_id = int(request.match_info["id"])
        body = await self._body(request)
        decision = body.get("decision")
        if decision == "revoke":
            took = await self.svc.revoke_order(order_id, str(body.get("note") or ""))
            if took is None:
                return fail("state", "Faqat tasdiqlangan karta to'lovini qaytarish mumkin.", status=409)
            return ok(took=took)
        done = await (self.svc.approve_order(order_id) if decision == "ok" else
                      self.svc.reject_order(order_id, str(body.get("reason") or "money"), str(body.get("note") or "")))
        if not done:
            return fail("state", "Bu buyurtma allaqachon ko'rib chiqilgan.", status=409)
        return ok()

    async def admin_hide(self, request: web.Request) -> web.Response:
        if not await self._admin(request):
            return fail("forbidden", "Faqat adminlar uchun.", status=403)
        wish_id = int(request.match_info["id"])
        if not await self.db.wish(wish_id):
            return fail("wish", "Tilak topilmadi.", status=404)
        await self.db.hide_wish(wish_id, bool((await self._body(request)).get("hidden", True)))
        return ok()

    async def _own_wish(self, request: web.Request, user: WebAppUser):
        wish = await self.db.wish(int(request.match_info["id"]))
        if not wish or wish["owner_id"] != user.id:
            return None
        return wish

    async def riddle(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        wish = await self._own_wish(request, user)
        if not wish or not wish["riddle_q"]:
            return fail("wish", "Tilak topilmadi.", status=404)
        if wish["unlocked_at"] or self.svc.opened():
            return ok(solved=True, triesLeft=0)
        left = logic.RIDDLE_TRIES - wish["riddle_tries"]
        if left <= 0:
            return ok(solved=False, triesLeft=0)
        answer = logic.clean_text((await self._body(request)).get("answer"), logic.MAX_ANSWER)
        solved = logic.answer_matches(answer, wish["riddle_a"] or "")
        await self.db.riddle_attempt(wish["id"], solved)
        return ok(solved=solved, triesLeft=left if solved else left - 1)

    # ------------------------------------------------------------------ media
    def _media_dir(self) -> Path:
        d = Path(self.config.db_path).resolve().parent / "media"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _media_ok(self, name: str, user_id: int) -> bool:
        return bool(re.fullmatch(rf"{user_id}-[0-9a-f]{{16}}\.(mp3|m4a|ogg|webm|jpg|png|webp|mp4|mov)", name)) \
            and (self._media_dir() / name).is_file()

    async def upload_media(self, request: web.Request) -> web.Response:
        """Premium o'yinchoq uchun qo'shiq/ovozli tabrik yoki surat. Tilak yuborilganda nomi bilan bog'lanadi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        if self._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin urinib ko'ring.", status=429)
        try:
            form = await request.post()
        except Exception:  # noqa: BLE001
            return fail("file", "Fayl yuklanmadi.")
        what = str(form.get("type", ""))
        field = form.get("file")
        if what not in ("audio", "photo", "video") or not hasattr(field, "file"):
            return fail("file", "Fayl yuklanmadi.")
        limit = {"audio": AUDIO_MAX, "photo": PHOTO_MAX, "video": VIDEO_MAX}[what]
        data = field.file.read(limit + 1)
        ext = sniff(data, what)
        if not ext or len(data) > limit:
            return fail("file", {"audio": "MP3/M4A qo'shiq (10 MB gacha) yuklang.",
                                 "photo": "Rasm yuklang (JPG yoki PNG, 6 MB gacha).",
                                 "video": "Video yuklang (MP4/MOV, 1 daqiqagacha, 20 MB gacha)."}[what])
        path = self._media_dir() / f"{user.id}-{secrets.token_hex(8)}.{ext}"
        path.write_bytes(data)
        if what == "audio":
            mp3 = await to_mp3(path)
            if mp3 != path:
                path.unlink(missing_ok=True)
                path = mp3
        return ok(id=path.name)

    async def wish_media(self, request: web.Request) -> web.StreamResponse:
        """Faqat archa egasi (tilak ochilgach), muallif yoki admin eshitadi/ko'radi."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        wish = await self.db.wish(int(request.match_info["id"]))
        what = request.match_info["what"]
        name = wish[what] if wish else None
        if name and what == "photo":   # albom: ?i=0..2
            names = name.split(",")
            i = request.query.get("i", "0")
            name = names[int(i)] if i.isdigit() and int(i) < len(names) else None
        if not name:
            return fail("file", "Topilmadi.", status=404)
        owner_sees = wish["owner_id"] == user.id and not wish["hidden"] and self.svc.wish_open(wish) \
            and not await self.svc.missing_channels(user.id, scope="read")
        if not (owner_sees or wish["author_id"] == user.id or self.svc.is_admin(user.id)):
            return fail("file", "Topilmadi.", status=404)
        path = self._media_dir() / name
        if not path.is_file():
            return fail("file", "Topilmadi.", status=404)
        headers = {"Cache-Control": "private, max-age=3600"}
        if what == "audio":
            path = await to_mp3(path)   # avval yuklangan yozuvlar ham
            headers["Content-Type"] = AUDIO_TYPES.get(path.suffix, "audio/mpeg")
        if what == "video":
            headers["Content-Type"] = VIDEO_TYPES.get(path.suffix, "video/mp4")
        return web.FileResponse(path, headers=headers)

    async def delete_own(self, request: web.Request) -> web.Response:
        """Muallif o'z tilagini 1-yanvargacha o'chiradi. Premium o'yinchoq puli qaytarilmaydi (ilovada ogohlantiriladi)."""
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        wish = await self.db.wish(int(request.match_info["id"]))
        if not wish or wish["author_id"] != user.id:
            return fail("wish", "Tilak topilmadi.", status=404)
        if self.svc.opened() or wish["unlocked_at"]:
            return fail("read", "Bu tilak allaqachon o'qilgan — endi o'chirib bo'lmaydi.", status=409)
        await self.db.delete_wish(wish["id"])
        for what in ("audio", "photo", "video"):
            for name in (wish[what] or "").split(","):
                if name:
                    for f in self._media_dir().glob(Path(name).stem + ".*"):
                        f.unlink(missing_ok=True)
        return ok()

    async def hide(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        wish = await self._own_wish(request, user)
        if not wish:
            return fail("wish", "Tilak topilmadi.", status=404)
        await self.db.hide_wish(wish["id"], bool((await self._body(request)).get("hidden", True)))
        return ok()


async def start_web(svc: Service) -> web.AppRunner:
    runner = web.AppRunner(Api(svc).app(), access_log=None)
    await runner.setup()
    # backlog: bir vaqtda yuzlab odam kirganda ulanishlar rad etilmasin (nginx 502 bermasin)
    await web.TCPSite(runner, svc.config.host, svc.config.port, backlog=4096).start()
    log.info("Mini App serveri: http://%s:%s", svc.config.host, svc.config.port)
    return runner
