"""Mini App: statik sahifa va JSON API (/api/*). Har so'rovda Telegram initData imzosi tekshiriladi."""
from __future__ import annotations

import html
import logging
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice, WebAppInfo
from aiohttp import web

from archa import logic
from archa.auth import WebAppUser, validate_init_data
from archa.service import Service

log = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"
WISHES_PER_HOUR = 30


def ok(**data) -> web.Response:
    return web.json_response({"ok": True, **data})


def fail(code: str, message: str, status: int = 400, **data) -> web.Response:
    return web.json_response({"ok": False, "code": code, "message": message, **data}, status=status)


def order_title(kind: str, pack_qty: int = 0) -> str:
    title = logic.PREMIUM_TITLES.get(kind, kind)
    return f"Paket: {pack_qty} × {title.lower()}" if pack_qty else title


class Api:
    def __init__(self, svc: Service) -> None:
        self.svc = svc
        self.db = svc.db
        self.config = svc.config
        self._rate: dict[int, deque[float]] = defaultdict(deque)

    def app(self) -> web.Application:
        app = web.Application(middlewares=[self._headers], client_max_size=7 * 1024 * 1024)
        app.router.add_get("/", self.index)
        app.router.add_static("/static/", STATIC, show_index=False)
        app.router.add_get("/api/state", self.state)
        app.router.add_post("/api/check-sub", self.check_sub)
        app.router.add_post("/api/tree", self.create_tree)
        app.router.add_post("/api/wish", self.create_wish)
        app.router.add_post("/api/pack", self.buy_pack)
        app.router.add_post("/api/wish/{id:\\d+}/riddle", self.riddle)
        app.router.add_post("/api/wish/{id:\\d+}/hide", self.hide)
        app.router.add_get("/api/order/{id:\\d+}", self.order_status)
        app.router.add_post("/api/order/{id:\\d+}/receipt", self.receipt)
        app.router.add_post("/api/order/{id:\\d+}/cancel", self.cancel_order)
        app.router.add_get("/api/admin", self.admin_state)
        app.router.add_get("/api/admin/receipt/{id:\\d+}", self.admin_receipt)
        app.router.add_post("/api/admin/order/{id:\\d+}", self.admin_decide)
        app.router.add_post("/api/admin/wish/{id:\\d+}/hide", self.admin_hide)
        app.router.add_post("/api/admin/settings", self.admin_settings)
        app.router.add_get("/healthz", self.health)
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

    async def health(self, _: web.Request) -> web.Response:
        return web.Response(text="ok")

    async def index(self, _: web.Request) -> web.Response:
        return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})

    # ------------------------------------------------------------------ auth
    async def _user(self, request: web.Request, referrer: int | None = None) -> WebAppUser | None:
        header = request.headers.get("Authorization", "")
        if self.config.dev and header.startswith("dev "):
            uid, _, name = header[4:].partition(":")
            if uid.isdigit():
                dev_user = WebAppUser(int(uid), name or f"User {uid}", "", None, "")
                await self.db.upsert_user(dev_user.id, dev_user.full_name, None, referrer)
                return dev_user
        init_data = header[4:] if header.startswith("tma ") else ""
        user = validate_init_data(init_data, self.config.bot_token)
        if user:
            await self.db.upsert_user(user.id, user.full_name, user.username, referrer)
        return user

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
        prices = self.config.prices
        return {
            "free": list(logic.FREE_KINDS),
            "premium": [
                {"kind": k, "title": logic.PREMIUM_TITLES[k], "stars": prices[k].stars, "uzs": prices[k].uzs}
                for k in logic.PREMIUM_KINDS
            ],
            "advice": [{"kind": k, "label": v} for k, v in logic.ADVICE_KINDS.items()],
            "card": bool(self.svc.card_number),
            "packs": [
                {"id": p.id, "kind": p.kind, "title": logic.PREMIUM_TITLES[p.kind], "qty": p.qty, "uzs": p.uzs,
                 "full": p.qty * prices[p.kind].uzs}
                for p in self.config.packs
            ] if self.svc.card_number else [],
            "stars": not self.config.shared,
        }

    async def _tree_view(self, owner_id: int, viewer_id: int) -> dict | None:
        tree = await self.db.get_tree(owner_id)
        if not tree:
            return None
        is_owner = owner_id == viewer_id
        opened = self.svc.opened()
        items = []
        for w in await self.db.wishes(owner_id):
            if w["hidden"]:
                continue
            visible = is_owner and (opened or bool(w["unlocked_at"]))
            item = {
                "id": w["id"], "kind": w["kind"], "premium": bool(w["premium"]),
                "riddle": bool(w["riddle_q"]) and not w["unlocked_at"], "mine": w["author_id"] == viewer_id,
                "open": visible,
            }
            if is_owner and w["riddle_q"] and not visible:
                item["riddleQ"] = w["riddle_q"]
                item["triesLeft"] = max(0, logic.RIDDLE_TRIES - w["riddle_tries"])
            if visible:
                item.update(
                    text=w["text"], author=w["author_name"],
                    advice={"kind": w["advice_kind"], "label": logic.ADVICE_KINDS.get(w["advice_kind"] or "", ""),
                            "text": w["advice_text"]} if w["advice_text"] else None,
                )
            items.append(item)
        return {
            "owner": owner_id, "title": tree["title"], "isMine": is_owner, "count": len(items),
            "link": self.svc.tree_link(owner_id), "ornaments": items,
        }

    async def state(self, request: web.Request) -> web.Response:
        target = request.query.get("t", "")
        target_id = int(target) if target.isdigit() else None
        # Kimning archasi orqali kelgan bo'lsa — o'sha taklif qilgan (faqat yangi foydalanuvchiga yoziladi)
        referrer = target_id if target_id and await self.db.get_tree(target_id) else None
        user = await self._user(request, referrer)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        my_tree = await self._tree_view(user.id, user.id)
        view = await self._tree_view(target_id, user.id) if target_id and target_id != user.id else None
        free_used = bool(view) and await self.db.free_wish_exists(target_id, user.id)
        return ok(
            me={"id": user.id, "name": user.first_name or user.full_name, "admin": self.svc.is_admin(user.id),
                "credits": await self.db.credits(user.id)},
            now=datetime.now(timezone.utc).isoformat(), openAt=self.config.open_at.isoformat(),
            opened=self.svc.opened(), myTree=my_tree, view=view, freeUsed=free_used,
            catalog=self._catalog(), bot=self.svc.bot_username,
        )

    async def check_sub(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        missing = await self.svc.missing_channels(user.id, fresh=True)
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
        await self.db.create_tree(user.id, title)
        return ok(tree=await self._tree_view(user.id, user.id))

    # ------------------------------------------------------------------ wish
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
        if err := await self._sub_error(user.id):
            return err

        kind = str(body.get("kind", ""))
        premium = kind in logic.PREMIUM_KINDS
        if kind not in logic.FREE_KINDS and not premium:
            return fail("kind", "Sharni tanlang.")
        text = logic.clean_text(body.get("text"), logic.MAX_TEXT)
        if len(text) < 3:
            return fail("text", "Tilakni yozing.")
        advice_kind = str(body.get("adviceKind") or "")
        advice_text = logic.clean_text(body.get("adviceText"), logic.MAX_ADVICE)
        if advice_text and advice_kind not in logic.ADVICE_KINDS:
            return fail("advice", "Tavsiya turini tanlang.")
        riddle_q = logic.clean_text(body.get("riddleQ"), logic.MAX_RIDDLE)
        riddle_a = logic.normalize_answer(logic.clean_text(body.get("riddleA"), logic.MAX_ANSWER))
        if bool(riddle_q) != bool(riddle_a):
            return fail("riddle", "Topishmoq uchun savol va javobni yozing.")
        if any(logic.has_bad_words(x) for x in (text, advice_text, riddle_q)):
            return fail("bad", "Matnda nojo'ya so'z bor. Iltimos, tilakni samimiy yozing 🙂")
        if not premium and await self.db.free_wish_exists(owner_id, user.id):
            return fail("free_used", "Bu archaga bepul sharingizni osgansiz. Yana tilak uchun premium shar tanlang.")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p tilak. Birozdan keyin urinib ko'ring.", status=429)

        draft = {
            "author_name": (user.first_name or user.full_name)[:40] if body.get("showName", True) else None,
            "kind": kind, "premium": premium, "text": text,
            "advice_kind": advice_kind if advice_text else None, "advice_text": advice_text or None,
            "riddle_q": riddle_q or None, "riddle_a": riddle_a or None,
        }
        if not premium:
            wish_id = await self.svc.hang_wish(owner_id, user.id, draft)
            return ok(wish=wish_id)
        if body.get("pay") == "credit":   # paketdan: to'lovsiz, darhol osiladi
            if not await self.db.use_credit(user.id, kind):
                return fail("credit", "Paketingizda bu turdagi shar qolmagan.")
            wish_id = await self.svc.hang_wish(owner_id, user.id, draft)
            return ok(wish=wish_id, credits=await self.db.credits(user.id))
        return await self._premium(user, owner_id, tree["title"], kind, draft, str(body.get("pay", "stars")))

    async def _premium(self, user: WebAppUser, owner_id: int, title: str, kind: str, draft: dict,
                       method: str) -> web.Response:
        price = self.config.prices[kind]
        name = logic.PREMIUM_TITLES[kind]
        if method == "card" or self.config.shared:
            if not self.svc.card_number:
                return fail("card", "Karta orqali to'lov hozircha yo'q.")
            order_id = await self.db.create_order(user.id, owner_id, kind, "card", price.uzs, draft)
            return ok(order=order_id, method="card", card={
                "number": self.svc.card_number, "holder": self.svc.card_holder,
                "amount": price.uzs, "title": name,
            })

        order_id = await self.db.create_order(user.id, owner_id, kind, "stars", price.stars, draft)
        if self.svc.bot is None:
            return ok(order=order_id, method="stars", invoice="")
        try:
            link = await self.svc.bot.create_invoice_link(
                title=name,
                description=f"«{title}» archasiga {name.lower()} va tilagingiz",
                payload=f"o:{order_id}",
                currency="XTR",
                prices=[LabeledPrice(label=name, amount=price.stars)],
            )
        except TelegramAPIError as exc:
            log.warning("Invoice yaratilmadi: %s", exc)
            await self.db.set_order(order_id, status="cancelled")
            return fail("invoice", "To'lovni ochib bo'lmadi. Keyinroq urinib ko'ring.", status=502)
        return ok(order=order_id, method="stars", invoice=link)

    async def buy_pack(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        pack_id = str((await self._body(request)).get("pack"))
        pack = next((p for p in self.config.packs if p.id == pack_id), None)
        if not pack or not self.svc.card_number:
            return fail("pack", "Paket topilmadi.")
        if self.svc.opened():
            return fail("closed", "Archalar ochildi — yangi tilaklar qabul qilinmaydi.")
        if self._limited(user.id):
            return fail("rate", "Juda ko'p urinish. Birozdan keyin qayta urinib ko'ring.", status=429)
        title = order_title(pack.kind, pack.qty)
        order_id = await self.db.create_order(user.id, user.id, pack.kind, "card", pack.uzs, {}, pack_qty=pack.qty)
        return ok(order=order_id, method="card", card={
            "number": self.svc.card_number, "holder": self.svc.card_holder, "amount": pack.uzs, "title": title,
        })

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
        return ok(status="review")

    async def _notify_admins(self, order, user: WebAppUser, photo: bytes) -> None:
        who = html.escape(user.full_name) + (f" (@{user.username})" if user.username else "")
        caption = (f"💳 <b>Buyurtma #{order['id']}</b> — {order_title(order['kind'], order['pack_qty'])}\n"
                   f"{who} · <code>{user.id}</code>\nSumma: <b>{logic.format_uzs(order['amount'])}</b>")
        kb = None
        if self.config.webapp_url:
            kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                text="🧾 Ko'rib chiqish", web_app=WebAppInfo(url=self.config.webapp_url + "/?admin=1"))]])
        for admin in self.config.admin_ids:
            await self.svc.send_photo(admin, photo, caption, kb)

    async def cancel_order(self, request: web.Request) -> web.Response:
        user = await self._user(request)
        if not user:
            return fail("auth", "Ilovani Telegram ichidan oching.", status=401)
        order = await self.db.order(int(request.match_info["id"]))
        if not order or order["buyer_id"] != user.id:
            return fail("order", "Buyurtma topilmadi.", status=404)
        await self.db.claim_order(order["id"], ("pending",), status="cancelled")
        return ok()

    # ----------------------------------------------------------------- admin
    async def _admin(self, request: web.Request) -> WebAppUser | None:
        user = await self._user(request)
        return user if user and self.svc.is_admin(user.id) else None

    async def admin_state(self, request: web.Request) -> web.Response:
        if not await self._admin(request):
            return fail("forbidden", "Faqat adminlar uchun.", status=403)
        orders = [{
            "id": o["id"], "kind": o["kind"], "title": order_title(o["kind"], o["pack_qty"]), "pack": o["pack_qty"],
            "amount": o["amount"], "buyer": o["buyer_name"] or str(o["buyer_id"]), "buyerId": o["buyer_id"],
            "username": o["buyer_username"], "tree": o["tree_title"], "created": o["created_at"],
        } for o in await self.db.orders_for_review()]
        top = [{"name": r["full_name"] or str(r["user_id"]), "username": r["username"], "n": r["n"]}
               for r in await self.db.top_inviters()]
        return ok(stats=await self.db.stats(), orders=orders, top=top, settings=self.svc.settings())

    async def admin_receipt(self, request: web.Request) -> web.StreamResponse:
        if not await self._admin(request):
            return fail("forbidden", "Faqat adminlar uchun.", status=403)
        order = await self.db.order(int(request.match_info["id"]))
        path = Path(order["receipt"]) if order and order["receipt"] else None
        if not path or not path.is_file() or path.parent != self._receipts_dir():
            return fail("file", "Chek topilmadi.", status=404)
        return web.FileResponse(path, headers={"Cache-Control": "no-store"})

    async def admin_decide(self, request: web.Request) -> web.Response:
        if not await self._admin(request):
            return fail("forbidden", "Faqat adminlar uchun.", status=403)
        order_id = int(request.match_info["id"])
        decision = (await self._body(request)).get("decision")
        done = await (self.svc.approve_order(order_id) if decision == "ok" else self.svc.reject_order(order_id))
        if not done:
            return fail("state", "Bu buyurtma allaqachon ko'rib chiqilgan.", status=409)
        return ok()

    async def admin_settings(self, request: web.Request) -> web.Response:
        if not await self._admin(request):
            return fail("forbidden", "Faqat adminlar uchun.", status=403)
        body = await self._body(request)
        card = "".join(ch for ch in str(body.get("card", "")) if ch.isdigit() or ch == " ").strip()
        card = " ".join(card.split())
        digits = card.replace(" ", "")
        if digits and not 12 <= len(digits) <= 19:
            return fail("card", "Karta raqami noto'g'ri (16 ta raqam).")
        if digits and len(digits) == 16:
            card = " ".join(digits[i:i + 4] for i in range(0, 16, 4))
        holder = " ".join(str(body.get("holder", "")).split())[:64]
        channels = str(body.get("channels", ""))[:300]
        for ref in (c.strip() for c in channels.replace("\n", ",").split(",")):
            if ref and not (ref.startswith("@") and len(ref) > 2 or ref.lstrip("-").isdigit()):
                return fail("channels", f"Kanal noto'g'ri: {ref} (@kanal yoki -100... ko'rinishida)")
        await self.svc.save_settings(card, holder, channels)
        return ok(settings=self.svc.settings())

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
    await web.TCPSite(runner, svc.config.host, svc.config.port).start()
    log.info("Mini App serveri: http://%s:%s", svc.config.host, svc.config.port)
    return runner
