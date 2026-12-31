"""Bot va veb-API uchun umumiy amallar: obuna, tilak osish, xabarnomalar, 1-yanvardagi ochilish."""
from __future__ import annotations

import asyncio
import csv
import io
import gzip
import html
import json
import logging
import re
import shutil
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import BufferedInputFile, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from archa.config import Config, Pack, Price, _packs
from archa.db import Database, now_iso as _now
from archa import channel_posts, i18n, logic, santa
from archa.logic import PERKS, PREMIUM_TITLES, format_uzs, theme_item

OLD_CONTEST_PRIZES = "1-o'rin — barcha bezaklar, 2–3-o'rin — premium o'yinchoq"
CONTEST_PRIZES = ("1-o'rin — 1 yillik Telegram Premium, 2-o'rin — 6 oylik Telegram Premium, "
                  "3-o'rin — 3 oylik Telegram Premium")

log = logging.getLogger(__name__)

_NOT_MEMBER = {ChatMemberStatus.LEFT, ChatMemberStatus.KICKED}
_SUB_TTL = 90  # soniya


def _blocked_why(error: str) -> str:
    """Telegram «Forbidden» xatosidan log sarlavhasi: blokladi / akkaunt o'chgan / '' (bloklamagan)."""
    low = error.lower()
    if "blocked" in low:
        return "⛔ <b>Blokladi:</b>"
    if "deactivated" in low:
        return "🗑 <b>Akkaunti o'chirilgan:</b>"
    return ""


@dataclass
class Channel:
    ref: str
    title: str
    url: str
    chat_id: int = 0


DEFAULT_TEXTS = {
    "share": "🎄 Archamga sirli tilak yozib ket! 1-yanvar 00:00 da o'qiyman — kimligingni bilmasligim ham mumkin 😉",
    "welcome": ("Salom, {name}! 🎄\n\nO'z Yangi yil archangizni yarating va havolani do'stlaringizga yuboring. "
                "Ular archangizga tilak osadi, siz esa ularni <b>1-yanvar soat 00:00</b> da o'qiysiz.\n\n"
                "🎁 Yaqinlaringizga <b>tabriknoma</b> ham yasang — shu yerning o'zida, bepul."),
    "opened": "🎆 <b>Yangi yil muborak!</b>\n\nArchangiz ochildi — sizni <b>{count}</b> ta tilak kutmoqda.",
    "nudge": ("🎈 Bepul o'yinchog'ingiz <b>{tree}</b> archasiga osildi!\n\n"
              "Ochig'ini aytsak, qizil o'yinchoq ham yaxshi… lekin u archada <b>{count}</b> ta o'yinchoq orasida turibdi 🙈\n"
              "🎵 <b>Musiqali o'yinchoq</b> — 1-yanvarda ovozingiz yangraydi\n"
              "🎆 <b>Salyut o'yinchog'i</b> — ochilganda ekranda salyut\n"
              "⭐ <b>Oltin yulduz</b> — archa tepasida, hammadan birinchi ochiladi\n\n"
              "Do'stingiz «buni kim yubordi?!» deb hayratda qolsin 😉"),
    "reject_money": ("🎈 <b>Voy, {ball} yo'lda qolib ketdi…</b>\n\n"
                     "Chekingizni ko'rdik, lekin kartaga pul tushmadi 😔 Balki o'tkazma hali kelmagandir yoki boshqa "
                     "kartaga ketgandir — bank ilovangizni bir tekshirib ko'ring.\n\n"
                     "{tree} archasida o'yinchog'ingiz uchun joy hali <b>bo'sh turibdi</b> ✨ 1-yanvar 00:00 da "
                     "«buni kim yubordi?!» deb hayratda qolishi uchun yana bir urinish kifoya 😉"),
    "reject_notreceipt": ("📸 <b>Chiroyli surat, lekin bu chek emas</b> 🙂\n\n"
                          "{ball} uchun to'lov chekini kutgan edik — bank ilovasidagi o'tkazma skrinshotini. "
                          "{tree} archasida o'yinchog'ingiz uchun joy hali bo'sh turibdi ✨\n\n"
                          "Kartaga o'tkazib, <b>chekni</b> yuboring — admin tasdiqlashi bilan o'yinchoq osiladi."),
    "reject_unclear": ("🧐 <b>Chek biroz xira chiqibdi…</b>\n\n"
                       "Summa va vaqt ko'rinmagani uchun to'lovni tasdiqlay olmadik. Chekning aniq skrinshotini "
                       "qayta yuboring — {ball} {tree} archasida porlashga tayyor turibdi 🌟"),
    "reject_amount": ("🪙 <b>Bir oz yetmay qoldi!</b>\n\n"
                      "{ball} narxi — <b>{amount}</b>, o'tkazmangiz esa kamroq ekan. Qayta to'lab, to'liq chekni yuboring.\n\n"
                      "💡 Bir nechta do'stga sovg'a qilmoqchimisiz? <b>O'yinchoq paketlari</b> arzonroq chiqadi!"),
    "reject_reused": ("🔁 <b>Bu chek avval ishlatilganga o'xshaydi…</b>\n\n"
                      "Har bir o'yinchoq uchun alohida to'lov kerak. {ball} uchun yangi o'tkazma qilib, o'sha chekni "
                      "yuboring — {tree} archasi sizni kutyapti 🎄"),
    "reject_other": ("😔 <b>{ball} uchun to'lov tasdiqlanmadi</b>\n\n"
                     "Sabab: {reason}\n\n"
                     "{tree} archasida o'yinchog'ingiz uchun joy hali bo'sh — qayta urinib ko'ring ✨"),
    "grant": ("🎁 {name}, sizga sovg'a!\n\nSizga premium o'yinchoqlar sovg'a qilindi:\n{list}\n\n"
              "Ularni istalgan do'stingiz archasiga to'lovsiz osishingiz mumkin. "
              "O'yinchoq tanlaganda <b>×</b> belgisi turgan o'yinchoqlar — sizniki."),
}
TEXT_INFO = {
    "share": ("Ulashish matni", "Do'stlarga yuborilganda havola bilan birga boradi", []),
    "welcome": ("/start xabari", "Botga birinchi kirganda", ["name"]),
    "opened": ("1-yanvar xabari", "Archalar ochilganda har bir egaga", ["count"]),
    "reject_money": ("Rad: pul tushmadi", "Admin «Pul tushmadi» deb rad etganda", ["ball", "tree", "amount"]),
    "reject_notreceipt": ("Rad: bu chek emas", "Admin «Bu chek emas» deb rad etganda (chek o'rniga boshqa rasm)",
                          ["ball", "tree", "amount"]),
    "reject_unclear": ("Rad: chek o'qilmaydi", "Admin «Chek o'qilmaydi» deb rad etganda", ["ball", "tree", "amount"]),
    "reject_amount": ("Rad: summa kam", "Admin «Summa kam» deb rad etganda", ["ball", "tree", "amount"]),
    "reject_reused": ("Rad: eski chek", "Admin «Eski yoki boshqa chek» deb rad etganda", ["ball", "tree", "amount"]),
    "reject_other": ("Rad: boshqa sabab", "Admin sababni o'zi yozganda", ["ball", "tree", "amount", "reason"]),
    "grant": ("Sovg'a xabari", "Admin premium o'yinchoq sovg'a qilganda (bloggerlar)", ["name", "list"]),
    "nudge": ("Premiumga undash", "Bepul o'yinchoq osgan odamga (1- va 3-bepul o'yinchog'idan keyin)", ["tree", "count"]),
}


def _split_channels(raw: str) -> tuple[str, ...]:
    return tuple(c.strip() for c in raw.replace("\n", ",").split(",") if c.strip())


def _int_set(raw: str) -> frozenset[int]:
    return frozenset(int(x) for x in raw.replace(" ", "").split(",") if x.lstrip("-").isdigit())


