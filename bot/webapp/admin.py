"""Mini App ichidagi admin panel API: /api/admin/*. Faqat adminlar (config.admin_ids yoki bazadagi adminlar)."""
from __future__ import annotations

import asyncio
import csv
import html
import io
import json
import logging
import re
import secrets
from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile, FSInputFile
from aiohttp import web

from bot.keyboards import play_kb
from bot.services.buttons import ButtonParseError, build_markup, needs_personal_markup, parse_buttons
from bot.webapp.admin_bot import BotSettingsAPI
from bot.services.broadcast import BroadcastResult, _send_one
from bot.services import winner_chat
from bot.services.game import SLOT_TITLES, Game, _hm

if TYPE_CHECKING:
    from bot.webapp.server import WebApp

log = logging.getLogger(__name__)

IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_IMAGE = 5 * 1024 * 1024
SEGMENTS = {
    "all": "Hammaga",
    "players": "O'yinchilar",
    "noplay": "O'yinga kirmaganlar",
    "idle": "Bugun javob bermaganlar",
}
SETTINGS = ("game_start", "game_days", "game_top", "game_bonus", "game_hint_penalty", "game_reminder", "support_username")


def _ok(**data) -> web.Response:
    return web.json_response({"ok": True, **data})


def _fail(message: str, status: int = 400) -> web.Response:
    return web.json_response({"ok": False, "message": message}, status=status)


def _format(text: str) -> str:
    """Oddiy matn -> Telegram HTML. **qalin** va _kursiv_ qo'llab-quvvatlanadi."""
    text = html.escape(text.strip())
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text, flags=re.S)
    return re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<i>\1</i>", text, flags=re.S)


