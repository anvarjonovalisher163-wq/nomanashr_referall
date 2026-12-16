"""Secret Santa: do'stlar davrasi va notanishlar qopi.

Davra: kimdir guruh ochadi, do'stlar havola bilan qo'shiladi. Taqdir (tashkilotchi bosganda yoki
tarqatish kuni) har kimga davradan bitta odamni tanlaydi — hech kimga o'zi tushmaydi (bitta halqa).
Santa unga premium o'yinchoq yoki sovg'a qutisi yuboradi: archada «🎅 Secret Santa» nomi bilan turadi.
Santa muddatgacha ulgurmasa, bot o'sha odamga bepul tilak osadi — hech kim sovg'asiz qolmaydi.
1-yanvarda niqob tushadi: kim kimning Santasi bo'lgani ochiladi.

Notanish Santa: sovg'a oldindan to'lanib qopga solinadi. Tarqatish kuni qopdagilar narxi yaqinlari
bilan halqa bo'lib almashadi: har kim bitta sovg'a yuboradi va bitta oladi.
"""
from __future__ import annotations

import asyncio
import html
import json
import logging
import random
import secrets
from datetime import datetime, timedelta, timezone

from aiogram.types import InlineKeyboardMarkup
from aiohttp import web

from archa import logic

log = logging.getLogger(__name__)

SANTA_NAME = "🎅 Secret Santa"
# faqat matn bilan to'liq ishlaydigan premium o'yinchoqlar (muallif bilan muloqot kerak bo'lganlari yo'q)
SANTA_KINDS = ("kristall", "naqsh", "qor", "salyut", "atirgul", "yurak", "yulduz")
MIN_MEMBERS, MAX_MEMBERS, MAX_OWNED = 3, 60, 5
TITLE_MAX, MAIL_MAX, GUESS_TRIES, WISH_NOTE_MAX = 30, 300, 3, 120
FALLBACK_TEXT = ("Santangiz yo'lda biroz adashib qoldi, lekin Archam sizni unutmadi! "
                 "Yangi yilingiz quvonch va iliqlikka to'lsin 🎄")
_rng = random.SystemRandom()


# ------------------------------------------------------------------ taqdir
def derange(ids: list[int]) -> dict[int, int]:
    """Har kimga bitta odam: aralashtiriladi va halqa yopiladi (a→b→c→a) — hech kimga o'zi tushmaydi."""
    order = list(dict.fromkeys(ids))
    if len(order) < 2:
        return {}
    _rng.shuffle(order)
    return {order[i]: order[(i + 1) % len(order)] for i in range(len(order))}


def world_buckets(entries: list[tuple[int, int]]) -> list[list[int]]:
    """Qop: [(sack_id, narx)] -> narxi yaqinlar guruhlari. Yolg'iz qolgan narx eng yaqin guruhga qo'shiladi."""
    by: dict[int, list[int]] = {}
    for sid, amount in entries:
        by.setdefault(amount, []).append(sid)
    buckets = [[a, ids] for a, ids in sorted(by.items())]
    while len(buckets) > 1:
        lone = next((i for i, b in enumerate(buckets) if len(b[1]) < 2), None)
        if lone is None:
            break
        a = buckets[lone][0]
        cand = [j for j in (lone - 1, lone + 1) if 0 <= j < len(buckets)]
        j = min(cand, key=lambda k: abs(buckets[k][0] - a))
        buckets[j][1].extend(buckets[lone][1])
        buckets.pop(lone)
    return [b[1] for b in buckets if len(b[1]) >= 2]


def draw_at(svc) -> datetime:
    """Tarqatish kuni: ochilishdan 6 kun 4 soat oldin (1-yanvar 00:00 bo'lsa — 25-dekabr 20:00)."""
    return svc.open_at - timedelta(days=6, hours=4)


def deadline(svc) -> datetime:
    """Sovg'a qo'yish muddati: ochilishdan 1 soat oldin. Undan keyin bot ulgurmaganlar o'rniga tilak osadi."""
    return svc.open_at - timedelta(hours=1)


def last_call(svc) -> datetime:
    """25-dekabrdan keyin ochilgan davralar: tashkilotchi aylantiradi; aylantirmasa — muddatdan 24 soat oldin
    (30-dekabr 23:00) taqdir o'zi tanlaydi, sovg'a uchun bir kun qoladi."""
    return deadline(svc) - timedelta(hours=24)


def group_auto_at(svc) -> datetime:
    """Davrada taqdir o'zi tanlaydigan payt: 25-dekabr 20:00 gacha — o'sha payt, keyin — so'nggi chaqiriq."""
    return draw_at(svc) if _now() < draw_at(svc) else last_call(svc)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _kb(svc, text: str, code: str = "") -> InlineKeyboardMarkup | None:
    if not svc.config.webapp_url:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[svc.app_button(text, f"s{code}" if code else "o_santa")]])


