"""Ishga tushirish: python -m archa"""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo

from archa.bot import router
from archa.tabrik import router as tabrik_router
from archa.config import load_config
from archa.db import Database
from archa.service import Service
from archa.web import start_web


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = load_config()
    db = Database(config.db_path)
    await db.connect()

    if config.dev:
        # Telegram'siz: faqat Mini App serveri (lokal sinov uchun)
        svc = Service(None, db, config, "archa_dev_bot")
        runner = await start_web(svc)
        asyncio.create_task(svc.online_loop())
        logging.warning("DEV rejim: bot ishga tushmadi, obuna va to'lovlar soxta.")
        try:
            await asyncio.Event().wait()
        finally:
            await runner.cleanup()
            await db.close()
        return

    bot = Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    me = await bot.get_me()
    svc = Service(bot, db, config, me.username or "")

    if config.shared:
        # Boshqa bot (Aql chempionati) tokeni: uning yangilanishlariga, buyruqlari va menyu tugmasiga
        # tegmaymiz — faqat Mini App serveri, xabar yuborish va 1-yanvardagi ochilish.
        if not config.app_name:
            logging.warning("ARCHA_APP_NAME bo'sh: ulashish havolasi botning /start'iga olib boradi.")
        runner = await start_web(svc)
        opener = asyncio.create_task(svc.opener_loop())
        backups = asyncio.create_task(svc.backup_loop())
        logger = asyncio.create_task(svc.log_loop())
        online = asyncio.create_task(svc.online_loop())
        logging.info("Archa (umumiy bot rejimi) ishga tushdi: @%s/%s", me.username, config.app_name)
        try:
            await asyncio.Event().wait()
        finally:
            opener.cancel()
            backups.cancel()
            logger.cancel()
            online.cancel()
            await runner.cleanup()
            await db.close()
            await bot.session.close()
        return

    dp = Dispatcher()
    dp["svc"] = svc

    @dp.update.outer_middleware()
    async def _online(handler, event, data):   # «hozir onlayn»: botga yozgan / tugma bosgan
        user = data.get("event_from_user")
        if user:
            svc.touch(user.id, "bot")
        return await handler(event, data)

    dp.include_router(tabrik_router)   # holatli (FSM) qadamlar umumiy fallback'dan oldin
    dp.include_router(router)

    await bot.set_my_commands([BotCommand(command="start", description="Archani ochish"),
                               BotCommand(command="lang", description="🌐 Til · Язык · Тіл")])
    if config.webapp_url:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text="🎄 Archa", web_app=WebAppInfo(url=config.webapp_url + "/"))
        )
    runner = await start_web(svc)
    opener = asyncio.create_task(svc.opener_loop())
    backups = asyncio.create_task(svc.backup_loop())
    logger = asyncio.create_task(svc.log_loop())
    online = asyncio.create_task(svc.online_loop())
    logging.info("Archa boti ishga tushdi: @%s", me.username)
    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        opener.cancel()
        backups.cancel()
        logger.cancel()
        online.cancel()
        await runner.cleanup()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