class AdminAPI:
    def __init__(self, webapp: "WebApp") -> None:
        self.w = webapp
        self.bot, self.db, self.config = webapp.bot, webapp.db, webapp.config
        self.game: Game = webapp.game
        self.uploads = Path(self.config.db_path).resolve().parent / "uploads"
        self.job: dict | None = None
        self._job_task: asyncio.Task | None = None

    def routes(self, app: web.Application) -> None:
        r = app.router
        r.add_get("/media/{name:[A-Za-z0-9_-]+\\.(?:jpg|png|webp)}", self.media)
        r.add_get("/api/admin/overview", self.overview)
        r.add_get("/api/admin/puzzles", self.puzzles)
        r.add_get("/api/admin/puzzle/{id:\\d+}", self.puzzle)
        r.add_post("/api/admin/puzzle", self.save_puzzle)
        r.add_post("/api/admin/puzzle/{id:\\d+}/delete", self.delete_puzzle)
        r.add_post("/api/admin/puzzle/{id:\\d+}/accept", self.accept)
        r.add_post("/api/admin/import", self.import_json)
        r.add_post("/api/admin/upload", self.upload)
        r.add_get("/api/admin/audiences", self.audiences)
        r.add_get("/api/admin/broadcast", self.broadcast_status)
        r.add_post("/api/admin/broadcast", self.broadcast)
        r.add_get("/api/admin/settings", self.settings)
        r.add_post("/api/admin/settings", self.save_settings)
        r.add_post("/api/admin/channel", self.add_channel)
        r.add_post("/api/admin/channel/{id:\\d+}/delete", self.delete_channel)
        r.add_post("/api/admin/export", self.export_top)
        r.add_get("/api/admin/winners", self.winners)
        r.add_get("/api/admin/wchat/{uid:\\d+}", self.wchat)
        r.add_post("/api/admin/wchat/{uid:\\d+}", self.wchat_send)
        r.add_post("/api/admin/wsend", self.wsend)
        BotSettingsAPI(self).routes(app)

    # ------------------------------------------------------------------ himoya
    async def _admin(self, request: web.Request):
        user = await self.w._user(request)
        if not user:
            return None, _fail("Mini App'ni Telegram ichidan oching.", 401)
        if not self.w._is_admin(user.id):
            return None, _fail("Bu bo'lim faqat adminlar uchun.", 403)
        return user, None

    # ------------------------------------------------------------- boshqaruv
    async def overview(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        g, now = self.game, self.game.now()
        day = g.day_number(now)
        stats = await self.db.stats()
        puzzles = await g.puzzles()
        today_ids = [p.id for p in puzzles if p.day == day]
        answers_today = correct_today = 0
        if today_ids:
            marks = ",".join("?" * len(today_ids))
            async with self.db.conn.execute(
                f"SELECT COUNT(*), COALESCE(SUM(correct), 0) FROM answers WHERE puzzle_id IN ({marks})", today_ids
            ) as cur:
                answers_today, correct_today = map(int, await cur.fetchone())
        upcoming = [(g.opens_at(p), p) for p in puzzles if g.puzzle_state(p, now) == "upcoming"]
        upcoming.sort(key=lambda x: x[0])
        nxt = upcoming[0] if upcoming else None
        start = g.start_date()
        return _ok(
            now=now.isoformat(), status=g.status(now), day=day, days=g.days,
            start=start.isoformat() if start else None, end=g.end_at().isoformat() if g.end_at() else None,
            next=None if not nxt else {"at": nxt[0].isoformat(), "kind": SLOT_TITLES[nxt[1].slot], "opens": nxt[1].opens},
            users=stats["users"], users_today=stats["today"], players=stats["players"],
            answers_today=answers_today, correct_today=correct_today,
            refs=stats["refs_total"] + stats["refs_pending"], refs_confirmed=stats["refs_total"],
            puzzles=len(puzzles), puzzles_today=len(today_ids), top=g.top,
        )

    # -------------------------------------------------------------- jumboqlar
    def _meta(self, p, counts, now) -> dict:
        g = self.game
        return {
            "id": p.id, "code": p.code, "day": p.day, "slot": p.slot, "kind": SLOT_TITLES[p.slot], "title": p.title,
            "points": p.points, "opens": p.opens, "closes": p.closes, "closes_next_day": p.closes_next_day,
            "opens_at": g.opens_at(p).isoformat() if g.opens_at(p) else None,
            "closes_at": g.closes_at(p).isoformat() if g.closes_at(p) else None,
            "state": g.puzzle_state(p, now) if g.start_date() else "upcoming",
            "answers": counts[0], "correct": counts[1], "has_hint": bool(p.hint), "has_image": bool(p.image),
        }

    async def puzzles(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        now = self.game.now()
        stats = await self.game.puzzle_stats()
        start = self.game.start_date()
        return _ok(
            day=self.game.day_number(now), days=self.game.days, start=start.isoformat() if start else None,
            items=[self._meta(p, (total, correct), now) for p, total, correct in stats],
        )

    async def puzzle(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        p = await self.game.puzzle(int(request.match_info["id"]))
        if not p:
            return _fail("Jumboq topilmadi.", 404)
        first = await self.game.first_correct(p.id)
        all_ids = [x.id for x in await self.game.puzzles()]
        return _ok(
            puzzle={**self._meta(p, await self.game.answer_counts(p.id), self.game.now()),
                    "body": p.body, "image": p.image, "answers_list": p.answers, "hint": p.hint,
                    "no": all_ids.index(p.id) + 1 if p.id in all_ids else None},
            hints=await self.game.hint_count(p.id),
            wrong=await self.game.wrong_answers(p.id),
            first=None if not first else {"name": first["name"], "at": first["answered_at"]},
        )

    async def save_puzzle(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        data = await self.w._json(request)
        pid = data.get("id")
        if pid and not await self.game.puzzle(int(pid)):
            return _fail("Jumboq topilmadi.", 404)
        try:
            pid = await self.game.save_puzzle(data, int(pid) if pid else None)
        except ValueError as exc:
            return _fail(str(exc).removeprefix("1-jumboq: "))
        return _ok(id=pid)

    async def delete_puzzle(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        if not await self.game.delete_puzzle(int(request.match_info["id"])):
            return _fail("Javob berilgan jumboqni o'chirib bo'lmaydi.")
        return _ok()

    async def accept(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        answer = str((await self.w._json(request)).get("answer", ""))
        try:
            before, after = await self.game.accept_answer(int(request.match_info["id"]), answer)
        except ValueError:
            return _fail("Jumboq yoki javob topilmadi.")
        return _ok(before=before, after=after, added=after - before)

    async def import_json(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        try:
            data = json.loads(await request.text())
            added, updated = await self.game.import_puzzles(data)
        except json.JSONDecodeError as exc:
            return _fail(f"JSON o'qilmadi: {exc}")
        except ValueError as exc:
            return _fail(str(exc))
        return _ok(added=added, updated=updated)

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
        return web.FileResponse(path, headers={"Cache-Control": "public, max-age=604800"})

    def _media_path(self, url: str) -> Path | None:
        m = re.fullmatch(r"/media/([A-Za-z0-9_-]+\.(?:jpg|png|webp))", url or "")
        path = self.uploads / m.group(1) if m else None
        return path if path and path.is_file() else None

    # ------------------------------------------------------------------- e'lon
    async def _segment(self, key: str) -> list[int]:
        if key in ("all", "players", "noplay"):
            return await self.db.segment_user_ids(key)
        # idle: o'yinchilar, bugungi (ochilgan) jumboqlarning hech biriga javob bermagan
        now = self.game.now()
        day = self.game.day_number(now)
        ids = [p.id for p in await self.game.puzzles() if p.day == day and self.game.puzzle_state(p, now) != "upcoming"]
        if not ids:
            return []
        marks = ",".join("?" * len(ids))
        async with self.db.conn.execute(
            "SELECT user_id FROM users WHERE is_blocked = 0 AND game_joined_at IS NOT NULL AND user_id NOT IN "
            f"(SELECT user_id FROM answers WHERE puzzle_id IN ({marks}))",
            ids,
        ) as cur:
            return [row[0] async for row in cur]

    async def audiences(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        return _ok(items=[{"key": k, "label": v, "count": len(await self._segment(k))} for k, v in SEGMENTS.items()])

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
        play = play_kb(self.db) if data.get("play") else None

        def markup(uid: int):
            # Tugmalar (ref bo'lsa — har kimga shaxsiy) + «O'ynash» tugmasi
            kb = build_markup(rows, self.w.bot_username, uid) if rows else None
            if play:
                kb_rows = (kb.inline_keyboard if kb else []) + play.inline_keyboard
                return type(play)(inline_keyboard=kb_rows)
            return kb

        if rows and not needs_personal_markup(rows):
            fixed = markup(0)
            markup = lambda uid: fixed  # noqa: E731
        ids = await self._segment(segment)
        if data.get("test"):
            ids = [user.id]
        if not ids:
            return _fail("Bu guruhda hech kim yo'q.")
        self.job = {"segment": SEGMENTS[segment], "total": len(ids), "sent": 0, "failed": 0, "blocked": 0,
                    "done": False, "test": bool(data.get("test")), "started": datetime.now().isoformat()}
        self._job_task = asyncio.create_task(self._run(ids, text, image, markup))
        return _ok(job=self._job_view())

    async def _run(self, ids: list[int], text: str, image: Path | None, markup) -> None:
        result, job = BroadcastResult(total=len(ids)), self.job
        file_id: list[str] = []

        async def send(uid: int):
            if image:
                photo = file_id[0] if file_id else FSInputFile(image)
                msg = await self.bot.send_photo(uid, photo, caption=text or None, reply_markup=markup(uid))
                if not file_id and msg.photo:
                    file_id.append(msg.photo[-1].file_id)
            else:
                await self.bot.send_message(uid, text, reply_markup=markup(uid), disable_web_page_preview=True)

        try:
            for uid in ids:
                await _send_one(self.bot, send, uid, self.db, result)
                job.update(sent=result.sent, failed=result.failed, blocked=result.blocked)
                await asyncio.sleep(1 / 25)
        except Exception:  # noqa: BLE001
            log.exception("E'lon yuborishda xatolik")
        finally:
            job["done"] = True

    # -------------------------------------------------------------- sozlamalar
    async def settings(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        joins = await self.db.join_stats()
        channels = []
        for ch in await self.db.channels():
            try:
                me = await self.bot.get_chat_member(ch.chat_id, self.bot.id)
                admin = me.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
            except TelegramAPIError:
                admin = False
            channels.append({"id": ch.id, "title": ch.title, "link": ch.invite_link, "admin": admin,
                             "joined": joins.get(ch.chat_id, (0, 0))[0]})
        return _ok(
            values={k: self.db.get(k) or "" for k in SETTINGS},
            bot_enabled=self.db.get_bool("bot_enabled"),
            need_phone=self.game.need_phone,
            bloggers=self.game.blogger_ids(),
            admins=len(set(self.config.admin_ids) | self.db.db_admins),
            channels=channels,
        )

    async def save_settings(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        data = await self.w._json(request)
        updates: dict[str, str] = {}
        limits = {"game_days": (1, 31), "game_top": (1, 1000), "game_bonus": (0, 100), "game_hint_penalty": (0, 100)}
        for key, (lo, hi) in limits.items():
            if key in data:
                try:
                    value = int(data[key])
                except (TypeError, ValueError):
                    return _fail("Son kiriting.")
                if not lo <= value <= hi:
                    return _fail(f"Qiymat {lo}–{hi} oralig'ida bo'lsin.")
                updates[key] = str(value)
        if "game_start" in data:
            value = str(data["game_start"] or "")
            if value:
                try:
                    date.fromisoformat(value)
                except ValueError:
                    return _fail("Sana noto'g'ri.")
            updates["game_start"] = value
        if "game_reminder" in data:
            value = str(data["game_reminder"] or "")
            if value:
                try:
                    _hm(value)
                except ValueError:
                    return _fail("Vaqt HH:MM ko'rinishida bo'lsin.")
            updates["game_reminder"] = value
        if "support_username" in data:
            value = re.sub(r"^(https?://)?(t\.me/|telegram\.me/)?@?", "", str(data["support_username"] or "").strip()).strip("/")
            if value and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,31}", value):
                return _fail("Username noto'g'ri: masalan @aql_admin")
            updates["support_username"] = value
        if "bloggers" in data:
            raw = re.split(r"[\s,]+", str(data["bloggers"]).strip())
            ids = [x for x in raw if x]
            if not all(x.isdigit() for x in ids):
                return _fail("Bloggerlar uchun faqat Telegram ID raqamlari.")
            updates["blogger_ids"] = ",".join(dict.fromkeys(ids))
        if "need_phone" in data:
            updates["game_need_phone"] = "1" if data["need_phone"] else "0"
        if "bot_enabled" in data:
            updates["bot_enabled"] = "1" if data["bot_enabled"] else "0"
        rescore = any(k in updates and updates[k] != (self.db.get(k) or "") for k in ("game_top", "game_bonus", "game_hint_penalty"))
        for key, value in updates.items():
            await self.db.set(key, value)
        if rescore:
            await self.game.rescore_all()
        return _ok(rescored=rescore)

    async def add_channel(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        raw = str((await self.w._json(request)).get("ref", "")).strip()
        if raw.startswith("https://t.me/") and "+" not in raw:
            raw = "@" + raw.removeprefix("https://t.me/").strip("/")
        if not raw:
            return _fail("Kanal username'ini yozing, masalan @kanal.")
        ref: int | str = int(raw) if raw.lstrip("-").isdigit() else (raw if raw.startswith("@") else "@" + raw)
        try:
            chat = await self.bot.get_chat(ref)
            me = await self.bot.get_chat_member(chat.id, self.bot.id)
        except TelegramAPIError:
            return _fail("Kanal topilmadi yoki bot unga qo'shilmagan.")
        if me.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR):
            return _fail("Bot bu kanalda admin emas. Avval botni kanalga admin qiling.")
        link = f"https://t.me/{chat.username}" if chat.username else chat.invite_link
        if not link:
            try:
                link = await self.bot.export_chat_invite_link(chat.id)
            except TelegramAPIError:
                return _fail("Taklif havolasini olib bo'lmadi.")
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

    # ----------------------------------------------------------------- eksport
    async def winners(self, request: web.Request) -> web.Response:
        """G'oliblar (kitob oladiganlar) — ism, telefon, manzil bilan."""
        _, err = await self._admin(request)
        if err:
            return err
        items = []
        summary = await self.db.wm_summary()
        for row in await self.game.standings():
            if not row["prize"]:
                continue
            sm = summary.get(row["user_id"]) or {}
            pl = await self.game.player(row["user_id"])
            items.append({
                "place": row["place"], "id": row["user_id"], "name": row["name"] or str(row["user_id"]),
                "username": pl["username"] or "", "phone": pl["phone"] or "", "address": (pl["address"] or "").strip(),
                "points": row["points"] or 0, "solved": row["solved"] or 0,
                "unread": sm.get("unread") or 0, "msgs": sm.get("total") or 0, "last": sm.get("last"),
            })
        return _ok(items=items, top=self.game.top, status=self.game.status(),
                   with_address=sum(1 for i in items if i["address"]))

    async def wchat(self, request: web.Request) -> web.Response:
        _, err = await self._admin(request)
        if err:
            return err
        uid = int(request.match_info["uid"])
        pl = await self.game.player(uid)
        if not pl:
            return _fail("Foydalanuvchi topilmadi.", 404)
        msgs = await self.db.wm_thread(uid)
        await self.db.wm_seen(uid)
        row = await winner_chat.winner_row(self.game, uid)
        return _ok(user={"id": uid, "name": pl["game_name"] or pl["full_name"] or str(uid), "username": pl["username"] or "",
                         "phone": pl["phone"] or "", "address": pl["address"] or "", "place": row["place"] if row else None},
                   items=msgs)

    async def wchat_send(self, request: web.Request) -> web.Response:
        user, err = await self._admin(request)
        if err:
            return err
        uid = int(request.match_info["uid"])
        text = str((await request.json()).get("text", "")).strip()
        if not text:
            return _fail("Xabar bo'sh.")
        if not await winner_chat.to_winner(self.bot, self.db, uid, text, user.id):
            return _fail("Xabar yetib bormadi — foydalanuvchi botni bloklagan bo'lishi mumkin.")
        return _ok(items=await self.db.wm_thread(uid))

    async def wsend(self, request: web.Request) -> web.Response:
        """Bir nechta g'olibga birdaniga (masalan, manzil yubormaganlarga)."""
        user, err = await self._admin(request)
        if err:
            return err
        data = await request.json()
        text = str(data.get("text", "")).strip()
        ids = [int(x) for x in data.get("ids", []) if str(x).lstrip("-").isdigit()][:500]
        if not text or not ids:
            return _fail("Xabar yoki qabul qiluvchilar bo'sh.")
        sent = 0
        for uid in ids:
            sent += await winner_chat.to_winner(self.bot, self.db, uid, text, user.id)
            await asyncio.sleep(0.05)
        return _ok(sent=sent, total=len(ids))

    async def export_top(self, request: web.Request) -> web.Response:
        user, err = await self._admin(request)
        if err:
            return err
        file, total = await build_top_csv(self.game, self.config.tz)
        if not total:
            return _fail("Hali ball to'plagan o'yinchi yo'q.")
        try:
            await self.bot.send_document(user.id, file, caption=f"🏆 Jami {total} o'yinchi. G'oliblar — {self.game.top} kishi («G'olib» ustuni, bloggerlarsiz).")
        except TelegramAPIError:
            return _fail("Botga fayl yuborib bo'lmadi. Avval botga /start yozing.")
        return _ok(total=total)


async def build_top_csv(game: Game, tz) -> tuple[BufferedInputFile, int]:
    rows = await game.standings()
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["O'rin", "ID", "Ism", "Username", "Telefon", "Ball", "Topgan", "Vaqt (s)", "Manzil", "G'olib"])
    for row in rows:
        player = await game.player(row["user_id"])
        writer.writerow([
            row["place"], row["user_id"], row["name"], f"@{player['username']}" if player["username"] else "",
            player["phone"] or "", row["points"], row["solved"], round(row["spent"] or 0),
            player["address"] or "", "ha" if row["prize"] else ("blogger" if row["blogger"] else ""),
        ])
    name = f"aql_chempionati_{datetime.now(tz).strftime('%Y%m%d_%H%M')}.csv"
    return BufferedInputFile(buffer.getvalue().encode("utf-8-sig"), filename=name), len(rows)