def gift_title(d: dict) -> str:
    if d.get("type") == "box" or "gift" in d:
        g = logic.GIFT_BY_ID.get(int(d.get("gift", -1)))
        return f"Sovg'a qutisi: {g[1]}" if g else "Sovg'a qutisi"
    return logic.PREMIUM_TITLES.get(d.get("kind"), "Premium o'yinchoq")


def wish_view(m) -> dict | None:
    """A'zo Santasidan nima xohlaydi: {type: toy|box|any, kind, gift, title, note} yoki None."""
    if not m:
        return None
    kind, gift, note = m["w_kind"], m["w_gift"], m["w_note"] or ""
    if kind in SANTA_KINDS:
        return {"type": "toy", "kind": kind, "title": logic.PREMIUM_TITLES.get(kind, ""), "note": note}
    if gift is not None and logic.GIFT_BY_ID.get(gift):
        g = logic.GIFT_BY_ID[gift]
        return {"type": "box", "gift": gift, "tier": g[2], "title": g[1], "note": note}
    return {"type": "any", "title": "", "note": note} if note else None


# ------------------------------------------------------------------ xizmat
async def draw_group(svc, g) -> bool:
    members = await svc.db.santa_members(g["id"])
    if len(members) < MIN_MEMBERS:
        return False
    pairs = derange([m["user_id"] for m in members])
    if not await svc.db.santa_set_targets(g["id"], pairs):
        return False
    title = html.escape(g["title"])
    for i, m in enumerate(members):
        await svc.send(m["user_id"], f"🎲 <b>«{title}»</b> davrasida taqdir tanladi!\n\n"
                       "Kimning Santasi ekaningizni bilish uchun ilovada gulchambar ichidagi qorni arting 🎅\n"
                       "Bu sir — hech kimga aytmang 🤫", _kb(svc, "🎅 Qorni artish", g["code"]))
        if i % 25 == 24:
            await asyncio.sleep(1.1)
    await svc.log(f"🎅 <b>Secret Santa:</b> «{title}» — taqdir tanladi, {len(members)} kishi")
    return True


async def _deliver_sack(svc, entry, target_id: int) -> str:
    """Qopdagi sovg'ani target archasiga qo'yadi. -> ref (wish:ID | box:ID)."""
    d = json.loads(entry["gift"])
    if d.get("type") == "box":
        g = logic.GIFT_BY_ID[int(d["gift"])]
        box_id = await svc.db.add_box(target_id, entry["user_id"], SANTA_NAME, g[0], g[2], d.get("note") or "",
                                      entry["order_id"])
        await svc.send(target_id, "🎁 <b>Secret Santa</b> archangiz tagiga sovg'a qutisi qo'ydi!\n"
                       "Kimdan ekanini va ichida nima borligini 1-yanvar 00:00 da bilasiz ✨",
                       svc.app_kb("🎄 Archamni ko'rish"))
        svc._people = None
        return f"box:{box_id}"
    draft = {"kind": d["kind"], "premium": True, "text": d.get("text") or "", "author_name": SANTA_NAME}
    wish_id = await svc.hang_wish(target_id, entry["user_id"], draft)
    return f"wish:{wish_id}"


async def bot_pair(svc, e) -> None:
    """Qopda juft topilmadi — bot juft bo'ladi: uning sovg'asini tasodifiy archaga yetkazadi va o'ziga xuddi
    shunday sovg'a qo'yadi. Pul qaytarilmaydi, hech kim sovg'asiz qolmaydi."""
    d = json.loads(e["gift"])
    rid = await svc.db.random_tree_owner(e["user_id"])
    if rid:
        await svc.db.sack_set_target(e["id"], rid)
        await svc.db.sack_delivered(e["id"], await _deliver_sack(svc, e, rid))
    if await svc.db.get_tree(e["user_id"]):
        if d.get("type") == "box":
            g = logic.GIFT_BY_ID[int(d["gift"])]
            ref = f"box:{await svc.db.add_box(e['user_id'], 0, SANTA_NAME, g[0], g[2], 'Santa qopidan 🎅')}"
            svc._people = None
        else:
            ref = "wish:%d" % await svc.db.add_wish(e["user_id"], 0, {"kind": d["kind"], "premium": True,
                                                                     "text": FALLBACK_TEXT, "author_name": SANTA_NAME})
        await svc.db.sack_bot(e["id"], ref)
    await svc.send(e["user_id"], "🛷 Santa qopi ochildi! Sovg'angiz notanish do'stning archasiga uchdi 🎁\n"
                   "Sizga ham Secret Santa sovg'asi keldi — 1-yanvar 00:00 da ochasiz ✨", svc.app_kb("🎄 Archamni ko'rish"))


