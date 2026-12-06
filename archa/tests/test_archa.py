import asyncio
import json
import os

os.environ.setdefault("ARCHA_DEV", "1")

import aiohttp  # noqa: E402
from aiohttp import FormData  # noqa: E402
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
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await flow(c)
        finally:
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

    # begona matnni ko'rmaydi, egasi ham ochilmaguncha ko'rmaydi
    st = await (await client.get("/api/state?t=1", headers=H(2))).json()
    assert st["view"]["count"] == 1 and st["view"]["ornaments"][0]["text"] == "Baxtli bo'l!"   # muallif o'zinikini ko'radi
    assert st["freeUsed"] is True
    other = await (await client.get("/api/state?t=1", headers=H(4))).json()
    assert "text" not in other["view"]["ornaments"][0]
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
    assert not bad["ok"]
    assert (await (await client.post("/api/admin/settings", json={
        "card": "9860123412341234", "holder": " Ali  Valiyev "}, headers=H(1))).json())["ok"]
    st = await (await client.get("/api/admin/settings", headers=H(1))).json()
    assert st["card"] == "9860 1234 1234 1234" and st["holder"] == "Ali Valiyev"
    assert (await (await client.post("/api/admin/settings", json={"price": {"kind": "kristall", "uzs": 15000}},
                                     headers=H(1))).json())["ok"]
    assert (await (await client.post("/api/admin/pack", json={"kind": "naqsh", "qty": 5, "uzs": 25000},
                                     headers=H(1))).json())["ok"]
    assert (await (await client.post("/api/admin/settings", json={"text": {"key": "share", "value": "Salom!"}},
                                     headers=H(1))).json())["ok"]
    assert (await (await client.post("/api/admin/channel", json={"ref": "kanal"}, headers=H(1))).json())["ok"] is False
    assert (await (await client.post("/api/admin/channel", json={"ref": "https://t.me/archa_kanal"},
                                     headers=H(1))).json())["ok"]
    await client.post("/api/admin/channel/delete", json={"ref": "@archa_kanal"}, headers=H(1))
    st = await (await client.get("/api/admin/settings", headers=H(1))).json()
    assert [p for p in st["prices"] if p["kind"] == "kristall"][0]["uzs"] == 15000
    assert any(p["id"] == "naqsh5" for p in st["packs"]) and st["channels"] == []
    state = await (await client.get("/api/state", headers=H(3))).json()
    assert state["shareText"] == "Salom!"
    await client.post("/api/admin/pack/delete", json={"id": "naqsh5"}, headers=H(1))
    await client.post("/api/admin/settings", json={"price": {"kind": "kristall", "uzs": 12000}}, headers=H(1))
    ov = await (await client.get("/api/admin/overview", headers=H(1))).json()
    assert ov["ok"] and ov["stats"]["users"] >= 2
    aud = await (await client.get("/api/admin/audiences", headers=H(1))).json()
    assert {a["key"] for a in aud["items"]} == {"all", "owners", "no_tree", "empty"}
    music = FormData()
    music.add_field("file", b"ID3" + b"\0" * 500, filename="m.mp3")
    assert (await (await client.post("/api/admin/music", data=music, headers=H(1))).json())["ok"]
    state = await (await client.get("/api/state", headers=H(3))).json()
    music = FormData()
    music.add_field("file", b"ID3" + b"\1" * 500, filename="Qor yog'ar.mp3")
    assert (await (await client.post("/api/admin/music", data=music, headers=H(1))).json())["ok"]
    state = await (await client.get("/api/state", headers=H(3))).json()
    tracks = state["music"]["tracks"]
    assert len(tracks) == 2 and all(t.startswith("/music") for t in tracks)
    assert (await client.get(tracks[1])).status == 200 and (await client.get("/music?v=../t.db")).status == 404
    st = await (await client.get("/api/admin/settings", headers=H(1))).json()
    assert st["music"]["tracks"][1]["name"] == "Qor yog'ar"
    await client.post("/api/admin/music/delete", json={"file": st["music"]["tracks"][0]["file"]}, headers=H(1))
    state = await (await client.get("/api/state", headers=H(3))).json()
    assert len(state["music"]["tracks"]) == 1
    await client.post("/api/admin/music/delete", json={}, headers=H(1))
    state = await (await client.get("/api/state", headers=H(3))).json()
    assert state["music"] is None
    form = FormData()
    form.add_field("text", "**Salom** hammaga")
    form.add_field("test", "1")
    bc = await (await client.post("/api/admin/broadcast", data=form, headers=H(1))).json()
    assert bc["ok"] and bc["job"]["total"] == 1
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

    # premium media: musiqali shar — qo'shiq faqat musiqa/yulduz sharlariga, begona odam eshitmaydi
    assert (await (await client.post("/api/wish", json={**body, "kind": "pink", "owner": 6}, headers=H(8))).json())["code"] == "kind"
    bad = FormData()
    bad.add_field("type", "audio")
    bad.add_field("file", b"hello world", filename="x.mp3")
    assert (await (await client.post("/api/media", data=bad, headers=H(8))).json())["code"] == "file"
    song = FormData()
    song.add_field("type", "audio")
    song.add_field("file", b"ID3" + b"\0" * 300, filename="q.mp3")
    up = await (await client.post("/api/media", data=song, headers=H(8))).json()
    assert up["ok"] and up["id"].startswith("8-")
    w = {**body, "owner": 6, "riddleQ": "", "riddleA": "", "audio": up["id"], "pay": "card"}
    assert (await (await client.post("/api/wish", json={**w, "kind": "naqsh"}, headers=H(8))).json())["code"] == "media"
    assert (await (await client.post("/api/wish", json={**w, "kind": "musiqa", "audio": up["id"]}, headers=H(9))).json())["code"] == "media"
    long_text = "a" * 550
    r = await (await client.post("/api/wish", json={**w, "kind": "musiqa"}, headers=H(8))).json()
    assert r["ok"] and r["card"]["amount"] == 15000
    form = aiohttp.FormData()
    form.add_field("file", b"\xff\xd8\xff\xe0x", filename="c.jpg", content_type="image/jpeg")
    await client.post(f"/api/order/{r['order']}/receipt", data=form, headers=H(8))
    assert (await (await client.post(f"/api/admin/order/{r['order']}", json={"decision": "ok"}, headers=H(1))).json())["ok"]
    st = await (await client.get("/api/state", headers=H(6))).json()
    orn = next(o for o in st["myTree"]["ornaments"] if o["kind"] == "musiqa")
    assert orn["perks"] == ["audio"] and "audio" not in orn   # 1-yanvargacha yopiq
    assert (await client.get(f"/api/wish/{orn['id']}/media/audio", headers=H(6))).status == 404
    st = await (await client.get("/api/state?preview=1", headers=H(6))).json()   # admin emas — sinov yo'q
    assert st["preview"] is False and not st["opened"]
    st = await (await client.get("/api/state?preview=1", headers=H(1))).json()
    assert st["preview"] and st["opened"] and all(o["open"] for o in st["myTree"]["ornaments"])
    assert (await client.get(f"/api/wish/{orn['id']}/media/audio", headers=H(8))).status == 200
    assert (await client.get(f"/api/wish/{orn['id']}/media/audio", headers=H(1))).status == 200
    r = await (await client.post("/api/wish", json={**w, "kind": "kristall", "audio": None, "text": long_text, "pay": "card"},
                                 headers=H(8))).json()
    assert r["ok"]
    st = await (await client.get("/api/state?t=6", headers=H(8))).json()
    assert {p["kind"] for p in st["catalog"]["premium"]} == {"naqsh", "kristall", "musiqa", "surat", "salyut", "yulduz"}
    assert st["catalog"]["free"] == ["red", "gold", "blue"]

    # muallif o'z tilagini o'chiradi; boshqa odam o'chira olmaydi; bepul shar qayta ochiladi
    st = await (await client.get("/api/state?t=6", headers=H(8))).json()
    mine = next(o for o in st["view"]["ornaments"] if o["mine"] and o["kind"] == "musiqa")
    assert mine["text"] == body["text"]
    assert (await client.post(f"/api/wish/{mine['id']}/delete", headers=H(9))).status == 404
    assert (await (await client.post(f"/api/wish/{mine['id']}/delete", headers=H(8))).json())["ok"]
    r = await (await client.post("/api/wish", json={**body, "owner": 6, "riddleQ": "", "riddleA": ""}, headers=H(8))).json()
    free_id = r["wish"]
    assert (await (await client.post(f"/api/wish/{free_id}/delete", headers=H(8))).json())["ok"]
    assert (await (await client.post("/api/wish", json={**body, "owner": 6, "riddleQ": "", "riddleA": ""},
                                     headers=H(8))).json())["ok"]

    # referal: archa havolasi orqali kelgan yangi foydalanuvchi
    await client.get("/api/state?t=1", headers=H(77))

    # boshqa odam egasining tilagini yashira olmaydi
    r = await client.post(f"/api/wish/{wid}/hide", json={}, headers=H(2))
    assert r.status == 404
    assert json.loads(await r.text())["code"] == "wish"


