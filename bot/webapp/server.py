"""Mini App uchun veb-server: statik sahifa va JSON API (aiohttp — aiogram bilan birga keladi)."""
from __future__ import annotations

import html
import logging
import re
from datetime import datetime
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiohttp import web

from bot.config import Config
from bot.db import Database
from bot.services import subscription, winner_chat
from bot.services.buttons import ref_link
from bot.services.referrals import on_user_verified
from bot.services.game import SLOT_TITLES, Game, Puzzle
from bot.webapp.admin import AdminAPI
from bot.webapp.auth import WebAppUser, validate_init_data

log = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"
ERRORS = {
    "unauthorized": "Mini App'ni Telegram ichidan oching.",
    "only_winners": "Adminga yozish faqat g'oliblar uchun.",
    "empty_msg": "Xabarni yozing.",
    "not_registered": "Avval ro'yxatdan o'ting.",
    "not_found": "Jumboq topilmadi.",
    "closed": "Bu jumboq hozir yopiq.",
    "already": "Bu jumboqqa allaqachon javob bergansiz.",
    "empty": "Javobni yozing.",
    "no_hint": "Bu jumboqda ishora yo'q.",
    "no_hints_left": "Ishora qolmagan. Do'st chaqirib ishora oling.",
    "answered": "Javob berilgan jumboqqa ishora ochilmaydi.",
    "bad_name": "Ism 2–32 belgidan iborat bo'lsin.",
    "bad_address": "Manzilni to'liqroq yozing.",
    "not_winner": "Manzil faqat Top g'oliblaridan so'raladi.",
    "disabled": "Bot vaqtincha texnik ishlar sababli to'xtatilgan.",
}


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def _error(code: str, status: int = 400) -> web.Response:
    return web.json_response({"ok": False, "error": code, "message": ERRORS.get(code, code)}, status=status)