async def world_draw(svc) -> None:
    """Notanish Santa: qopni ochadi — narxi yaqinlar halqa bo'lib almashadi."""
    entries = [e for e in await svc.db.sack_all() if e["target_id"] is None]
    alive = []
    for e in entries:   # archasi yo'qlarga sovg'a qo'yib bo'lmaydi — ular almashuvdan chiqadi
        (alive if await svc.db.get_tree(e["user_id"]) else []).append(e)
    by_id = {e["id"]: e for e in alive}
    paired: set[int] = set()
    n = 0
    for bucket in world_buckets([(e["id"], e["amount"]) for e in alive]):
        for sid, tid in derange(bucket).items():
            await svc.db.sack_set_target(sid, by_id[tid]["user_id"])
            paired.add(sid)
    for sid in paired:
        e = await svc.db._one("SELECT * FROM santa_sack WHERE id = ?", sid)
        try:
            ref = await _deliver_sack(svc, e, e["target_id"])
            await svc.db.sack_delivered(sid, ref)
            tree = await svc.db.get_tree(e["target_id"])
            who = html.escape(tree["title"]) if tree else "Notanish do'st"
            await svc.send(e["user_id"], f"🛷 Santa qopi ochildi! Sovg'angiz <b>{who}</b> archasiga uchdi 🎁\n"
                           "Sizga ham boshqa Santaning sovg'asi keldi — 1-yanvarda ochasiz ✨",
                           svc.app_kb("🎄 Archamni ko'rish"))
        except Exception:  # noqa: BLE001
            log.exception("Qop sovg'asi yetkazilmadi: %s", sid)
        n += 1
        if n % 20 == 19:
            await asyncio.sleep(1.1)
    left = [e for e in entries if e["id"] not in paired]
    for e in left:
        try:
            await bot_pair(svc, e)
        except Exception:  # noqa: BLE001
            log.exception("Qop: bot juftligi bo'lmadi: %s", e["id"])
    await svc.log(f"🛷 <b>Notanish Santa:</b> qop ochildi — {len(paired)} ta sovg'a tarqatildi"
                  + (f", {len(left)} tasiga bot juft bo'ldi" if left else ""))


async def fallback(svc) -> None:
    """Muddat tugadi: sovg'a qo'ymagan Santa o'rniga bot o'sha odamga bepul tilak osadi."""
    for i, m in enumerate(await svc.db.santa_late()):
        if not await svc.db.santa_mark_sent(m["group_id"], m["user_id"], "bot", "Bot tilagi", only_empty=True):
            continue
        if await svc.db.get_tree(m["target_id"]):
            wish_id = await svc.db.add_wish(m["target_id"], 0, {"kind": "gold", "premium": False,
                                                              "text": FALLBACK_TEXT, "author_name": SANTA_NAME})
            await svc.db.santa_mark_sent(m["group_id"], m["user_id"], f"bot:{wish_id}", "Bot tilagi")
            await svc.send(m["target_id"], "🎅 Archangizga <b>Secret Santa</b> tilagi osildi! U 1-yanvar 00:00 da ochiladi ✨",
                           svc.app_kb("🎄 Archamni ko'rish"))
        await svc.send(m["user_id"], f"⏰ «{html.escape(m['group_title'])}» davrasida sovg'a qo'yishga ulgurmadingiz — "
                       "bot o'rningizga bepul tilak osib qo'ydi, do'stingiz sovg'asiz qolmadi 🎄", None)
        if i % 25 == 24:
            await asyncio.sleep(1.1)


async def reveal(svc) -> None:
    """1-yanvar: niqob tushadi — har kimga Santasi kim bo'lgani."""
    for g in await svc.db.santa_unrevealed():
        await svc.db.santa_set_revealed(g["id"])
        members = {m["user_id"]: m for m in await svc.db.santa_members(g["id"])}
        title = html.escape(g["title"])
        for i, m in enumerate(members.values()):
            santa = next((x for x in members.values() if x["target_id"] == m["user_id"]), None)
            if not santa:
                continue
            found = " Siz uni topgan edingiz — <b>«Sherlok»</b> 🕵️ nishoni sizniki!" if m["g_found"] else ""
            who = html.escape(santa["name"] or "do'stingiz")
            await svc.send(m["user_id"], f"🎅 <b>Niqob tushdi!</b>\n«{title}» davrasida sizning Santangiz — "
                           f"<b>{who}</b> edi!{found}",
                           _kb(svc, "🎅 Kim kimning Santasi edi?", g["code"]))
            if i % 25 == 24:
                await asyncio.sleep(1.1)


