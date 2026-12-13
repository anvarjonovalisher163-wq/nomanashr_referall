"""Muhit o'zgaruvchilaridan (.env) sozlamalar."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


@dataclass(frozen=True)
class Price:
    stars: int
    uzs: int


@dataclass(frozen=True)
class Pack:
    id: str
    kind: str       # naqsh | kristall | yulduz
    qty: int
    uzs: int


def _packs(raw: str) -> tuple[Pack, ...]:
    """PACKS=kristall:3:30000,yulduz:3:90000 — tur:soni:narx (so'm)."""
    out = []
    for item in raw.split(","):
        parts = item.strip().split(":")
        if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit() and int(parts[1]) > 1:
            out.append(Pack(f"{parts[0]}{parts[1]}", parts[0], int(parts[1]), int(parts[2])))
    return tuple(out)


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: frozenset[int]
    db_path: str
    tz: ZoneInfo
    open_at: datetime                      # archalar ochiladigan payt (1-yanvar 00:00)
    channels: tuple[str, ...]              # majburiy obuna: @kanal yoki -100...
    webapp_url: str = ""
    host: str = "0.0.0.0"
    port: int = 8090
    card_number: str = ""                  # bo'sh bo'lsa karta orqali to'lov o'chiq
    card_holder: str = ""
    prices: dict[str, Price] = field(default_factory=dict)
    dev: bool = False                      # Telegram'siz sinov rejimi (faqat lokal)
    # shared: boshqa botning (Aql chempionati) tokeni ishlatiladi — yangilanishlarni olmaymiz,
    # faqat xabar yuboramiz va obunani tekshiramiz. Stars yo'q, karta cheki ilova ichida.
    shared: bool = True
    app_name: str = ""                     # BotFather /newapp qisqa nomi: t.me/<bot>/<app_name>
    packs: tuple[Pack, ...] = ()           # shar paketlari (faqat karta orqali)
    # Click (SHOP API) va Payme (Merchant API) — kalitlar faqat serverdagi .env da
    click_service_id: str = ""
    click_merchant_id: str = ""
    click_secret: str = ""
    payme_merchant_id: str = ""
    payme_key: str = ""
    payme_test: bool = False               # checkout.test.paycom.uz (sinov kassasi)
    backup_keep: int = 14                  # kunlik zaxira nusxalari soni


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


def load_config() -> Config:
    load_dotenv()
    dev = os.getenv("ARCHA_DEV", "") == "1"
    token = os.getenv("ARCHA_BOT_TOKEN", "").strip()
    if not token and not dev:
        raise RuntimeError("ARCHA_BOT_TOKEN topilmadi (.env.example ga qarang).")
    admins = frozenset(
        int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x.lstrip("-").isdigit()
    )
    tz = ZoneInfo(os.getenv("TIMEZONE", "Asia/Tashkent"))
    raw_open = os.getenv("OPEN_AT", "2027-01-01T00:00:00")
    open_at = datetime.fromisoformat(raw_open)
    if open_at.tzinfo is None:
        open_at = open_at.replace(tzinfo=tz)
    channels = tuple(c.strip() for c in os.getenv("CHANNELS", "").split(",") if c.strip())
    prices = {
        "naqsh": Price(_int("PRICE_NAQSH_STARS", 25), _int("PRICE_NAQSH_UZS", 6000)),
        "kristall": Price(_int("PRICE_KRISTALL_STARS", 50), _int("PRICE_KRISTALL_UZS", 12000)),
        "musiqa": Price(_int("PRICE_MUSIQA_STARS", 60), _int("PRICE_MUSIQA_UZS", 15000)),
        "surat": Price(_int("PRICE_SURAT_STARS", 60), _int("PRICE_SURAT_UZS", 15000)),
        "yurak": Price(_int("PRICE_YURAK_STARS", 60), _int("PRICE_YURAK_UZS", 15000)),
        "salyut": Price(_int("PRICE_SALYUT_STARS", 100), _int("PRICE_SALYUT_UZS", 25000)),
        "yulduz": Price(_int("PRICE_YULDUZ_STARS", 150), _int("PRICE_YULDUZ_UZS", 35000)),
        "sirli": Price(_int("PRICE_SIRLI_STARS", 50), _int("PRICE_SIRLI_UZS", 12000)),
        "jamoa": Price(_int("PRICE_JAMOA_STARS", 80), _int("PRICE_JAMOA_UZS", 20000)),
        "kapsula": Price(_int("PRICE_KAPSULA_STARS", 60), _int("PRICE_KAPSULA_UZS", 15000)),
        "qor": Price(_int("PRICE_QOR_STARS", 40), _int("PRICE_QOR_UZS", 10000)),
        "pochta": Price(_int("PRICE_POCHTA_STARS", 50), _int("PRICE_POCHTA_UZS", 12000)),
        "bashorat": Price(_int("PRICE_BASHORAT_STARS", 35), _int("PRICE_BASHORAT_UZS", 8000)),
        "video": Price(_int("PRICE_VIDEO_STARS", 100), _int("PRICE_VIDEO_UZS", 25000)),
        "atirgul": Price(_int("PRICE_ATIRGUL_STARS", 40), _int("PRICE_ATIRGUL_UZS", 10000)),
        "maktub": Price(_int("PRICE_MAKTUB_STARS", 80), _int("PRICE_MAKTUB_UZS", 20000)),
        "medalyon": Price(_int("PRICE_MEDALYON_STARS", 100), _int("PRICE_MEDALYON_UZS", 25000)),
        "uzuk": Price(_int("PRICE_UZUK_STARS", 120), _int("PRICE_UZUK_UZS", 30000)),
        "ikkimiz": Price(_int("PRICE_IKKIMIZ_STARS", 80), _int("PRICE_IKKIMIZ_UZS", 20000)),
        "kaptar": Price(_int("PRICE_KAPTAR_STARS", 100), _int("PRICE_KAPTAR_UZS", 25000)),
    }
    for item in ("bg:kamin", "bg:kutubxona", "bg:mehmonxona"):
        prices[item] = Price(50, 12000)
    prices["tab:premium"] = Price(40, 9900)   # premium tabriknoma: 7 ta dizayn, bir marta
    prices["tq:card"] = Price(20, 5000)       # tabrik qutisi (1-si bepul)
    # archalar: qimmatrog'i — kattaroq (logic.TREE_CAP)
    for tid, uzs in (("kumush", 9900), ("atlas", 14900), ("nurli", 19900), ("qorli", 24900), ("sehrli", 29900),
                     ("oltin", 39900), ("kristall", 59900), ("shoh", 99000)):
        prices[f"tree:{tid}"] = Price(max(1, uzs // 240), uzs)
    return Config(
        bot_token=token or "0:dev",
        admin_ids=admins,
        db_path=os.getenv("DB_PATH", "data/archa.db"),
        tz=tz,
        open_at=open_at,
        channels=channels,
        webapp_url=os.getenv("WEBAPP_URL", "").strip().rstrip("/"),
        host=os.getenv("HOST", "0.0.0.0"),
        port=_int("PORT", 8090),
        card_number=os.getenv("CARD_NUMBER", "").strip(),
        card_holder=os.getenv("CARD_HOLDER", "").strip(),
        prices=prices,
        dev=dev,
        shared=os.getenv("BOT_MODE", "shared").strip().lower() != "own",
        app_name=os.getenv("ARCHA_APP_NAME", "").strip(),
        click_service_id=os.getenv("CLICK_SERVICE_ID", "").strip(),
        click_merchant_id=os.getenv("CLICK_MERCHANT_ID", "").strip(),
        click_secret=os.getenv("CLICK_SECRET_KEY", "").strip(),
        payme_merchant_id=os.getenv("PAYME_MERCHANT_ID", "").strip(),
        payme_key=os.getenv("PAYME_KEY", "").strip(),
        payme_test=os.getenv("PAYME_TEST", "") == "1",
        backup_keep=_int("BACKUP_KEEP", 14),
        packs=tuple(p for p in _packs(os.getenv("PACKS", "naqsh:3:15000,kristall:3:30000,yulduz:3:90000"))
                    if p.kind in prices),
    )
