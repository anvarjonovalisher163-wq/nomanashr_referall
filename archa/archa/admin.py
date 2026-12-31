"""Admin panel API (/admin sahifasi): boshqaruv, cheklar, tilaklar, e'lon, sozlamalar, adminlar, musiqa."""
from __future__ import annotations

import asyncio
import base64
import csv
import html
import io
import json
import logging
import re
import secrets
import shutil
from urllib.parse import unquote
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BufferedInputFile
from aiohttp import web

from archa import channel_posts, i18n, logic
from archa.config import Pack
from archa.service import DEFAULT_TEXTS, TEXT_INFO

if TYPE_CHECKING:
    from archa.web import Api as Web

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"
_SEGMENTS = {
    "all": "Hamma foydalanuvchilar",
    "owners": "Archa yaratganlar",
    "no_tree": "Hali archa yaratmaganlar",
    "empty": "Archasi bo'sh (tilak yo'q)",
}
_AUDIO = {b"ID3": "mp3", b"\xff\xfb": "mp3", b"\xff\xf3": "mp3", b"\xff\xf2": "mp3", b"OggS": "ogg"}


def ok(**data) -> web.Response:
    return web.json_response({"ok": True, **data})


def fail(message: str, status: int = 400) -> web.Response:
    return web.json_response({"ok": False, "message": message}, status=status)


def _rich(text: str) -> str:
    """E'lon matni: HTML belgilar ekranlanadi, **qalin** va _qiya_ ishlaydi."""
    t = html.escape(text.strip())
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t, flags=re.S)
    return re.sub(r"(?<![\w/])_(.+?)_(?!\w)", r"<i>\1</i>", t, flags=re.S)


def _unrich(t: str) -> str:
    """Post HTML'i → tahrirlash uchun oddiy matn (**qalin**, _qiya_)."""
    t = re.sub(r"<b>(.+?)</b>", r"**\1**", t, flags=re.S)
    t = re.sub(r"<i>(.+?)</i>", r"_\1_", t, flags=re.S)
    return html.unescape(t)


def _audio_ext(data: bytes) -> str | None:
    if data[4:8] == b"ftyp":
        return "m4a"
    for magic, ext in _AUDIO.items():
        if data.startswith(magic):
            return ext
    return None


MAX_TRACKS = 6   # fon musiqasi: har ochilganda bittasi tasodifiy