async def tick(svc) -> None:
    """opener_loop har 15 soniyada chaqiradi: tarqatish, muddat, ochilish."""
    now = _now()
    # davralar bir marta 25-dekabr 20:00 da, keyin ochilganlari bir marta 30-dekabr 23:00 da o'zi tanlanadi —
    # oradagi kunlarda 3-odam qo'shilishi bilan darhol tanlanib, do'stlar yig'ilolmay qolmasin
    for key, at in (("santa_groups_auto", draw_at(svc)), ("santa_groups_last", last_call(svc))):
        if at <= now < deadline(svc) and await svc.db.get_setting(key) != "1":
            await svc.db.set_setting(key, "1")
            for g in await svc.db.santa_undrawn():
                await draw_group(svc, g)
    if now >= draw_at(svc) and now < deadline(svc):
        if await svc.db.get_setting("santa_world_done") != "1":
            await svc.db.set_setting("santa_world_done", "1")
            await world_draw(svc)
    if now >= deadline(svc) and await svc.db.get_setting("santa_fallback_done") != "1":
        await svc.db.set_setting("santa_fallback_done", "1")
        await fallback(svc)
    if svc.opened():
        await reveal(svc)


async def after_paid(svc, order, ref: str) -> None:
    """To'langan (yoki tekin) Santa sovg'asi qo'yildi — a'zo «sovg'a qo'ydi» deb belgilanadi."""
    d = json.loads(order["draft"] or "{}")
    if d.get("santa"):
        await svc.db.santa_mark_sent(int(d["santa"]), order["buyer_id"], ref, gift_title(d))


async def sack_paid(svc, order) -> None:
    d = json.loads(order["draft"] or "{}")
    gift = {k: d[k] for k in ("type", "kind", "text", "gift", "note") if k in d}
    if await svc.db.sack_add(order["buyer_id"], d.get("name") or "", order["id"], gift, order["amount"]):
        if await svc.db.get_setting("santa_world_done") == "1":   # chek qop ochilgandan keyin tasdiqlandi
            await bot_pair(svc, await svc.db.sack_entry(order["buyer_id"]))
            return
        await svc.send(order["buyer_id"], "✅ To'lov tasdiqlandi! Sovg'angiz <b>Santa qopida</b> 🛷\n"
                       f"{_fmt_day(draw_at(svc), svc)} kechasi qop ochiladi: sovg'angiz notanish odamga uchadi, "
                       "sizga esa boshqa Santaning sovg'asi keladi 🎁", _kb(svc, "🎅 Secret Santa"))
    else:
        await svc.log(f"⚠️ Santa qopi: {await svc.who(order['buyer_id'])} ikkinchi marta to'ladi — #{order['id']} qaytaring")


async def before_revoke(svc, order) -> None:
    """To'lov qaytarildi: Santa sovg'asi belgisi va qop yozuvi olib tashlanadi."""
    refs = []
    if order["wish_id"]:
        refs.append(f"wish:{order['wish_id']}")
    if box := await svc.db.box_by_order(order["id"]):
        refs.append(f"box:{box['id']}")
    if refs:
        await svc.db.santa_unsend(refs)
    if order["kind"] == "santa":
        await svc.db.sack_remove_order(order["id"])


def _fmt_day(when: datetime, svc) -> str:
    local = when.astimezone(svc.config.tz)
    months = ("yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentyabr", "oktyabr",
              "noyabr", "dekabr")
    return f"{local.day}-{months[local.month - 1]}"