class WebApp:
    def __init__(self, bot: Bot, db: Database, config: Config, bot_username: str) -> None:
        self.bot = bot
        self.db = db
        self.config = config
        self.bot_username = bot_username
        self.game = Game(db, config.tz)

    # ------------------------------------------------------------------ setup
    def app(self) -> web.Application:
        app = web.Application(middlewares=[self._security_headers], client_max_size=6 * 1024 * 1024)
        app.router.add_get("/", self.index)
        app.router.add_static("/static/", STATIC, show_index=False)
        app.router.add_get("/api/state", self.state)
        app.router.add_get("/api/puzzle/{id:\\d+}", self.puzzle)
        app.router.add_post("/api/answer", self.answer)
        app.router.add_post("/api/hint", self.hint)
        app.router.add_get("/api/leaderboard", self.leaderboard)
        app.router.add_get("/api/friends", self.friends)
        app.router.add_post("/api/name", self.name)
        app.router.add_post("/api/check-sub", self.check_sub)
        app.router.add_post("/api/address", self.address)
        app.router.add_get("/api/wchat", self.wchat)
        app.router.add_post("/api/wchat", self.wchat_send)
        AdminAPI(self).routes(app)
        return app

    @web.middleware
    async def _security_headers(self, request: web.Request, handler):
        response = await handler(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    async def index(self, _: web.Request) -> web.Response:
        return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    # ------------------------------------------------------------------- auth
    async def _user(self, request: web.Request) -> WebAppUser | None:
        header = request.headers.get("Authorization", "")
        init_data = header[4:] if header.startswith("tma ") else ""
        user = validate_init_data(init_data, self.config.bot_token)
        if not user:
            return None
        existing = await self.db.get_user(user.id)
        if existing is None:
            payload = user.start_param.removeprefix("ref")
            referrer = int(payload) if payload.isdigit() and int(payload) != user.id else None
            if referrer and not await self.db.get_user(referrer):
                referrer = None
            await self.db.add_user(user.id, user.full_name, user.username, referrer)
        return user

    def _is_admin(self, user_id: int) -> bool:
        return user_id in self.config.admin_ids or user_id in self.db.db_admins

    async def _missing_channels(self, user_id: int, use_cache: bool = True) -> list[dict]:
        missing = await subscription.unsubscribed_channels(self.bot, self.db, user_id, use_cache)
        await self.db.track_subscriptions(user_id, {ch.chat_id for ch in missing})
        if not missing or not self.db.get_bool("ref_requires_sub"):
            await on_user_verified(self.bot, self.db, user_id)
        return [{"title": ch.title, "url": ch.invite_link} for ch in missing]

    async def _guard(self, request: web.Request, need_registered: bool = True):
        """(user, player) yoki xato javobi."""
        user = await self._user(request)
        if not user:
            return None, None, _error("unauthorized", 401)
        if not self.db.get_bool("bot_enabled") and not self._is_admin(user.id):
            return None, None, _error("disabled", 503)
        player = await self.game.player(user.id)
        if need_registered:
            if not player["game_joined_at"] or await self._missing_channels(user.id):
                return None, None, _error("not_registered", 403)
        return user, player, None

    async def _json(self, request: web.Request) -> dict:
        try:
            data = await request.json()
        except Exception:  # noqa: BLE001 — noto'g'ri JSON
            return {}
        return data if isinstance(data, dict) else {}

    # --------------------------------------------------------------- yordamchi
    def _puzzle_meta(self, p: Puzzle, mine: dict | None, counts: tuple[int, int], now: datetime) -> dict:
        state = self.game.puzzle_state(p, now)
        return {
            "id": p.id,
            "day": p.day,
            "slot": p.slot,
            "kind": SLOT_TITLES[p.slot],
            "title": p.title if state != "upcoming" else None,
            "points": p.points,
            "opens": p.opens,
            "opens_at": _iso(self.game.opens_at(p)),
            "closes_at": _iso(self.game.closes_at(p)),
            "state": state,
            "answers": counts[0],
            "bonus_left": max(self.game.top - counts[1], 0),
            "has_hint": bool(p.hint),
            "mine": None if not mine else {
                "correct": bool(mine["correct"]), "points": mine["points"], "correct_no": mine["correct_no"],
            },
        }

    async def _standing(self, user_id: int) -> dict:
        rows = await self.game.standings()
        me = next((r for r in rows if r["user_id"] == user_id), None)
        points = me["points"] if me else 0
        rank = me["place"] if me else len(rows) + 1
        _, border = self.game.prize_line(rows)
        blogger = user_id in self.game.blogger_ids()
        winner = bool(me and me["prize"] and points > 0)
        gap = 0 if winner or blogger else max(border - points + 1, 1)
        return {"points": points, "rank": rank, "gap": gap, "border": border, "ranked": len(rows),
                "winner": winner, "blogger": blogger}

    # -------------------------------------------------------------------- API
    async def state(self, request: web.Request) -> web.Response:
        user, player, err = await self._guard(request, need_registered=False)
        if err:
            return err
        if not player["game_name"]:
            name = (user.first_name or user.full_name or "O'yinchi")[:32]
            await self.game.set_name(user.id, name)
            player = await self.game.player(user.id)
        missing = await self._missing_channels(user.id)
        if not missing and not player["game_joined_at"] and not self.game.need_phone:
            await self.game.join(user.id)  # raqam so'ralmaydi — obuna bo'lgani yetarli
            player = await self.game.player(user.id)
        game, now = self.game, self.game.now()
        puzzles = await game.puzzles()
        mine = await game.my_answers(user.id)
        earned, used = await game.hints(user.id)
        day = game.day_number(now)

        today, cases = [], []
        for p in puzzles:
            answered = mine.get(p.id)
            state = game.puzzle_state(p, now)
            if answered:
                cases.append("correct" if answered["correct"] else "wrong")
            elif state == "closed":
                cases.append("missed")
            else:
                cases.append(state)
            if p.day == day:
                today.append(self._puzzle_meta(p, answered, await game.answer_counts(p.id), now))
        upcoming = [p for p in puzzles if game.puzzle_state(p, now) == "upcoming"]
        nxt = upcoming[0] if upcoming else None

        day_points = await game.day_points(user.id)
        bars = [{"day": d, "base": day_points.get(d, (0, 0))[0], "bonus": day_points.get(d, (0, 0))[1]}
                for d in range(1, game.days + 1)]
        standing = await self._standing(user.id)
        return web.json_response({
            "ok": True,
            "now": now.isoformat(),
            "status": game.status(now),
            "day": day,
            "days": game.days,
            "top": game.top,
            "bonus": self.db.get_int("game_bonus"),
            "support": self.db.get("support_username") or "",
            "penalty": self.db.get_int("game_hint_penalty"),
            "start": game.start_date().isoformat() if game.start_date() else None,
            "end": _iso(game.end_at()),
            "players": await game.players_count(),
            "total_puzzles": len(puzzles),
            "me": {
                "id": user.id,
                "is_admin": self._is_admin(user.id),
                "name": player["game_name"],
                "phone": bool(player["phone"]),
                "missing": missing,
                "need_phone": game.need_phone,
                "registered": bool(player["game_joined_at"]) and not missing,
                "hints_left": max(earned - used, 0),
                "hints_earned": earned,
                "hints_used": used,
                "address": bool(player["address"]),
                "ref_link": ref_link(self.bot_username, user.id),
                **standing,
            },
            "today": today,
            "next": None if not nxt else {
                "id": nxt.id, "day": nxt.day, "slot": nxt.slot, "kind": SLOT_TITLES[nxt.slot],
                "points": nxt.points, "opens": nxt.opens, "opens_at": _iso(game.opens_at(nxt)),
            },
            "cases": cases,
            "case_ids": [p.id for p in puzzles],
            "bars": bars,
        })

    async def puzzle(self, request: web.Request) -> web.Response:
        user, _, err = await self._guard(request)
        if err:
            return err
        p = await self.game.puzzle(int(request.match_info["id"]))
        if not p or self.game.puzzle_state(p) == "upcoming":
            return _error("not_found", 404)
        mine = (await self.game.my_answers(user.id)).get(p.id)
        meta = self._puzzle_meta(p, mine, await self.game.answer_counts(p.id), self.game.now())
        earned, used = await self.game.hints(user.id)
        opened = await self.game.hint_opened(user.id, p.id)
        meta.update({
            "body": p.body,
            "image": p.image,
            "hint": p.hint if opened else None,
            "hints_left": max(earned - used, 0),
            "now": self.game.now().isoformat(),
        })
        return web.json_response({"ok": True, "puzzle": meta})

    async def answer(self, request: web.Request) -> web.Response:
        user, _, err = await self._guard(request)
        if err:
            return err
        data = await self._json(request)
        p = await self.game.puzzle(int(data.get("puzzle_id") or 0))
        if not p:
            return _error("not_found", 404)
        try:
            result = await self.game.submit(user.id, p, str(data.get("answer", "")))
        except ValueError as exc:
            return _error(str(exc))
        standing = await self._standing(user.id)
        return web.json_response({"ok": True, "result": result, "me": standing, "puzzle": {
            "id": p.id, "day": p.day, "kind": SLOT_TITLES[p.slot], "points": p.points,
        }})

    async def hint(self, request: web.Request) -> web.Response:
        user, _, err = await self._guard(request)
        if err:
            return err
        data = await self._json(request)
        p = await self.game.puzzle(int(data.get("puzzle_id") or 0))
        if not p:
            return _error("not_found", 404)
        try:
            text = await self.game.open_hint(user.id, p)
        except ValueError as exc:
            return _error(str(exc))
        earned, used = await self.game.hints(user.id)
        return web.json_response({"ok": True, "hint": text, "hints_left": max(earned - used, 0)})

    async def leaderboard(self, request: web.Request) -> web.Response:
        user, _, err = await self._guard(request, need_registered=False)
        if err:
            return err
        tab = request.query.get("tab", "all")
        if tab == "today":
            rows = await self.game.standings(day=self.game.day_number())
        elif tab == "bloggers":
            rows = await self.game.standings(only=self.game.blogger_ids())
        else:
            tab, rows = "all", await self.game.standings()
        top = self.game.top
        me = next((r for r in rows if r["user_id"] == user.id), None)
        # Bloggerlar bo'limida sovg'a yo'q; boshqalarida kitob chizig'i oxirgi g'olibdan keyin
        line, border = (0, 0) if tab == "bloggers" else self.game.prize_line(rows)
        items = [{"place": r["place"], "name": r["name"], "points": r["points"], "me": r["user_id"] == user.id,
                  "blogger": r["blogger"]} for r in rows[:max(top, line)]]
        points = me["points"] if me else 0
        winner = bool(me and me["prize"] and points > 0)
        return web.json_response({
            "ok": True, "tab": tab, "top": top, "items": items, "total": len(rows), "line": line,
            "me": {
                "place": me["place"] if me else len(rows) + 1,
                "points": points,
                "winner": winner,
                "blogger": bool(me and me["blogger"]),
                "gap": 0 if winner or (me and me["blogger"]) else max(border - points + 1, 1),
            },
        })

    async def friends(self, request: web.Request) -> web.Response:
        user, _, err = await self._guard(request, need_registered=False)
        if err:
            return err
        rows = await self.game.friends(user.id)
        earned, used = await self.game.hints(user.id)
        return web.json_response({
            "ok": True,
            "link": ref_link(self.bot_username, user.id),
            "invited": len(rows),
            "confirmed": earned,
            "used": used,
            "left": max(earned - used, 0),
            "items": [{"name": r["name"] or "Do'st", "confirmed": bool(r["confirmed"])} for r in rows[:50]],
        })

    async def name(self, request: web.Request) -> web.Response:
        user, _, err = await self._guard(request, need_registered=False)
        if err:
            return err
        name = re.sub(r"\s+", " ", str((await self._json(request)).get("name", ""))).strip()
        if not 2 <= len(name) <= 32:
            return _error("bad_name")
        await self.game.set_name(user.id, name)
        return web.json_response({"ok": True, "name": name})

    async def check_sub(self, request: web.Request) -> web.Response:
        user, _, err = await self._guard(request, need_registered=False)
        if err:
            return err
        subscription.invalidate(user.id)
        missing = await self._missing_channels(user.id, use_cache=False)
        return web.json_response({"ok": True, "missing": missing})

    async def address(self, request: web.Request) -> web.Response:
        user, player, err = await self._guard(request)
        if err:
            return err
        if self.game.status() != "finished" or not (await self._standing(user.id))["winner"]:
            return _error("not_winner", 403)
        text = re.sub(r"\s+", " ", str((await self._json(request)).get("address", ""))).strip()[:300]
        if len(text) < 8:
            return _error("bad_address")
        await self.game.set_address(user.id, text)
        note = (
            f"📦 <b>G'olib manzili</b>\n\n{html.escape(player['game_name'] or '')} "
            f"(<a href=\"tg://user?id={user.id}\">profil</a>)\n📞 {html.escape(player['phone'] or '')}\n"
            f"🏠 {html.escape(text)}"
        )
        for admin_id in self.config.admin_ids | self.db.db_admins:
            try:
                await self.bot.send_message(admin_id, note)
            except TelegramAPIError:
                pass
        return web.json_response({"ok": True})


    async def wchat(self, request: web.Request) -> web.Response:
        """G'olibning admin bilan yozishmasi (Mini App yakuniy ekrani)."""
        user, _, err = await self._guard(request, need_registered=False)
        if err:
            return err
        if not await winner_chat.can_write(self.game, self.db, user.id):
            return _error("only_winners", 403)
        items = await self.db.wm_thread(user.id, 50)
        return web.json_response({"ok": True, "items": [{"mine": not m["from_admin"], "text": m["text"], "at": m["created_at"]} for m in items]})

    async def wchat_send(self, request: web.Request) -> web.Response:
        user, _, err = await self._guard(request, need_registered=False)
        if err:
            return err
        if not await winner_chat.can_write(self.game, self.db, user.id):
            return _error("only_winners", 403)
        text = str((await self._json(request)).get("text", "")).strip()
        if len(text) < 2:
            return _error("empty_msg")
        await winner_chat.from_winner(self.bot, self.db, self.game, user.id, text)
        return await self.wchat(request)


async def start_webapp(bot: Bot, db: Database, config: Config, bot_username: str) -> web.AppRunner:
    runner = web.AppRunner(WebApp(bot, db, config, bot_username).app(), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, config.webapp_host, config.webapp_port).start()
    log.info("Mini App serveri: http://%s:%s", config.webapp_host, config.webapp_port)
    return runner