def test_themes(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                # archa yo'q — bezak tanlab bo'lmaydi
                r = await (await c.post("/api/theme", json={"item": "bg:xona"}, headers=H(5))).json()
                assert r["code"] == "tree"
                await c.post("/api/tree", json={"title": "Vali"}, headers=H(5))
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert st["myTree"]["theme"] == {"bg": "xona", "tree": "klassik"}
                cat = st["catalog"]["themes"]
                assert len(cat["bg"]) == 5 and len(cat["tree"]) == 5
                assert sum(not x["premium"] for x in cat["bg"]) == 2 and sum(x["premium"] for x in cat["tree"]) == 3
                # bepul — darhol
                r = await (await c.post("/api/theme", json={"item": "tree:tuvak"}, headers=H(5))).json()
                assert r["ok"] and r["tree"]["theme"]["tree"] == "tuvak"
                assert (await (await c.post("/api/theme", json={"item": "tree:yoq"}, headers=H(5))).json())["code"] == "theme"
                # premium — karta buyurtmasi, tasdiqlangach sotib olingan va qo'yilgan
                r = await (await c.post("/api/theme", json={"item": "bg:mehmonxona", "pay": "card"}, headers=H(5))).json()
                assert r["ok"] and r["method"] == "card" and r["card"]["amount"] == 12000
                assert "mehmonxona" in r["card"]["title"]
                assert await svc.approve_order(r["order"])
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert st["myTree"]["theme"] == {"bg": "mehmonxona", "tree": "tuvak"}
                assert st["me"]["themes"] == ["bg:mehmonxona"]
                # do'st ham shu ko'rinishni ko'radi
                fr = await (await c.get("/api/state?t=5", headers=H(6))).json()
                assert fr["view"]["theme"]["bg"] == "mehmonxona"
                # sotib olingani — keyin to'lovsiz qaytadan qo'yiladi
                await c.post("/api/theme", json={"item": "bg:oq"}, headers=H(5))
                r = await (await c.post("/api/theme", json={"item": "bg:mehmonxona"}, headers=H(5))).json()
                assert r["ok"] and r["tree"]["theme"]["bg"] == "mehmonxona"
                # admin narxni o'zgartiradi
                assert (await (await c.post("/api/admin/settings", json={"price": {"kind": "tree:atlas", "uzs": 20000}},
                                            headers=H(1))).json())["ok"]
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert next(x for x in st["catalog"]["themes"]["tree"] if x["id"] == "atlas")["uzs"] == 20000
                adm = await (await c.get("/api/admin/settings", headers=H(1))).json()
                assert any(p["kind"] == "tree:atlas" for p in adm["prices"])
                # admin uchun hammasi tekin: premium shar darhol osiladi, premium bezak darhol qo'yiladi
                await c.post("/api/tree", json={"title": "Admin"}, headers=H(1))
                r = await (await c.post("/api/wish", json={"owner": 5, "kind": "yulduz", "text": "Tekin tilak!"},
                                        headers=H(1))).json()
                assert r["ok"] and r.get("wish")
                r = await (await c.post("/api/theme", json={"item": "tree:sehrli"}, headers=H(1))).json()
                assert r["ok"] and r["tree"]["theme"]["tree"] == "sehrli"
                st = await (await c.get("/api/state", headers=H(1))).json()
                assert st["me"]["free"] and "tree:sehrli" in st["me"]["themes"]
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert not st["me"]["free"]
                # bezakdan paket yasab bo'lmaydi
                assert not (await (await c.post("/api/admin/pack", json={"kind": "tree:atlas", "qty": 3, "uzs": 30000},
                                                headers=H(1))).json())["ok"]
        finally:
            await db.close()

    asyncio.run(run())
