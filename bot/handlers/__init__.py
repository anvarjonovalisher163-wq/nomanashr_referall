from aiogram import Router

from bot.handlers import admin_link, user, winner_chat


def setup_routers() -> Router:
    root = Router(name="root")
    # Admin panel Mini App ichida; botda faqat uni ochadigan /admin buyrug'i qolgan.
    root.include_routers(winner_chat.router, admin_link.router, user.router)
    return root
