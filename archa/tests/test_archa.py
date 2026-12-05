import asyncio
import json
import os

os.environ.setdefault("ARCHA_DEV", "1")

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

    # premium (dev: invoice bo'sh)
    r = await (await client.post("/api/wish", json={**body, "kind": "yulduz", "pay": "stars"}, headers=H(2))).json()
    assert r["ok"] and r["method"] == "stars"
    o = await (await client.get(f"/api/order/{r['order']}", headers=H(2))).json()
    assert o["status"] == "pending"
    o = await (await client.get(f"/api/order/{r['order']}", headers=H(3))).json()
    assert not o["ok"]

    # boshqa odam egasining tilagini yashira olmaydi
    r = await client.post(f"/api/wish/{wid}/hide", json={}, headers=H(2))
    assert r.status == 404
    assert json.loads(await r.text())["code"] == "wish"
