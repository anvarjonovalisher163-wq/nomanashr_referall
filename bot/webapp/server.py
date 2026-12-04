"""Admin panel (Telegram Mini App) uchun veb-server: statik sahifa va JSON API.

aiohttp aiogram bilan birga keladi — qo'shimcha kutubxona kerak emas.
"""
from __future__ import annotations

import logging
from pathlib import Path

from aiogram import Bot
from aiohttp import web

from bot.config import Config
from bot.db import Database
from bot.webapp.admin import AdminAPI
from bot.webapp.auth import WebAppUser, validate_init_data

log = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"


class WebApp:
    def __init__(self, bot: Bot, db: Database, config: Config, bot_username: str) -> None:
        self.bot = bot
        self.db = db
        self.config = config
        self.bot_username = bot_username

    def app(self) -> web.Application:
        app = web.Application(middlewares=[self._security_headers], client_max_size=6 * 1024 * 1024)
        app.router.add_get("/", self.index)
        app.router.add_static("/static/", STATIC, show_index=False)
        app.router.add_get("/api/me", self.me)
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
        return validate_init_data(init_data, self.config.bot_token)

    def _is_admin(self, user_id: int) -> bool:
        return user_id in self.config.admin_ids or user_id in self.db.db_admins

    async def _json(self, request: web.Request) -> dict:
        try:
            data = await request.json()
        except Exception:  # noqa: BLE001 — noto'g'ri JSON
            return {}
        return data if isinstance(data, dict) else {}

    async def me(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return web.json_response({"ok": False, "message": "Panelni Telegram ichidan oching."}, status=401)
        return web.json_response({
            "ok": True, "id": user.id, "name": user.first_name or user.full_name,
            "is_admin": self._is_admin(user.id), "bot": self.bot_username,
        })


async def start_webapp(bot: Bot, db: Database, config: Config, bot_username: str) -> web.AppRunner:
    runner = web.AppRunner(WebApp(bot, db, config, bot_username).app(), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, config.webapp_host, config.webapp_port).start()
    log.info("Admin panel serveri: http://%s:%s", config.webapp_host, config.webapp_port)
    return runner