class Service:
    def __init__(self, bot: Bot | None, db: Database, config: Config, bot_username: str) -> None:
        self.bot = bot
        self.db = db
        self.config = config
        self.bot_username = bot_username
        self._sub_cache: dict[int, float] = {}
        self.seen: dict[int, tuple] = {}   # bazaga yozilgan foydalanuvchilar (ism, username) — web keshi
        self.writable: set[int] = set()    # bot shaxsiy xabar yubora oladiganlar (tekshirilgan)
        # «Hozir onlayn»: faqat xotirada — oxirgi ko'rilgan vaqt (ilovada signal, botda xabar)
        self.on_app: dict[int, float] = {}
        self.on_bot: dict[int, float] = {}
        self.on_hist: list[int] = []        # oxirgi 60 daqiqa, har daqiqada bitta qiymat
        self.on_peak: dict = {}             # {day, n, at} — bugungi eng yuqori (bazada ham)
        self._channels: list[Channel] | None = None
        # Majburiy kanal hisobi: {ref: {"limit": n, "since": iso}}; to'xtaganlar ro'yxati
        self.ch_meta: dict[str, dict] = {}
        self.ch_stopped: list[dict] = []
        self._gate: set[tuple[str, int]] | None = None   # a'zo bo'lmagani ko'rilgan (ref, user) — xotirada
        # Admin panelidan o'zgaradigan sozlamalar (.env dagilar boshlang'ich qiymat)
        self.payments = None   # web.py ulaydi (Click/Payme havolalari)
        self.card_number = config.card_number
        self.card_holder = config.card_holder
        self.card_type = "auto"      # auto | uzcard | humo — to'lov oynasidagi logo
        self.bundles: list[dict] | None = None   # aralash to'plamlar (None — standart)
        self.theme_pct: dict[str, int] = {}      # bezak to'plamlari chegirmasi (bo'sh — standart)
        self.channel_refs: tuple[str, ...] = config.channels
        self.prices: dict[str, Price] = dict(config.prices)
        self.packs: tuple[Pack, ...] = config.packs
        self.open_at: datetime = config.open_at
        self.extra_admins: frozenset[int] = frozenset()
        self.posters: frozenset[int] = frozenset()   # faqat «Kanal postlari»ni ko'radigan yordamchilar
        self.accepting = True
        self.news_auto = False   # tayyor postlarni har kuni kanalga avtomatik joylash
        self.news_hour = 19
        self.countdown_on = True   # har kuni hammaga «Yangi yilga N kun qoldi» eslatmasi
        self.countdown_hour = 10
        self.last_photo_id: str | None = None
        self.news_channel = "archam_tilaklar"   # ilovadagi «Kanalimiz» (bo'sh — ko'rinmaydi)
        self.log_chat = 0          # log kanal: kim kirdi (kim orqali), archa, tilak, to'lov, blok (0 — o'chiq)
        self.log_title = ""
        self._logq: list[str] = []
        self._sweeping = False
        self.support = "alisheranvar"   # «Adminga yozish» tugmasi: Telegram username (bo'sh — tugma yo'q)
        self.sale_pct = 0            # premium o'yinchoq chegirmasi, foiz (0 — yo'q)
        self.sale_until: datetime | None = None
        self.sale_first = True       # faqat birinchi premium o'yinchoqqa
        self.texts: dict[str, str] = {}
        self.job: dict | None = None
        self.music_tracks: list[dict] = []   # [{"f": data/ ichidagi fayl, "n": asl nomi}]
        self.music_on = False
        self.music_volume = 40      # foiz
        self._job_task: asyncio.Task | None = None
        self.ref_goal = logic.REF_GOAL     # do'st chaqirish: shuncha do'st — 1 premium o'yinchoq (0 — o'chiq)
        self.regions_on = False             # konkurs (bellashuv) — bekor qilingan, admin paneldan yoqiladi
        self.total_on = True                # archa tepasida «jami N ta tilak yozildi»
        self._board: tuple[float, list[dict]] | None = None   # reyting keshi (vaqt, qatorlar)
        self._people: tuple | None = None   # shaxslar reytingi keshi (vaqt, qatorlar, o'rinlar)
        self.contest_prizes = CONTEST_PRIZES
        self.share_file = None   # web.Api._share_file — archa rasmi (kanal posti uchun)
        from archa.custom_themes import CustomThemes
        self.custom = CustomThemes(self)

    async def load_settings(self) -> None:
        g = self.db.get_setting
        await self.custom.load()   # yuklangan bezaklar narxlardan oldin ro'yxatga olinadi
        if (v := await g("card_number", None)) is not None:
            self.card_number = v
        if (v := await g("card_holder", None)) is not None:
            self.card_holder = v
        self.card_type = await g("card_type", "auto") or "auto"
        if v := await g("bundles", None):
            self.bundles = self._clean_bundles(json.loads(v))
        if v := await g("theme_pct", None):
            self.theme_pct = {k: int(x) for k, x in json.loads(v).items() if k in ("tree", "bg", "all")}
        if (v := await g("channels", None)) is not None:
            self.channel_refs = _split_channels(v)
        if v := await g("ch_meta", None):
            self.ch_meta = json.loads(v)
        if v := await g("ch_stopped", None):
            self.ch_stopped = json.loads(v)
        # archa narxlari sig'im bilan birga yangilandi (2-avlod): eski saqlangan archa narxlari bir marta tashlanadi
        trees_v2 = await g("tree_prices", "") == "2"
        if v := await g("prices", None):
            for kind, pair in json.loads(v).items():
                if kind in self.prices and (trees_v2 or not kind.startswith("tree:")):
                    self.prices[kind] = Price(int(pair[0]), int(pair[1]))
        if not trees_v2:
            if v:
                await self.db.set_setting("prices", json.dumps({k: [p.stars, p.uzs] for k, p in self.prices.items()}))
            await self.db.set_setting("tree_prices", "2")
        if (v := await g("packs", None)) is not None:
            self.packs = tuple(p for p in _packs(v) if p.kind in self.prices)
        if v := await g("open_at", None):
            self.open_at = datetime.fromisoformat(v)
        if v := await g("admins", None):
            self.extra_admins = _int_set(v)
        if v := await g("posters", None):
            self.posters = _int_set(v)
        self.accepting = (await g("accepting", "1")) != "0"
        self.support = await g("support", self.support)
        self.news_channel = await g("news_channel", self.news_channel)
        self.log_chat = int(await g("log_chat", "0") or 0)
        self.log_title = await g("log_title", "")
        self.news_auto = (await g("news_auto", "0")) == "1"
        self.news_hour = int(await g("news_hour", "19") or 19)
        self.countdown_on = (await g("countdown_on", "1")) == "1"
        self.countdown_hour = int(await g("countdown_hour", "10") or 10)
        if v := await g("sale", None):
            d = json.loads(v)
            self.sale_pct = int(d.get("pct", 0))
            self.sale_until = datetime.fromisoformat(d["until"]) if d.get("until") else None
            self.sale_first = bool(d.get("first", True))
        raw = await g("music_tracks", None)
        if raw:
            self.music_tracks = [t for t in json.loads(raw) if isinstance(t, dict) and t.get("f")]
        elif old := await g("music_file", ""):   # eski: bitta fayl
            self.music_tracks = [{"f": old, "n": "Musiqa"}]
        self.music_on = (await g("music_on", "0")) == "1" and bool(self.music_tracks)
        self.music_volume = int(await g("music_volume", "40") or 40)
        self.ref_goal = int(await g("ref_goal", str(logic.REF_GOAL)) or 0)
        self.regions_on = (await g("regions_on", "0")) != "0"
        if (await g("mig_contest_off", "")) != "1":   # bir martalik: konkurs bekor qilindi (2026-12)
            await self.db.set_setting("regions_on", "0")
            await self.db.set_setting("mig_contest_off", "1")
            self.regions_on = False
        self.contest_prizes = await g("contest_prizes", self.contest_prizes)
        if self.contest_prizes == OLD_CONTEST_PRIZES:   # eski standart matn — yangisiga
            self.contest_prizes = CONTEST_PRIZES
        self.total_on = (await g("total_on", "1")) != "0"
        if v := await g("texts", None):
            self.texts = {k: t for k, t in json.loads(v).items() if k in DEFAULT_TEXTS}

    def text(self, key: str, lang: str | None = None, **values) -> str:
        """Admin tahrirlagan matn o'zbekchada; boshqa tillarda — i18n tarjimasi (bo'lsa)."""
        if lang and lang != i18n.DEFAULT and key in i18n.T:
            raw = i18n.t(lang, key)
        else:
            raw = self.texts.get(key) or DEFAULT_TEXTS[key]
        for k, v in values.items():
            raw = raw.replace("{" + k + "}", str(v))
        return raw

    # -------------------------------------------------- admin panelidan o'zgartirish
    async def set_card(self, number: str, holder: str) -> None:
        self.card_number, self.card_holder = number, holder
        await self.db.set_setting("card_number", number)
        await self.db.set_setting("card_holder", holder)

    async def set_card_type(self, value: str) -> None:
        self.card_type = value if value in ("uzcard", "humo") else "auto"
        await self.db.set_setting("card_type", self.card_type)

    def card_brand(self) -> str:
        from archa.logic import card_brand
        return card_brand(self.card_number, self.card_type)

    # ------------------------------------------------------ aralash to'plamlar
    @staticmethod
    def _clean_bundles(raw) -> list[dict]:
        from archa.logic import clean_bundle_items
        out = []
        for b in raw if isinstance(raw, list) else []:
            if not isinstance(b, dict):
                continue
            items = clean_bundle_items(b.get("items"))
            title = " ".join(str(b.get("title", "")).split())[:40]
            bid = re.sub(r"[^a-z0-9]", "", str(b.get("id", "")).lower())[:16]
            try:
                uzs = int(b.get("uzs", 0))
            except (TypeError, ValueError):
                uzs = 0
            if items and title and bid and 500 <= uzs <= 50_000_000 and bid not in {x["id"] for x in out}:
                out.append({"id": bid, "title": title, "items": items, "uzs": uzs})
        return out

    def bundle_full(self, items: dict[str, int]) -> int:
        return sum(self.prices[k].uzs * q for k, q in items.items() if k in self.prices)

    def get_bundles(self) -> list[dict]:
        """Admin saqlagan to'plamlar yoki standart ikkitasi (narx joriy narxlardan chegirma bilan)."""
        if self.bundles is not None:
            return self.bundles
        from archa.logic import DEFAULT_BUNDLES
        out = []
        for bid, title, items, k in DEFAULT_BUNDLES:
            items = {x: q for x, q in items.items() if x in self.prices}
            if items:
                out.append({"id": bid, "title": title, "items": items,
                            "uzs": max(1000, round(self.bundle_full(items) * k / 1000) * 1000)})
        return out

    def theme_bundle_pct(self) -> dict[str, int]:
        from archa.logic import THEME_BUNDLE_PCT
        return {**THEME_BUNDLE_PCT, **self.theme_pct}

    async def set_theme_pct(self, pct: dict[str, int]) -> None:
        self.theme_pct = pct
        await self.db.set_setting("theme_pct", json.dumps(pct))

    async def set_bundles(self, raw) -> list[dict]:
        self.bundles = self._clean_bundles(raw)
        await self.db.set_setting("bundles", json.dumps(self.bundles, ensure_ascii=False))
        return self.bundles

    async def set_channels(self, refs: tuple[str, ...]) -> None:
        self.channel_refs = refs
        await self.db.set_setting("channels", ",".join(refs))
        self._channels = None
        self._sub_cache.clear()

    async def set_price(self, kind: str, stars: int, uzs: int) -> None:
        self.prices[kind] = Price(stars, uzs)
        await self.db.set_setting("prices", json.dumps({k: [p.stars, p.uzs] for k, p in self.prices.items()}))

    async def set_packs(self, packs: tuple[Pack, ...]) -> None:
        self.packs = packs
        await self.db.set_setting("packs", ",".join(f"{p.kind}:{p.qty}:{p.uzs}" for p in packs))

    async def set_open_at(self, when: datetime) -> None:
        self.open_at = when
        await self.db.set_setting("open_at", when.isoformat())
        if not self.opened():
            await self.db.set_setting("opened_sent", "0")

    async def set_sale(self, pct: int, until: datetime | None, first: bool) -> None:
        self.sale_pct, self.sale_until, self.sale_first = pct, until, first
        await self.db.set_setting("sale", json.dumps(
            {"pct": pct, "until": until.isoformat() if until else "", "first": first}))

    def sale_on(self) -> bool:
        return self.sale_pct > 0 and (self.sale_until is None or datetime.now(timezone.utc) < self.sale_until) \
            and not self.opened()

    async def sale_for(self, user_id: int) -> int:
        """Shu foydalanuvchi uchun chegirma foizi (0 — yo'q)."""
        if not self.sale_on() or self.is_admin(user_id):
            return 0
        if self.sale_first and await self.db.has_paid_premium(user_id):
            return 0
        return self.sale_pct

    @staticmethod
    def discounted(uzs: int, pct: int) -> int:
        """Chegirmali narx, 500 so'mga yaxlitlangan."""
        return max(1000, int(round(uzs * (100 - pct) / 100 / 500)) * 500) if pct else uzs

    async def set_news_channel(self, username: str) -> None:
        self.news_channel = username
        await self.db.set_setting("news_channel", username)

    # --------------------------------------------------------- yangiliklar kanaliga tayyor postlar
    async def news_sent(self) -> dict[str, str]:
        raw = await self.db.get_setting("news_posts", "")
        try:
            return json.loads(raw) if raw else {}
        except ValueError:
            return {}

    async def news_items(self) -> list[dict]:
        """Tayyor postlar, admin tahrirlagan matn/tugma bilan (asli channel_posts.py da)."""
        raw = await self.db.get_setting("news_texts", "")
        try:
            edits = json.loads(raw) if raw else {}
        except ValueError:
            edits = {}
        return [{**p, **edits.get(str(p["id"]), {}), "edited": str(p["id"]) in edits} for p in channel_posts.POSTS]

    async def set_news_text(self, post_id: int, text: str | None, button: str | None) -> None:
        """Matn va tugmani saqlaydi; ikkalasi ham None bo'lsa — asl holiga qaytadi."""
        raw = await self.db.get_setting("news_texts", "")
        try:
            edits = json.loads(raw) if raw else {}
        except ValueError:
            edits = {}
        if text is None and button is None:
            edits.pop(str(post_id), None)
        else:
            edits[str(post_id)] = {"text": text, "button": button}
        await self.db.set_setting("news_texts", json.dumps(edits, ensure_ascii=False))

    def news_link(self, open_: str = "") -> str:
        if self.config.app_name:
            return f"https://t.me/{self.bot_username}/{self.config.app_name}" + (f"?startapp=o_{open_}" if open_ else "")
        return f"https://t.me/{self.bot_username}?start=kanal"

    async def news_post(self, post_id: int) -> str:
        """Tayyor postni kanalga joylaydi: ok | nochannel | nopost | forbidden | fail."""
        post = next((p for p in await self.news_items() if p["id"] == post_id), None)
        if not post:
            return "nopost"
        if not self.news_channel:
            return "nochannel"
        chat = "@" + self.news_channel
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=post["button"], url=self.news_link(post.get("open", "")))]])
        if self.bot is None:
            log.info("[dev] news post %s -> %s", post_id, chat)
        else:
            photo = Path(__file__).parent / "static" / "img" / "posts" / f"post-{post_id}.jpg"
            try:
                await self.bot.send_photo(chat, BufferedInputFile(photo.read_bytes(), photo.name),
                                          caption=post["text"], reply_markup=kb)
            except TelegramForbiddenError:
                return "forbidden"
            except TelegramAPIError as exc:
                log.warning("Kanal posti joylanmadi (%s): %s", post_id, exc)
                low = str(exc).lower()
                return "forbidden" if "rights" in low or "not enough" in low or "not found" in low else "fail"
        sent = await self.news_sent()
        sent[str(post_id)] = _now()
        await self.db.set_setting("news_posts", json.dumps(sent))
        return "ok"

    async def set_news_auto(self, on: bool, hour: int | None = None) -> None:
        self.news_auto = on
        await self.db.set_setting("news_auto", "1" if on else "0")
        if hour is not None:
            self.news_hour = hour
            await self.db.set_setting("news_hour", str(hour))

    async def news_auto_tick(self) -> None:
        """Har kuni belgilangan soatda navbatdagi joylanmagan postni kanalga joylaydi (kuniga bittadan)."""
        if not self.news_auto or not self.news_channel:
            return
        local = datetime.now(self.config.tz)
        today = local.strftime("%Y-%m-%d")
        if local.hour != self.news_hour or await self.db.get_setting("news_auto_day", "") == today:
            return
        sent = await self.news_sent()
        nxt = next((p["id"] for p in channel_posts.POSTS if str(p["id"]) not in sent
                    and (self.regions_on or not p.get("contest"))), None)
        await self.db.set_setting("news_auto_day", today)
        if nxt is None:
            return
        res = await self.news_post(nxt)
        if res != "ok":
            log.warning("Avtomatik kanal posti joylanmadi: %s", res)

    async def set_countdown(self, on: bool, hour: int | None = None) -> None:
        self.countdown_on = on
        await self.db.set_setting("countdown_on", "1" if on else "0")
        if hour is not None:
            self.countdown_hour = hour
            await self.db.set_setting("countdown_hour", str(hour))

    COUNTDOWN_TIPS = 6   # i18n: cd_tip0 … cd_tip5

    def countdown_days(self, now: datetime | None = None) -> int:
        """Yangi yilgacha qolgan to'liq kunlar, bugungisiz (11-dekabr -> 20, 31-dekabr -> 0)."""
        local = (now or datetime.now(timezone.utc)).astimezone(self.config.tz).date()
        return (self.open_at.astimezone(self.config.tz).date() - local).days - 1

    def countdown_message(self, days: int, lang: str = "uz") -> tuple[str, InlineKeyboardMarkup | None]:
        t = lambda k, **kw: i18n.t(lang, k, **kw)  # noqa: E731
        head = t("cd_tomorrow") if days < 1 else t("cd_head", days=days)
        tip = t(f"cd_tip{days % self.COUNTDOWN_TIPS}")
        text = f"{head}\n\n{tip}"
        rows = []
        if self.config.webapp_url:
            rows.append([self.app_button(t("cd_btn_write"), "o_gift", "success")])
            rows.append([self.app_button(t("m_open"))])
        if not self.config.shared:   # tugma bosilishini bot o'zi qabul qiladi
            rows.insert(1 if rows else 0, [InlineKeyboardButton(text=t("m_tab"), callback_data="tab:new",
                                                                style="primary")])
        return text, InlineKeyboardMarkup(inline_keyboard=rows) if rows else None

    COUNTDOWN_BGS = ("yashil", "salyut", "shimol", "oltin", "qizil", "sovga")

    def countdown_image(self, days: int, lang: str = "uz") -> bytes:
        from archa import share
        bg = self.COUNTDOWN_BGS[days % len(self.COUNTDOWN_BGS)]   # har kuni boshqa fon
        return share.render_countdown(share.STATIC / "tabrik" / f"{bg}.jpg", bg, days, self.bot_username, lang)

    # ------------------------------------------------- yuborish tezligi
    SEND_RATE = 20   # xabar/soniya: Telegram ~30 beradi, token Aql boti bilan umumiy — joy qoldiramiz

    async def _pump(self, ids: list[int], one, progress=None, start: int = 0) -> None:
        """ids ni soniyasiga SEND_RATE tadan parallel yuboradi. one(uid) -> ok|blocked|fail.
        progress(i, natijalar) har to'plamdan keyin chaqiriladi (i — keyingi indeks)."""
        loop = asyncio.get_running_loop()
        i = start
        while i < len(ids):
            t0 = loop.time()
            batch = ids[i:i + self.SEND_RATE]
            res = await asyncio.gather(*(one(u) for u in batch), return_exceptions=True)
            i += len(batch)
            if progress:
                await progress(i, [r if isinstance(r, str) else "fail" for r in res])
            wait = 1.0 - (loop.time() - t0)
            if wait > 0:
                await asyncio.sleep(wait)

    # ------------------------------------------------- kunlik eslatma (qo'lda)
    async def countdown_status(self) -> dict:
        """Admin panel uchun: bugungi eslatma holati. running — shu jarayonda hozir ketyapti;
        stalled — bugun boshlangan-u, oxiriga yetmagan (server qayta ishga tushgan)."""
        last = json.loads(await self.db.get_setting("countdown_last", "") or "null")
        running = bool(self.job and not self.job["done"] and self.job.get("kind") == "countdown")
        today = self.today()
        stalled = bool(last and last.get("day") == today and not running
                       and last.get("idx", last.get("sent", 0) + last.get("blocked", 0)) < last.get("total", 0))
        return {"last": last, "running": running, "stalled": stalled, "today": today}

    async def start_countdown(self, test_uid: int | None = None) -> dict | str:
        """«Yangi yilga N kun qoldi» — rasm va tugmalar bilan, har kim o'z tilida. Admin o'zi bosadi.
        Bugun to'xtab qolgan bo'lsa — o'sha ro'yxatdan, to'xtagan joyidan davom etadi.
        -> job yoki xato matni."""
        if self.bot is None:
            return "Bot ulanmagan."
        if self.opened():
            return "Archalar allaqachon ochilgan."
        days = self.countdown_days()
        if days < 0:
            return "Yangi yil keldi — eslatma kerak emas."
        if self.job and not self.job["done"]:
            return "Boshqa yuborish hali tugamagan."
        today = self.today()
        start = 0
        if test_uid:
            ids = [test_uid]
        else:
            st = await self.countdown_status()
            last = st["last"]
            snap = json.loads(await self.db.get_setting("countdown_ids", "") or "null")
            if st["stalled"] and snap and snap.get("day") == today:
                ids, start = snap["ids"], last.get("idx", 0)
            elif st["stalled"]:   # eski (avtomatik) yuborish yarim qolgan: o'sha tartib, taxminiy joydan
                ids = await self.db.segment_ids("all")
                start = min(len(ids), last.get("sent", 0) + last.get("blocked", 0))
            elif last and last.get("day") == today:
                return "Bugungi eslatma hammaga yuborib bo'lingan."
            else:
                ids = await self.db.segment_ids("all")
            if start == 0 or not (snap and snap.get("day") == today):
                await self.db.set_setting("countdown_ids", json.dumps({"day": today, "ids": ids}))
        langs = await self.db.langs_of(ids[start:])
        msgs: dict[str, tuple] = {}
        pics: dict[str, bytes | str | None] = {}
        locks: dict[str, asyncio.Lock] = {}
        prev = (await self.countdown_status())["last"] if start else None
        job = {"total": len(ids), "sent": (prev or {}).get("sent", 0), "blocked": (prev or {}).get("blocked", 0),
               "failed": (prev or {}).get("failed", 0) if start else 0, "done": False, "kind": "countdown",
               "segment": f"⏳ Kunlik eslatma · {days} kun", "test": bool(test_uid)}
        if start:   # ro'yxat yangidan sanalmaydi: qolganlar shundan keyin
            job["failed"] = max(job["failed"], start - job["sent"] - job["blocked"])
        self.job = job

        prep_lock = asyncio.Lock()

        async def prep(lang: str) -> None:
            if lang in pics:
                return
            async with prep_lock:   # parallel yuborishda rasm bir marta chiziladi
                if lang in pics:
                    return
                msgs[lang] = self.countdown_message(days, lang)
                locks[lang] = asyncio.Lock()
                try:
                    pic = await asyncio.to_thread(self.countdown_image, days, lang)
                except Exception:  # noqa: BLE001
                    log.exception("Kunlik eslatma rasmi chizilmadi — matnning o'zi ketadi")
                    pic = None
                pics[lang] = pic

        async def one(uid: int) -> str:
            lang = i18n.norm(langs.get(uid))
            await prep(lang)
            text, markup = msgs[lang]
            if isinstance(pics[lang], bytes):   # rasm bir marta yuklanadi, qolganlarga file_id
                async with locks[lang]:
                    if isinstance(pics[lang], bytes):
                        self.last_photo_id = None
                        res = await self.deliver(uid, text, markup, pics[lang])
                        if res == "ok" and self.last_photo_id:
                            pics[lang] = self.last_photo_id
                        return res
            return await self.deliver(uid, text, markup, pics[lang])

        async def save(idx: int, running: bool) -> None:
            if test_uid:
                return
            await self.db.set_setting("countdown_last", json.dumps(
                {"day": today, "days": days, "total": job["total"], "sent": job["sent"], "blocked": job["blocked"],
                 "failed": job["failed"], "idx": idx, "running": running}))
            await self.db.set_setting("countdown_day", today)

        async def progress(idx: int, res: list[str]) -> None:
            for r in res:
                job["sent" if r == "ok" else "blocked" if r == "blocked" else "failed"] += 1
            if idx % (self.SEND_RATE * 5) < self.SEND_RATE or idx >= len(ids):
                await save(idx, idx < len(ids))

        async def run() -> None:
            try:
                await save(start, True)
                await self._pump(ids, one, progress, start)
                await save(len(ids), False)
                if not test_uid:
                    await self.log(f"⏳ <b>Kunlik eslatma</b> ({days} kun): {job['sent']} ta yuborildi, "
                                   f"{job['blocked']} ta bloklagan")
            except Exception:  # noqa: BLE001
                log.exception("Kunlik eslatma yuborilmadi")
            finally:
                job["done"] = True

        self._countdown_task = asyncio.create_task(run())
        return job

    async def set_support(self, username: str) -> None:
        self.support = username
        await self.db.set_setting("support", username)

    async def set_accepting(self, on: bool) -> None:
        self.accepting = on
        await self.db.set_setting("accepting", "1" if on else "0")

    async def set_admins(self, ids: frozenset[int]) -> None:
        self.extra_admins = frozenset(i for i in ids if i not in self.config.admin_ids)
        await self.db.set_setting("admins", ",".join(str(i) for i in sorted(self.extra_admins)))

    async def set_posters(self, ids: frozenset[int]) -> None:
        self.posters = frozenset(ids)
        await self.db.set_setting("posters", ",".join(str(i) for i in sorted(self.posters)))

    def is_poster(self, user_id: int) -> bool:
        """Kanal postlarini boshqara oladimi: adminlar va post yozuvchilar."""
        return self.is_admin(user_id) or user_id in self.posters

    async def set_text(self, key: str, value: str) -> None:
        if value.strip() and value != DEFAULT_TEXTS[key]:
            self.texts[key] = value
        else:
            self.texts.pop(key, None)
        await self.db.set_setting("texts", json.dumps(self.texts, ensure_ascii=False))

    async def set_music(self, tracks: list[dict] | None = None, on: bool | None = None, volume: int | None = None) -> None:
        if tracks is not None:
            self.music_tracks = tracks
            await self.db.set_setting("music_tracks", json.dumps(tracks, ensure_ascii=False))
        if on is not None:
            await self.db.set_setting("music_on", "1" if on else "0")
        if volume is not None:
            self.music_volume = max(5, min(100, volume))
            await self.db.set_setting("music_volume", str(self.music_volume))
        self.music_on = (await self.db.get_setting("music_on", "0")) == "1" and bool(self.music_tracks)

    def admin_ids(self) -> list[int]:
        return sorted(self.config.admin_ids | self.extra_admins)

    # ---------------------------------------------------------------- helpers
    def is_boss(self, user_id: int) -> bool:
        """Bosh admin (ADMIN_IDS): faqat u cheklar va moliyani ko'radi; panel orqali qo'shilganlar — yo'q."""
        return user_id in self.config.admin_ids

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.config.admin_ids or user_id in self.extra_admins

    def opened(self, now: datetime | None = None) -> bool:
        return (now or datetime.now(timezone.utc)) >= self.open_at

    def today(self) -> str:
        return datetime.now(self.config.tz).date().isoformat()

    def wish_open(self, w, preview: bool = False) -> bool:
        """Tilak egasiga ochiqmi: kapsula — o'z sanasida, qolganlari 1-yanvarda yoki topishmoq yechilganda."""
        if preview:
            return True
        if w["open_on"]:
            return self.opened() and self.today() >= w["open_on"]
        return self.opened() or bool(w["unlocked_at"])

    def capsule_range(self) -> tuple[str, str]:
        """Vaqt kapsulasi sanasi: ochilish kunidan keyingi kundan boshlab bir yil ichida."""
        first = self.open_at.astimezone(self.config.tz).date() + timedelta(days=1)
        return first.isoformat(), (first + timedelta(days=364)).isoformat()

    def group_link(self, code: str) -> str:
        return self.gift_link(code)

    def quiz_link(self, owner_id: int) -> str:
        """«Meni qanchalik bilasan?» testi havolasi: do'st ochsa — darhol test boshlanadi."""
        if self.config.app_name:
            return f"https://t.me/{self.bot_username}/{self.config.app_name}?startapp=m{owner_id}"
        return f"https://t.me/{self.bot_username}?start=m{owner_id}"

    async def quiz_done(self, owner_id: int, player_id: int, score: int, n: int, res: dict | None = None) -> None:
        """Do'st testni tugatdi: o'ziga natija (reyting, tilak yozish taklifi), egasiga xabar va log — har biriga o'z tilida."""
        try:
            tree = await self.db.get_tree(owner_id)
            raw_title = tree["title"] if tree else "Do'stingiz"
            title = html.escape(raw_title)
            res = res or {}
            lang = await self.lang(player_id)
            t = lambda k, **kw: i18n.t(lang, k, **kw)  # noqa: E731
            place = ""
            if res.get("total", 0) > 1:
                place = t("quiz_rank", total=res["total"], rank=res["rank"])
                if res.get("ahead"):
                    place += t("quiz_ahead", name=html.escape(res["ahead"]["name"]), gap=res["ahead"]["gap"])
            elif res:
                place = t("quiz_first")
            if self.config.webapp_url:
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [self.app_button(t("quiz_wish_btn", title=raw_title)[:60], f"t{owner_id}")],
                    [self.app_button(t("quiz_own_btn"), "o_quiz")]])
            else:
                kb = None
            badge = (" · 🏅 " + html.escape(t("b:" + res["badge"]))) if res.get("badge") else ""
            await self.send(player_id, t("quiz_done", title=title, score=score, n=n) + badge + place + t("quiz_lit", title=title), kb)
            plays = len(await self.db.quiz_board(owner_id))
            g = await self.db.quiz_growth()
            await self.log(f"🎯 <b>Test yechildi:</b> {await self.who(player_id)} → {await self.who(owner_id)} · {score}/{n}"
                           f"\n   ↳ bu testni {plays} kishi yechdi · jami yechimlar: {g['quiz_plays']} · bugun {g['quiz_plays_today']}")
            row = await self.db.get_user(player_id)
            name = html.escape((row["full_name"] if row else "") or "Do'stingiz")
            olang = await self.lang(owner_id)
            await self.send(owner_id, i18n.t(olang, "quiz_owner", name=name, score=score, n=n),
                            self.app_kb(i18n.t(olang, "quiz_owner_btn")))
        except Exception:  # noqa: BLE001
            log.exception("Test natijasi xabari yuborilmadi")

    def tree_link(self, owner_id: int) -> str:
        if self.config.app_name:   # Mini App to'g'ridan-to'g'ri ochiladi (bot chatiga kirmasdan)
            return f"https://t.me/{self.bot_username}/{self.config.app_name}?startapp=t{owner_id}"
        return f"https://t.me/{self.bot_username}?start=t{owner_id}"

    def own_link(self) -> str:
        """Do'stga kelgan xabardan: «o'zimga ham archa» — ilova to'g'ridan-to'g'ri ochiladi."""
        if self.config.app_name:
            return f"https://t.me/{self.bot_username}/{self.config.app_name}"
        return f"https://t.me/{self.bot_username}?start=new"

    def promo_link(self, code: str) -> str:
        return self.gift_link(code)

    async def promo_status(self, code: str, user_id: int) -> str:
        """ok | taken | over (limit to'ldi yoki to'xtatilgan) | none"""
        p = await self.db.promo(code)
        if not p:
            return "none"
        if await self.db.promo_taken(code, user_id):
            return "taken"
        if not p["active"] or (p["limit_n"] and p["claimed"] >= p["limit_n"]):
            return "over"
        return "ok"

    async def promo_claim(self, code: str, user_id: int, kind: str) -> str:
        if kind not in logic.REF_KINDS:
            return "kind"
        st = await self.promo_status(code, user_id)
        if st != "ok":
            return st
        if not await self.db.promo_claim(code, user_id, kind):
            return "taken"
        p = await self.db.promo(code)
        await self.log(f"🎁 <b>Post sovg'asi:</b> {await self.who(user_id)} — {logic.PREMIUM_TITLES.get(kind, kind)}"
                       f" · {p['claimed']}{'/' + str(p['limit_n']) if p['limit_n'] else ''}"
                       + (f" · {html.escape(p['note'])}" if p["note"] else ""))
        if p["limit_n"] and p["claimed"] >= p["limit_n"]:
            await self.log(f"🎁 Post sovg'asi limiti to'ldi ({p['limit_n']} ta) — havola yopildi.")
        return "ok"

    def gift_link(self, code: str) -> str:
        if self.config.app_name:
            return f"https://t.me/{self.bot_username}/{self.config.app_name}?startapp={code}"
        return f"https://t.me/{self.bot_username}?start={code}"

    def app_url(self, owner_id: int | None = None, gift: str | None = None) -> str:
        base = self.config.webapp_url + "/"
        if gift:
            return base + (f"?j={gift}" if gift.startswith("j") else f"?g={gift}")
        return base + (f"?t={owner_id}" if owner_id else "")

    def app_button(self, text: str, param: str = "", style: str | None = None) -> InlineKeyboardButton:
        """Ilovani ochadigan tugma. param: "" (bosh sahifa), t<id> (archa), g…/j… (tilak kodi),
        o_<bo'lim> (gift, letter, ref, regions), admin.

        ARCHA_APP_NAME bo'lsa — t.me/<bot>/<app>?startapp=… havolasi: Telegram ilovani bitta oynada ochadi
        (web_app tugmasi har bosilganda yangi oyna ochib, ular ustma-ust yig'ilib qolardi)."""
        if self.config.app_name:
            url = f"https://t.me/{self.bot_username}/{self.config.app_name}" + (f"?startapp={param}" if param else "")
            return InlineKeyboardButton(text=text, url=url, style=style)
        base = self.config.webapp_url
        if param == "admin":
            url = base + "/admin"
        elif param.startswith("o_"):
            url = base + f"/?open={param[2:]}"
        elif param.startswith("t") and param[1:].isdigit():
            url = self.app_url(int(param[1:]))
        elif param[:1] in ("g", "j"):
            url = self.app_url(gift=param)
        elif param[:1] == "q":
            url = base + f"/?q={param}"
        elif param[:1] == "m" and param[1:].isdigit():
            url = base + f"/?m={param[1:]}"
        elif param[:1] == "s" and len(param) == 11:   # Secret Santa davrasi
            url = base + f"/?s={param[1:]}"
        else:
            url = base + "/"
        return InlineKeyboardButton(text=text, web_app=WebAppInfo(url=url), style=style)

    def app_kb(self, text: str, owner_id: int | None = None, gift: str | None = None) -> InlineKeyboardMarkup | None:
        if not self.config.webapp_url:
            return None
        param = gift or (f"t{owner_id}" if owner_id else "")
        return InlineKeyboardMarkup(inline_keyboard=[[self.app_button(text, param)]])

    async def lang(self, user_id: int) -> str:
        return i18n.norm(await self.db.get_lang(user_id))

    def menu_kb(self, mine: bool, lang: str = "uz") -> InlineKeyboardMarkup | None:
        """/start menyusi: rangli tugmalar (eski Telegram'da oddiy ko'rinadi)."""
        if not self.config.webapp_url:
            return None
        t = lambda k: i18n.t(lang, k)  # noqa: E731
        def app(text: str, open_: str = "", style: str | None = None) -> list[InlineKeyboardButton]:
            return [self.app_button(text, f"o_{open_}" if open_ else "", style)]
        rows = [
            app(t("m_open") if mine else t("m_create"), style="success"),
            [InlineKeyboardButton(text=t("m_tab"), callback_data="tab:new", style="primary")],
            app(t("m_gift"), "gift"),
            [InlineKeyboardButton(text=t("m_ch"), callback_data="menu:ch", style="danger")],
            app(t("m_letter"), "letter"),
            app(t("m_ref"), "ref"),
            app(t("m_regions"), "regions") if self.regions_on else None,
            [InlineKeyboardButton(text=f"🌐 {i18n.LANGS[lang]}", callback_data="lang:menu")],
        ]
        return InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r])

    async def can_write(self, user_id: int) -> bool:
        """Bot bu foydalanuvchiga yoza oladimi (botga /start bosgan yoki ilovada ruxsat bergan)."""
        if self.bot is None or user_id in self.writable:
            return True
        try:
            await self.bot.send_chat_action(user_id, "typing")
        except TelegramForbiddenError as exc:
            if await self.db.get_user(user_id) and _blocked_why(str(exc)):   # botni bloklagan
                await self.mark_blocked(user_id, str(exc))
            return False
        except TelegramAPIError as exc:   # "chat not found" — hali hech qachon yozishmagan
            if "chat not found" in str(exc).lower():
                return False
            log.warning("Yozish ruxsatini tekshirib bo'lmadi (%s): %s", user_id, exc)
            return True                   # Telegram nosozligida foydalanuvchini to'xtatmaymiz
        self.writable.add(user_id)
        return True

    async def send(self, user_id: int, text: str, markup: InlineKeyboardMarkup | None = None) -> bool:
        return await self.deliver(user_id, text, markup) == "ok"

    async def deliver(self, user_id: int, text: str, markup: InlineKeyboardMarkup | None = None,
                      photo: bytes | str | None = None) -> str:
        """Xabar (ixtiyoriy rasm bilan) yuboradi: ok | blocked | fail.
        photo — bayt yoki Telegram file_id; bayt yuborilganda file_id self.last_photo_id ga yoziladi
        (ommaviy jo'natmada rasm bir marta yuklanadi, keyingilarga file_id ketadi)."""
        if self.bot is None:
            log.info("[dev] -> %s: %s", user_id, text)
            return "ok"
        for _ in range(3):
            try:
                if photo:
                    msg = await self.bot.send_photo(
                        user_id, photo if isinstance(photo, str) else BufferedInputFile(photo, "rasm.jpg"),
                        caption=text or None, reply_markup=markup)
                    if not isinstance(photo, str) and getattr(msg, "photo", None):
                        self.last_photo_id = msg.photo[-1].file_id
                else:
                    await self.bot.send_message(user_id, text, reply_markup=markup)
                return "ok"
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after + 0.5)
            except TelegramForbiddenError as exc:
                await self.mark_blocked(user_id, str(exc))
                self.writable.discard(user_id)
                self.seen.pop(user_id, None)   # qaytib kirsa — «bloklagan» belgisi olinadi
                return "blocked"
            except TelegramAPIError as exc:
                log.warning("Xabar yuborilmadi (%s): %s", user_id, exc)
                return "fail"
        return "fail"

    # ----------------------------------------------------------- postbot posti
    async def save_post_draft(self, message) -> dict:
        """PostBot orqali yaratilgan (yoki forward qilingan) postni e'lon uchun saqlaydi.
        Tugmalar alohida saqlanadi: havolali tugmalar ishlaydi, boshqa botning bosiladigan tugmalari ishlamaydi."""
        kb, lost = [], 0
        for row in (message.reply_markup.inline_keyboard if message.reply_markup else []):
            out = []
            for b in row:
                if b.url:   # rang (style) va emoji-belgi ham saqlanadi — tugma postdagidek chiqadi
                    item = {"text": b.text, "url": b.url}
                    if getattr(b, "style", None):
                        item["style"] = b.style
                    if getattr(b, "icon_custom_emoji_id", None):
                        item["icon"] = b.icon_custom_emoji_id
                    out.append(item)
                else:
                    lost += 1   # callback / reaksiya tugmalari boshqa botniki — ishlamaydi
            if out:
                kb.append(out)
        kind = message.content_type
        text = message.html_text if (message.text or message.caption) else ""
        draft = {"chat": message.chat.id, "msg": message.message_id, "kb": kb, "lost": lost, "kind": str(kind),
                 "preview": re.sub(r"<[^>]+>", "", text)[:300],
                 "via": message.via_bot.username if message.via_bot else "",
                 "at": datetime.now(self.config.tz).isoformat(timespec="minutes"),
                 "by": message.from_user.id}
        await self.db.set_setting("post_draft", json.dumps(draft, ensure_ascii=False))
        return draft

    async def post_draft(self) -> dict | None:
        raw = await self.db.get_setting("post_draft", "")
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return None

    async def copy_post(self, user_id: int, post: dict, markup: InlineKeyboardMarkup | None) -> str:
        """Saqlangan postni aynan nusxalaydi: ok | blocked | fail."""
        if self.bot is None:
            log.info("[dev] post -> %s", user_id)
            return "ok"
        for _ in range(3):
            try:
                await self.bot.copy_message(user_id, post["chat"], post["msg"], reply_markup=markup)
                return "ok"
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after + 0.5)
            except TelegramForbiddenError as exc:
                await self.mark_blocked(user_id, str(exc))
                self.writable.discard(user_id)
                self.seen.pop(user_id, None)
                return "blocked"
            except TelegramAPIError as exc:
                log.warning("Post yuborilmadi (%s): %s", user_id, exc)
                return "fail"
        return "fail"

    # ----------------------------------------------------------------- e'lon
    def start_broadcast(self, targets: list[tuple[int, str]], text: str, photo: bytes | None, button: bool,
                        label: str, test: bool = False, texts: dict[str, str] | None = None,
                        post: dict | None = None) -> dict:
        """targets — [(user_id, til)]; texts — har tilga alohida matn (yo'q tilga umumiy `text` ketadi).
        Tugma har odamga o'z tilida."""
        texts = texts or {}
        job = {"total": len(targets), "sent": 0, "blocked": 0, "failed": 0, "done": False,
               "segment": label, "test": test, "byLang": {}}
        for _u, lg in targets:
            job["byLang"][lg] = job["byLang"].get(lg, 0) + 1
        self.job = job
        kbs: dict[str, InlineKeyboardMarkup] = {}

        post_rows = [[InlineKeyboardButton(text=b["text"], url=b["url"], style=b.get("style"),
                                           icon_custom_emoji_id=b.get("icon")) for b in row]
                     for row in (post or {}).get("kb", [])]

        def markup(lg: str) -> InlineKeyboardMarkup | None:
            if not button and not post_rows:
                return None
            if lg not in kbs:
                rows = list(post_rows)
                if button:
                    rows += self.app_kb(i18n.t(lg, "btn_open")).inline_keyboard
                kbs[lg] = InlineKeyboardMarkup(inline_keyboard=rows)
            return kbs[lg]

        pic: list = [photo]
        lock = asyncio.Lock()

        async def one(target: tuple[int, str]) -> str:
            uid, lg = target
            if post:
                return await self.copy_post(uid, post, markup(lg))
            body = texts.get(lg) or text
            if isinstance(pic[0], bytes):   # rasm bir marta yuklanadi, qolganlarga file_id
                async with lock:
                    if isinstance(pic[0], bytes):
                        self.last_photo_id = None
                        res = await self.deliver(uid, body, markup(lg), pic[0])
                        if res == "ok" and self.last_photo_id:
                            pic[0] = self.last_photo_id
                        return res
            return await self.deliver(uid, body, markup(lg), pic[0])

        async def progress(_i: int, res: list[str]) -> None:
            for r in res:
                job["sent" if r == "ok" else "blocked" if r == "blocked" else "failed"] += 1

        async def run() -> None:
            try:
                await self._pump(targets, one, progress)
            except Exception:  # noqa: BLE001
                log.exception("E'lon yuborishda xato")
            finally:
                job["done"] = True

        self._job_task = asyncio.create_task(run())
        return job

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
                chat_id = 0
                try:
                    chat = await self.bot.get_chat(ref)
                    title, chat_id = chat.title or title, getattr(chat, "id", 0) or 0
                    if chat.username:
                        url = f"https://t.me/{chat.username}"
                    else:   # yopiq kanal: bot o'zi «zayavka» havolasini yaratadi — so'rov yuborgan a'zo hisoblanadi
                        url = await self._join_link(ref) or chat.invite_link or ""
                except TelegramAPIError as exc:
                    log.warning("Kanal ma'lumoti olinmadi (%s): %s", ref, exc)
                result.append(Channel(ref, title, url, chat_id))
                continue
            result.append(Channel(ref, title, url))
        self._channels = result
        return result

    async def _join_link(self, ref: str) -> str:
        """Kanalga qo'shilish so'rovi (zayavka) havolasi — bir marta yaratilib saqlanadi."""
        meta = self.ch_meta.setdefault(ref, {})
        if meta.get("jr_link"):
            return meta["jr_link"]
        try:
            link = await self.bot.create_chat_invite_link(ref, name="Archam", creates_join_request=True)
        except TelegramAPIError as exc:
            log.warning("Zayavka havolasi yaratilmadi (%s): %s", ref, exc)
            return ""
        meta["jr_link"] = link.invite_link
        await self._save_ch_meta()
        return link.invite_link

    async def join_requested(self, chat_id: int, username: str | None, user_id: int) -> bool:
        """Bot kanalga kelgan qo'shilish so'rovini yozib oladi (faqat majburiy kanallar uchun)."""
        refs = set(self.channel_refs)
        if str(chat_id) not in refs and not (username and f"@{username}".lower() in {r.lower() for r in refs}):
            return False
        await self.db.add_join_request(user_id, chat_id)
        self._sub_cache.pop((user_id, "app"), None)
        self._sub_cache.pop((user_id, "read"), None)
        return True

    async def missing_channels(self, user_id: int, fresh: bool = False, scope: str = "app") -> list[Channel]:
        """Foydalanuvchi obuna bo'lmagan kanallar. Bot kanalda admin bo'lmasa — bloklamaymiz.
        scope="app" — ilovaga kirish uchun (oddiy kanallar); scope="read" — tilaklarni ochib o'qish uchun
        («tilaklar ochilganda majburiy» kanallar, faqat tilaklar ochilgandan keyin)."""
        if self.bot is None or not self.channel_refs or self.is_admin(user_id):
            return []
        read = scope == "read"
        if read and (not self.opened() or not any(self.ch_open_only(r) for r in self.channel_refs)):
            return []
        key = (user_id, scope)
        if not fresh and time.monotonic() - self._sub_cache.get(key, 0) < _SUB_TTL:
            return []
        missing = []
        for ch in await self.channels():
            if self.ch_open_only(ch.ref) != read:   # har kanal o'z joyida: kirishda yoki tilak o'qishda so'raladi
                continue
            try:
                member = await self.bot.get_chat_member(ch.ref, user_id)
            except TelegramAPIError as exc:
                log.warning("Obunani tekshirib bo'lmadi (%s): %s", ch.ref, exc)
                continue
            not_member = member.status in _NOT_MEMBER or (
                member.status == ChatMemberStatus.RESTRICTED and not getattr(member, "is_member", True))
            if not_member and ch.chat_id and await self.db.has_join_request(user_id, ch.chat_id):
                not_member = False   # zayavka yuborgan — a'zo hisoblanadi (admin tasdiqlashini kutmaymiz)
            if not_member:
                missing.append(ch)
                await self._gate_missing(ch.ref, user_id)
            else:
                await self._gate_pass(ch, user_id)
        if missing:
            self._sub_cache.pop(key, None)
        else:
            if len(self._sub_cache) > 100_000:
                self._sub_cache.clear()
            self._sub_cache[key] = time.monotonic()
            if read:
                return missing
            user = await self.db.get_user(user_id)
            if user and not user["subscribed"]:
                await self.db.set_subscribed(user_id, True)
                await self._notify_referrer(user)
        return missing

    # ------------------------------------------------- majburiy kanal hisobi
    async def _gate_load(self) -> set[tuple[str, int]]:
        if self._gate is None:
            self._gate = {(r["ref"], r["user_id"]) for r in await self.db.gate_pending()}
            # eski kanallar: hisob shu yangilanishdan boshlanadi
            new = [r for r in self.channel_refs if not self.ch_meta.get(r, {}).get("since")]
            for r in new:
                self.ch_meta.setdefault(r, {"limit": 0})["since"] = _now()
            if new:
                await self._save_ch_meta()
        return self._gate

    async def _gate_missing(self, ref: str, user_id: int) -> None:
        gate = await self._gate_load()
        if (ref, user_id) not in gate:
            gate.add((ref, user_id))
            await self.db.gate_missing(ref, user_id)

    async def _gate_pass(self, ch: Channel, user_id: int) -> None:
        """Oldin a'zo bo'lmagan odam endi a'zo — «o'tdi» +1; limitga yetsa kanal majburiydan chiqadi."""
        gate = await self._gate_load()
        if (ch.ref, user_id) not in gate:
            return
        gate.discard((ch.ref, user_id))
        if not await self.db.gate_pass(ch.ref, user_id):
            return
        limit = int(self.ch_meta.get(ch.ref, {}).get("limit") or 0)
        if limit and ch.ref in self.channel_refs:
            n = await self.db.gate_count(ch.ref, self.ch_since(ch.ref))
            if n >= limit:
                await self.stop_channel(ch, n, limit)

    def ch_open_only(self, ref: str) -> bool:
        """Kanal faqat tilaklar ochilgan paytdan (open_at, odatda 00:00) majburiy bo'ladimi."""
        return bool(self.ch_meta.get(ref, {}).get("open"))

    async def set_channel_open_only(self, ref: str, on: bool) -> None:
        self.ch_meta.setdefault(ref, {})["open"] = bool(on)
        await self._save_ch_meta()
        self._sub_cache.clear()

    def ch_since(self, ref: str) -> str:
        return self.ch_meta.get(ref, {}).get("since") or ""

    async def _save_ch_meta(self) -> None:
        await self.db.set_setting("ch_meta", json.dumps(self.ch_meta))

    async def channel_added(self, ref: str) -> None:
        """Yangi qo'shilgan kanal hisobi noldan boshlanadi."""
        self.ch_meta[ref] = {"limit": int(self.ch_meta.get(ref, {}).get("limit") or 0), "since": _now()}
        await self.db.gate_reset(ref)
        if self._gate is not None:
            self._gate = {k for k in self._gate if k[0] != ref}
        await self._save_ch_meta()

    async def set_channel_limit(self, ref: str, limit: int) -> None:
        meta = self.ch_meta.setdefault(ref, {})
        meta["limit"] = max(0, int(limit))
        meta.setdefault("since", _now())
        await self._save_ch_meta()

    async def channel_stats(self, ref: str) -> dict:
        meta = self.ch_meta.get(ref)
        if meta is None or not meta.get("since"):
            # eski kanal: hisob shu yangilanishdan boshlanadi
            meta = self.ch_meta.setdefault(ref, {})
            meta["since"] = _now()
            meta.setdefault("limit", 0)
            await self._save_ch_meta()
        from archa.db import _day_start
        since = meta["since"]
        return {"passed": await self.db.gate_count(ref, since),
                "today": await self.db.gate_count(ref, max(since, _day_start())),
                "limit": int(meta.get("limit") or 0), "since": since}

    async def stop_channel(self, ch: Channel, n: int, limit: int) -> None:
        await self.set_channels(tuple(c for c in self.channel_refs if c != ch.ref))
        self.ch_stopped = [x for x in self.ch_stopped if x.get("ref") != ch.ref]
        self.ch_stopped.insert(0, {"ref": ch.ref, "title": ch.title, "n": n, "limit": limit, "at": _now()})
        self.ch_stopped = self.ch_stopped[:10]
        await self.db.set_setting("ch_stopped", json.dumps(self.ch_stopped))
        log.info("Majburiy kanal limitga yetdi: %s (%s/%s)", ch.ref, n, limit)
        await self.log(f"📢 {html.escape(ch.title)} ({html.escape(ch.ref)}) — {n} kishi o'tdi, "
                       f"limit {limit}. Majburiy obuna to'xtatildi.")

    # -------------------------------------------------------- do'st chaqirish
    async def set_ref_goal(self, goal: int) -> None:
        self.ref_goal = max(0, min(100, int(goal)))
        await self.db.set_setting("ref_goal", str(self.ref_goal))

    async def ref_info(self, user_id: int, friends: bool = False) -> dict | None:
        if not self.ref_goal:
            return None
        count = await self.db.ref_count(user_id)
        claimed = await self.db.ref_claimed(user_id)
        info = {"goal": self.ref_goal, "count": count, "claimed": claimed,
                "avail": max(0, count // self.ref_goal - claimed), "kinds": list(logic.REF_KINDS)}
        if friends:
            info["friends"] = [{"name": r["full_name"] or "Do'st", "at": r["created_at"]}
                               for r in await self.db.ref_friends(user_id, 30)]
        return info

    async def claim_ref(self, user_id: int, kind: str) -> bool:
        if kind not in logic.REF_KINDS or not self.ref_goal:
            return False
        claimed = await self.db.ref_claimed(user_id)
        if await self.db.ref_count(user_id) // self.ref_goal <= claimed:
            return False
        return await self.db.add_ref_reward(user_id, claimed + 1, kind)

    async def tree_created(self, user_id: int) -> None:
        """Yangi archa: uni taklif qilgan do'stga hisob (har N-chisida sovg'a xabari)."""
        user = await self.db.get_user(user_id)
        tree = await self.db.get_tree(user_id)
        await self.log(f"🎄 <b>Archa ochdi:</b> {await self.who(user_id)}"
                       + (f" — «{html.escape(tree['title'])}»" if tree else ""))
        ref = user["referrer_id"] if user else None
        if not ref or not self.ref_goal:
            return
        count = await self.db.ref_count(ref)
        name = html.escape((user["full_name"] or "Do'stingiz").split()[0])
        if count % self.ref_goal == 0:
            await self.send(ref, f"🎁 <b>{name}</b> ham archa ochdi — bu sizning {count}-do'stingiz!\n\n"
                                 "<b>Sovg'a tayyor:</b> bepul premium o'yinchoq. Ilovada tanlab oling ✨",
                            self.app_kb("🎁 Sovg'ani olish"))
        elif self.ref_goal - count % self.ref_goal <= 3:
            left = self.ref_goal - count % self.ref_goal
            await self.send(ref, f"🎄 <b>{name}</b> sizning havolangiz orqali archa ochdi! "
                                 f"Bepul premium o'yinchoqqacha yana <b>{left}</b> ta do'st qoldi.")

    # ------------------------------------------------------------ bellashuv (shaxslar)
    def kind_points(self) -> dict[str, int]:
        """Premium o'yinchoq turi → ochko (admin paneldagi hozirgi narxdan)."""
        return {k: logic.wish_points(p.uzs) for k, p in self.prices.items() if k in PREMIUM_TITLES and ":" not in k}

    async def contest_board(self) -> tuple[list[dict], dict[int, int]]:
        """(reyting, egasi → o'rni). 60 soniya keshlanadi."""
        if self._people and time.monotonic() - self._people[0] < 60:
            return self._people[1], self._people[2]
        rows = await self.db.people_points(self.kind_points(), logic.FREE_PTS)
        pts = {r["owner_id"]: [int(r["points"]), r["full_name"], r["created_at"]] for r in rows}
        for b in await self.db.box_gifts():   # sovg'a qutilari ham ochko beradi (narxidan)
            if b["owner_id"] not in pts:
                tree, user = await self.db.get_tree(b["owner_id"]), await self.db.get_user(b["owner_id"])
                if not tree:
                    continue
                pts[b["owner_id"]] = [0, user["full_name"] if user else "", tree["created_at"]]
            pts[b["owner_id"]][0] += logic.box_points(b["gift"])
        ranked = sorted(pts.items(), key=lambda kv: (-kv[1][0], kv[1][2] or ""))
        board = [{"id": oid, "name": logic.short_name(v[1]), "points": v[0], "place": i + 1}
                 for i, (oid, v) in enumerate(ranked) if v[0] > 0]
        rank = {b["id"]: i for i, b in enumerate(board)}
        self._people = (time.monotonic(), board, rank)
        return board, rank

    def contest_prize(self, place: int) -> str:
        """Sovg'alar matnidan shu o'rinning sovg'asi («1-o'rin — …, 2-o'rin — …»)."""
        for part in self.contest_prizes.split(","):
            m = re.match(r"\s*(\d+)(?:[–-](\d+))?-o'rin\s*[—–-]\s*(.+)", part)
            if m and int(m.group(1)) <= place <= int(m.group(2) or m.group(1)):
                return m.group(3).strip()
        return ""

    async def set_contest_prizes(self, text: str) -> None:
        self.contest_prizes = text
        await self.db.set_setting("contest_prizes", text)

    # ------------------------------------------------------------ viloyatlar
    async def region_board(self) -> list[dict]:
        if self._board and time.monotonic() - self._board[0] < 60:
            return self._board[1]
        rows = logic.region_board(await self.db.region_points(logic.REGION_PREMIUM_PTS))
        self._board = (time.monotonic(), rows)
        return rows

    async def set_total_on(self, on: bool) -> None:
        self.total_on = on
        await self.db.set_setting("total_on", "1" if on else "0")

    async def set_regions_on(self, on: bool) -> None:
        self.regions_on = on
        await self.db.set_setting("regions_on", "1" if on else "0")

    # --------------------------------------------------------- o'zimga maktub
    def letter_time(self) -> datetime:
        return logic.letter_deliver_at(self.open_at, datetime.now(timezone.utc), self.config.tz)

    async def _send_self_letters(self) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for i, row in enumerate(await self.db.due_letters(now)):
            await self.db.mark_letter(row["user_id"])
            when = datetime.fromisoformat(row["created_at"]).astimezone(self.config.tz)
            res = await self.deliver(
                row["user_id"],
                "✉️ <b>Bir yil oldingi o'zingizdan xat keldi!</b>\n\n"
                f"<i>{html.escape(row['text'])}</i>\n\n— {when.year}-yil {when.day}-{logic.MONTHS[when.month - 1]}",
                self.app_kb("🎄 Yangi archa ochish"))
            if res == "fail":
                await self.db.mark_letter(row["user_id"], 0)   # keyingi aylanishda yana urinadi
            if i % 25 == 24:
                await asyncio.sleep(1.1)

    # ------------------------------------------------------------- kanal posti
    def post_caption(self, title: str, count: int) -> str:
        from archa.share import story_title
        head = f"🎄 <b>{html.escape(story_title(title))}</b>"
        tail = f"\n\n🎁 Osilgan tilaklar: <b>{count}</b>" if count else ""
        return (f"{head}\n\nArchamga tilak yozib keting! 1-yanvar 00:00 da hammasini o'qiyman ✨{tail}")

    def post_kb(self, owner_id: int) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🎁 Tilak yozish", url=self.tree_link(owner_id))]])

    CH_REQ, GR_REQ, NEWS_REQ, LOG_REQ = 701, 702, 703, 704   # request_chat id: kanal / guruh / yangiliklar / log kanali

    async def ask_channel(self, user_id: int) -> None:
        """Bot chatiga Telegram'ning o'z «kanal/guruh tanlash» tugmalari: bot o'zini post huquqi bilan qo'shadi."""
        from aiogram.types import (ChatAdministratorRights, KeyboardButton, KeyboardButtonRequestChat,
                                   ReplyKeyboardMarkup)

        def rights(**on) -> ChatAdministratorRights:
            names = ChatAdministratorRights.model_fields
            return ChatAdministratorRights(**{k: bool(on.get(k)) for k in names
                                              if k not in ("can_manage_topics", "can_manage_direct_messages",
                                                           "can_manage_tags")})
        kb = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True, keyboard=[
            [KeyboardButton(text="📢 Kanalni tanlash", request_chat=KeyboardButtonRequestChat(
                request_id=self.CH_REQ, chat_is_channel=True, request_title=True,
                user_administrator_rights=rights(can_post_messages=True, can_edit_messages=True),
                bot_administrator_rights=rights(can_post_messages=True, can_edit_messages=True)))],
            [KeyboardButton(text="👥 Guruhni tanlash", request_chat=KeyboardButtonRequestChat(
                request_id=self.GR_REQ, chat_is_channel=False, bot_is_member=True, request_title=True))],
        ])
        text = ("📢 <b>Archangizni kanal yoki guruhga joylaymiz</b>\n\n"
                "Pastdagi tugmani bosib kanal yoki guruhni tanlang. Telegram meni admin qilishni so'rasa, "
                "«Ruxsat berish»ni bosing — faqat post joylash huquqi kerak.")
        if self.bot is None:
            log.info("[dev] ask_channel -> %s", user_id)
            return
        try:
            await self.bot.send_message(user_id, text, reply_markup=kb)
        except TelegramAPIError as exc:
            log.warning("Kanal tanlash tugmasi yuborilmadi (%s): %s", user_id, exc)

    # ------------------------------------------------------------- log kanal
    async def who(self, user_id: int, user=None) -> str:
        """Log uchun: bosiladigan ism, @username va ID."""
        user = user or await self.db.get_user(user_id)
        name = html.escape(((user["full_name"] if user else "") or "Noma'lum")[:40])
        un = f" @{user['username']}" if user and user["username"] else ""
        return f'<a href="tg://user?id={user_id}">{name}</a>{un} <code>{user_id}</code>'

    async def log(self, line: str) -> None:
        """Log kanalga qator qo'shadi — log_loop har bir necha soniyada bitta xabar qilib yuboradi."""
        if not self.log_chat:
            return
        if len(self._logq) < 5000:
            self._logq.append(line)

    async def log_app_wishes(self, rows: list, kind: str, text: str, admin: str, segment: str) -> None:
        """E'londa ilova nomidan osilgan tilaklar: log kanalga xulosa + ro'yxat (ko'p bo'lsa CSV fayl)."""
        if not self.log_chat:
            return
        title = PREMIUM_TITLES.get(kind) or {"red": "qizil shar", "gold": "oltin shar", "blue": "ko'k shar"}.get(kind, kind)
        head = (f"🎄 <b>Ilova nomidan tilak:</b> {len(rows)} ta archaga · {html.escape(title)}\n"
                f"👤 {admin} · 👥 {html.escape(segment)}" + self.wish_quote({"text": text}, 300))
        if not rows:
            await self.log(head + "\n(hech kimga osilmadi — hammasida bu tilak bor)")
            return
        if len(rows) <= 30:
            await self.log(head + "\n" + "\n".join([f"{i}. {await self.who(r['user_id'])}" for i, r in enumerate(rows, 1)]))
            return
        await self.log(head + "\n📎 Ro'yxat faylda.")
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["user_id", "ism", "username", "archa"])
        for r in rows:
            w.writerow([r["user_id"], r["full_name"] or "", ("@" + r["username"]) if r["username"] else "", r["title"] or ""])
        data = ("\ufeff" + buf.getvalue()).encode()
        if self.bot is None:
            log.info("[dev] log fayl -> %s: %d qator", self.log_chat, len(rows))
            return
        await asyncio.sleep(5)   # xulosa qatori log_loop orqali avval chiqsin
        try:
            await self.bot.send_document(self.log_chat, BufferedInputFile(data, f"ilova-tilak-{self.today()}.csv"),
                                         caption=f"🎄 Ilova nomidan tilak osilganlar: {len(rows)} ta", disable_notification=True)
        except TelegramAPIError as exc:
            log.warning("Log faylini yuborib bo'lmadi: %s", exc)

    async def log_joined(self, user_id: int, status: str, via: str = "ilova") -> None:
        """upsert_user natijasi: yangi foydalanuvchi (kim orqali) yoki bloklab qaytgan."""
        if not status or not self.log_chat:
            return
        user = await self.db.get_user(user_id)
        if status == "back":
            await self.log(f"🔓 <b>Qaytdi</b> (blokdan chiqardi): {await self.who(user_id, user)}")
            return
        ref = user["referrer_id"] if user else None
        src = f"\n   ↳ <b>kim orqali:</b> {await self.who(ref)}" if ref else "\n   ↳ o'zi kirdi"
        code = user["source"] if user and (user["source"] or "").startswith("q") else None
        if code:   # tabrik qutisi havolasi: shu quti va jami qutilar nechta odam olib keldi
            by_card = await self.db.count_source(code)
            total = (await self.db.card_growth())["via_card"]
            src += (f"\n   ↳ 🎁 <b>tabrik qutisi</b> <code>{code}</code> — bu quti olib kelgan {by_card}-odam"
                    f"\n   ↳ qutilar orqali jami: {total} kishi")
        if user and (user["source"] or "").startswith("m"):   # test havolasi orqali
            by_quiz = await self.db.count_source(user["source"])
            g = await self.db.quiz_growth()
            src += (f"\n   ↳ 🎯 <b>test havolasi</b> — {await self.who(int(user['source'][1:]))} testi olib kelgan {by_quiz}-odam"
                    f"\n   ↳ testlar orqali jami: {g['via_quiz']} kishi")
        n = await self.db.user_count()
        await self.log(f"🆕 <b>Yangi</b> ({via}{f' · {n}-chi' if n else ''}): {await self.who(user_id, user)}{src}")

    async def mark_blocked(self, user_id: int, error: str = "bot was blocked by the user") -> None:
        why = _blocked_why(error)
        if await self.db.set_blocked(user_id) and why:
            await self.log(f"{why} {await self.who(user_id)}")

    async def sweep_blocks(self) -> int:
        """Kim botni bloklaganini Archa o'zi tekshiradi (xabar yubormasdan, «typing» holati bilan).
        Umumiy bot rejimida Telegram blok haqida faqat token egasiga (Aql botiga) aytadi — shuning uchun
        har kecha bir marta o'zimiz so'raymiz. -> topilgan bloklar soni."""
        if self.bot is None:
            return 0
        found = 0
        for uid in await self.db.segment_ids("all"):
            try:
                await self.bot.send_chat_action(uid, "typing")
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after + 1)
            except TelegramForbiddenError as exc:
                if _blocked_why(str(exc)):
                    await self.mark_blocked(uid, str(exc))
                    self.writable.discard(uid)
                    self.seen.pop(uid, None)
                    found += 1
            except TelegramAPIError:
                pass
            await asyncio.sleep(0.25)   # Aql boti bilan umumiy limitga xalaqit bermaslik uchun sekin
        await self.db.set_setting("last_sweep", datetime.now(self.config.tz).date().isoformat())
        if found or self.log_chat:
            await self.log(f"🔎 Tungi tekshiruv: {found} ta yangi bloklagan topildi.")
        return found

    async def _sweep_tick(self) -> None:
        """Har kecha 03:00 (Toshkent) da bir marta — log kanal ulangan bo'lsa."""
        local = datetime.now(self.config.tz)
        if (self.log_chat and local.hour == 3 and not self._sweeping
                and await self.db.get_setting("last_sweep", "") != local.date().isoformat()):
            self._sweeping = True

            async def go():
                try:
                    await self.sweep_blocks()
                except Exception:  # noqa: BLE001
                    log.exception("Blok tekshiruvi xatosi")
                finally:
                    self._sweeping = False
            asyncio.create_task(go())

    # ---------------------------------------------------------------- onlayn
    ONLINE_WINDOW = 120   # oxirgi 2 daqiqada ko'ringanlar «hozir onlayn»

    def touch(self, uid: int, where: str = "app") -> None:
        (self.on_app if where == "app" else self.on_bot)[uid] = time.monotonic()

    def _online_counts(self) -> tuple[int, int, int]:
        edge = time.monotonic() - self.ONLINE_WINDOW
        for d in (self.on_app, self.on_bot):
            for uid in [u for u, t in d.items() if t < edge]:
                d.pop(uid, None)
        return len(self.on_app.keys() | self.on_bot.keys()), len(self.on_app), len(self.on_bot)

    async def online_tick(self) -> None:
        """Har daqiqada: eskilarni tozalaydi, grafikka nuqta qo'shadi, bugungi rekordni saqlaydi."""
        total, _, _ = self._online_counts()
        self.on_hist = (self.on_hist + [total])[-60:]
        today = self.today()
        if not self.on_peak:
            self.on_peak = json.loads(await self.db.get_setting("online_peak", "") or "{}")
        if self.on_peak.get("day") != today:
            self.on_peak = {"day": today, "n": 0, "at": ""}
        if total > self.on_peak["n"]:
            at = datetime.now(timezone.utc).astimezone(self.config.tz).strftime("%H:%M")
            self.on_peak = {"day": today, "n": total, "at": at}
            await self.db.set_setting("online_peak", json.dumps(self.on_peak))

    async def online_loop(self) -> None:
        while True:
            try:
                await self.online_tick()
            except Exception:  # noqa: BLE001
                log.exception("online_tick")
            await asyncio.sleep(60)

    def online_now(self) -> dict:
        total, app, bot = self._online_counts()
        peak = self.on_peak if self.on_peak.get("day") == self.today() else {"n": 0, "at": ""}
        if total > peak.get("n", 0):
            peak = {"n": total, "at": datetime.now(timezone.utc).astimezone(self.config.tz).strftime("%H:%M")}
        return {"total": total, "app": app, "bot": None if self.config.shared else bot, "hist": self.on_hist[-59:] + [total],
                "peak": peak.get("n", 0), "peakAt": peak.get("at", "")}

    async def log_loop(self) -> None:
        """Navbatdagi log qatorlarini bitta xabarga yig'ib yuboradi (Telegram limitiga tushmaslik uchun)."""
        while True:
            await asyncio.sleep(4)
            if not self._logq or not self.log_chat:
                continue
            chunk, size = [], 0
            while self._logq and size + len(self._logq[0]) < 3800:
                line = self._logq.pop(0)
                chunk.append(line)
                size += len(line) + 1
            if not chunk:   # bitta juda uzun qator
                chunk = [self._logq.pop(0)[:3800]]
            if self.bot is None:
                log.info("[dev] log -> %s:\n%s", self.log_chat, "\n".join(chunk))
                continue
            try:
                await self.bot.send_message(self.log_chat, "\n".join(chunk), disable_notification=True,
                                            disable_web_page_preview=True)
            except TelegramRetryAfter as exc:
                self._logq[:0] = chunk
                await asyncio.sleep(exc.retry_after + 1)
            except TelegramAPIError as exc:
                log.warning("Log kanalga yuborilmadi (%s): %s", self.log_chat, exc)
                await asyncio.sleep(30)
            except Exception:  # noqa: BLE001
                log.exception("Log xatosi")

    async def set_log_channel(self, raw: str) -> str | None:
        """@username, t.me/username yoki -100… ID. Bot u yerda yoza olishi kerak. -> xato matni yoki None."""
        raw = (raw or "").strip().rsplit("/", 1)[-1]
        if not raw:
            self.log_chat, self.log_title = 0, ""
            await self.db.set_setting("log_chat", "0")
            await self.db.set_setting("log_title", "")
            return None
        if raw.lstrip("-").isdigit():
            target: int | str = int(raw)
        elif re.fullmatch(r"@?[A-Za-z0-9_]{4,32}", raw):
            target = "@" + raw.lstrip("@")
        else:
            return "Kanal username yoki ID noto'g'ri (masalan: @archa_log yoki -1001234567890)."
        if self.bot is None:
            chat_id, title = (target if isinstance(target, int) else -100), str(target)
        else:
            try:
                chat = await self.bot.get_chat(target)
                await self.bot.send_message(chat.id, "✅ <b>Log kanal ulandi.</b> Bu yerga kim kirgani (kim orqali), "
                                                     "archa, tilak, to'lov va bloklaganlar yozib boriladi.",
                                            disable_notification=True)
            except TelegramAPIError as exc:
                log.warning("Log kanal ulanmadi (%s): %s", target, exc)
                return ("Bot bu kanalga yoza olmadi. Botni kanalga admin qiling (post joylash huquqi bilan) "
                        "va qayta urinib ko'ring.")
            chat_id, title = chat.id, chat.title or str(target)
        self.log_chat, self.log_title = chat_id, title
        await self.db.set_setting("log_chat", str(chat_id))
        await self.db.set_setting("log_title", title)
        return None

    async def ask_news_admin(self, user_id: int, log_chan: bool = False) -> bool:
        """Adminga «Kanalni tanlash» tugmasi: tanlaganda Telegram botni kanalga post huquqi bilan o'zi qo'shadi."""
        from aiogram.types import (ChatAdministratorRights, KeyboardButton, KeyboardButtonRequestChat,
                                   ReplyKeyboardMarkup)
        names = ChatAdministratorRights.model_fields
        rights = ChatAdministratorRights(**{k: k == "can_post_messages" for k in names
                                            if k not in ("can_manage_topics", "can_manage_direct_messages",
                                                         "can_manage_tags")})
        kb = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True, keyboard=[
            [KeyboardButton(text="📢 Kanalni tanlash", request_chat=KeyboardButtonRequestChat(
                request_id=self.LOG_REQ if log_chan else self.NEWS_REQ, chat_is_channel=True, request_title=True,
                user_administrator_rights=rights, bot_administrator_rights=rights))]])
        ch = f"@{self.news_channel}" if self.news_channel else "yangiliklar kanalingiz"
        text = (f"📢 <b>Meni {ch} ga admin qiling</b>\n\n"
                "Pastdagi «Kanalni tanlash» tugmasini bosing, kanalni tanlang va Telegram so'raganda "
                "«Ruxsat berish»ni bosing. Faqat post joylash huquqi beriladi.\n\n"
                "So'ng admin paneldagi «Kanal postlari»ga qayting.")
        if log_chan:
            text = ("📋 <b>Meni log kanalingizga admin qiling</b>\n\n"
                    "Pastdagi «Kanalni tanlash» tugmasini bosing, log kanalni tanlang va «Ruxsat berish»ni bosing. "
                    "Faqat post joylash huquqi beriladi.\n\n"
                    "So'ng admin panel → Sozlamalar → «Log kanal»ga kanal username'ini yoki ID'sini yozing.")
        if self.bot is None:
            log.info("[dev] ask_news_admin -> %s", user_id)
            return True
        try:
            await self.bot.send_message(user_id, text, reply_markup=kb)
            return True
        except TelegramAPIError as exc:
            log.warning("Admin so'rovi yuborilmadi (%s): %s", user_id, exc)
            return False

    async def post_tree(self, owner_id: int, chat_id: int, photo: bytes | None) -> str:
        """Archani kanal/guruhga joylaydi: ok | notree | forbidden | fail."""
        tree = await self.db.get_tree(owner_id)
        if not tree:
            return "notree"
        count = await self.db.wish_count(owner_id)
        caption = self.post_caption(tree["title"], count)
        if self.bot is None:
            log.info("[dev] post -> %s: %s", chat_id, caption)
            await self.db.add_channel_post(chat_id, 1, owner_id, tree["title"], count)
            return "ok"
        try:
            if photo:
                msg = await self.bot.send_photo(chat_id, BufferedInputFile(photo, "archa.jpg"), caption=caption,
                                                reply_markup=self.post_kb(owner_id))
            else:
                msg = await self.bot.send_message(chat_id, caption, reply_markup=self.post_kb(owner_id))
        except TelegramForbiddenError:
            return "forbidden"
        except TelegramAPIError as exc:
            log.warning("Kanalga joylanmadi (%s): %s", chat_id, exc)
            return "forbidden" if "rights" in str(exc).lower() or "not enough" in str(exc).lower() else "fail"
        await self.db.add_channel_post(chat_id, msg.message_id, owner_id, tree["title"], count)
        return "ok"

    async def _refresh_posts(self, owner_id: int, count: int) -> None:
        """Kanal postidagi tilaklar sonini yangilaydi (har 10 ta yangi tilakda — Telegram cheklovini asrab)."""
        if self.bot is None:
            return
        for p in await self.db.channel_posts(owner_id):
            if count - p["shown"] < 10:
                continue
            await self.db.set_post_shown(p["chat_id"], p["message_id"], count)
            try:
                await self.bot.edit_message_caption(chat_id=p["chat_id"], message_id=p["message_id"],
                                                    caption=self.post_caption(p["title"], count),
                                                    reply_markup=self.post_kb(owner_id))
            except TelegramAPIError as exc:
                text = str(exc).lower()
                if "not found" in text or "forbidden" in text or "kicked" in text:
                    await self.db.drop_channel_post(p["chat_id"], p["message_id"])

    async def _notify_referrer(self, user) -> None:
        ref = user["referrer_id"]
        if not ref:
            return
        name = html.escape(user["full_name"] or "Do'stingiz")
        await self.send(ref, f"🎉 <b>{name}</b> sizning havolangiz orqali qo'shildi!")

    def tree_cap(self, style: str | None) -> int:
        """Archa sig'imi (ko'rinadigan o'yinchoqlar soni) — joylar xaritasidan oshmaydi."""
        tid = style if style and logic.theme_item(f"tree:{style}") else logic.DEFAULT_THEME["tree"]
        extra = self.custom.catalog_extra("tree", tid)
        if extra:
            slots = len(extra["meta"]["slots"])
        else:
            from archa import share
            slots = len(share._builtin_meta()["trees"].get(tid, {}).get("slots", ())) or None
        return logic.tree_cap(tid, slots)

    # ------------------------------------------------------------- tilaklar
    @staticmethod
    def wish_quote(draft: dict, limit: int = 700) -> str:
        """Log uchun tilak matni (iqtibos): imzo, ilova belgilari, topishmoq, ochilish sanasi."""
        text = str(draft.get("text") or "").strip()
        if len(text) > limit:
            text = text[:limit].rstrip() + "…"
        marks = [m for k, m in (("photo", "🖼 rasm"), ("video", "🎬 video"), ("audio", "🎙 ovoz")) if draft.get(k)]
        if draft.get("riddle_q"):
            marks.append(f"🔒 topishmoq: {html.escape(str(draft['riddle_q'])[:120])} → "
                         f"<tg-spoiler>{html.escape(str(draft.get('riddle_a') or ''))[:60]}</tg-spoiler>")
        if draft.get("open_on"):
            marks.append(f"⏳ {html.escape(str(draft['open_on']))} da ochiladi")
        if draft.get("advice_text"):
            marks.append(f"💡 {html.escape(str(draft['advice_text'])[:200])}")
        sign = f"\n— <i>{html.escape(str(draft['author_name'])[:40])}</i>" if draft.get("author_name") else ""
        tag = "blockquote expandable" if len(text) > 250 else "blockquote"
        out = f"\n<{tag}>{html.escape(text)}{sign}</blockquote>" if text else ""
        return out + "".join(f"\n   {m}" for m in marks)

    async def hang_wish(self, owner_id: int, author_id: int, draft: dict) -> int:
        wish_id = await self.db.add_wish(owner_id, author_id, draft)
        count = await self.db.wish_count(owner_id)
        kind = PREMIUM_TITLES.get(draft.get("kind"), "") if draft.get("premium") else "oddiy"
        await self.log(f"✍️ <b>Tilak:</b> {await self.who(author_id)} → {await self.who(owner_id)} archasiga "
                       f"· {html.escape(kind or str(draft.get('kind')))} · jami {count}" + self.wish_quote(draft))
        if draft.get("premium"):
            title = PREMIUM_TITLES.get(draft["kind"], "Premium o'yinchoq")
            text = (f"✨ Archangizga <b>{title}</b> osildi! Bu tilak 1-yanvarda birinchilardan bo'lib ochiladi.\n"
                    f"Jami tilaklar: <b>{count}</b>")
        else:
            text = f"🎁 Archangizga yangi tilak osildi! Jami: <b>{count}</b>\nUlar 1-yanvar 00:00 da ochiladi."
        if draft.get("open_on"):
            text = (f"⏳ Archangizga <b>Vaqt kapsulasi</b> osildi! U <b>{draft['open_on']}</b> kuni ochiladi.\n"
                    f"Jami tilaklar: <b>{count}</b>")
        if draft.get("riddle_q"):
            text += "\n🔒 Bu tilak topishmoq bilan qulflangan — yechsangiz, hozir o'qiysiz."
        tree = await self.db.get_tree(owner_id)
        cap = self.tree_cap(tree["style"] if tree else None)
        if count > cap:
            text += (f"\n\n🎄 Archangiz to'ldi: <b>{count - cap}</b> ta o'yinchoq joy kutmoqda. "
                     "Kattaroq archa tanlasangiz — hammasi ko'rinadi («Bezash»).")
        await self.send(owner_id, text, self.app_kb("🎄 Archamni ko'rish"))
        try:
            await self._refresh_posts(owner_id, count)
        except Exception:  # noqa: BLE001
            log.exception("Kanal posti yangilanmadi")
        if not draft.get("premium") and await self.db.free_wish_count(author_id) in (1, 3):
            tree = await self.db.get_tree(owner_id)
            await self.send(author_id, self.text("nudge", tree=tree["title"] if tree else "", count=count),
                            self.app_kb("✨ Premium o'yinchoq tanlash", owner_id))
        return wish_id

    async def claim_gift(self, code: str, owner_id: int) -> dict | None:
        """Sovg'a tilakni yangi archaga osadi. -> {"from": ism} yoki None (olingan / o'ziniki / yo'q)."""
        gift = await self.db.gift(code)
        if not gift or not await self.db.get_tree(owner_id) or not await self.db.claim_gift(code, owner_id):
            return None
        draft = json.loads(gift["draft"])
        wish_id = await self.hang_wish(owner_id, gift["author_id"], draft)
        await self.db.set_gift_wish(code, wish_id)
        tree = await self.db.get_tree(owner_id)
        await self.send(
            gift["author_id"],
            f"🎁 <b>{html.escape(tree['title'])}</b> archa yaratdi — siz oldindan yozgan tilak uning archasiga osildi!\n"
            "U 1-yanvar 00:00 da ochiladi ✨",
            self.app_kb("🎄 Archani ko'rish", owner_id),
        )
        return {"from": draft.get("author_name") or "Anonim do'stingiz", "wish": wish_id}

    async def approve_order(self, order_id: int) -> bool:
        """Karta to'lovi tasdiqlandi: buyurtma bajariladi, xaridorga xabar."""
        if not await self.db.claim_order(order_id, ("review", "pending"), status="paid", paid_at=_now()):
            return False
        await self.fulfil(order_id)
        return True

    async def fulfil(self, order_id: int) -> None:
        """To'langan buyurtmani bajaradi (karta tasdig'i yoki Stars to'lovi)."""
        order = await self.db.order(order_id)
        try:
            what = PREMIUM_TITLES.get(order["kind"]) or {"tbundle": "Bezaklar to'plami", "bundle": "To'plam",
                                                          "box": "Sovg'a qutisi", "tq": "Tabrik qutisi",
                                                          "santa": "Secret Santa qopi"}.get(
                order["kind"], order["kind"])
            amount = f"{order['amount']} ⭐" if order["method"] == "stars" else f"{format_uzs(order['amount'])} so'm"
            await self.log(f"💰 <b>To'lov:</b> {await self.who(order['buyer_id'])} · {html.escape(str(what))} · "
                           f"{amount} · {html.escape(order['method'] or '')} · #{order_id}")
        except Exception:  # noqa: BLE001
            log.exception("To'lov logi yozilmadi")
        if order["kind"] == "tbundle":   # bezak to'plami: hammasi uniki, tanlagani darhol qo'yiladi
            d = json.loads(order["draft"] or "{}")
            for item in d.get("themes") or []:
                if theme_item(item):
                    await self.db.own_theme(order["buyer_id"], item)
            if await self.db.get_tree(order["buyer_id"]):
                for item in d.get("apply") or []:
                    if t := theme_item(item):
                        await self.db.set_theme(order["buyer_id"], t[0], t[1])
            name = html.escape(d.get("title") or "Bezaklar", quote=False)
            await self.send(order["buyer_id"], f"✅ To'lov tasdiqlandi! <b>{name}</b> endi sizniki 🎨\n"
                            "Archani bezash bo'limida xohlaganingizni tanlab qo'yishingiz mumkin.",
                            self.app_kb("🎄 Archamni ko'rish"))
            return
        if order["kind"] == "bundle":   # aralash to'plam: har bir o'yinchoq turi hisobga tushadi
            d = json.loads(order["draft"] or "{}")
            items = {k: int(q) for k, q in (d.get("items") or {}).items() if k in PREMIUM_TITLES}
            for k, q in items.items():
                await self.db.add_credits(order["buyer_id"], k, q)
            name = html.escape(d.get("title") or "To'plam", quote=False)
            lst = ", ".join(f"{q} ta {PREMIUM_TITLES[k].lower()}" for k, q in items.items())
            await self.send(order["buyer_id"],
                            f"✅ <b>{name}</b> faollashdi: {lst}!\n"
                            "Ularni istalgan do'stingiz archasiga osishingiz mumkin — to'lovsiz, darhol.",
                            self.app_kb("🎄 Archani ochish"))
            return
        if order["kind"] == logic.TABRIK_ITEM:   # premium tabriknoma: 4 ta dizayn doim ochiq
            await self.db.own_theme(order["buyer_id"], logic.TABRIK_ITEM)
            await self.send(order["buyer_id"], "✅ To'lov tasdiqlandi! <b>Premium tabriknoma</b> ochildi ⭐\n"
                            "Endi barcha 10 ta dizayn siz uchun — xohlagancha tabriknoma yasang.",
                            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                                text="🎁 Tabriknoma yasash", callback_data="tab:new", style="success")]]))
            return
        if theme := theme_item(order["kind"]):   # premium fon yoki archa: endi har doim uniki
            await self.db.own_theme(order["buyer_id"], order["kind"])
            if await self.db.get_tree(order["buyer_id"]):
                await self.db.set_theme(order["buyer_id"], theme[0], theme[1])
            title = PREMIUM_TITLES.get(order["kind"], "Bezak")
            await self.send(order["buyer_id"], f"✅ To'lov tasdiqlandi! <b>{title}</b> archangizga qo'yildi 🎨\n"
                            "Endi u sizniki — xohlagan paytda almashtirishingiz mumkin.",
                            self.app_kb("🎄 Archamni ko'rish"))
            return
        if order["kind"] == "box":
            box_id = await self.place_box(order)
            await santa.after_paid(self, order, f"box:{box_id}")
            return
        if order["kind"] == "santa":   # Notanish Santa qopi
            await santa.sack_paid(self, order)
            return
        if order["kind"] == "tq":
            code = await self.make_card(order["buyer_id"], json.loads(order["draft"] or "{}"))
            link = self.gift_link(code)
            lang = await self.lang(order["buyer_id"])
            share = "https://t.me/share/url?" + urlencode({"url": link, "text": i18n.t(lang, "card_share")})
            await self.send(order["buyer_id"], i18n.t(lang, "card_paid", link=link),
                            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=i18n.t(lang, "share_btn"), url=share)]]))
            return
        if order["pack_qty"]:
            await self.db.add_credits(order["buyer_id"], order["kind"], order["pack_qty"])
            title = PREMIUM_TITLES.get(order["kind"], "premium o'yinchoq")
            await self.send(order["buyer_id"],
                            f"✅ Paketingiz faollashdi: <b>{order['pack_qty']} ta {title.lower()}</b>!\n"
                            "Ularni istalgan do'stingiz archasiga osishingiz mumkin — to'lovsiz, darhol.",
                            self.app_kb("🎄 Archani ochish"))
            return
        wish_id = await self.hang_wish(order["owner_id"], order["buyer_id"], json.loads(order["draft"]))
        await self.db.set_order(order_id, wish_id=wish_id)
        await santa.after_paid(self, order, f"wish:{wish_id}")
        await self.send(order["buyer_id"], "✅ To'lovingiz tasdiqlandi! O'yinchog'ingiz archaga osildi 🎄",
                        self.app_kb("🎄 Archani ko'rish", order["owner_id"]))

    async def make_card(self, owner_id: int, d: dict) -> str:
        """Tabrik qutisini yaratadi (to'lovdan keyin yoki admin uchun darhol). Ikki marta yaratilmaydi."""
        code = d["code"]
        if await self.db.card(code):
            return code
        toy = d.get("toy")
        if toy and not await self.db.use_credit(owner_id, toy):
            toy = None   # o'yinchoq bu orada ishlatib bo'lingan — quti o'yinchoqsiz
        await self.db.card_create(code, owner_id, d["mode"], d.get("to") or "", d.get("tpl") or "", d["text"],
                                  d["box"], toy, d.get("audio"), d.get("photo"), d.get("call"), d.get("tiny"), d.get("sign"), d.get("big"))
        await self.log(f"🎁 <b>Tabrik qutisi:</b> {await self.who(owner_id)} — "
                       + (f"«{html.escape(d.get('to') or '')}» uchun" if d["mode"] == "one" else "hammaga")
                       + (f" · ichida {PREMIUM_TITLES.get(toy, toy)}" if toy else "")
                       + (f" · 🤏 «{html.escape(d['tiny'])}»" if d.get("tiny") else "")
                       + (" · 🎙 ovoz" if d.get("audio") else "") + (" · 📸 surat" if d.get("photo") else ""))
        return code

    async def place_box(self, order) -> int:
        """To'langan quti archa tagiga qo'yiladi: egasiga xabar, yuboruvchiga tasdiq, log."""
        if box := await self.db.box_by_order(order["id"]):   # ikki marta bajarilmasin
            return box["id"]
        d = json.loads(order["draft"] or "{}")
        gift = logic.GIFT_BY_ID[int(d["gift"])]
        box_id = await self.db.add_box(order["owner_id"], order["buyer_id"], d.get("name") or "", gift[0], gift[2],
                                       d.get("note") or "", order["id"])
        tree = await self.db.get_tree(order["owner_id"])
        title = html.escape(tree["title"]) if tree else "Do'stingiz"
        await self.send(order["buyer_id"], f"✅ To'lov tasdiqlandi! Qutingiz <b>{title}</b> archasi tagiga qo'yildi 🎁\n"
                        "U 1-yanvar 00:00 da ochiladi — ichida nima borligini hozircha hech kim bilmaydi.",
                        self.app_kb("🎄 Archani ko'rish", order["owner_id"]))
        if order["owner_id"] != order["buyer_id"]:
            who = html.escape(d.get("name") or "Do'stingiz")
            await self.send(order["owner_id"], f"🎁 <b>{who}</b> archangiz tagiga sovg'a qutisi qo'ydi!\n"
                            "Ichida nima borligini 1-yanvar 00:00 da bilasiz ✨", self.app_kb("🎄 Archamni ko'rish"))
        try:
            await self.log(f"🎁 <b>Quti:</b> {await self.who(order['buyer_id'])} → {await self.who(order['owner_id'])} · "
                           f"{html.escape(gift[1])} ({format_uzs(order['amount'])} so'm)"
                           + (f"\n<blockquote>{html.escape(d['note'])}</blockquote>" if d.get("note") else ""))
        except Exception:  # noqa: BLE001
            log.exception("Quti logi yozilmadi")
        self._people = None
        return box_id

    async def revoke_order(self, order_id: int, note: str = "") -> dict | None:
        """Ehtiyotsizlikda tasdiqlangan karta to'lovini qaytaradi: buyurtma rad etilganga o'tadi,
        berilgan narsa (o'yinchoq, paket, bezak, quti, tabrik qutisi) olib qo'yiladi, odamga xabar boradi."""
        order = await self.db.order(order_id)
        if not order or order["method"] != "card":
            return None
        if not await self.db.claim_order(order_id, ("paid",), status="rejected", reject_reason="revoked"):
            return None
        try:
            await santa.before_revoke(self, order)
        except Exception:  # noqa: BLE001
            log.exception("Santa belgisi qaytarilmadi")
        took = await self.db.revoke_effects(order)
        self._people = None
        title = PREMIUM_TITLES.get(order["kind"]) or {"tbundle": "Bezaklar to'plami", "bundle": "To'plam",
                                                      "box": "Sovg'a qutisi", "tq": "Tabrik qutisi"}.get(order["kind"], "Buyurtma")
        if order["pack_qty"]:
            title = f"{order['pack_qty']} ta {title.lower()} paketi"
        text = (f"⚠️ <b>Kechirasiz, {html.escape(title)} xato tasdiqlanib ketgan edi</b>\n\n"
                "Bu buyurtma uchun to'lov cheki kelmagan, shuning uchun tasdiq bekor qilindi.\n"
                + (f"\n<i>{html.escape(note.strip()[:300])}</i>\n" if note.strip() else "")
                + "\nAgar pul o'tkazgan bo'lsangiz — chekni yuboring yoki adminga yozing, darhol tiklaymiz.")
        row = []
        if self.config.webapp_url:
            row.append(self.app_button("🎄 Qayta urinish", ""))
        if self.support:
            row.append(InlineKeyboardButton(text="💬 Adminga yozish", url=f"https://t.me/{self.support}"))
        await self.send(order["buyer_id"], text, InlineKeyboardMarkup(inline_keyboard=[row]) if row else None)
        try:
            await self.log(f"↩️ <b>Tasdiq bekor qilindi:</b> {await self.who(order['buyer_id'])} · {html.escape(title)} · "
                           f"{format_uzs(order['amount'])} so'm · #{order_id}")
        except Exception:  # noqa: BLE001
            log.exception("Qaytarish logi yozilmadi")
        return took

    REJECT_REASONS = ("money", "notreceipt", "unclear", "amount", "reused", "other")

    async def reject_order(self, order_id: int, reason: str = "money", note: str = "") -> bool:
        if reason not in self.REJECT_REASONS or (reason == "other" and not note.strip()):
            reason = "money"
        if not await self.db.claim_order(order_id, ("review", "pending"), status="rejected", reject_reason=reason):
            return False
        order = await self.db.order(order_id)
        title = PREMIUM_TITLES.get(order["kind"], "Premium o'yinchoq")
        ball = f"{order['pack_qty']} ta {title.lower()} paketi" if order["pack_qty"] else title
        if order["kind"] == "box":
            ball = "Sovg'a qutisi"
        if order["kind"] == "tq":
            ball = "Tabrik qutisi"
        if order["kind"] in ("bundle", "tbundle"):
            ball = html.escape(json.loads(order["draft"] or "{}").get("title") or "To'plam", quote=False)
        tree_row = None if order["pack_qty"] or theme_item(order["kind"]) or order["kind"] in (logic.TABRIK_ITEM, "tq") else await self.db.get_tree(order["owner_id"])
        tree = html.escape(tree_row["title"]) if tree_row else "Do'stingiz"
        amount = format_uzs(order["amount"]) if order["method"] != "stars" else f"{order['amount']} ⭐"
        text = self.text("reject_" + reason, ball=ball, tree=tree, amount=amount, reason=html.escape(note.strip()[:300]))
        row = []
        if self.config.webapp_url:
            row.append(self.app_button("🎄 Qayta urinish", f"t{order['owner_id']}" if tree_row else ""))
        if self.support:
            row.append(InlineKeyboardButton(text="💬 Adminga yozish", url=f"https://t.me/{self.support}"))
        await self.send(order["buyer_id"], text, InlineKeyboardMarkup(inline_keyboard=[row]) if row else None)
        return True

    # ---------------------------------------------------------------- zaxira
    def backups_dir(self) -> Path:
        d = Path(self.config.db_path).resolve().parent / "backups"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _snapshot(self, target: Path) -> None:
        """SQLite «online backup»: ilova ishlab turganda ham butun va izchil nusxa."""
        tmp = target.with_suffix(".tmp")
        src = sqlite3.connect(self.config.db_path)
        dst = sqlite3.connect(tmp)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        with open(tmp, "rb") as fin, gzip.open(target, "wb", compresslevel=6) as fout:
            shutil.copyfileobj(fin, fout)
        tmp.unlink(missing_ok=True)
        keep = max(1, self.config.backup_keep)
        for old in sorted(self.backups_dir().glob("archa-*.db.gz"))[:-keep]:
            old.unlink(missing_ok=True)

    async def backup(self, send_to: list[int] | None = None, note: str = "") -> Path:
        """Baza nusxasi data/backups ga (siqilgan) va adminlarga Telegram fayli sifatida."""
        stamp = datetime.now(self.config.tz).strftime("%Y%m%d-%H%M%S")
        path = self.backups_dir() / f"archa-{stamp}.db.gz"
        await asyncio.to_thread(self._snapshot, path)
        await self.db.set_setting("last_backup", _now())
        log.info("Zaxira olindi: %s (%d KB)", path.name, path.stat().st_size // 1024)
        if send_to and self.bot is not None and path.stat().st_size < 48 * 1024 * 1024:
            stats = await self.db.stats()
            caption = (f"🗄 <b>Baza zaxirasi</b> {note}\n{path.name}\n"
                       f"Foydalanuvchi: {stats['users']} · archa: {stats['trees']} · tilak: {stats['wishes']}")
            for uid in send_to:
                try:
                    await self.bot.send_document(uid, BufferedInputFile(path.read_bytes(), path.name), caption=caption)
                except TelegramAPIError as exc:
                    log.warning("Zaxira yuborilmadi (%s): %s", uid, exc)
        return path

    async def backup_loop(self) -> None:
        """Har kuni 04:00 (Toshkent) da zaxira — asosiy adminlarga ham yuboriladi."""
        while True:
            try:
                local = datetime.now(self.config.tz)
                last = await self.db.get_setting("last_backup", "")
                fresh = last and datetime.now(timezone.utc) - datetime.fromisoformat(last) < timedelta(hours=20)
                if local.hour == 4 and not fresh:
                    await self.backup(sorted(self.config.admin_ids), "(kunlik)")
            except Exception:  # noqa: BLE001
                log.exception("Zaxira olinmadi")
            try:
                await self._sweep_tick()
            except Exception:  # noqa: BLE001
                log.exception("Blok tekshiruvi xatosi")
            try:
                await self.news_auto_tick()
            except Exception:  # noqa: BLE001
                log.exception("Kanal posti xatosi")
            await asyncio.sleep(600)

    # --------------------------------------------------------------- ochilish
    async def opener_loop(self) -> None:
        """1-yanvar 00:00 da barcha archa egalariga «Archangiz ochildi!» xabari (bir marta)."""
        while True:
            try:
                if self.opened() and await self.db.get_setting("opened_sent") != "1":
                    await self.db.set_setting("opened_sent", "1")
                    try:   # ochilishdan oldingi holat albatta saqlanib qolsin
                        await self.backup(sorted(self.config.admin_ids), "(ochilish oldidan)")
                    except Exception:  # noqa: BLE001
                        log.exception("Ochilish oldidan zaxira olinmadi")
                    await self._broadcast_open()
                if self.opened():
                    await self._send_letters()
                await self._send_self_letters()
                await santa.tick(self)
            except Exception:  # noqa: BLE001
                log.exception("Ochilish xabarida xato")
            await asyncio.sleep(15)

    async def _send_letters(self) -> None:
        """Pochta o'yinchog'i — 1-yanvarda tilak botga xat bo'lib keladi; vaqt kapsulasi — o'z sanasida xabar."""
        mail = tuple(k for k in PREMIUM_TITLES if "mail" in PERKS.get(k, ()))
        for i, w in enumerate(await self.db.mail_wishes(mail)):
            await self.db.set_notified(w["id"])
            who = html.escape(w["author_name"] or "Anonim do'st")
            await self.send(w["owner_id"], f"💌 <b>{who}dan xat</b>\n\n{html.escape(w['text'])}",
                            self.app_kb("🎄 Archamni ochish"))
            if i % 25 == 24:
                await asyncio.sleep(1.1)
        for w in await self.db.due_capsules(self.today()):
            await self.db.set_notified(w["id"])
            await self.send(w["owner_id"], "⏳ <b>Vaqt kapsulasi ochildi!</b>\n\nBugun uchun saqlab qo'yilgan tilak "
                            "archangizda sizni kutyapti.", self.app_kb("⏳ Kapsulani ochish"))

    async def _broadcast_open(self) -> None:
        owners = await self.db.tree_owner_ids()
        log.info("Archalar ochildi: %d ta egaga xabar", len(owners))
        kb = self.app_kb("🎆 Tilaklarni o'qish")
        top, rank = [], {}
        if self.regions_on:
            self._people = None
            board, rank = await self.contest_board()
            top = board[:3]
            if top:
                lines = [f"{b['place']}. {await self.who(b['id'])} — {b['points']} ochko" for b in top]
                await self.log("🏆 <b>Konkurs g'oliblari:</b>\n" + "\n".join(lines))
        medals = ("🥇", "🥈", "🥉")
        langs = await self.db.langs_of(list(owners))
        for i, owner in enumerate(owners):
            count = await self.db.wish_count(owner)
            lang = i18n.norm(langs.get(owner))
            if count:
                text = self.text("opened", lang, count=count)
            else:
                text = i18n.t(lang, "opened0")
            if top:
                text += "\n\n🏆 <b>Konkurs g'oliblari:</b>\n" + "\n".join(
                    f"{medals[b['place'] - 1]} {html.escape(b['name'])} — {b['points']} ochko" for b in top)
                if owner in rank:
                    place = rank[owner] + 1
                    prize = self.contest_prize(place)
                    text += ("\n\n🎉 <b>Tabriklaymiz — siz " + f"{place}-o'rinni oldingiz!</b>"
                             + (f" Sovg'angiz: <b>{html.escape(prize)}</b>." if prize else "") + " Sovg'angiz haqida admin yozadi."
                             if place <= 3 else f"\n\nSiz <b>{place}-o'rinni</b> egalladingiz.")
            await self.send(owner, text, kb if lang == i18n.DEFAULT else self.app_kb(i18n.t(lang, "btn_read")))
            if i % 25 == 24:
                await asyncio.sleep(1.1)  # Telegram cheklovi: ~30 xabar/soniya