class AdminApi:
    def __init__(self, web_: Web) -> None:
        self.web = web_
        self.svc = web_.svc
        self.db = web_.svc.db
        self._lite_jobs: set[str] = set()

    def routes(self, app: web.Application) -> None:
        r = app.router
        r.add_get("/admin", self.page)
        r.add_get("/music", self.music_file)
        r.add_get("/api/admin/overview", self.overview)
        r.add_get("/api/admin/online", self.online)
        r.add_get("/api/admin/finance/day", self.finance_day)
        r.add_get("/api/admin/growth", self.growth)
        r.add_get("/api/admin/orders", self.orders)
        r.add_get("/api/admin/wishes", self.wishes)
        r.add_get("/api/admin/santa", self.santa)
        r.add_post("/api/admin/santa/draw", self.santa_draw)
        r.add_get("/api/admin/settings", self.settings)
        r.add_post("/api/admin/settings", self.save_settings)
        r.add_post("/api/admin/channel", self.add_channel)
        r.add_post("/api/admin/channel/delete", self.del_channel)
        r.add_post("/api/admin/channel/limit", self.channel_limit)
        r.add_post("/api/admin/channel/open", self.channel_open)
        r.add_post("/api/admin/pack", self.add_pack)
        r.add_post("/api/admin/pack/delete", self.del_pack)
        r.add_post("/api/admin/bundles", self.save_bundles)
        r.add_get("/api/admin/admins", self.admins)
        r.add_post("/api/admin/admins", self.add_admin)
        r.add_post("/api/admin/admins/{id:\\d+}/delete", self.del_admin)
        r.add_get("/api/admin/audiences", self.audiences)
        r.add_get("/api/admin/broadcast", self.job)
        r.add_post("/api/admin/broadcast", self.broadcast)
        r.add_get("/api/admin/post", self.post_draft)
        r.add_post("/api/admin/post/delete", self.post_delete)
        r.add_post("/api/admin/export", self.export)
        r.add_post("/api/admin/backup", self.backup)
        r.add_get("/api/admin/news", self.news)
        r.add_post("/api/admin/news/{id:\\d+}/send", self.news_send)
        r.add_post("/api/admin/news/{id:\\d+}/edit", self.news_edit)
        r.add_post("/api/admin/news/askadmin", self.news_askadmin)
        r.add_post("/api/admin/log/askadmin", self.log_askadmin)
        r.add_post("/api/admin/news/auto", self.news_auto)
        r.add_get("/api/admin/countdown", self.countdown)
        r.add_post("/api/admin/countdown/send", self.countdown_send)
        r.add_get("/api/admin/role", self.role)
        r.add_post("/api/admin/posters", self.add_poster)
        r.add_post("/api/admin/posters/{id:\\d+}/delete", self.del_poster)
        r.add_get("/api/admin/users", self.users)
        r.add_post("/api/admin/wipe", self.wipe)
        r.add_get("/api/admin/grants", self.grants)
        r.add_get("/api/admin/promos", self.promos)
        r.add_post("/api/admin/promo", self.add_promo)
        r.add_post("/api/admin/promo/set", self.set_promo)
        r.add_post("/api/admin/grant", self.add_grant)
        r.add_post("/api/admin/grant/{id:\\d+}/revoke", self.revoke_grant)
        r.add_post("/api/admin/music", self.upload_music)
        r.add_get("/api/admin/funnel", self.funnel)
        r.add_get("/api/admin/finance", self.finance)
        r.add_post("/api/admin/expense", self.add_expense)
        r.add_post("/api/admin/expense/{id:\\d+}/delete", self.del_expense)
        r.add_post("/api/admin/music/delete", self.delete_music)
        r.add_post("/api/admin/theme", self.upload_theme)
        r.add_post("/api/admin/theme/delete", self.delete_theme)

    async def _who(self, request: web.Request):
        user = await self.web._user(request)
        return user if user and self.svc.is_admin(user.id) else None

    async def _boss(self, request: web.Request):
        """Cheklar va moliya — faqat bosh admin (ADMIN_IDS)."""
        user = await self.web._user(request)
        return user if user and self.svc.is_boss(user.id) else None

    async def _poster(self, request: web.Request):
        """Admin yoki post yozuvchi (faqat «Kanal postlari» ochiq)."""
        user = await self.web._user(request)
        return user if user and self.svc.is_poster(user.id) else None

    # ------------------------------------------------------------- sahifalar
    async def page(self, _: web.Request) -> web.Response:
        return web.FileResponse(STATIC / "admin" / "index.html", headers={"Cache-Control": "no-cache"})

    async def music_file(self, request: web.Request) -> web.StreamResponse:
        name = request.query.get("v", "")
        if name not in {t["f"] for t in self.svc.music_tracks}:
            raise web.HTTPNotFound()
        path = self._data_dir() / name
        if not path.is_file():
            raise web.HTTPNotFound()
        lite = self._lite_path(path)
        if lite.is_file():   # siqilgan nusxa: hamma telefonda tez yuklanadi, server kanalini band qilmaydi
            path = lite
        else:
            self._make_lite(path)
        return web.FileResponse(path, headers={"Cache-Control": "public, max-age=2592000, immutable"})

    @staticmethod
    def _lite_path(path: Path) -> Path:
        return path.with_name(path.stem + ".lite.mp3")

    def _make_lite(self, path: Path) -> None:
        """Fon musiqasini fonda 96 kbps MP3 ga siqadi (bir marta). Tayyor bo'lguncha asl fayl beriladi."""
        if path.name in self._lite_jobs or not shutil.which("ffmpeg"):
            return
        self._lite_jobs.add(path.name)

        async def job() -> None:
            tmp = path.with_name(path.stem + ".tmp.mp3")
            try:
                proc = await asyncio.create_subprocess_exec(
                    "nice", "-n", "15", "ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vn", "-map_metadata", "-1",
                    "-ac", "2", "-ar", "44100", "-codec:a", "libmp3lame", "-b:a", "96k", str(tmp),
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                if await asyncio.wait_for(proc.wait(), 300) == 0 and tmp.is_file() and tmp.stat().st_size > 0:
                    tmp.replace(self._lite_path(path))
                    log.info("Musiqa siqildi: %s (%d KB -> %d KB)", path.name, path.stat().st_size // 1024,
                             self._lite_path(path).stat().st_size // 1024)
            except Exception:  # noqa: BLE001
                log.warning("Musiqa siqilmadi: %s", path.name)
            finally:
                tmp.unlink(missing_ok=True)
                self._lite_jobs.discard(path.name)

        asyncio.get_running_loop().create_task(job())

    async def funnel(self, request: web.Request) -> web.Response:
        """Premium savdo voronkasi: oxirgi N kun (standart 7) va bugungi savdo."""
        if not await self._boss(request):
            return fail("Faqat bosh admin uchun.", 403)
        days = request.query.get("days", "7")
        days = int(days) if days.isdigit() and 1 <= int(days) <= 90 else 7
        today = datetime.now(timezone.utc).date()
        since = (today - timedelta(days=days - 1)).isoformat()
        steps = await self.db.funnel(since)
        uzs, n, top = await self.db.sales(today.isoformat())
        _, _, top_all = await self.db.sales(since)
        return ok(days=days, steps=steps, today={"uzs": uzs, "count": n},
                  top=[{"kind": r["kind"], "title": logic.PREMIUM_TITLES.get(r["kind"], r["kind"]), "n": r["n"]} for r in top_all])

    # ------------------------------------------------------------ moliya
    def _expense_row(self, e, stats: dict | None = None) -> dict:
        out = {"id": e["id"], "amount": e["amount"], "cat": e["category"],
               "catTitle": logic.EXPENSE_CATS.get(e["category"], e["category"]), "note": e["note"], "day": e["day"]}
        if e["category"] in logic.AD_CATS:
            st = (stats or {}).get(f"ad{e['id']}", {"joined": 0, "trees": 0, "paid": 0, "revenue": 0, "selfRev": 0, "treeRev": 0})
            out.update(st, link=self.svc.gift_link(f"ad{e['id']}"), roi=logic.ad_roi(e["amount"], st["revenue"]),
                       perUser=round(e["amount"] / st["joined"]) if st["joined"] else None,
                       perTree=round(e["amount"] / st["trees"]) if st["trees"] else None)
        return out

    async def finance(self, request: web.Request) -> web.Response:
        """Sof foyda: tushum (so'm) − rasxod; kunlik grafik; reklama havolalari samaradorligi."""
        if not await self._boss(request):
            return fail("Faqat bosh admin uchun.", 403)
        days = request.query.get("days", "0")
        days = int(days) if days.isdigit() and int(days) <= 365 else 0
        today = datetime.now(self.svc.config.tz).date()
        since = (today - timedelta(days=days - 1)).isoformat() if days else ""
        income, stars = await self.db.income_total(since)
        expense = await self.db.expense_total(since)
        span = 30 if days == 30 else 14 if days == 0 else 7
        chart_from = today - timedelta(days=span - 1)
        money = await self.db.daily_money(chart_from.isoformat())
        daily = []
        for i in range(span):
            d = (chart_from + timedelta(days=i)).isoformat()
            inc, exp = money.get(d, [0, 0])
            daily.append({"day": d, "income": inc, "expense": exp})
        stats = await self.db.source_stats()
        rows = [self._expense_row(e, stats) for e in await self.db.expenses(since)]
        cats: dict[str, int] = {}
        for r in rows:
            cats[r["cat"]] = cats.get(r["cat"], 0) + r["amount"]
        return ok(days=days, income=income, stars=stars, expense=expense, profit=income - expense,
                  margin=round((income - expense) * 100 / income) if income else None, daily=daily, today=today.isoformat(),
                  ads=[r for r in rows if "link" in r], other=[r for r in rows if "link" not in r],
                  cats=[{"cat": k, "title": logic.EXPENSE_CATS.get(k, k), "amount": v} for k, v in
                        sorted(cats.items(), key=lambda x: -x[1])])

    async def growth(self, request: web.Request) -> web.Response:
        """Archalar / tilaklar: oxirgi 30 kun, har kuni nechta (tilaklarda — nechtasi premium)."""
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        what = "wishes" if request.query.get("what") == "wishes" else "trees"
        daily = await self.db.growth_daily(what, 30)
        today = datetime.now(self.svc.config.tz).date()
        rows = []
        for i in range(29, -1, -1):
            d = (today - timedelta(days=i)).isoformat()
            n, p = daily.get(d, [0, 0])
            rows.append({"d": d, "n": n, "p": p})
        st = await self.db.stats()
        week = sum(r["n"] for r in rows[-7:])
        return ok(what=what, daily=rows, today=today.isoformat(), week=week, best=max(rows, key=lambda r: r["n"]),
                  total=st[what], todayN=rows[-1]["n"], premium=st["premium"] if what == "wishes" else None,
                  premiumToday=rows[-1]["p"])

    async def finance_day(self, request: web.Request) -> web.Response:
        """Bitta kun: tushum nimalardan (nom bo'yicha guruh) va rasxodlar ro'yxati."""
        if not await self._boss(request):
            return fail("Faqat bosh admin uchun.", 403)
        from archa.web import order_title
        day = request.query.get("d", "")
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            return fail("Sana noto'g'ri.")
        groups: dict[str, dict] = {}
        methods: dict[str, int] = {}
        for o in await self.db.day_orders(day):
            title = order_title(o["kind"], o["pack_qty"], o["draft"])
            g = groups.setdefault(title, {"title": title, "n": 0, "amount": 0})
            g["n"] += 1
            g["amount"] += o["amount"]
            methods[o["method"]] = methods.get(o["method"], 0) + o["amount"]
        exp = [self._expense_row(e) for e in await self.db.expenses(day) if e["day"] == day]
        income = sum(g["amount"] for g in groups.values())
        expense = sum(e["amount"] for e in exp)
        return ok(day=day, income=income, expense=expense, profit=income - expense,
                  count=sum(g["n"] for g in groups.values()),
                  items=sorted(groups.values(), key=lambda g: -g["amount"]),
                  methods=[{"method": k, "amount": v} for k, v in sorted(methods.items(), key=lambda x: -x[1])],
                  expenses=exp)

    async def add_expense(self, request: web.Request) -> web.Response:
        me = await self._boss(request)
        if not me:
            return fail("Faqat bosh admin uchun.", 403)
        b = await self.web._body(request)
        try:
            amount = int(str(b.get("amount", "")).replace(" ", ""))
        except ValueError:
            amount = 0
        if not 0 < amount <= 10_000_000_000:
            return fail("Summani kiriting.")
        cat = str(b.get("cat") or "")
        if cat not in logic.EXPENSE_CATS:
            return fail("Rasxod turini tanlang.")
        note = " ".join(str(b.get("note") or "").split())[:120]
        today = datetime.now(self.svc.config.tz).date()
        day = str(b.get("day") or today.isoformat())
        try:
            d = datetime.strptime(day, "%Y-%m-%d").date()
        except ValueError:
            return fail("Sana noto'g'ri.")
        if d > today + timedelta(days=1) or d < today - timedelta(days=400):
            return fail("Sana noto'g'ri.")
        eid = await self.db.add_expense(amount, cat, note, d.isoformat(), me.id)
        await self.svc.log(f"💸 <b>Rasxod:</b> {amount:,} so'm · {logic.EXPENSE_CATS[cat]}".replace(",", " ")
                           + (f" · {html.escape(note)}" if note else "") + f" — {await self.svc.who(me.id)}")
        return ok(expense=self._expense_row(await self.db.expense(eid)))

    async def del_expense(self, request: web.Request) -> web.Response:
        if not await self._boss(request):
            return fail("Faqat bosh admin uchun.", 403)
        if not await self.db.del_expense(int(request.match_info["id"])):
            return fail("Rasxod topilmadi.", 404)
        return ok()

    def _data_dir(self) -> Path:
        d = Path(self.svc.config.db_path).resolve().parent
        d.mkdir(parents=True, exist_ok=True)
        return d

    # ------------------------------------------------------------ boshqaruv
    async def overview(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        top = [{"name": r["full_name"] or str(r["user_id"]), "username": r["username"], "n": r["n"]}
               for r in await self.db.top_inviters()]
        me = await self._who(request)
        boss = self.svc.is_boss(me.id)
        st = await self.db.stats()
        if not boss:   # pul va cheklar soni faqat bosh adminga
            for k in ("uzs", "stars", "packs", "review"):
                st[k] = 0
        st["langs"] = await self.db.lang_counts()
        return ok(stats=st, boss=boss, santa=await self.db._scalar("SELECT COUNT(*) FROM santa_groups"), expense=await self.db.expense_total() if boss else 0, openAt=self.svc.open_at.isoformat(), opened=self.svc.opened(),
                  now=datetime.now(timezone.utc).isoformat(), accepting=self.svc.accepting,
                  card=self.web.can_pay(), top=top, bot=self.svc.bot_username,
                  online=self.svc.online_now())

    async def online(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        return ok(**self.svc.online_now())

    async def orders(self, request: web.Request) -> web.Response:
        if not await self._boss(request):
            return fail("Faqat bosh admin uchun.", 403)

        from archa.web import order_title

        def row(o) -> dict:
            return {"id": o["id"], "kind": o["kind"], "pack": o["pack_qty"], "amount": o["amount"],
                    "method": o["method"], "status": o["status"],
                    "title": order_title(o["kind"], o["pack_qty"], o["draft"]), "bundle": o["kind"] == "bundle",
                    "buyer": o["buyer_name"] or str(o["buyer_id"]), "username": o["buyer_username"],
                    "tree": o["tree_title"], "created": o["created_at"], "receipt": bool(o["receipt"]),
                    "revoked": o["reject_reason"] == "revoked"}
        return ok(review=[row(o) for o in await self.db.orders_for_review()],
                  history=[row(o) for o in await self.db.orders_history()])

    async def wishes(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        raw = request.query.get("id", "").strip().lstrip("#")
        rows = await self.db.recent_wishes(wish_id=int(raw)) if raw.isdigit() else await self.db.recent_wishes()
        return ok(items=[{
            "id": w["id"], "kind": w["kind"], "premium": bool(w["premium"]), "text": w["text"],
            "advice": w["advice_text"], "riddle": w["riddle_q"], "hidden": bool(w["hidden"]),
            "author": w["author_full"] or str(w["author_id"]), "authorUser": w["author_username"],
            "anon": not w["author_name"], "tree": w["tree_title"], "created": w["created_at"],
            "audio": bool(w["audio"]), "photo": bool(w["photo"]),
        } for w in rows])

    # ------------------------------------------------------------ Secret Santa
    async def santa(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        from archa import santa as sm
        q = request.query.get("q", "").strip()[:60]
        groups, members = await self.db.santa_admin(q)
        by_g: dict[int, list] = {}
        names = {}
        for m in members:
            by_g.setdefault(m["group_id"], []).append(m)
            names[(m["group_id"], m["user_id"])] = m["name"] or m["full_name"] or str(m["user_id"])
        sack_rows = await self.db.sack_admin()
        refs = await self.db.gift_refs([m["sent"] for m in members if m["sent"]]
                                       + [e["ref"] for e in sack_rows if e["ref"]] + [e["bot_ref"] for e in sack_rows if e["bot_ref"]])

        def gift_of(ref):
            d = refs.get(ref or "")
            if not d:
                return None
            if "gift" in d:
                g = logic.GIFT_BY_ID.get(d["gift"])
                return {"title": f"Sovg'a qutisi: {g[1]}" if g else "Sovg'a qutisi", "text": d["text"], "when": d["when"]}
            return {"title": logic.PREMIUM_TITLES.get(d["kind"], d["kind"]), "text": d["text"], "when": d["when"]}
        mail: dict[tuple[int, int], list] = {}
        for x in await self.db.santa_mail_of([g["id"] for g in groups]):
            mail.setdefault((x["group_id"], x["santa_id"]), []).append(
                {"fromSanta": bool(x["from_santa"]), "text": x["text"], "when": x["created_at"]})
        out = []
        for g in groups:
            ms = by_g.get(g["id"], [])
            out.append({
                "id": g["id"], "code": g["code"], "title": g["title"], "created": g["created_at"],
                "mailN": sum(len(mail.get((g["id"], m["user_id"]), [])) for m in ms),
                "drawn": g["drawn_at"], "revealed": bool(g["revealed"]), "n": g["n"], "sent": g["sent_n"],
                "owner": names.get((g["id"], g["owner_id"]), str(g["owner_id"])),
                "members": [{
                    "id": m["user_id"], "name": names[(g["id"], m["user_id"])], "user": m["username"],
                    "owner": m["user_id"] == g["owner_id"],
                    "target": names.get((g["id"], m["target_id"])) if m["target_id"] else None,
                    "targetId": m["target_id"],
                    "mail": mail.get((g["id"], m["user_id"]), []),
                    "sent": m["sent"], "gift": m["gift_title"], "bot": bool(m["sent"] and m["sent"].startswith("bot:")),
                    "wish": sm.wish_view(m), "found": bool(m["g_found"]), "giftInfo": gift_of(m["sent"]),
                } for m in ms],
            })
        sack = [{
            "id": e["id"], "name": e["name"] or e["full_name"] or str(e["user_id"]), "user": e["username"],
            "gift": sm.gift_title(json.loads(e["gift"])), "raw": json.loads(e["gift"]),
            "amount": e["amount"], "order": e["order_id"], "created": e["created_at"],
            "target": (e["target_name"] or str(e["target_id"])) if e["target_id"] else None, "targetUser": e["target_user"],
            "delivered": e["delivered_at"], "bot": bool(e["bot_ref"]), "botGift": gift_of(e["bot_ref"]),
        } for e in sack_rows]
        tz = self.svc.config.tz
        return ok(stats=await self.db.santa_stats(), groups=out, sack=sack, q=q,
                  drawAt=sm.draw_at(self.svc).astimezone(tz).strftime("%d.%m %H:%M"),
                  lastCall=sm.last_call(self.svc).astimezone(tz).strftime("%d.%m %H:%M"),
                  deadline=sm.deadline(self.svc).astimezone(tz).strftime("%d.%m %H:%M"),
                  worldDone=await self.db.get_setting("santa_world_done") == "1")

    async def santa_draw(self, request: web.Request) -> web.Response:
        """Admin davrada taqdirni o'zi aylantiradi (3+ a'zo, hali tanlanmagan)."""
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        from archa import santa as sm
        body = await request.json()
        g = await self.db.santa_group(str(body.get("code", "")).strip().lower())
        if not g or g["drawn_at"]:
            return fail("Davra topilmadi yoki taqdir allaqachon tanlangan.")
        if not await sm.draw_group(self.svc, g):
            return fail("Kamida 3 kishi kerak.")
        return ok()

    # ------------------------------------------------------------ sozlamalar
    async def settings(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        s = self.svc
        channels = []
        for ch in await s.channels():
            channels.append({"ref": ch.ref, "title": ch.title, "url": ch.url, "admin": await self._bot_admin(ch.ref),
                             "openOnly": s.ch_open_only(ch.ref),
                             **await s.channel_stats(ch.ref)})
        local = s.open_at.astimezone(s.config.tz)
        return ok(
            card=s.card_number, holder=s.card_holder, cardType=s.card_type, cardBrand=s.card_brand(),
            channels=channels, chStopped=s.ch_stopped,
            online={"click": self.web.pay.click_on, "payme": self.web.pay.payme_on,
                    "test": s.config.payme_test, "base": s.config.webapp_url},
            prices=[{"kind": k, "title": logic.PREMIUM_TITLES[k], "stars": s.prices[k].stars, "uzs": s.prices[k].uzs}
                    for k in sorted(logic.PREMIUM_KINDS, key=lambda k: s.prices[k].uzs) + list(logic.theme_premium())
                    + [logic.TABRIK_ITEM, logic.CARD_ITEM]],
            balls=[{"kind": k, "title": logic.PREMIUM_TITLES[k], "uzs": s.prices[k].uzs, "about": logic.PERK_LABELS[k],
                     "perks": [logic.PERK_NAMES[x] for x in logic.PERKS[k]], "anim": logic.ANIMATIONS.get(k, "")}
                    for k in sorted(logic.PREMIUM_KINDS, key=lambda k: s.prices[k].uzs)],   # arzonidan qimmatiga
            free=list(logic.FREE_KINDS),
            packs=[{"id": p.id, "kind": p.kind, "qty": p.qty, "uzs": p.uzs, "title": logic.PREMIUM_TITLES[p.kind],
                    "full": p.qty * s.prices[p.kind].uzs} for p in s.packs],
            themePct=s.theme_bundle_pct(),
            refGoal=s.ref_goal, regionsOn=s.regions_on, contestPrizes=s.contest_prizes, totalOn=s.total_on, letters=await self.db.letters_count(),
            regionPeople=await self.db.region_people(),
            bundles=[{**b, "full": s.bundle_full(b["items"]),
                      "list": [{"kind": k, "qty": q, "title": logic.PREMIUM_TITLES[k]} for k, q in b["items"].items()]}
                     for b in s.get_bundles()],
            openAt=local.strftime("%Y-%m-%dT%H:%M"), opened=s.opened(), accepting=s.accepting, stars=False, support=s.support, newsChannel=s.news_channel, logChannel=s.log_title if s.log_chat else "", newsAuto=s.news_auto, newsHour=s.news_hour,
            lastBackup=await self.db.get_setting("last_backup", ""),
            themes=[{"part": p, "id": x["id"], "title": x["title"], "premium": x["premium"],
                     "uzs": s.prices[f"{p}:{x['id']}"].uzs if x["premium"] else 0,
                     "thumb": f"/themes/{p}-{x['id']}-s.webp"}
                    for p, items in s.custom.items.items() for x in items],
            texts=[{"key": k, "title": TEXT_INFO[k][0], "sub": TEXT_INFO[k][1], "placeholders": TEXT_INFO[k][2],
                    "text": s.text(k), "custom": k in s.texts} for k in DEFAULT_TEXTS],
            music={"on": s.music_on, "file": bool(s.music_tracks), "volume": s.music_volume, "max": MAX_TRACKS,
                   "tracks": [{"file": t["f"], "name": t.get("n") or "Musiqa", "url": "/music?v=" + t["f"]}
                              for t in s.music_tracks]},
            admins=len(s.admin_ids()),
            sale={"pct": s.sale_pct, "first": s.sale_first, "on": s.sale_on(),
                  "until": s.sale_until.astimezone(s.config.tz).strftime("%Y-%m-%dT%H:%M") if s.sale_until else ""},
        )

    async def _bot_admin(self, ref: str) -> bool | None:
        bot = self.svc.bot
        if bot is None:
            return None
        try:
            me = await bot.get_me()
            m = await bot.get_chat_member(ref, me.id)
            return m.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR)
        except TelegramAPIError:
            return False

    async def _can_post(self, channel: str) -> bool | None:
        """Bot kanalda «Xabar joylash» huquqi bilan admin mi (None — tekshirib bo'lmadi / dev)."""
        bot = self.svc.bot
        if bot is None or not channel:
            return None
        try:
            me = await bot.get_me()
            m = await bot.get_chat_member("@" + channel, me.id)
        except TelegramAPIError:
            return False
        if m.status == ChatMemberStatus.CREATOR:
            return True
        return m.status == ChatMemberStatus.ADMINISTRATOR and bool(getattr(m, "can_post_messages", True))

    async def save_settings(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        b = await self.web._body(request)
        s = self.svc
        if "card" in b or "holder" in b:
            digits = re.sub(r"\D", "", str(b.get("card", s.card_number)))
            if digits and not 12 <= len(digits) <= 19:
                return fail("Karta raqami noto'g'ri (16 ta raqam).")
            card = " ".join(digits[i:i + 4] for i in range(0, len(digits), 4))
            holder = " ".join(str(b.get("holder", s.card_holder)).split())[:64]
            await s.set_card(card, holder)
        if "themePct" in b:
            d = b["themePct"] if isinstance(b["themePct"], dict) else {}
            try:
                pct = {k: int(d[k]) for k in ("tree", "bg", "all") if k in d}
            except (TypeError, ValueError):
                return fail("Chegirmani raqam bilan yozing.")
            if any(not 0 <= v <= 90 for v in pct.values()):
                return fail("Chegirma 0–90% oralig'ida bo'lsin.")
            await s.set_theme_pct({**s.theme_pct, **pct})
        if "cardType" in b:
            await s.set_card_type(str(b["cardType"]))
        if "refGoal" in b:
            try:
                goal = int(b["refGoal"])
            except (TypeError, ValueError):
                return fail("Do'stlar sonini raqam bilan yozing.")
            if not 0 <= goal <= 100:
                return fail("Do'stlar soni 0–100 oralig'ida bo'lsin (0 — o'chiq).")
            await s.set_ref_goal(goal)
        if "totalOn" in b:
            await s.set_total_on(bool(b["totalOn"]))
        if "contestPrizes" in b:
            await s.set_contest_prizes(str(b["contestPrizes"] or "").strip()[:200])
        if "regionsOn" in b:
            await s.set_regions_on(bool(b["regionsOn"]))
        if "openAt" in b:
            try:
                when = datetime.fromisoformat(str(b["openAt"]))
            except ValueError:
                return fail("Sana noto'g'ri.")
            if when.tzinfo is None:
                when = when.replace(tzinfo=s.config.tz)
            await s.set_open_at(when)
        if "accepting" in b:
            await s.set_accepting(bool(b["accepting"]))
        if "newsAuto" in b or "newsHour" in b:
            hour = b.get("newsHour")
            if hour is not None and not (isinstance(hour, int) and 0 <= hour <= 23):
                return fail("Soat 0–23 oralig'ida bo'lsin.")
            await s.set_news_auto(bool(b.get("newsAuto", s.news_auto)), hour)
        if "logChannel" in b:
            if err := await s.set_log_channel(str(b["logChannel"] or "")):
                return fail(err)
        if "newsChannel" in b:
            name = str(b["newsChannel"]).strip().rsplit("/", 1)[-1].lstrip("@")
            if name and not re.fullmatch(r"[A-Za-z0-9_]{4,32}", name):
                return fail("Kanal username noto'g'ri (masalan: @archam_tilaklar).")
            await s.set_news_channel(name)
        if "support" in b:
            name = str(b["support"]).strip().rsplit("/", 1)[-1].lstrip("@")
            if name and not re.fullmatch(r"[A-Za-z0-9_]{4,32}", name):
                return fail("Username noto'g'ri (masalan: @alisheranvar).")
            await s.set_support(name)
        if "sale" in b:
            d = b["sale"] if isinstance(b["sale"], dict) else {}
            try:
                pct = int(d.get("pct", 0))
            except (TypeError, ValueError):
                pct = -1
            if not 0 <= pct <= 90:
                return fail("Chegirma 0–90% oralig'ida bo'lsin.")
            until = None
            if d.get("until"):
                try:
                    until = datetime.fromisoformat(str(d["until"]))
                except ValueError:
                    return fail("Chegirma muddati noto'g'ri.")
                if until.tzinfo is None:
                    until = until.replace(tzinfo=s.config.tz)
            await s.set_sale(pct, until, bool(d.get("first", True)))
        if "price" in b:
            p = b["price"] if isinstance(b["price"], dict) else {}
            kind = p.get("kind")
            if kind not in s.prices:
                return fail("O'yinchoq turi topilmadi.")
            try:
                uzs = int(p.get("uzs", s.prices[kind].uzs))
                stars = int(p.get("stars", s.prices[kind].stars))
            except (TypeError, ValueError):
                return fail("Narx raqam bo'lishi kerak.")
            if not (500 <= uzs <= 10_000_000 and 1 <= stars <= 100_000):
                return fail("Narx juda kichik yoki juda katta.")
            await s.set_price(kind, stars, uzs)
        if "text" in b:
            t = b["text"] if isinstance(b["text"], dict) else {}
            key = t.get("key")
            if key not in DEFAULT_TEXTS:
                return fail("Matn topilmadi.")
            value = str(t.get("value", "")).strip()[:1500]
            if key != "share" and value and "<" in value and not re.fullmatch(r"(?s)(?:[^<]|<(/?)(b|i|u|s|code)>)*", value):
                return fail("Faqat <b>, <i>, <u>, <s>, <code> teglari ishlaydi.")
            await s.set_text(key, value)
        if "music" in b:
            m = b["music"] if isinstance(b["music"], dict) else {}
            on = bool(m["on"]) if "on" in m else None
            if on and not s.music_tracks:
                return fail("Avval musiqa faylini yuklang.")
            try:
                vol = int(m["volume"]) if "volume" in m else None
            except (TypeError, ValueError):
                vol = None
            await s.set_music(on=on, volume=vol)
        return ok()

    async def add_channel(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        ref = str((await self.web._body(request)).get("ref", "")).strip()
        ref = re.sub(r"^(https?://)?t\.me/", "@", ref).split("?")[0].rstrip("/")
        if not (re.fullmatch(r"@[A-Za-z0-9_]{4,32}", ref) or re.fullmatch(r"-100\d{5,}", ref)):
            return fail("Kanal @kanal, t.me/kanal yoki -100… ko'rinishida bo'lsin.")
        if ref in self.svc.channel_refs:
            return fail("Bu kanal allaqachon bor.")
        title = ref
        if self.svc.bot is not None:
            try:
                chat = await self.svc.bot.get_chat(ref)
                title = chat.title or ref
            except TelegramAPIError:
                return fail("Kanal topilmadi. Botni kanalga admin qilib qo'shing va qayta urining.")
            if not await self._bot_admin(ref):
                return fail("Bot kanalda admin emas — obunani tekshirib bo'lmaydi. Avval botni admin qiling.")
        await self.svc.channel_added(ref)
        if (await self.web._body(request)).get("openOnly"):
            self.svc.ch_meta.setdefault(ref, {})["open"] = True
            await self.svc._save_ch_meta()
        await self.svc.set_channels(self.svc.channel_refs + (ref,))
        return ok(title=title)

    async def channel_limit(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        b = await self.web._body(request)
        ref = str(b.get("ref", ""))
        if ref not in self.svc.channel_refs:
            return fail("Kanal topilmadi.")
        try:
            limit = int(str(b.get("limit") or 0).replace(" ", ""))
        except ValueError:
            return fail("Limit son bo'lsin.")
        if not 0 <= limit <= 10_000_000:
            return fail("Limit 0 dan 10 000 000 gacha bo'lsin.")
        await self.svc.set_channel_limit(ref, limit)
        st = await self.svc.channel_stats(ref)
        if limit and st["passed"] >= limit:
            ch = next((c for c in await self.svc.channels() if c.ref == ref), None)
            if ch:
                await self.svc.stop_channel(ch, st["passed"], limit)
                return ok(stopped=True)
        return ok()

    async def channel_open(self, request: web.Request) -> web.Response:
        """Kanalni faqat tilaklar ochilgan paytdan (00:00) majburiy qilish yoki darhol majburiy qilish."""
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        b = await self.web._body(request)
        ref = str(b.get("ref", ""))
        if ref not in self.svc.channel_refs:
            return fail("Kanal topilmadi.")
        await self.svc.set_channel_open_only(ref, bool(b.get("on")))
        return ok()

    async def del_channel(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        ref = str((await self.web._body(request)).get("ref", ""))
        await self.svc.set_channels(tuple(c for c in self.svc.channel_refs if c != ref))
        return ok()

    async def add_pack(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        b = await self.web._body(request)
        kind = b.get("kind")
        try:
            qty, uzs = int(b.get("qty")), int(b.get("uzs"))
        except (TypeError, ValueError):
            return fail("Soni va narxini raqam bilan yozing.")
        if kind not in logic.PREMIUM_KINDS:
            return fail("O'yinchoq turini tanlang.")
        if not (2 <= qty <= 50 and 500 <= uzs <= 50_000_000):
            return fail("Soni 2–50 orasida, narx 500 so'mdan katta bo'lsin.")
        packs = tuple(p for p in self.svc.packs if not (p.kind == kind and p.qty == qty))
        packs = tuple(sorted(packs + (Pack(f"{kind}{qty}", kind, qty, uzs),),
                             key=lambda p: (logic.PREMIUM_KINDS.index(p.kind), p.qty)))
        await self.svc.set_packs(packs)
        return ok()

    async def save_bundles(self, request: web.Request) -> web.Response:
        """Aralash to'plamlar ro'yxatini butunlay saqlaydi: [{id, title, items:{tur: soni}, uzs}]."""
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        raw = (await self.web._body(request)).get("bundles")
        if not isinstance(raw, list) or len(raw) > 8:
            return fail("To'plamlar ro'yxati noto'g'ri.")
        clean = self.svc._clean_bundles(raw)
        if len(clean) != len(raw):
            return fail("Har bir to'plamda nom, kamida 1 ta o'yinchoq va 500 so'mdan katta narx bo'lsin.")
        await self.svc.set_bundles(clean)
        return ok()

    async def del_pack(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        pid = str((await self.web._body(request)).get("id", ""))
        await self.svc.set_packs(tuple(p for p in self.svc.packs if p.id != pid))
        return ok()

    # --------------------------------------------------------------- adminlar
    async def admins(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        ids = self.svc.admin_ids()
        users = await self.db.users_by_ids(ids)
        main = self.svc.config.admin_ids
        pu = await self.db.users_by_ids(sorted(self.svc.posters))
        return ok(can_manage=me.id in main, items=[{
            "id": i, "name": users[i]["full_name"] if i in users else "", "username": users[i]["username"] if i in users else None,
            "main": i in main, "me": i == me.id} for i in ids],
            posters=[{"id": i, "name": pu[i]["full_name"] if i in pu else "",
                      "username": pu[i]["username"] if i in pu else None} for i in sorted(self.svc.posters)])

    async def add_admin(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        if me.id not in self.svc.config.admin_ids:
            return fail("Adminlarni faqat asosiy adminlar qo'sha oladi.", 403)
        raw = str((await self.web._body(request)).get("id", "")).strip()
        if not raw.isdigit():
            return fail("Telegram ID raqamini yozing (masalan 123456789).")
        uid = int(raw)
        user = await self.db.get_user(uid)
        if not user:
            return fail("Bu odam hali botga kirmagan. Avval botni ochsin.")
        await self.svc.set_admins(self.svc.extra_admins | {uid})
        return ok(name=user["full_name"] or raw)

    async def del_admin(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        if me.id not in self.svc.config.admin_ids:
            return fail("Adminlarni faqat asosiy adminlar o'chira oladi.", 403)
        uid = int(request.match_info["id"])
        await self.svc.set_admins(frozenset(i for i in self.svc.extra_admins if i != uid))
        return ok()

    # ------------------------------------------------------------------ e'lon
    async def audiences(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        return ok(items=[{"key": k, "label": v, "count": await self.db.segment_count(k),
                          "langs": await self.db.lang_counts(k)} for k, v in _SEGMENTS.items()],
                  langs=[{"code": c, "title": t, "flag": i18n.FLAGS[c]} for c, t in i18n.LANGS.items()],
                  kinds=[{"kind": k, "premium": k in logic.PREMIUM_KINDS,
                          "title": logic.PREMIUM_TITLES.get(k) or {"red": "Qizil", "gold": "Oltin", "blue": "Ko'k"}[k]}
                         for k in logic.APP_KINDS], author=logic.APP_AUTHOR)

    async def post_draft(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        return ok(post=await self.svc.post_draft())

    async def post_delete(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        await self.db.set_setting("post_draft", "")
        return ok()

    async def job(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        return ok(job=self.svc.job)

    async def broadcast(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        if self.svc.job and not self.svc.job["done"]:
            return fail("Oldingi e'lon hali yuborilmoqda.")
        form = await request.post()
        fields = {k: str(v)[:4000] for k, v in form.items() if isinstance(v, str)}
        upload = form.get("file")
        photo: bytes | None = upload.file.read() if isinstance(upload, web.FileField) else None
        photo = photo or None
        if photo and len(photo) > 8 * 1024 * 1024:
            return fail("Rasm 8 MB dan katta.")
        if photo and not (photo.startswith(b"\xff\xd8") or photo.startswith(b"\x89PNG") or photo[8:12] == b"WEBP"):
            return fail("Rasm JPG, PNG yoki WEBP bo'lsin.")
        post = None
        if fields.get("post") == "1":   # PostBot orqali tayyorlangan post — aynan nusxasi ketadi
            post = await self.svc.post_draft()
            if not post:
                return fail("Avval postni botga yuboring (PostBot orqali yoki kanaldan forward).")
            photo = None
        text = _rich(fields.get("text", "")) if not post else ""
        lang = fields.get("lang", "")
        if lang and lang not in i18n.LANGS:
            return fail("Til topilmadi.")
        texts: dict[str, str] = {}   # har tilga alohida matn (bo'sh qolgani — umumiy matn)
        if not lang and fields.get("texts"):
            try:
                raw = json.loads(fields["texts"])
            except ValueError:
                return fail("Matnlar noto'g'ri.")
            texts = {c: _rich(str(v)[:4000]) for c, v in (raw or {}).items() if c in i18n.LANGS and str(v).strip()}
            if texts and not text:   # umumiy matn yo'q — o'zbekchasi (yoki birinchisi) umumiy bo'ladi
                text = texts.get("uz") or next(iter(texts.values()))
        if post:
            texts = {}
        elif not text and not photo:
            return fail("Xabar matnini yozing.")
        if photo and max([len(text)] + [len(v) for v in texts.values()]) > 1024:
            return fail("Rasmli xabar matni 1024 belgidan oshmasin.")
        segment = fields.get("segment", "all")
        if segment not in _SEGMENTS:
            return fail("Auditoriya topilmadi.")
        test = fields.get("test") == "1"
        ids = [me.id] if test else await self.db.segment_ids(segment, lang)
        if not ids:
            return fail("Bu auditoriyada hech kim yo'q.")
        hung = 0
        if fields.get("app_wish") == "1":   # xabardan oldin har bir archaga ilova nomidan tilak
            kind = fields.get("app_kind", "")
            wish = logic.clean_text(fields.get("app_text"), 600)
            if kind not in logic.APP_KINDS:
                return fail("O'yinchoqni tanlang.")
            if len(wish) < 3:
                return fail("Tilak matnini yozing.")
            if segment == "no_tree":
                return fail("Bu auditoriyada archa yo'q — tilak osib bo'lmaydi.")
            if not test:
                rows = await self.db.app_wish_bulk(segment, kind, kind in logic.PREMIUM_KINDS, wish, logic.APP_AUTHOR)
                hung = len(rows)
                asyncio.get_running_loop().create_task(
                    self.svc.log_app_wishes(rows, kind, wish, await self.svc.who(me.id), _SEGMENTS[segment]))
        label = "Sinov" if test else _SEGMENTS[segment] + (f" · {i18n.FLAGS[lang]} {i18n.LANGS[lang]}" if lang else "")
        if test:   # sinovda har tildagi matn adminning o'ziga ketma-ket keladi
            targets = [(me.id, c) for c in i18n.LANGS if c in texts] or [(me.id, lang or await self.svc.lang(me.id))]
        else:
            langs = await self.db.langs_of(ids)
            targets = [(u, lang or langs.get(u, i18n.DEFAULT)) for u in ids]
        if post:
            label += " · post"
        job = self.svc.start_broadcast(targets, text, photo, fields.get("button") == "1", label, test, texts, post)
        return ok(job=job, hung=hung)

    # ---------------------------------------------------------------- eksport
    async def users(self, request: web.Request) -> web.Response:
        """Kanal statistikasidek: kim qachon kirgan, kunlik o'sish, qayerdan kelgan."""
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        from datetime import timedelta
        q = request.query.get("q", "").strip()[:64]
        try:
            offset = max(0, int(request.query.get("offset", 0)))
        except ValueError:
            offset = 0
        try:
            ref = int(request.query.get("ref", 0) or 0)
        except ValueError:
            ref = 0
        inv = request.query.get("sort") == "inv"
        src = logic.ad_source(request.query.get("src")) or ""
        rows = await self.db.users_page(offset, 50, q, ref, inv, src)
        items = [{"id": r["user_id"], "name": r["full_name"] or str(r["user_id"]), "username": r["username"],
                  "joined": r["created_at"], "blocked": bool(r["blocked"]), "tree": r["tree"],
                  "wishes": r["wishes"], "hung": r["hung"], "invited": r["invited"],
                  "joinedN": r["joined_n"], "invTrees": r["inv_trees"], "refId": r["referrer_id"],
                  "paid": r["paid"], "treePaid": r["tree_paid"],
                  "ref": (r["ref_name"] or str(r["referrer_id"])) if r["referrer_id"] else None} for r in rows]
        out = {"items": items, "total": await self.db.users_count(q, ref, inv, src), "offset": offset}
        if src:
            e = await self.db.expense(int(src[2:]))
            out["src"] = {"id": int(src[2:]), "title": (e["note"] or logic.EXPENSE_CATS.get(e["category"], "")) if e else src,
                          "amount": e["amount"] if e else 0, "day": e["day"] if e else ""}
        if ref:
            who = await self.db.get_user(ref)
            out["refName"] = (who["full_name"] if who else None) or str(ref)
        if not offset and not q and not ref and not inv and not src:
            daily = await self.db.users_daily(30)
            today = datetime.now(self.svc.config.tz).date()
            out["daily"] = [{"d": (today - timedelta(days=i)).isoformat(),
                             "n": daily.get((today - timedelta(days=i)).isoformat(), 0)} for i in range(29, -1, -1)]
            out["summary"] = await self.db.users_summary()
            if not self.svc.is_boss(me.id):   # pul — faqat bosh adminga
                out["summary"].update(card_paid=None, card_sales=None)
        if "src" in out and not self.svc.is_boss(me.id):
            out["src"]["amount"] = 0
        return ok(**out)

    # -------------------------------------------------- premium sovg'a (bloggerlar)
    async def grants(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        rows = await self.db.grants()
        left: dict[int, dict] = {}
        used: dict[int, int] = {}
        for r in rows:
            if r["user_id"] not in left:
                left[r["user_id"]] = await self.db.credits(r["user_id"])
                used[r["user_id"]] = await self.db.gifted_used(r["user_id"])
        items = [{"id": r["id"], "userId": r["user_id"], "name": r["full_name"] or str(r["user_id"]),
                  "username": r["username"], "items": json.loads(r["items"]), "note": r["note"],
                  "by": r["by_name"] or str(r["by_id"]), "created": r["created_at"], "revoked": r["revoked"],
                  "left": sum(left[r["user_id"]].values()), "used": used[r["user_id"]]} for r in rows]
        kinds = [{"kind": k, "title": logic.PREMIUM_TITLES[k]} for k in logic.PREMIUM_KINDS]
        return ok(items=items, kinds=kinds)

    async def promos(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        items = [{"code": r["code"], "note": r["note"], "limit": r["limit_n"], "active": bool(r["active"]),
                  "claimed": r["claimed"], "today": r["today"], "created": r["created_at"],
                  "link": self.svc.promo_link(r["code"])} for r in await self.db.promos()]
        return ok(items=items, appName=bool(self.svc.config.app_name))

    @staticmethod
    def _limit(v) -> int | None:
        try:
            n = int(str(v or 0).replace(" ", ""))
        except ValueError:
            return None
        return n if 0 <= n <= 1_000_000 else None

    async def add_promo(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            return fail("Noto'g'ri so'rov.")
        limit_n = self._limit(body.get("limit"))
        if limit_n is None:
            return fail("Limit — 0 dan 1 000 000 gacha son.")
        code = "p" + secrets.token_hex(4)
        await self.db.promo_create(code, limit_n, str(body.get("note", "")).strip()[:120], me.id)
        return ok(code=code, link=self.svc.promo_link(code))

    async def set_promo(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            return fail("Noto'g'ri so'rov.")
        code = str(body.get("code", ""))
        if not await self.db.promo(code):
            return fail("Havola topilmadi.")
        limit_n = None
        if "limit" in body:
            limit_n = self._limit(body.get("limit"))
            if limit_n is None:
                return fail("Limit — 0 dan 1 000 000 gacha son.")
        await self.db.promo_set(code, active=None if "active" not in body else bool(body["active"]), limit_n=limit_n)
        return ok()

    async def add_grant(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            return fail("Noto'g'ri so'rov.")
        who = await self.db.find_user(str(body.get("user", "")))
        if not who:
            return fail("Bunday foydalanuvchi topilmadi. U avval botga /start bosgan bo'lishi kerak.")
        items: dict[str, int] = {}
        for kind, qty in (body.get("items") or {}).items():
            try:
                qty = int(qty)
            except (TypeError, ValueError):
                continue
            if kind in logic.PREMIUM_KINDS and 0 < qty <= 50:
                items[kind] = qty
        if not items:
            return fail("Kamida bitta o'yinchoq tanlang.")
        note = str(body.get("note", "")).strip()[:200]
        await self.db.add_grant(who["user_id"], items, note, me.id)
        sent = False
        if body.get("notify", True):
            lines = "\n".join(f"• <b>{n} ta {logic.PREMIUM_TITLES[k].lower()}</b>" for k, n in items.items())
            name = html.escape((who["full_name"] or "").split(" ")[0] or "Do'stim")
            sent = await self.svc.send(who["user_id"], self.svc.text("grant", name=name, list=lines),
                                       self.svc.app_kb("🎄 Archani ochish"))
        return ok(sent=sent, name=who["full_name"] or str(who["user_id"]), total=sum(items.values()))

    async def revoke_grant(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        g = await self.db.grant(int(request.match_info["id"]))
        if not g:
            return fail("Topilmadi.", 404)
        if g["revoked"]:
            return fail("Bu sovg'a allaqachon qaytarib olingan.")
        taken = 0
        for kind, qty in json.loads(g["items"]).items():
            taken += await self.db.take_credits(g["user_id"], kind, qty)
        await self.db.mark_revoked(g["id"], taken)
        return ok(taken=taken)

    async def wipe(self, request: web.Request) -> web.Response:
        """Tabriklar va daromadni tozalash — faqat asosiy adminlar, oldin zaxira olinadi."""
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        if me.id not in self.svc.config.admin_ids:
            return fail("Buni faqat asosiy adminlar qila oladi.", 403)
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            body = {}
        if str(body.get("confirm", "")).strip().upper() != "TOZALASH":
            return fail("Tasdiqlash uchun TOZALASH deb yozing.")
        try:
            backup = await self.svc.backup([me.id], "(tozalashdan oldin)")
        except Exception:  # noqa: BLE001
            log.exception("Tozalashdan oldin zaxira olinmadi")
            return fail("Zaxira olinmadi — tozalash bekor qilindi.", 500)
        counts = await self.db.wipe_wishes_and_revenue(set(logic.theme_premium()))
        data = self._data_dir()
        removed = 0
        for sub in ("media", "receipts", "share"):
            d = data / sub
            if d.is_dir():
                for f in d.iterdir():
                    if f.is_file():
                        f.unlink(missing_ok=True)
                        removed += 1
        log.warning("Admin %s tabrik va daromadni tozaladi: %s, %d fayl", me.id, counts, removed)
        return ok(**counts, files=removed, backup=backup.name)

    async def news(self, request: web.Request) -> web.Response:
        if not await self._poster(request):
            return fail("Faqat adminlar uchun.", 403)
        sent = await self.svc.news_sent()
        return ok(bot=self.svc.bot_username, botAdmin=await self._can_post(self.svc.news_channel),
                  channel=self.svc.news_channel, auto=self.svc.news_auto, hour=self.svc.news_hour,
                  items=[{"id": p["id"], "title": p["title"], "text": p["text"], "raw": _unrich(p["text"]),
                          "button": p["button"], "edited": p["edited"],
                          "img": f"/static/img/posts/post-{p['id']}.jpg", "sent": sent.get(str(p["id"]))}
                         for p in await self.svc.news_items()])

    async def role(self, request: web.Request) -> web.Response:
        user = await self.web._user(request)
        if user and self.svc.is_admin(user.id):
            return ok(role="admin", boss=self.svc.is_boss(user.id))
        if user and self.svc.is_poster(user.id):
            return ok(role="poster")
        return fail("Faqat adminlar uchun.", 403)

    async def countdown(self, request: web.Request) -> web.Response:
        """E'lon bo'limi: bugungi tayyor eslatma — rasm, matn va holat."""
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        s = self.svc
        days = s.countdown_days()
        st = await s.countdown_status()
        if s.opened() or days < 0:
            return ok(days=days, available=False, **st)
        text, _ = s.countdown_message(days)
        try:
            pic = await asyncio.to_thread(s.countdown_image, days)
            image = "data:image/jpeg;base64," + base64.b64encode(pic).decode()
        except Exception:  # noqa: BLE001
            image = ""
        return ok(days=days, available=True, text=text, image=image,
                  people=await self.db.segment_count("all"), **st)

    async def countdown_send(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        b = await self.web._body(request)
        res = await self.svc.start_countdown(me.id if b.get("test") else None)
        if isinstance(res, str):
            return fail(res)
        return ok(job=res)

    async def news_auto(self, request: web.Request) -> web.Response:
        if not await self._poster(request):
            return fail("Faqat adminlar uchun.", 403)
        b = await self.web._body(request)
        hour = b.get("hour")
        if hour is not None and not (isinstance(hour, int) and 0 <= hour <= 23):
            return fail("Soat 0–23 oralig'ida bo'lsin.")
        await self.svc.set_news_auto(bool(b.get("on", self.svc.news_auto)), hour)
        return ok(auto=self.svc.news_auto, hour=self.svc.news_hour)

    async def add_poster(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me or me.id not in self.svc.config.admin_ids:
            return fail("Post yozuvchini faqat asosiy adminlar qo'sha oladi.", 403)
        raw = str((await self.web._body(request)).get("id", "")).strip()
        if not raw.isdigit():
            return fail("Telegram ID raqamini yozing (masalan 123456789).")
        uid = int(raw)
        user = await self.db.get_user(uid)
        if not user:
            return fail("Bu odam hali botga kirmagan. Avval botni ochsin.")
        if self.svc.is_admin(uid):
            return fail("Bu odam allaqachon admin — hamma bo'lim unga ochiq.")
        await self.svc.set_posters(self.svc.posters | {uid})
        return ok(name=user["full_name"] or raw)

    async def del_poster(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me or me.id not in self.svc.config.admin_ids:
            return fail("Post yozuvchini faqat asosiy adminlar o'chira oladi.", 403)
        uid = int(request.match_info["id"])
        await self.svc.set_posters(frozenset(i for i in self.svc.posters if i != uid))
        return ok()

    async def news_askadmin(self, request: web.Request) -> web.Response:
        me = await self._poster(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        if not await self.svc.ask_news_admin(me.id):
            return fail(f"Bot sizga yozolmadi — avval @{self.svc.bot_username} ga /start bosing.")
        return ok(bot=self.svc.bot_username)

    async def log_askadmin(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        if not await self.svc.ask_news_admin(me.id, log_chan=True):
            return fail(f"Bot sizga yozolmadi — avval @{self.svc.bot_username} ga /start bosing.")
        return ok(bot=self.svc.bot_username)

    async def news_edit(self, request: web.Request) -> web.Response:
        if not await self._poster(request):
            return fail("Faqat adminlar uchun.", 403)
        pid = int(request.match_info["id"])
        if pid not in channel_posts.BY_ID:
            return fail("Bunday post yo'q.")
        b = await request.json()
        if b.get("reset"):
            await self.svc.set_news_text(pid, None, None)
            return ok()
        text, button = str(b.get("text") or "").strip(), str(b.get("button") or "").strip()
        if not text or not button:
            return fail("Matn va tugma bo'sh bo'lmasin.")
        rich = _rich(text)
        if len(html.unescape(re.sub(r"<[^>]+>", "", rich))) > 1024:
            return fail("Matn juda uzun — Telegram rasm ostiga 1024 belgigacha ruxsat beradi.")
        if len(button) > 40:
            return fail("Tugma matni 40 belgigacha bo'lsin.")
        await self.svc.set_news_text(pid, rich, button)
        return ok()

    async def news_send(self, request: web.Request) -> web.Response:
        if not await self._poster(request):
            return fail("Faqat adminlar uchun.", 403)
        res = await self.svc.news_post(int(request.match_info["id"]))
        if res == "ok":
            return ok(sent=(await self.svc.news_sent()).get(request.match_info["id"]))
        return fail({"nochannel": "Avval «Yangiliklar kanali» username'ini kiriting.",
                     "nopost": "Bunday post yo'q.",
                     "forbidden": f"Bot @{self.svc.news_channel} kanalida admin emas — botni kanalga admin qilib, "
                                  "«Xabar joylash» huquqini bering."}.get(res, "Joylanmadi — server jurnaliga qarang."))

    async def backup(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        try:
            path = await self.svc.backup([me.id], "(qo'lda)")
        except Exception:  # noqa: BLE001
            log.exception("Qo'lda zaxira olinmadi")
            return fail("Zaxira olinmadi — server jurnaliga qarang.", 500)
        return ok(name=path.name, size=path.stat().st_size, last=await self.db.get_setting("last_backup", ""))

    async def export(self, request: web.Request) -> web.Response:
        me = await self._who(request)
        if not me:
            return fail("Faqat adminlar uchun.", 403)
        rows = await self.db.users_export()
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["ID", "Ism", "Username", "Qo'shilgan", "Obuna", "Bloklagan", "Kim orqali",
                    "Archa", "Archadagi tilaklar", "Osgan tilaklari", "Taklif qilganlari"])
        for r in rows:
            w.writerow([r["user_id"], r["full_name"], ("@" + r["username"]) if r["username"] else "", r["created_at"][:16],
                        "ha" if r["subscribed"] else "", "ha" if r["blocked"] else "", r["referrer_id"] or "",
                        r["tree"] or "", r["wishes"], r["hung"], r["invited"]])
        if self.svc.bot is None:
            return ok(total=len(rows))
        data = ("﻿" + buf.getvalue()).encode("utf-8")
        try:
            await self.svc.bot.send_document(me.id, BufferedInputFile(data, "archa-foydalanuvchilar.csv"),
                                             caption=f"👥 Foydalanuvchilar: {len(rows)} ta")
        except TelegramAPIError as exc:
            return fail(f"Fayl yuborilmadi: {exc}. Botga /start bosing.")
        return ok(total=len(rows))

    # ----------------------------------------------------------------- musiqa
    async def upload_theme(self, request: web.Request) -> web.Response:
        """Yangi fon yoki archa: rasm serverda qayta ishlanadi (o'lcham, soya, o'yinchoq joylari)."""
        from archa.custom_themes import ThemeError
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        fields: dict[str, str] = {}
        data = b""
        try:
            reader = await request.multipart()
            while (part := await reader.next()) is not None:
                if part.name == "file":
                    data = await part.read(decode=False)
                elif part.name:
                    fields[part.name] = (await part.text())[:100]
        except Exception:  # noqa: BLE001
            return fail("Fayl yuklanmadi — qayta urinib ko'ring.")
        if not data:
            return fail("Rasm tanlang.")
        if len(data) > 15 * 1024 * 1024:
            return fail("Rasm 15 MB dan katta.")
        try:
            uzs = int(re.sub(r"\D", "", fields.get("uzs", "")) or 0)
            item = await self.svc.custom.add(fields.get("part", ""), fields.get("title", ""),
                                             fields.get("premium") == "1", uzs, data)
        except ThemeError as exc:
            return fail(str(exc))
        return ok(item={"id": item["id"], "title": item["title"]})

    async def delete_theme(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            body = {}
        if not await self.svc.custom.remove(str(body.get("part", "")), str(body.get("id", ""))):
            return fail("Bezak topilmadi.")
        return ok()

    async def upload_music(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        if len(self.svc.music_tracks) >= MAX_TRACKS:
            return fail(f"Ko'pi bilan {MAX_TRACKS} ta qo'shiq. Avval bittasini o'chiring.")
        reader = await request.multipart()
        part = await reader.next()
        if not part or part.name != "file":
            return fail("Fayl topilmadi.")
        title = re.sub(r"\.(mp3|m4a|ogg)$", "", unquote(part.filename or ""), flags=re.I).strip()[:60] or "Musiqa"
        data = await part.read(decode=False)
        if len(data) > 12 * 1024 * 1024:
            return fail("Musiqa 12 MB dan katta. Qisqaroq yoki siqilgan mp3 yuklang.")
        ext = _audio_ext(data)
        if not ext:
            return fail("Faqat MP3, M4A yoki OGG fayl yuklang.")
        name = f"music-{int(datetime.now(timezone.utc).timestamp() * 1000)}.{ext}"
        (self._data_dir() / name).write_bytes(data)
        self._make_lite(self._data_dir() / name)
        await self.svc.set_music(tracks=[*self.svc.music_tracks, {"f": name, "n": title}], on=True)
        return ok(url="/music?v=" + name)

    async def delete_music(self, request: web.Request) -> web.Response:
        if not await self._who(request):
            return fail("Faqat adminlar uchun.", 403)
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            body = {}
        file = str((body or {}).get("file", ""))
        keep = []
        for t in self.svc.music_tracks:
            if file and t["f"] != file:
                keep.append(t)
                continue
            path = self._data_dir() / t["f"]
            if path.is_file() and path.name.startswith("music-"):
                path.unlink()
                self._lite_path(path).unlink(missing_ok=True)
        await self.svc.set_music(tracks=keep, on=self.svc.music_on and bool(keep))
        return ok()
