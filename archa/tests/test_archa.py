import asyncio
import json
import os

os.environ.setdefault("ARCHA_DEV", "1")

import aiohttp  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from archa import logic  # noqa: E402
from archa.config import load_config  # noqa: E402
from archa.db import Database  # noqa: E402
from archa.service import Service  # noqa: E402
from archa.web import Api  # noqa: E402


def test_bad_words_and_answers():
    assert logic.has_bad_words("salom " + logic.BAD_ROOTS[0])
    assert not logic.has_bad_words("Yangi yilingiz bilan, baxt tilayman!")
    assert logic.answer_matches("Maktabda", "maktabda")
    assert logic.answer_matches("  toshkent ", logic.normalize_answer("Toshkent"))
    assert logic.answer_matches("samarkand", logic.normalize_answer("samarqand"))
    assert not logic.answer_matches("buxoro", logic.normalize_answer("samarqand"))
    assert logic.clean_text("  a\n\n\nb  ", 10).startswith("a")


def test_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        async with TestClient(TestServer(Api(svc).app())) as c:
            await flow(c)
        await db.close()

    asyncio.run(run())


def H(uid):
    return {"Authorization": f"dev {uid}:User{uid}"}


async def flow(client):
    r = await client.get("/api/state")
    assert r.status == 401

    r = await (await client.post("/api/tree", json={"title": "Ali"}, headers=H(1))).json()
    assert r["ok"] and r["tree"]["title"] == "Ali"

    body = {"owner": 1, "kind": "red", "text": "Baxtli bo'l!", "riddleQ": "Qayerda?", "riddleA": "Maktab"}
    r = await (await client.post("/api/wish", json=body, headers=H(2))).json()
    assert r["ok"], r
    wid = r["wish"]

    r = await (await client.post("/api/wish", json=body, headers=H(2))).json()
    assert r["code"] == "free_used"
    r = await (await client.post("/api/wish", json={**body, "owner": 2}, headers=H(2))).json()
    assert r["code"] in ("self", "owner")

    # do'st matnni ko'rmaydi, egasi ham ochilmaguncha ko'rmaydi
    st = await (await client.get("/api/state?t=1", headers=H(2))).json()
    assert st["view"]["count"] == 1 and "text" not in st["view"]["ornaments"][0]
    assert st["freeUsed"] is True
    st = await (await client.get("/api/state", headers=H(1))).json()
    orn = st["myTree"]["ornaments"][0]
    assert "text" not in orn and orn["riddleQ"] == "Qayerda?" and orn["triesLeft"] == 3

    r = await (await client.post(f"/api/wish/{wid}/riddle", json={"answer": "uyda"}, headers=H(1))).json()
    assert r == {"ok": True, "solved": False, "triesLeft": 2}
    r = await (await client.post(f"/api/wish/{wid}/riddle", json={"answer": "maktab"}, headers=H(1))).json()
    assert r["solved"]
    st = await (await client.get("/api/state", headers=H(1))).json()
    assert st["myTree"]["ornaments"][0]["text"] == "Baxtli bo'l!"

    # premium: umumiy bot rejimi — faqat karta, chek ilova ichida
    st = await (await client.get("/api/state?t=1", headers=H(2))).json()
    assert st["catalog"]["stars"] is False and st["me"]["admin"] is False
    r = await (await client.post("/api/wish", json={**body, "kind": "yulduz", "pay": "stars"}, headers=H(2))).json()
    assert r["ok"] and r["method"] == "card" and r["card"]["amount"] == 35000
    oid = r["order"]
    form = aiohttp.FormData()
    form.add_field("file", b"not an image", filename="x.jpg")
    bad = await (await client.post(f"/api/order/{oid}/receipt", data=form, headers=H(2))).json()
    assert bad["code"] == "file"
    form = aiohttp.FormData()
    form.add_field("file", b"\xff\xd8\xff\xe0fakejpeg", filename="chek.jpg", content_type="image/jpeg")
    up = await (await client.post(f"/api/order/{oid}/receipt", data=form, headers=H(2))).json()
    assert up == {"ok": True, "status": "review"}

    assert (await client.get("/api/admin", headers=H(2))).status == 403
    assert (await client.post("/api/admin/settings", json={"card": "1"}, headers=H(2))).status == 403
    bad = await (await client.post("/api/admin/settings", json={"card": "123"}, headers=H(1))).json()
    assert bad["code"] == "card"
    bad = await (await client.post("/api/admin/settings", json={"card": "", "channels": "kanal"}, headers=H(1))).json()
    assert bad["code"] == "channels"
    st = await (await client.post("/api/admin/settings", json={
        "card": "9860123412341234", "holder": " Ali  Valiyev ", "channels": ""}, headers=H(1))).json()
    assert st["settings"] == {"card": "9860 1234 1234 1234", "holder": "Ali Valiyev", "channels": ""}
    adm = await (await client.get("/api/admin", headers=H(1))).json()
    assert [o["id"] for o in adm["orders"]] == [oid]
    rc = await client.get(f"/api/admin/receipt/{oid}", headers=H(1))
    assert rc.status == 200 and (await rc.read()).startswith(b"\xff\xd8")
    ok_ = await (await client.post(f"/api/admin/order/{oid}", json={"decision": "ok"}, headers=H(1))).json()
    assert ok_["ok"]
    again = await client.post(f"/api/admin/order/{oid}", json={"decision": "no"}, headers=H(1))
    assert again.status == 409
    st = await (await client.get("/api/state", headers=H(1))).json()
    assert st["myTree"]["count"] == 2 and any(o["kind"] == "yulduz" for o in st["myTree"]["ornaments"])

    # shar paketi: 3 ta kristall → istalgan archaga to'lovsiz
    st = await (await client.get("/api/state?t=1", headers=H(5))).json()
    pack = next(p for p in st["catalog"]["packs"] if p["kind"] == "kristall")
    assert pack["qty"] == 3 and pack["uzs"] < pack["full"]
    r = await (await client.post("/api/pack", json={"pack": pack["id"]}, headers=H(5))).json()
    assert r["ok"] and r["card"]["amount"] == pack["uzs"]
    form = aiohttp.FormData()
    form.add_field("file", b"\x89PNG\r\n", filename="c.png", content_type="image/png")
    assert (await (await client.post(f"/api/order/{r['order']}/receipt", data=form, headers=H(5))).json())["ok"]
    adm = await (await client.get("/api/admin", headers=H(1))).json()
    assert adm["orders"][0]["pack"] == 3
    assert (await (await client.post(f"/api/admin/order/{r['order']}", json={"decision": "ok"}, headers=H(1))).json())["ok"]
    st = await (await client.get("/api/state?t=1", headers=H(5))).json()
    assert st["me"]["credits"] == {"kristall": 3}
    await client.post("/api/tree", json={"title": "Vali"}, headers=H(6))
    w = {"kind": "kristall", "text": "Omad!", "pay": "credit"}
    r1 = await (await client.post("/api/wish", json={**w, "owner": 1}, headers=H(5))).json()
    r2 = await (await client.post("/api/wish", json={**w, "owner": 6}, headers=H(5))).json()
    assert r1["ok"] and r2["ok"] and r2["credits"] == {"kristall": 1}
    r3 = await (await client.post("/api/wish", json={**w, "kind": "yulduz", "owner": 6}, headers=H(5))).json()
    assert r3["code"] == "credit"

    # referal: archa havolasi orqali kelgan yangi foydalanuvchi
    await client.get("/api/state?t=1", headers=H(77))

    # boshqa odam egasining tilagini yashira olmaydi
    r = await client.post(f"/api/wish/{wid}/hide", json={}, headers=H(2))
    assert r.status == 404
    assert json.loads(await r.text())["code"] == "wish"
