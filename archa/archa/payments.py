"""Click (SHOP API) va Payme (Merchant API): avtomatik to'lov, admin tasdig'isiz.

Kassa kabinetida ko'rsatiladigan manzillar:
  Click  Prepare:  https://<domen>/pay/click/prepare
         Complete: https://<domen>/pay/click/complete
  Payme  Endpoint: https://<domen>/pay/payme
Buyurtma raqami Click'da `merchant_trans_id`, Payme'da `account.order_id` sifatida keladi.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import time
from typing import TYPE_CHECKING
from urllib.parse import urlencode

from aiohttp import web

if TYPE_CHECKING:
    from archa.service import Service

log = logging.getLogger(__name__)
PAYME_TIMEOUT = 43_200_000   # 12 soat (ms): shu vaqtda bajarilmagan tranzaksiya bekor bo'ladi


def _ms() -> int:
    return int(time.time() * 1000)


class Payments:
    def __init__(self, svc: Service) -> None:
        self.svc = svc
        self.db = svc.db
        self.cfg = svc.config

    # ---------------------------------------------------------------- holat
    @property
    def click_on(self) -> bool:
        c = self.cfg
        return bool(c.click_service_id and c.click_merchant_id and c.click_secret)

    @property
    def payme_on(self) -> bool:
        return bool(self.cfg.payme_merchant_id and self.cfg.payme_key)

    def methods(self) -> list[str]:
        return [m for m, on in (("click", self.click_on), ("payme", self.payme_on)) if on]

    def _return_url(self) -> str:
        bot = self.svc.bot_username
        app = self.cfg.app_name
        return f"https://t.me/{bot}/{app}" if app else f"https://t.me/{bot}"

    def links(self, order_id: int, amount_uzs: int) -> dict[str, str]:
        """Ilovadagi «Click / Payme orqali to'lash» tugmalari uchun havolalar."""
        out = {}
        if self.click_on:
            out["click"] = "https://my.click.uz/services/pay?" + urlencode({
                "service_id": self.cfg.click_service_id, "merchant_id": self.cfg.click_merchant_id,
                "amount": amount_uzs, "transaction_param": order_id, "return_url": self._return_url(),
            })
        if self.payme_on:
            raw = (f"m={self.cfg.payme_merchant_id};ac.order_id={order_id};a={amount_uzs * 100};"
                   f"c={self._return_url()};l=uz")
            host = "https://checkout.test.paycom.uz/" if self.cfg.payme_test else "https://checkout.paycom.uz/"
            out["payme"] = host + base64.b64encode(raw.encode()).decode()
        return out

    def routes(self, app: web.Application) -> None:
        app.router.add_post("/pay/click/prepare", self.click_prepare)
        app.router.add_post("/pay/click/complete", self.click_complete)
        app.router.add_post("/pay/payme", self.payme)

    async def _paid(self, order_id: int, method: str, charge_id: str) -> bool:
        """Buyurtmani to'langan deb belgilaydi va bajaradi (faqat bir marta)."""
        from archa.db import now_iso
        if not await self.db.claim_order(order_id, ("pending", "review"), status="paid", method=method,
                                         charge_id=charge_id, paid_at=now_iso()):
            return False
        try:
            await self.svc.fulfil(order_id)
        except Exception:  # noqa: BLE001
            log.exception("To'langan buyurtma #%s bajarilmadi", order_id)
        return True

    async def _order(self, raw) -> object | None:
        try:
            return await self.db.order(int(str(raw).strip()))
        except (TypeError, ValueError):
            return None

    # ------------------------------------------------------------------ Click
    async def _click_form(self, request: web.Request) -> dict[str, str]:
        try:
            data = await request.post()
        except Exception:  # noqa: BLE001
            return {}
        return {k: str(v) for k, v in data.items()}

    def _click_sign(self, f: dict[str, str], with_prepare: bool) -> bool:
        parts = [f.get("click_trans_id", ""), f.get("service_id", ""), self.cfg.click_secret,
                 f.get("merchant_trans_id", "")]
        if with_prepare:
            parts.append(f.get("merchant_prepare_id", ""))
        parts += [f.get("amount", ""), f.get("action", ""), f.get("sign_time", "")]
        expected = hashlib.md5("".join(parts).encode()).hexdigest()
        return hmac.compare_digest(expected, f.get("sign_string", "").lower())

    @staticmethod
    def _click_reply(f: dict[str, str], error: int, note: str, **extra) -> web.Response:
        return web.json_response({"click_trans_id": f.get("click_trans_id"),
                                  "merchant_trans_id": f.get("merchant_trans_id"),
                                  "error": error, "error_note": note, **extra})

    async def _click_check(self, f: dict[str, str], action: str, with_prepare: bool):
        """Umumiy tekshiruv: (buyurtma, None) yoki (None, xato javobi)."""
        if not self.click_on:
            return None, self._click_reply(f, -8, "Click o'chirilgan")
        if not self._click_sign(f, with_prepare):
            return None, self._click_reply(f, -1, "SIGN CHECK FAILED!")
        if f.get("action") != action:
            return None, self._click_reply(f, -3, "Action not found")
        if f.get("service_id") != self.cfg.click_service_id:
            return None, self._click_reply(f, -8, "Error in request from click")
        order = await self._order(f.get("merchant_trans_id"))
        if not order:
            return None, self._click_reply(f, -5, "User does not exist")
        if order["status"] == "paid":
            return None, self._click_reply(f, -4, "Already paid")
        if order["status"] in ("cancelled", "rejected"):
            return None, self._click_reply(f, -9, "Transaction cancelled")
        try:
            amount = float(f.get("amount", ""))
        except ValueError:
            amount = -1
        if abs(amount - order["amount"]) > 0.01:
            return None, self._click_reply(f, -2, "Incorrect parameter amount")
        return order, None

    async def click_prepare(self, request: web.Request) -> web.Response:
        f = await self._click_form(request)
        order, err = await self._click_check(f, "0", False)
        if err:
            return err
        return self._click_reply(f, 0, "Success", merchant_prepare_id=order["id"])

    async def click_complete(self, request: web.Request) -> web.Response:
        f = await self._click_form(request)
        order, err = await self._click_check(f, "1", True)
        if err:
            return err
        if f.get("merchant_prepare_id") != str(order["id"]):
            return self._click_reply(f, -6, "Transaction does not exist")
        if f.get("error", "0") not in ("0", ""):   # Click tomonda to'lov o'tmadi
            return self._click_reply(f, -9, "Transaction cancelled")
        if not await self._paid(order["id"], "click", f"click:{f.get('click_trans_id', '')}"):
            return self._click_reply(f, -4, "Already paid")
        return self._click_reply(f, 0, "Success", merchant_confirm_id=order["id"])

    # ------------------------------------------------------------------ Payme
    @staticmethod
    def _rpc_ok(rid, result: dict) -> web.Response:
        return web.json_response({"jsonrpc": "2.0", "id": rid, "result": result})

    @staticmethod
    def _rpc_err(rid, code: int, uz: str, ru: str = "", en: str = "", data: str | None = None) -> web.Response:
        err = {"code": code, "message": {"uz": uz, "ru": ru or uz, "en": en or uz}}
        if data:
            err["data"] = data
        return web.json_response({"jsonrpc": "2.0", "id": rid, "error": err})

    def _payme_auth(self, request: web.Request) -> bool:
        header = request.headers.get("Authorization", "")
        if not header.startswith("Basic "):
            return False
        try:
            login, _, key = base64.b64decode(header[6:]).decode().partition(":")
        except Exception:  # noqa: BLE001
            return False
        return login == "Paycom" and hmac.compare_digest(key, self.cfg.payme_key)

    async def payme(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            return self._rpc_err(None, -32700, "JSON xato", "Ошибка парсинга JSON", "Parse error")
        rid = body.get("id") if isinstance(body, dict) else None
        if not self.payme_on or not self._payme_auth(request):
            return self._rpc_err(rid, -32504, "Ruxsat yo'q", "Недостаточно привилегий", "Insufficient privileges")
        method = body.get("method")
        params = body.get("params") or {}
        handler = {
            "CheckPerformTransaction": self._check_perform, "CreateTransaction": self._create,
            "PerformTransaction": self._perform, "CancelTransaction": self._cancel,
            "CheckTransaction": self._check, "GetStatement": self._statement,
        }.get(method)
        if not handler or not isinstance(params, dict):
            return self._rpc_err(rid, -32601, "Metod topilmadi", "Метод не найден", "Method not found")
        try:
            return await handler(rid, params)
        except (KeyError, TypeError, ValueError):
            return self._rpc_err(rid, -32600, "So'rov xato", "Неверный запрос", "Invalid request")

    async def _payme_order(self, rid, params: dict):
        order = await self._order((params.get("account") or {}).get("order_id"))
        if not order or order["status"] not in ("pending", "review"):
            return None, self._rpc_err(rid, -31050, "Buyurtma topilmadi yoki to'langan", "Заказ не найден",
                                       "Order not found", data="order_id")
        if int(params.get("amount", -1)) != order["amount"] * 100:
            return None, self._rpc_err(rid, -31001, "Summa noto'g'ri", "Неверная сумма", "Incorrect amount")
        return order, None

    async def _check_perform(self, rid, params: dict) -> web.Response:
        order, err = await self._payme_order(rid, params)
        if err:
            return err
        if await self.db.payme_active(order["id"]):
            return self._rpc_err(rid, -31051, "Buyurtma to'lanmoqda", "Заказ ожидает оплаты", "Order is busy",
                                 data="order_id")
        return self._rpc_ok(rid, {"allow": True})

    async def _create(self, rid, params: dict) -> web.Response:
        tx_id = str(params["id"])
        tx = await self.db.payme_tx(tx_id)
        if tx:
            if tx["state"] != 1:
                return self._rpc_err(rid, -31008, "Amalni bajarib bo'lmaydi", "Невозможно выполнить операцию",
                                     "Unable to perform operation")
            if _ms() - tx["create_time"] > PAYME_TIMEOUT:
                await self.db.payme_set(tx_id, state=-1, reason=4, cancel_time=_ms())
                return self._rpc_err(rid, -31008, "Muddati o'tgan", "Время ожидания истекло", "Timed out")
            return self._rpc_ok(rid, {"create_time": tx["create_time"], "transaction": tx_id, "state": 1})
        order, err = await self._payme_order(rid, params)
        if err:
            return err
        if await self.db.payme_active(order["id"]):
            return self._rpc_err(rid, -31051, "Buyurtma to'lanmoqda", "Заказ ожидает оплаты", "Order is busy",
                                 data="order_id")
        if _ms() - int(params["time"]) > PAYME_TIMEOUT:
            return self._rpc_err(rid, -31008, "Muddati o'tgan", "Время ожидания истекло", "Timed out")
        now = _ms()
        await self.db.payme_add(tx_id, order["id"], int(params["amount"]), int(params["time"]), now)
        return self._rpc_ok(rid, {"create_time": now, "transaction": tx_id, "state": 1})

    async def _perform(self, rid, params: dict) -> web.Response:
        tx_id = str(params["id"])
        tx = await self.db.payme_tx(tx_id)
        if not tx:
            return self._rpc_err(rid, -31003, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found")
        if tx["state"] == 2:
            return self._rpc_ok(rid, {"transaction": tx_id, "perform_time": tx["perform_time"], "state": 2})
        if tx["state"] != 1:
            return self._rpc_err(rid, -31008, "Amalni bajarib bo'lmaydi", "Невозможно выполнить операцию",
                                 "Unable to perform operation")
        if _ms() - tx["create_time"] > PAYME_TIMEOUT:
            await self.db.payme_set(tx_id, state=-1, reason=4, cancel_time=_ms())
            return self._rpc_err(rid, -31008, "Muddati o'tgan", "Время ожидания истекло", "Timed out")
        order = await self.db.order(tx["order_id"])
        if not order or order["status"] not in ("pending", "review"):
            await self.db.payme_set(tx_id, state=-1, reason=3, cancel_time=_ms())
            return self._rpc_err(rid, -31008, "Buyurtma bekor qilingan", "Заказ отменён", "Order cancelled")
        now = _ms()
        await self.db.payme_set(tx_id, state=2, perform_time=now)
        await self._paid(tx["order_id"], "payme", f"payme:{tx_id}")
        return self._rpc_ok(rid, {"transaction": tx_id, "perform_time": now, "state": 2})

    async def _cancel(self, rid, params: dict) -> web.Response:
        tx_id = str(params["id"])
        tx = await self.db.payme_tx(tx_id)
        if not tx:
            return self._rpc_err(rid, -31003, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found")
        if tx["state"] == 1:
            now = _ms()
            await self.db.payme_set(tx_id, state=-1, reason=int(params.get("reason") or 0), cancel_time=now)
            return self._rpc_ok(rid, {"transaction": tx_id, "cancel_time": now, "state": -1})
        if tx["state"] == 2:
            # Raqamli mahsulot darhol berilgan (o'yinchoq osilgan / bezak qo'yilgan) — qaytarib bo'lmaydi
            return self._rpc_err(rid, -31007, "Buyurtma bajarilgan, bekor qilib bo'lmaydi",
                                 "Заказ выполнен, отмена невозможна", "Order completed, cannot cancel")
        return self._rpc_ok(rid, {"transaction": tx_id, "cancel_time": tx["cancel_time"], "state": tx["state"]})

    async def _check(self, rid, params: dict) -> web.Response:
        tx = await self.db.payme_tx(str(params["id"]))
        if not tx:
            return self._rpc_err(rid, -31003, "Tranzaksiya topilmadi", "Транзакция не найдена", "Transaction not found")
        return self._rpc_ok(rid, {"create_time": tx["create_time"], "perform_time": tx["perform_time"],
                                  "cancel_time": tx["cancel_time"], "transaction": tx["id"], "state": tx["state"],
                                  "reason": tx["reason"]})

    async def _statement(self, rid, params: dict) -> web.Response:
        rows = await self.db.payme_range(int(params["from"]), int(params["to"]))
        return self._rpc_ok(rid, {"transactions": [{
            "id": r["id"], "time": r["pay_time"], "amount": r["amount"], "account": {"order_id": str(r["order_id"])},
            "create_time": r["create_time"], "perform_time": r["perform_time"], "cancel_time": r["cancel_time"],
            "transaction": r["id"], "state": r["state"], "reason": r["reason"],
        } for r in rows]})