# ------------------------------------------------------------------ API
class SantaApi:
    def __init__(self, api) -> None:
        self.w = api
        self.db = api.db
        self.svc = api.svc

    def routes(self, app: web.Application) -> None:
        r = app.router
        r.add_get("/api/santa", self.hub)
        r.add_post("/api/santa/group", self.create)
        r.add_get("/api/santa/g/{code}", self.group)
        r.add_post("/api/santa/join", self.join)
        r.add_post("/api/santa/leave", self.leave)
        r.add_post("/api/santa/draw", self.draw)
        r.add_post("/api/santa/gift", self.gift)
        r.add_post("/api/santa/mail", self.mail)
        r.add_post("/api/santa/guess", self.guess)
        r.add_post("/api/santa/world", self.world)
        r.add_post("/api/santa/wish", self.wish)

    # yordamchilar
    async def _auth(self, request):
        from archa.web import fail
        user = await self.w._user(request)
        if not user:
            return None, fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        return user, None

    @staticmethod
    def _name(user) -> str:
        return (user.first_name or user.full_name or "Do'st")[:40]

    async def _toys(self, user_id: int) -> list[dict]:
        pct = await self.svc.sale_for(user_id)
        return [{"kind": k, "title": logic.PREMIUM_TITLES[k],
                 "uzs": self.svc.discounted(self.svc.prices[k].uzs, pct)} for k in SANTA_KINDS if k in self.svc.prices]

    def _times(self) -> dict:
        return {"drawAt": draw_at(self.svc).isoformat(), "deadline": deadline(self.svc).isoformat(),
                "drawDay": _fmt_day(draw_at(self.svc), self.svc), "opened": self.svc.opened(),
                "groupDrawDay": _fmt_day(group_auto_at(self.svc), self.svc) + ("" if _now() < draw_at(self.svc) else " 23:00"),
                "late": _now() >= draw_at(self.svc)}

    async def _code_group(self, code):
        code = str(code or "")
        return await self.db.santa_group(code) if len(code) == 10 else None

    # ekranlar
    async def hub(self, request: web.Request) -> web.Response:
        from archa.web import ok
        user, err = await self._auth(request)
        if err:
            return err
        groups = []
        for g in await self.db.santa_groups_of(user.id):
            item = {"code": g["code"], "title": g["title"], "n": g["n"], "drawn": bool(g["drawn_at"]),
                    "sent": bool(g["sent"])}
            if g["target_id"]:
                item["target"] = (await self.db.santa_member(g["id"], g["target_id"]) or {"name": ""})["name"]
            groups.append(item)
        entry = await self.db.sack_entry(user.id)
        world = {"count": await self.db.sack_count(), "done": await self.db.get_setting("santa_world_done") == "1"}
        if entry:
            d = json.loads(entry["gift"])
            world["mine"] = {"title": gift_title(d), "type": d.get("type"), "kind": d.get("kind"), "gift": d.get("gift")}
            if entry["target_id"]:
                tree = await self.db.get_tree(entry["target_id"])
                world["sentTo"] = {"id": entry["target_id"], "title": tree["title"] if tree else ""}
        got = await self.db.sack_received(user.id)
        if entry and entry["bot_ref"] and not got:
            world["got"] = True
            if self.svc.opened():
                world["gotFrom"] = "Secret Santa"
        if got:
            world["got"] = True
            if self.svc.opened():
                world["gotFrom"] = got["name"] or "Notanish Santa"
        return ok(groups=groups, world=world, toys=await self._toys(user.id), min=MIN_MEMBERS,
                  hasTree=bool(await self.db.get_tree(user.id)), **self._times())

    async def _view(self, g, user_id: int) -> dict:
        members = await self.db.santa_members(g["id"])
        by = {m["user_id"]: m for m in members}
        me = by.get(user_id)
        drawn, opened = bool(g["drawn_at"]), self.svc.opened()
        out = {"code": g["code"], "title": g["title"], "link": self.svc.gift_link("s" + g["code"]),
               "isOwner": g["owner_id"] == user_id, "drawn": drawn, "joined": bool(me), "min": MIN_MEMBERS,
               "members": [{"id": m["user_id"], "name": m["name"], "me": m["user_id"] == user_id,
                            **({"sent": bool(m["sent"])} if drawn else {})} for m in members],
               **self._times()}
        if not me:
            return out
        out["myWish"] = wish_view(me)
        if me["target_id"]:
            t = by.get(me["target_id"])
            tree = await self.db.get_tree(me["target_id"])
            want = tree["want"] if tree and tree["want"] in SANTA_KINDS else None
            out["target"] = {"id": me["target_id"], "name": t["name"] if t else "", "hasTree": bool(tree),
                             "want": want, "wantTitle": logic.PREMIUM_TITLES.get(want, "") if want else "",
                             "wish": wish_view(t)}
            out["sent"] = {"title": me["gift_title"], "bot": (me["sent"] or "").startswith("bot")} if me["sent"] else None
            out["mailOut"] = [{"mine": bool(x["from_santa"]), "text": x["text"], "at": x["created_at"]}
                              for x in await self.db.santa_thread(g["id"], user_id)]
        santa = next((m for m in members if m["target_id"] == user_id), None)
        if santa:
            out["me"] = {"tries": me["g_tries"], "left": max(0, GUESS_TRIES - me["g_tries"]) if not me["g_found"] else 0,
                         "wrong": [int(x) for x in me["g_wrong"].split(",") if x], "found": bool(me["g_found"]),
                         "got": bool(santa["sent"])}
            out["mailIn"] = [{"mine": not x["from_santa"], "text": x["text"], "at": x["created_at"]}
                             for x in await self.db.santa_thread(g["id"], santa["user_id"])]
            if opened:
                out["me"]["santa"] = {"id": santa["user_id"], "name": santa["name"], "gift": santa["gift_title"]}
        if opened and drawn:
            out["pairs"] = [{"santa": m["name"], "target": by[m["target_id"]]["name"] if m["target_id"] in by else ""}
                            for m in members if m["target_id"]]
        return out

    async def group(self, request: web.Request) -> web.Response:
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        g = await self._code_group(request.match_info["code"])
        if not g:
            return fail("group", "Davra topilmadi — havolani tekshiring.", status=404)
        return ok(group=await self._view(g, user.id), toys=await self._toys(user.id))

    async def create(self, request: web.Request) -> web.Response:
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        if self.svc.opened() or _now() >= deadline(self.svc):
            return fail("closed", "Bu yilgi Secret Santa yakunlandi.")
        if not await self.db.get_tree(user.id):
            return fail("tree", "Avval archangizni yarating — sovg'alar unga tushadi.")
        title = logic.clean_text((await self.w._body(request)).get("title"), TITLE_MAX)
        if len(title) < 2:
            return fail("title", "Davraga nom bering: masalan, «Ofis» yoki «Sinfdoshlar».")
        if logic.has_bad_words(title):
            return fail("bad", "Nomda nojo'ya so'z bor.")
        if await self.db.santa_owned(user.id) >= MAX_OWNED and not self.svc.is_admin(user.id):
            return fail("many", f"Ko'pi bilan {MAX_OWNED} ta davra ochish mumkin.")
        code = secrets.token_hex(5)
        await self.db.santa_create(code, title, user.id, self._name(user))
        await self.svc.log(f"🎅 <b>Santa davrasi:</b> {await self.svc.who(user.id)} — «{html.escape(title)}»")
        return ok(code=code)

    async def join(self, request: web.Request) -> web.Response:
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        g = await self._code_group((await self.w._body(request)).get("code"))
        if not g:
            return fail("group", "Davra topilmadi.", status=404)
        if g["drawn_at"]:
            return fail("drawn", "Bu davrada taqdir allaqachon tanlagan — yangi odam qo'shilmaydi.")
        if not await self.db.get_tree(user.id):
            return fail("tree", "Avval archangizni yarating — Santangizning sovg'asi unga tushadi.")
        if len(await self.db.santa_members(g["id"])) >= MAX_MEMBERS:
            return fail("full", f"Davra to'lgan ({MAX_MEMBERS} kishi).")
        if await self.db.santa_join(g["id"], user.id, self._name(user)):
            n = len(await self.db.santa_members(g["id"]))
            await self.svc.send(g["owner_id"], f"🎅 <b>{html.escape(self._name(user))}</b> «{html.escape(g['title'])}» "
                                f"davrasiga qo'shildi — endi {n} kishi", _kb(self.svc, "🎅 Davrani ochish", g["code"]))
            await self.svc.log(f"🎅 <b>Santa davrasiga qo'shildi:</b> {await self.svc.who(user.id)} → «{html.escape(g['title'])}» "
                               f"({await self.svc.who(g['owner_id'])} davrasi) — endi {n} kishi")
        return ok(group=await self._view(g, user.id))

    async def leave(self, request: web.Request) -> web.Response:
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        g = await self._code_group((await self.w._body(request)).get("code"))
        if not g:
            return fail("group", "Davra topilmadi.", status=404)
        if g["drawn_at"]:
            return fail("drawn", "Taqdir tanlagandan keyin davradan chiqib bo'lmaydi.")
        if g["owner_id"] == user.id:
            await self.db.santa_delete(g["id"])
            await self.svc.log(f"🎅 <b>Santa davrasi o'chirildi:</b> {await self.svc.who(user.id)} — «{html.escape(g['title'])}»")
        else:
            await self.db.santa_leave(g["id"], user.id)
            await self.svc.log(f"🎅 <b>Santa davrasidan chiqdi:</b> {await self.svc.who(user.id)} ← «{html.escape(g['title'])}»")
        return ok()

    async def draw(self, request: web.Request) -> web.Response:
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        g = await self._code_group((await self.w._body(request)).get("code"))
        if not g or g["owner_id"] != user.id:
            return fail("group", "Taqdirni faqat davra tashkilotchisi aylantiradi.", status=403)
        if g["drawn_at"]:
            return ok(group=await self._view(g, user.id))
        if _now() >= deadline(self.svc):
            return fail("closed", "Bu yilgi Secret Santa yakunlandi.")
        if len(await self.db.santa_members(g["id"])) < MIN_MEMBERS:
            return fail("few", f"Kamida {MIN_MEMBERS} kishi kerak — do'stlaringizni davraga chaqiring.")
        await draw_group(self.svc, g)
        return ok(group=await self._view(await self.db.santa_group(g["code"]), user.id))

    async def gift(self, request: web.Request) -> web.Response:
        """Santa sovg'asi: premium o'yinchoq yoki sovg'a quti — targetning archasiga anonim."""
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        body = await self.w._body(request)
        g = await self._code_group(body.get("code"))
        me = await self.db.santa_member(g["id"], user.id) if g else None
        if not me or not me["target_id"]:
            return fail("group", "Taqdir hali tanlamagan.")
        if me["sent"]:
            return fail("sent", "Sovg'angiz allaqachon qo'yilgan 🎁")
        if _now() >= deadline(self.svc):
            return fail("closed", "Sovg'a qo'yish muddati tugadi.")
        if not self.svc.accepting:
            return fail("paused", "Vaqtincha to'xtatilgan. Birozdan keyin urinib ko'ring.")
        target = me["target_id"]
        tree = await self.db.get_tree(target)
        if not tree:
            return fail("tree", "Do'stingiz archasini o'chirib qo'ygan — u qayta yaratgach sovg'a qo'ya olasiz.")
        if self.w._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        if body.get("type") == "box":
            gft = logic.box_gift(body.get("gift"))
            if not gft:
                return fail("gift", "Bu sovg'a hozircha yo'q — boshqasini tanlang.")
            note = logic.clean_text(body.get("note"), logic.BOX_NOTE_MAX)
            if logic.has_bad_words(note):
                return fail("bad", "Matnda nojo'ya so'z bor.")
            draft = {"gift": gft[0], "note": note, "name": SANTA_NAME, "santa": g["id"]}
            if self.svc.is_admin(user.id):   # admin uchun tekin (sinov)
                box_id = await self.db.add_box(target, user.id, SANTA_NAME, gft[0], gft[2], note)
                self.svc._people = None
                await self.db.santa_mark_sent(g["id"], user.id, f"box:{box_id}", gift_title(draft))
                return ok(done=True, group=await self._view(g, user.id))
            price = logic.BOX_TIERS[gft[2]][0]
            await self.db.track(user.id, "checkout", "box", self.w._day())
            return await self.w._checkout(user.id, target, "box", price, f"Secret Santa: {gft[1]}", draft)
        kind = str(body.get("kind") or "")
        if kind not in SANTA_KINDS:
            return fail("kind", "O'yinchoqni tanlang.")
        text = logic.clean_text(body.get("text"), logic.text_limit(kind))
        if len(text) < 3:
            return fail("text", "Tilakni yozing.")
        if logic.has_bad_words(text):
            return fail("bad", "Matnda nojo'ya so'z bor. Iltimos, tilakni samimiy yozing 🙂")
        draft = {"kind": kind, "premium": True, "text": text, "author_name": SANTA_NAME, "santa": g["id"]}
        if self.svc.is_admin(user.id) or body.get("pay") == "credit":
            if not self.svc.is_admin(user.id) and not await self.db.use_credit(user.id, kind):
                return fail("credit", "Paketingizda bu turdagi o'yinchoq qolmagan.")
            wish_id = await self.svc.hang_wish(target, user.id, draft)
            await self.db.santa_mark_sent(g["id"], user.id, f"wish:{wish_id}", gift_title(draft))
            return ok(done=True, group=await self._view(g, user.id), credits=await self.db.credits(user.id))
        return await self.w._premium(user, target, tree["title"], kind, draft)

    async def wish(self, request: web.Request) -> web.Response:
        """Santamdan nima xohlayman: o'yinchoq turi yoki sovg'a qutisi va qisqa izoh. Santa ko'radi."""
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        body = await self.w._body(request)
        g = await self._code_group(body.get("code"))
        me = await self.db.santa_member(g["id"], user.id) if g else None
        if not me:
            return fail("group", "Avval davraga qo'shiling.")
        if self.svc.opened():
            return fail("closed", "Niqob tushdi — sovg'alar allaqachon archada 🎄")
        kind, gift = None, None
        if body.get("type") == "toy":
            kind = str(body.get("kind") or "")
            if kind not in SANTA_KINDS:
                return fail("kind", "O'yinchoqni tanlang.")
        elif body.get("type") == "box":
            gft = logic.box_gift(body.get("gift"))
            if not gft:
                return fail("gift", "Bu sovg'a hozircha yo'q — boshqasini tanlang.")
            gift = gft[0]
        note = logic.clean_text(body.get("note"), WISH_NOTE_MAX)
        if logic.has_bad_words(note):
            return fail("bad", "Matnda nojo'ya so'z bor.")
        if self.w._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        old = wish_view(me)
        await self.db.santa_set_wish(g["id"], user.id, kind, gift, note)
        new = wish_view(await self.db.santa_member(g["id"], user.id))
        santa = await self.db.santa_santa_of(g["id"], user.id) if g["drawn_at"] else None
        if new and new != old and santa and not santa["sent"]:   # Santa hali sovg'a qo'ymagan — xabar beramiz
            what = new["title"] + (f" — «{html.escape(new['note'])}»" if new["note"] else "") if new["title"] \
                else f"«{html.escape(new['note'])}»"
            await self.svc.send(santa["user_id"], f"⭐ <b>{html.escape(me['name'])}</b> Santasidan nima xohlashini "
                                f"belgiladi («{html.escape(g['title'])}»):\n\n{what}",
                                _kb(self.svc, "🎁 Sovg'a tanlash", g["code"]))
        return ok(group=await self._view(g, user.id))

    async def mail(self, request: web.Request) -> web.Response:
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        body = await self.w._body(request)
        g = await self._code_group(body.get("code"))
        if not g or not g["drawn_at"]:
            return fail("group", "Davra topilmadi.")
        if self.svc.opened():
            return fail("closed", "Niqob tushdi — endi to'g'ridan-to'g'ri yozishingiz mumkin 🙂")
        text = logic.clean_text(body.get("text"), MAIL_MAX)
        if len(text) < 1:
            return fail("text", "Xatni yozing.")
        if logic.has_bad_words(text):
            return fail("bad", "Matnda nojo'ya so'z bor.")
        if self.w._limited(user.id):
            return fail("rate", "Juda tez yozyapsiz. Birozdan keyin.", status=429)
        title = html.escape(g["title"])
        if body.get("to") == "target":
            me = await self.db.santa_member(g["id"], user.id)
            if not me or not me["target_id"]:
                return fail("group", "Taqdir hali tanlamagan.")
            await self.db.santa_add_mail(g["id"], user.id, me["target_id"], True, text)
            await self.svc.send(me["target_id"], f"🎅 <b>Santangizdan xat</b> («{title}»):\n\n"
                                f"<blockquote>{html.escape(text)}</blockquote>",
                                _kb(self.svc, "✉️ Javob yozish", g["code"]))
        else:
            santa = await self.db.santa_santa_of(g["id"], user.id)
            if not santa:
                return fail("group", "Santangiz topilmadi.")
            await self.db.santa_add_mail(g["id"], santa["user_id"], user.id, False, text)
            me = await self.db.santa_member(g["id"], user.id)
            await self.svc.send(santa["user_id"], f"✉️ <b>{html.escape(me['name'] if me else '')}</b> Santasiga yozdi "
                                f"(«{title}»):\n\n<blockquote>{html.escape(text)}</blockquote>",
                                _kb(self.svc, "🎅 Javob yozish", g["code"]))
        return ok(group=await self._view(g, user.id))

    async def guess(self, request: web.Request) -> web.Response:
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        body = await self.w._body(request)
        g = await self._code_group(body.get("code"))
        me = await self.db.santa_member(g["id"], user.id) if g else None
        santa = await self.db.santa_santa_of(g["id"], user.id) if g else None
        if not me or not santa:
            return fail("group", "Taqdir hali tanlamagan.")
        if me["g_found"] or me["g_tries"] >= GUESS_TRIES or self.svc.opened():
            return fail("done", "Urinishlar tugadi — 1-yanvarni kuting 🎅")
        try:
            who = int(body.get("who"))
        except (TypeError, ValueError):
            return fail("who", "Kimni tanlang.")
        if who == user.id or not await self.db.santa_member(g["id"], who) or str(who) in me["g_wrong"].split(","):
            return fail("who", "Boshqa odamni tanlang.")
        right = who == santa["user_id"]
        await self.db.santa_guess(g["id"], user.id, None if right else str(who))
        return ok(right=right, group=await self._view(g, user.id))

    async def world(self, request: web.Request) -> web.Response:
        """Notanish Santa: sovg'a qopga solinadi (oldindan to'lov), tarqatish kuni notanishga uchadi."""
        from archa.web import fail, ok
        user, err = await self._auth(request)
        if err:
            return err
        if await self.db.get_setting("santa_world_done") == "1" or _now() >= draw_at(self.svc):
            return fail("closed", "Santa qopi bu yil yopildi.")
        if not await self.db.get_tree(user.id):
            return fail("tree", "Avval archangizni yarating — sizga keladigan sovg'a unga tushadi.")
        if await self.db.sack_entry(user.id):
            return fail("joined", "Sovg'angiz allaqachon qopda 🛷")
        if not self.svc.accepting:
            return fail("paused", "Vaqtincha to'xtatilgan. Birozdan keyin urinib ko'ring.")
        if self.w._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        body = await self.w._body(request)
        name = self._name(user)
        if body.get("type") == "box":
            gft = logic.box_gift(body.get("gift"))
            if not gft:
                return fail("gift", "Bu sovg'a hozircha yo'q — boshqasini tanlang.")
            note = logic.clean_text(body.get("note"), logic.BOX_NOTE_MAX)
            if logic.has_bad_words(note):
                return fail("bad", "Matnda nojo'ya so'z bor.")
            gift = {"type": "box", "gift": gft[0], "note": note}
            amount, title = logic.BOX_TIERS[gft[2]][0], f"Santa qopi: {gft[1]}"
        else:
            kind = str(body.get("kind") or "")
            if kind not in SANTA_KINDS:
                return fail("kind", "O'yinchoqni tanlang.")
            text = logic.clean_text(body.get("text"), logic.text_limit(kind))
            if len(text) < 3:
                return fail("text", "Tilakni yozing — notanish do'stingiz uni 1-yanvarda o'qiydi.")
            if logic.has_bad_words(text):
                return fail("bad", "Matnda nojo'ya so'z bor.")
            gift = {"type": "toy", "kind": kind, "text": text}
            amount = self.svc.discounted(self.svc.prices[kind].uzs, await self.svc.sale_for(user.id))
            title = f"Santa qopi: {logic.PREMIUM_TITLES[kind]}"
        if self.svc.is_admin(user.id):   # admin uchun tekin (sinov)
            await self.db.sack_add(user.id, name, None, gift, amount)
            return ok(done=True)
        await self.db.track(user.id, "checkout", "santa", self.w._day())
        return await self.w._checkout(user.id, user.id, "santa", amount, title, {**gift, "name": name})
