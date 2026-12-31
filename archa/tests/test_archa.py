import asyncio
import json
import os

os.environ.setdefault("ARCHA_DEV", "1")

import aiohttp  # noqa: E402
from aiohttp import FormData  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from archa import channel_posts, logic  # noqa: E402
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
    assert logic.max_photos("kaptar") == 2 and logic.max_photos("surat") == 3 and logic.max_photos("naqsh") == 1


def test_app_wish_bulk(tmp_path):
    async def run():
        db = Database(str(tmp_path / "a.db"))
        await db.connect()
        for u in (1, 2, 3):
            await db.upsert_user(u, f"U{u}", None)
        await db.create_tree(1, "A")
        await db.create_tree(2, "B")
        await db.add_wish(2, 3, {"kind": "red", "text": "x"})
        assert [r["user_id"] for r in await db.app_wish_bulk("empty", "gold", False, "Salom!", logic.APP_AUTHOR)] == [1]
        assert await db.app_wish_bulk("empty", "gold", False, "Salom!", logic.APP_AUTHOR) == []   # endi bo'sh emas
        assert len(await db.app_wish_bulk("owners", "kristall", True, "Yangi yil!", logic.APP_AUTHOR)) == 2
        assert await db.app_wish_bulk("owners", "kristall", True, "Yangi yil!", logic.APP_AUTHOR) == []   # qayta osilmaydi
        w = (await db.wishes(1))[0]
        assert (w["author_id"], w["author_name"], w["kind"]) == (0, logic.APP_AUTHOR, "gold")
        assert (await db.wishes(2))[-1]["premium"] == 1
        await db.close()

    asyncio.run(run())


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
    assert any(k["kind"] == "kristall" and k["premium"] for k in aud["kinds"]) and "maktub" not in {k["kind"] for k in aud["kinds"]}
    while (await (await client.get("/api/admin/broadcast", headers=H(1))).json())["job"]["done"] is False:
        await asyncio.sleep(0.05)
    form = FormData()
    for k, v in (("text", "Sinov"), ("test", "1"), ("app_wish", "1"), ("app_kind", "maktub"), ("app_text", "Salom")):
        form.add_field(k, v)
    assert (await (await client.post("/api/admin/broadcast", data=form, headers=H(1))).json())["ok"] is False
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
    assert orn["perks"] == ["long", "photo", "audio"] and "audio" not in orn   # 1-yanvargacha yopiq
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
    assert {p["kind"] for p in st["catalog"]["premium"]} == {"naqsh", "kristall", "musiqa", "surat", "yurak", "salyut", "yulduz",
                                                              "sirli", "jamoa", "kapsula", "qor", "pochta", "bashorat", "video",
                                                                  "atirgul", "maktub", "medalyon", "uzuk", "ikkimiz", "kaptar"}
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
                assert len(cat["bg"]) == 5 and len(cat["tree"]) == 10
                assert sum(not x["premium"] for x in cat["bg"]) == 2 and sum(x["premium"] for x in cat["tree"]) == 8
                caps = {x["id"]: x["cap"] for x in cat["tree"]}
                assert caps["tuvak"] == 15 and caps["klassik"] == 25 and caps["shoh"] == 100
                assert [x["cap"] for x in cat["tree"]] == sorted(caps.values())
                assert next(x for x in cat["tree"] if x["id"] == "shoh")["uzs"] == 99000
                # sig'im: joy yetmasa avval premium ko'rinadi, ortig'i kutadi
                ws = [{"id": i, "kind": "red"} for i in range(1, 6)] + [{"id": 9, "kind": "yulduz"}]
                assert [w["id"] for w in logic.shown_wishes(ws, 3)] == [1, 2, 9]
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


def test_payments(tmp_path, monkeypatch):
    """Click (prepare/complete) va Payme (Merchant API) — to'lov o'tishi bilan buyurtma bajariladi."""
    import base64
    import hashlib
    monkeypatch.setenv("DB_PATH", str(tmp_path / "p.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "")
    monkeypatch.setenv("ADMIN_IDS", "1")
    monkeypatch.setenv("CLICK_SERVICE_ID", "111")
    monkeypatch.setenv("CLICK_MERCHANT_ID", "222")
    monkeypatch.setenv("CLICK_SECRET_KEY", "sekret")
    monkeypatch.setenv("PAYME_MERCHANT_ID", "m123")
    monkeypatch.setenv("PAYME_KEY", "pkey")

    def click_form(order, amount, action, prepare=None, tx="9001"):
        f = {"click_trans_id": tx, "service_id": "111", "click_paydoc_id": "1", "merchant_trans_id": str(order),
             "amount": f"{amount}.00", "action": str(action), "error": "0", "error_note": "ok",
             "sign_time": "2026-12-06 10:00:00"}
        if prepare is not None:
            f["merchant_prepare_id"] = str(prepare)
        raw = f["click_trans_id"] + "111" + "sekret" + f["merchant_trans_id"] + (str(prepare) if prepare is not None else "") \
            + f["amount"] + f["action"] + f["sign_time"]
        f["sign_string"] = hashlib.md5(raw.encode()).hexdigest()
        return f

    payme_auth = {"Authorization": "Basic " + base64.b64encode(b"Paycom:pkey").decode()}

    async def rpc(c, method, params, auth=payme_auth):
        return await (await c.post("/pay/payme", json={"id": 1, "method": method, "params": params}, headers=auth)).json()

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Ali"}, headers=H(5))
                st = await (await c.get("/api/state", headers=H(6))).json()
                assert st["catalog"]["card"] and st["catalog"]["online"] == ["click", "payme"]
                body = {"owner": 5, "kind": "kristall", "text": "Baxtli bo'ling!"}
                r = await (await c.post("/api/wish", json=body, headers=H(6))).json()
                assert r["ok"] and r["card"] is None and set(r["links"]) == {"click", "payme"}
                order, amount = r["order"], r["amount"]
                assert "transaction_param=%d" % order in r["links"]["click"]
                assert base64.b64decode(r["links"]["payme"].rsplit("/", 1)[1]).decode().startswith(
                    f"m=m123;ac.order_id={order};a={amount * 100};")

                # --- Click
                bad = click_form(order, amount, 0)
                bad["sign_string"] = "0" * 32
                assert (await (await c.post("/pay/click/prepare", data=bad)).json())["error"] == -1
                assert (await (await c.post("/pay/click/prepare", data=click_form(order, amount + 1, 0))).json())["error"] == -2
                assert (await (await c.post("/pay/click/prepare", data=click_form(99999, amount, 0))).json())["error"] == -5
                p = await (await c.post("/pay/click/prepare", data=click_form(order, amount, 0))).json()
                assert p["error"] == 0 and p["merchant_prepare_id"] == order
                done = await (await c.post("/pay/click/complete", data=click_form(order, amount, 1, order))).json()
                assert done["error"] == 0 and done["merchant_confirm_id"] == order
                again = await (await c.post("/pay/click/complete", data=click_form(order, amount, 1, order))).json()
                assert again["error"] == -4
                assert (await (await c.get(f"/api/order/{order}", headers=H(6))).json())["status"] == "paid"
                assert (await db.order(order))["method"] == "click"
                assert await db.wish_count(5) == 1

                # --- Payme: bezak sotib olish
                r = await (await c.post("/api/theme", json={"item": "bg:kamin"}, headers=H(5))).json()
                order, tiyin = r["order"], r["amount"] * 100
                acc = {"order_id": str(order)}
                assert (await rpc(c, "CheckPerformTransaction", {"amount": tiyin, "account": acc},
                                  auth={"Authorization": "Basic eDp5"}))["error"]["code"] == -32504
                assert (await rpc(c, "CheckPerformTransaction", {"amount": tiyin + 100, "account": acc}))["error"]["code"] == -31001
                assert (await rpc(c, "CheckPerformTransaction", {"amount": tiyin, "account": {"order_id": "77777"}}))["error"]["code"] == -31050
                assert (await rpc(c, "CheckPerformTransaction", {"amount": tiyin, "account": acc}))["result"]["allow"]
                now = int(__import__("time").time() * 1000)
                cr = await rpc(c, "CreateTransaction", {"id": "tx1", "time": now, "amount": tiyin, "account": acc})
                assert cr["result"]["state"] == 1
                assert (await rpc(c, "CreateTransaction", {"id": "tx1", "time": now, "amount": tiyin, "account": acc}))["result"]["state"] == 1
                busy = await rpc(c, "CreateTransaction", {"id": "tx2", "time": now, "amount": tiyin, "account": acc})
                assert busy["error"]["code"] == -31051
                assert (await rpc(c, "PerformTransaction", {"id": "nope"}))["error"]["code"] == -31003
                pf = await rpc(c, "PerformTransaction", {"id": "tx1"})
                assert pf["result"]["state"] == 2
                assert (await rpc(c, "PerformTransaction", {"id": "tx1"}))["result"]["perform_time"] == pf["result"]["perform_time"]
                assert (await rpc(c, "CancelTransaction", {"id": "tx1", "reason": 5}))["error"]["code"] == -31007
                ch = await rpc(c, "CheckTransaction", {"id": "tx1"})
                assert ch["result"]["state"] == 2 and ch["result"]["transaction"] == "tx1"
                stmt = await rpc(c, "GetStatement", {"from": now - 10_000, "to": now + 60_000})
                assert [t["id"] for t in stmt["result"]["transactions"]] == ["tx1"]
                assert "bg:kamin" in await db.owned_themes(5)
                assert (await db.get_tree(5))["bg"] == "kamin"

                # --- Payme: yaratilgan, keyin bekor qilingan tranzaksiya → buyurtma yana to'lanishi mumkin
                r = await (await c.post("/api/pack", json={"pack": svc.packs[0].id}, headers=H(6))).json()
                order, tiyin = r["order"], r["amount"] * 100
                acc = {"order_id": str(order)}
                await rpc(c, "CreateTransaction", {"id": "tx3", "time": now, "amount": tiyin, "account": acc})
                cl = await rpc(c, "CancelTransaction", {"id": "tx3", "reason": 3})
                assert cl["result"]["state"] == -1
                assert (await rpc(c, "PerformTransaction", {"id": "tx3"}))["error"]["code"] == -31008
                assert (await rpc(c, "CheckPerformTransaction", {"amount": tiyin, "account": acc}))["result"]["allow"]
                assert (await db.order(order))["status"] == "pending"
                stats = await db.stats()
                assert stats["uzs"] == svc.prices["kristall"].uzs + svc.prices["bg:kamin"].uzs
        finally:
            await db.close()

    asyncio.run(run())


def test_backup(tmp_path, monkeypatch):
    import gzip
    import sqlite3
    monkeypatch.setenv("DB_PATH", str(tmp_path / "b.db"))
    monkeypatch.setenv("ADMIN_IDS", "1")
    monkeypatch.setenv("BACKUP_KEEP", "2")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Ali"}, headers=H(1))
                assert (await (await c.post("/api/admin/backup", json={}, headers=H(2))).json())["ok"] is False
                for _ in range(3):
                    r = await (await c.post("/api/admin/backup", json={}, headers=H(1))).json()
                    assert r["ok"] and r["last"]
                    await asyncio.sleep(1.05)
                files = sorted(svc.backups_dir().glob("archa-*.db.gz"))
                assert len(files) == 2   # BACKUP_KEEP
                raw = tmp_path / "restored.db"
                raw.write_bytes(gzip.decompress(files[-1].read_bytes()))
                assert sqlite3.connect(raw).execute("SELECT title FROM trees").fetchone()[0] == "Ali"
                st = await (await c.get("/api/admin/settings", headers=H(1))).json()
                assert st["lastBackup"]
        finally:
            await db.close()

    asyncio.run(run())


def test_custom_themes(tmp_path, monkeypatch):
    import io
    from PIL import Image, ImageDraw
    monkeypatch.setenv("DB_PATH", str(tmp_path / "c.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")

    def png(tree: bool) -> bytes:
        im = Image.new("RGBA" if tree else "RGB", (900, 1100), (0, 0, 0, 0) if tree else (90, 40, 20))
        d = ImageDraw.Draw(im)
        if tree:
            d.polygon([(450, 60), (820, 950), (80, 950)], fill=(20, 110, 40, 255))
            d.rectangle([400, 950, 500, 1060], fill=(90, 50, 20, 255))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return buf.getvalue()

    async def upload(c, uid, part, title, premium, data, uzs="15000"):
        fd = FormData()
        for k, v in (("part", part), ("title", title), ("premium", premium), ("uzs", uzs)):
            fd.add_field(k, v)
        fd.add_field("file", data, filename="x.png", content_type="image/png")
        return await (await c.post("/api/admin/theme", data=fd, headers=H(uid))).json()

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                assert (await upload(c, 2, "tree", "Kumush", "1", png(True)))["ok"] is False   # admin emas
                bad = await upload(c, 1, "tree", "Kumush", "1", png(False))
                assert not bad["ok"] and "shaffof" in bad["message"]
                t = await upload(c, 1, "tree", "Kumush archa", "1", png(True))
                b = await upload(c, 1, "bg", "Qishki oyna", "0", png(False))
                assert t["ok"] and b["ok"]
                tid, bid = t["item"]["id"], b["item"]["id"]
                assert (await c.get(f"/themes/tree-{tid}.webp")).status == 200
                assert (await c.get(f"/themes/tree-{tid}-s.webp")).status == 200
                assert (await c.get("/themes/../c.db")).status == 404

                await c.post("/api/tree", json={"title": "Ali"}, headers=H(5))
                st = await (await c.get("/api/state", headers=H(5))).json()
                trees = {x["id"]: x for x in st["catalog"]["themes"]["tree"]}
                assert trees[tid]["src"] == "/themes/" and trees[tid]["uzs"] == 15000
                assert len(trees[tid]["meta"]["slots"]) >= 8 and 0 < trees[tid]["meta"]["tip"] < 0.2
                bgs = {x["id"]: x for x in st["catalog"]["themes"]["bg"]}
                assert bgs[bid]["top"] == "#5a2814" and not bgs[bid]["premium"]

                r = await (await c.post("/api/theme", json={"item": f"bg:{bid}"}, headers=H(5))).json()
                assert r["ok"] and r["tree"]["theme"]["bg"] == bid          # bepul — darhol
                r = await (await c.post("/api/theme", json={"item": f"tree:{tid}"}, headers=H(5))).json()
                assert r["ok"] and r["order"] and r["amount"] == 15000      # premium — to'lov
                assert await svc.approve_order(r["order"])
                assert (await db.get_tree(5))["style"] == tid

                # server qayta ishga tushsa ham saqlanib qoladi
                svc2 = Service(None, db, config, "test_bot")
                await svc2.load_settings()
                assert svc2.prices[f"tree:{tid}"].uzs == 15000

                assert (await (await c.post("/api/admin/theme/delete", json={"part": "tree", "id": tid}, headers=H(1))).json())["ok"]
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert st["myTree"]["theme"]["tree"] == "klassik"           # o'chirilgani standartga qaytadi
                sets = await (await c.get("/api/admin/settings", headers=H(1))).json()
                assert [x["id"] for x in sets["themes"]] == [bid]
        finally:
            await db.close()

    asyncio.run(run())


def test_share_image(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "s.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                assert (await c.get("/share/5.jpg")).status == 404
                await c.post("/api/tree", json={"title": "Ali"}, headers=H(5))
                for uid, kind in ((6, "red"), (7, "gold")):
                    await c.post("/api/wish", json={"owner": 5, "kind": kind, "text": "Baxtli bo'ling!"}, headers=H(uid))
                r = await c.get("/share/5.jpg")
                body = await r.read()
                assert r.status == 200 and body[:3] == b"\xff\xd8\xff" and len(body) > 50_000
                files = list((tmp_path / "share").glob("5-*.jpg"))
                assert len(files) == 1
                await c.post("/api/wish", json={"owner": 5, "kind": "blue", "text": "Yana bir tilak!"}, headers=H(8))
                await c.get("/share/5.jpg")
                files2 = list((tmp_path / "share").glob("5-*.jpg"))
                assert len(files2) == 1 and files2 != files    # holat o'zgarsa — yangi rasm, eskisi o'chadi
                r = await (await c.post("/api/share", headers=H(5))).json()
                assert r["ok"] is False and r["code"] == "share"   # botsiz — oddiy havola bilan ulashiladi
        finally:
            await db.close()

    asyncio.run(run())


def test_opening_backup(tmp_path, monkeypatch):
    """Ochilish payti: bir marta zaxira olinadi va egalarga xabar boradi."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "o.db"))
    monkeypatch.setenv("OPEN_AT", "2020-01-01T00:00:00")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        await db.upsert_user(5, "Ali", None)
        await db.create_tree(5, "Ali")
        sent = []
        orig = svc.send

        async def spy(uid, text, markup=None):
            sent.append(uid)
            return await orig(uid, text, markup)
        svc.send = spy
        task = asyncio.create_task(svc.opener_loop())
        await asyncio.sleep(1.5)
        task.cancel()
        assert await db.get_setting("opened_sent") == "1"
        assert len(list(svc.backups_dir().glob("archa-*.db.gz"))) == 1
        assert sent == [5]
        await db.close()

    asyncio.run(run())


def test_log_channel(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "log.db"))
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        assert await db.upsert_user(5, "Ali", "ali") == "new"
        await svc.log_joined(5, "new")
        assert svc._logq == []                       # kanal ulanmagan — hech narsa yig'ilmaydi
        assert await svc.set_log_channel("x y") is not None
        assert await svc.set_log_channel("-1001234567890") is None and svc.log_chat == -1001234567890
        await db.create_tree(5, "Ali")
        assert await db.upsert_user(6, "Vali", None, referrer_id=5) == "new"
        await svc.log_joined(6, "new")
        assert "Yangi" in svc._logq[-1] and "kim orqali" in svc._logq[-1] and "Ali" in svc._logq[-1]
        assert await db.upsert_user(6, "Vali", None) == ""
        await svc.mark_blocked(6)
        await svc.mark_blocked(6)                    # ikkinchi marta — takror yozilmaydi
        assert sum("Blokladi" in x for x in svc._logq) == 1
        assert await db.upsert_user(6, "Vali", None) == "back"
        await svc.tree_created(6)
        await svc.hang_wish(5, 6, {"author_name": "Vali", "kind": "kaptar", "premium": True, "text": "Salom"})
        assert any("Archa ochdi" in x for x in svc._logq) and any("Ikki kabutar" in x for x in svc._logq)
        task = asyncio.create_task(svc.log_loop())
        await asyncio.sleep(4.5)
        task.cancel()
        assert svc._logq == []
        # tungi tekshiruv: xabar yubormasdan, kim bloklaganini Archa o'zi aniqlaydi
        from aiogram.exceptions import TelegramForbiddenError
        from archa.service import _blocked_why
        assert _blocked_why("Forbidden: bot was blocked by the user") and not _blocked_why("bot can't initiate conversation")
        await db.upsert_user(7, "Olim", None)

        class FakeBot:
            async def send_chat_action(self, uid, action):
                if uid == 7:
                    raise TelegramForbiddenError(method=None, message="Forbidden: bot was blocked by the user")
                if uid == 5:
                    raise TelegramForbiddenError(method=None, message="Forbidden: bot can't initiate conversation with a user")
        svc.bot = FakeBot()
        assert await svc.sweep_blocks() == 1
        assert (await db.get_user(7))["blocked"] == 1 and (await db.get_user(5))["blocked"] == 0
        svc.bot = None
        assert await svc.set_log_channel("") is None and svc.log_chat == 0
        await db.close()

    asyncio.run(run())


def test_users_stats_and_wipe(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "w.db"))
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
                await c.post("/api/tree", json={"title": "Ali"}, headers=H(5))
                await c.get("/api/state?t=5", headers={"Authorization": "dev 6:Vali"})   # 5 ning havolasi orqali
                await c.post("/api/wish", json={"owner": 5, "kind": "red", "text": "Baxtli bo'ling!"}, headers=H(6))
                r = await (await c.post("/api/theme", json={"item": "bg:kamin"}, headers=H(5))).json()
                assert await svc.approve_order(r["order"])
                assert (await db.stats())["uzs"] > 0

                assert (await c.get("/api/admin/users", headers=H(5))).status == 403
                u = await (await c.get("/api/admin/users", headers=H(1))).json()
                assert u["total"] == 3 and u["summary"]["total"] == 3 and u["summary"]["with_tree"] == 1
                assert len(u["daily"]) == 30 and u["daily"][-1]["n"] == 3
                vali = next(x for x in u["items"] if x["id"] == 6)
                assert vali["hung"] == 1 and vali["ref"] == "User5"
                found = await (await c.get("/api/admin/users?q=user6", headers=H(1))).json()
                assert [x["id"] for x in found["items"]] == [6] and "daily" not in found

                assert not (await (await c.post("/api/admin/wipe", json={"confirm": "ha"}, headers=H(1))).json())["ok"]
                svc.extra_admins = frozenset({7})
                assert (await c.post("/api/admin/wipe", json={"confirm": "TOZALASH"}, headers=H(7))).status == 403
                w = await (await c.post("/api/admin/wipe", json={"confirm": "tozalash"}, headers=H(1))).json()
                assert w["ok"] and w["wishes"] == 1 and w["orders"] == 1 and w["backup"]
                st = await db.stats()
                assert st["wishes"] == 0 and st["uzs"] == 0 and st["users"] == 4 and st["trees"] == 1
                assert await db.owned_themes(5) == set()
                assert (await db.get_tree(5))["bg"] is None
                assert len(list(svc.backups_dir().glob("archa-*.db.gz"))) == 1
        finally:
            await db.close()

    asyncio.run(run())


def test_write_access_before_wish(tmp_path, monkeypatch):
    from aiogram.exceptions import TelegramBadRequest
    from aiogram.methods import SendChatAction

    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("WEBAPP_URL", "https://archa.test")

    class FakeBot:
        def __init__(self):
            self.allowed, self.sent = set(), []

        async def send_chat_action(self, chat_id, action):
            if chat_id not in self.allowed:
                raise TelegramBadRequest(SendChatAction(chat_id=chat_id, action=action), "Bad Request: chat not found")

        async def send_message(self, chat_id, text, reply_markup=None):
            self.sent.append((chat_id, text))

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        bot = FakeBot()
        bot.allowed.add(5)
        svc = Service(bot, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                assert (await (await c.post("/api/tree", json={"title": "Ali"}, headers=H(5))).json())["ok"]
                body = {"owner": 5, "kind": "red", "text": "Baxtli bo'ling!"}
                r = await (await c.post("/api/wish", json=body, headers=H(6))).json()
                assert r["code"] == "start" and r["link"] == "https://t.me/test_bot"
                assert (await (await c.post("/api/write-access", json={"owner": 5}, headers=H(6))).json())["code"] == "start"
                bot.allowed.add(6)   # ilovada «Ruxsat berish» yoki botda /start
                r = await (await c.post("/api/write-access", json={"owner": 5, "fresh": True}, headers=H(6))).json()
                assert r["ok"] and bot.sent and bot.sent[0][0] == 6 and "Ali" in bot.sent[0][1]
                assert (await (await c.post("/api/write-access", json={"owner": 5, "fresh": True}, headers=H(6))).json())["ok"]
                assert len(bot.sent) == 1   # salom xabari bir marta
                r = await (await c.post("/api/wish", json=body, headers=H(6))).json()
                assert r["ok"] and r["wish"]
        finally:
            await db.close()

    asyncio.run(run())


def test_gift_wish_for_new_friend(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")
    monkeypatch.setenv("ARCHA_APP_NAME", "archa")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                body = {"kind": "red", "text": "Baxtli bo'l, do'stim!"}
                r = await (await c.post("/api/gift", json=body, headers=H(5))).json()
                assert r["ok"] and r["link"].startswith("https://t.me/test_bot/archa?startapp=g") and len(r["gifts"]) == 1
                code = r["code"]
                # premium — faqat paket yoki admin
                r = await (await c.post("/api/gift", json={**body, "kind": "kristall"}, headers=H(5))).json()
                assert r["code"] == "gift_premium"
                await db.add_credits(5, "kristall", 1)
                r = await (await c.post("/api/gift", json={**body, "kind": "kristall"}, headers=H(5))).json()
                assert r["ok"] and r["credits"].get("kristall", 0) == 0
                r = await (await c.post("/api/gift/delete", json={"code": r["code"]}, headers=H(5))).json()
                assert r["ok"] and r["credits"]["kristall"] == 1 and len(r["gifts"]) == 1   # shar qaytdi

                # do'st havolani ochadi: hali archasi yo'q
                st = await (await c.get(f"/api/state?g={code}", headers=H(6))).json()
                assert st["gift"]["status"] == "ok" and st["gift"]["from"] == "User5" and not st["myTree"]
                assert (await (await c.post("/api/gift/claim", json={"code": code}, headers=H(6))).json())["code"] == "gift_tree"
                assert (await (await c.post("/api/gift/claim", json={"code": code}, headers=H(5))).json())["code"] == "gift_own"
                await c.post("/api/tree", json={"title": "Vali"}, headers=H(6))
                r = await (await c.post("/api/gift/claim", json={"code": code}, headers=H(6))).json()
                assert r["ok"] and r["from"] == "User5"
                st = await (await c.get("/api/state", headers=H(6))).json()
                assert st["myTree"]["count"] == 1
                # ikkinchi marta / boshqa odam ololmaydi, o'chirib bo'lmaydi
                await c.post("/api/tree", json={"title": "G'ani"}, headers=H(7))
                assert (await (await c.post("/api/gift/claim", json={"code": code}, headers=H(7))).json())["code"] == "gift_taken"
                assert not (await (await c.post("/api/gift/delete", json={"code": code}, headers=H(5))).json())["ok"]
                st = await (await c.get(f"/api/state?g={code}", headers=H(7))).json()
                assert st["gift"]["status"] == "taken"
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert st["gifts"][0]["claimed"] and st["gifts"][0]["to"] == "Vali"
                # limit
                for i in range(9):
                    assert (await (await c.post("/api/gift", json={**body, "text": f"Tilak {i}!"}, headers=H(8))).json())["ok"]
                r = await (await c.post("/api/gift", json={**body}, headers=H(8))).json()
                assert r["ok"]
                assert (await (await c.post("/api/gift", json={**body}, headers=H(8))).json())["code"] == "gift_limit"
        finally:
            await db.close()

    asyncio.run(run())


def test_album_and_photo_for_all_premium(tmp_path, monkeypatch):
    import io
    from PIL import Image
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")

    # har bir premium sharda uzun tilak va surat bor; albom faqat surat/yurak/yulduzda
    for k in logic.PREMIUM_KINDS:
        assert logic.has_perk(k, "long") and (logic.has_perk(k, "photo") or logic.has_perk(k, "timeline"))
    assert {k for k in logic.PREMIUM_KINDS if logic.has_perk(k, "album")} == {"surat", "yurak", "yulduz"}

    def jpg():
        buf = io.BytesIO()
        Image.new("RGB", (40, 40), (200, 30, 30)).save(buf, "JPEG")
        return buf.getvalue()

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Ali"}, headers=H(5))
                ids = []
                for _ in range(4):
                    f = FormData()
                    f.add_field("type", "photo")
                    f.add_field("file", jpg(), filename="s.jpg", content_type="image/jpeg")
                    up = await (await c.post("/api/media", data=f, headers=H(1))).json()
                    assert up["ok"], up
                    ids.append(up["id"])
                w = {"owner": 5, "text": "Baxtli bo'l!"}
                # kristall: bitta surat bo'ladi, ikkitasi — yo'q
                assert (await (await c.post("/api/wish", json={**w, "kind": "kristall", "photos": ids[:2]}, headers=H(1))).json())["code"] == "media"
                assert (await (await c.post("/api/wish", json={**w, "kind": "kristall", "photos": ids[:1]}, headers=H(1))).json())["ok"]
                # surat: 3 tagacha
                assert (await (await c.post("/api/wish", json={**w, "kind": "surat", "photos": ids}, headers=H(1))).json())["code"] == "media"
                r = await (await c.post("/api/wish", json={**w, "kind": "surat", "photos": ids[1:]}, headers=H(1))).json()
                assert r["ok"]
                svc.open_at = svc.open_at.replace(year=2000)   # ochildi
                st = await (await c.get("/api/state", headers=H(5))).json()
                orn = next(o for o in st["myTree"]["ornaments"] if o["kind"] == "surat")
                assert orn["photos"] == 3 and "album" in orn["perks"]
                for i in range(3):
                    resp = await c.get(f"/api/wish/{r['wish']}/media/photo?i={i}", headers=H(5))
                    assert resp.status == 200
                assert (await c.get(f"/api/wish/{r['wish']}/media/photo?i=3", headers=H(5))).status == 404
                # admin panel: sharlar ro'yxati
                s = await (await c.get("/api/admin/settings", headers=H(1))).json()
                assert sorted(b["kind"] for b in s["balls"]) == sorted(logic.PREMIUM_KINDS)
                assert [b["uzs"] for b in s["balls"]] == sorted(b["uzs"] for b in s["balls"])   # arzonidan qimmatiga and all(b["anim"] for b in s["balls"])
        finally:
            await db.close()

    asyncio.run(run())


def test_new_premium_balls(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Ali"}, headers=H(5))
                for uid in (2, 3):   # boshqa mualliflar — sirli shar uchun «chalg'ituvchi» ismlar
                    await c.post("/api/wish", json={"owner": 5, "kind": "red", "text": "Salom!"}, headers=H(uid))
                w = {"owner": 5, "text": "Baxtli bo'l!"}

                # sirli: ism majburan saqlanadi
                r = await (await c.post("/api/wish", json={**w, "kind": "sirli", "showName": False}, headers=H(1))).json()
                sirli = r["wish"]
                # jamoa: havola beriladi, do'stlar qo'shiladi
                r = await (await c.post("/api/wish", json={**w, "kind": "jamoa"}, headers=H(1))).json()
                assert r["ok"] and "startapp=j" in r["group"] or "start=j" in r["group"]
                code = r["group"].rsplit("=", 1)[1]
                st = await (await c.get(f"/api/state?j={code}", headers=H(4))).json()
                assert st["group"]["to"] == "Ali" and st["group"]["count"] == 0
                assert (await (await c.post("/api/group/join", json={"code": code, "text": "Omad!"}, headers=H(5))).json())["code"] == "owner"
                assert (await (await c.post("/api/group/join", json={"code": code, "text": "Omad!"}, headers=H(1))).json())["code"] == "author"
                r = await (await c.post("/api/group/join", json={"code": code, "text": "Omad tilayman!"}, headers=H(4))).json()
                assert r["ok"] and r["group"]["mine"] == "Omad tilayman!"
                assert (await (await c.post("/api/group/join", json={"code": code, "text": "Yana"}, headers=H(4))).json())["code"] == "joined"
                st = await (await c.get("/api/state?t=5", headers=H(1))).json()
                assert next(o for o in st["view"]["ornaments"] if o["kind"] == "jamoa")["groupCount"] == 1
                # kapsula: sana oralig'i
                first, last = svc.capsule_range()
                assert first == "2099-01-02"
                assert (await (await c.post("/api/wish", json={**w, "kind": "kapsula", "openOn": "2098-05-01"}, headers=H(1))).json())["code"] == "date"
                r = await (await c.post("/api/wish", json={**w, "kind": "kapsula", "openOn": "2099-03-08",
                                                           "riddleQ": "?", "riddleA": "x"}, headers=H(1))).json()
                assert r["ok"]
                # video
                f = FormData()
                f.add_field("type", "video")
                f.add_field("file", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64, filename="v.mp4", content_type="video/mp4")
                up = await (await c.post("/api/media", data=f, headers=H(1))).json()
                assert up["ok"] and up["id"].endswith(".mp4")
                assert (await (await c.post("/api/wish", json={**w, "kind": "naqsh", "video": up["id"]}, headers=H(1))).json())["code"] == "media"
                r = await (await c.post("/api/wish", json={**w, "kind": "video", "video": up["id"]}, headers=H(1))).json()
                video = r["wish"]
                for k in ("bashorat", "pochta", "qor"):
                    assert (await (await c.post("/api/wish", json={**w, "kind": k}, headers=H(1))).json())["ok"]

                # ochilishdan oldin: kapsula sanasi ko'rinadi, video yopiq
                st = await (await c.get("/api/state", headers=H(5))).json()
                kap = next(o for o in st["myTree"]["ornaments"] if o["kind"] == "kapsula")
                assert kap["openOn"] == "2099-03-08" and not kap["riddle"]
                assert (await c.get(f"/api/wish/{video}/media/video", headers=H(5))).status == 404

                svc.open_at = svc.open_at.replace(year=2000)   # ochildi
                monkeypatch.setattr(svc, "today", lambda: "2000-01-01")
                st = await (await c.get("/api/state", headers=H(5))).json()
                orns = {o["kind"]: o for o in st["myTree"]["ornaments"]}
                assert not orns["kapsula"]["open"]   # o'z sanasini kutadi
                assert orns["bashorat"]["fortune"] in logic.FORTUNES
                assert orns["jamoa"]["group"] == [{"name": "User4", "text": "Omad tilayman!"}]
                m = orns["sirli"]["mystery"]
                assert orns["sirli"]["author"] is None and len(m["options"]) == 4 and "User1" in m["options"]
                assert {"User2", "User3"} <= set(m["options"])
                r = await (await c.post(f"/api/wish/{sirli}/guess", json={"name": "User2"}, headers=H(5))).json()
                assert r == {"ok": True, "correct": False, "triesLeft": 2, "author": None}
                r = await (await c.post(f"/api/wish/{sirli}/guess", json={"name": "User1"}, headers=H(5))).json()
                assert r["correct"] and r["author"] == "User1"
                st = await (await c.get("/api/state", headers=H(5))).json()
                orn = next(o for o in st["myTree"]["ornaments"] if o["kind"] == "sirli")
                assert orn["author"] == "User1" and orn["mystery"]["done"]
                assert orns["video"]["video"] and (await c.get(f"/api/wish/{video}/media/video", headers=H(5))).status == 200
                assert (await (await c.post("/api/group/join", json={"code": code, "text": "Kech!"}, headers=H(6))).json())["code"] == "closed"

                # pochta xati bir marta yuboriladi; kapsula o'z kunida
                sent = []

                async def fake_send(uid, text, markup=None):
                    sent.append(text)
                    return True
                monkeypatch.setattr(svc, "send", fake_send)
                await svc._send_letters()
                await svc._send_letters()
                assert len(sent) == 1 and "xat" in sent[0]
                monkeypatch.setattr(svc, "today", lambda: "2099-03-08")
                await svc._send_letters()
                assert len(sent) == 2 and "kapsula" in sent[1].lower()
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert next(o for o in st["myTree"]["ornaments"] if o["kind"] == "kapsula")["open"]
        finally:
            await db.close()

    asyncio.run(run())


def test_sales_features(tmp_path, monkeypatch):
    """Chegirma (faqat birinchi xaridga), istak shari, ijtimoiy isbot, voronka, kim nechta taklif qilgan."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "s.db"))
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
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(5))
                for uid in (6, 7, 8):
                    await c.get("/api/state?t=5", headers=H(uid))

                # istak
                assert not (await (await c.post("/api/tree/want", json={"kind": "yoq"}, headers=H(5))).json())["ok"]
                r = await (await c.post("/api/tree/want", json={"kind": "musiqa"}, headers=H(5))).json()
                assert r["ok"] and r["want"] == "musiqa"
                st = await (await c.get("/api/state?t=5", headers=H(6))).json()
                assert st["view"]["want"] == "musiqa" and st["view"]["proof"] is None and st["sale"] is None

                # chegirma: admin yoqadi
                assert (await c.post("/api/admin/settings", json={"sale": {"pct": 95}}, headers=H(1))).status in (200, 400)
                r = await (await c.post("/api/admin/settings", json={"sale": {"pct": 40, "until": "2098-12-31T23:00", "first": True}},
                                        headers=H(1))).json()
                assert r["ok"]
                st = await (await c.get("/api/state?t=5", headers=H(6))).json()
                assert st["sale"]["pct"] == 40 and st["sale"]["first"]

                await c.post("/api/track", json={"event": "form"}, headers=H(6))
                await c.post("/api/track", json={"event": "form"}, headers=H(6))   # kuniga bir marta hisoblanadi
                await c.post("/api/track", json={"event": "pick", "kind": "kristall"}, headers=H(6))
                await c.post("/api/track", json={"event": "form"}, headers=H(7))

                full = svc.prices["kristall"].uzs
                body = {"owner": 5, "kind": "kristall", "text": "Baxtli bo'ling!"}
                r = await (await c.post("/api/wish", json=body, headers=H(6))).json()
                assert r["ok"] and r["amount"] == svc.discounted(full, 40) < full
                assert await svc.approve_order(r["order"])
                # ikkinchi xarid — chegirmasiz (faqat birinchisiga)
                st = await (await c.get("/api/state?t=5", headers=H(6))).json()
                assert st["sale"] is None
                r2 = await (await c.post("/api/wish", json={**body, "text": "Yana bir tilak!"}, headers=H(6))).json()
                assert r2["ok"] and r2["amount"] == full

                # ijtimoiy isbot do'stlarga ko'rinadi, egasiga emas
                st = await (await c.get("/api/state?t=5", headers=H(7))).json()
                assert st["view"]["proof"]["premium"] == 1 and st["view"]["proof"]["last"]
                assert (await (await c.get("/api/state", headers=H(5))).json())["myTree"].get("proof") is None

                f = await (await c.get("/api/admin/funnel?days=7", headers=H(1))).json()
                assert f["ok"] and f["steps"]["form"] == 2 and f["steps"]["pick"] == 1
                assert f["steps"]["checkout"] == 1 and f["steps"]["paid"] == 1 and f["today"]["count"] == 1
                assert f["top"][0]["kind"] == "kristall"
                assert (await c.get("/api/admin/funnel", headers=H(6))).status == 403

                # kim nechta odam taklif qilgan
                u = await (await c.get("/api/admin/users?sort=inv", headers=H(1))).json()
                assert u["total"] == 1 and u["items"][0]["id"] == 5 and u["items"][0]["invited"] == 3
                u = await (await c.get("/api/admin/users?ref=5", headers=H(1))).json()
                assert u["total"] == 3 and {x["id"] for x in u["items"]} == {6, 7, 8} and u["refName"] == "User5"

                # jami tilaklar: kam bo'lsa ko'rsatilmaydi
                Api.total_cache["at"] = 0.0   # kesh muddati o'tgandek
                monkeypatch.setattr(Api, "total_min", 1)
                assert (await (await c.get("/api/state", headers=H(5))).json())["total"] == await db.total_wishes() >= 1
                await c.post("/api/admin/settings", json={"totalOn": False}, headers=H(1))   # admin o'chirdi
                assert (await (await c.get("/api/state", headers=H(5))).json())["total"] is None
                assert (await (await c.get("/api/admin/settings", headers=H(1))).json())["totalOn"] is False
                await c.post("/api/admin/settings", json={"totalOn": True}, headers=H(1))
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert st["me"]["channel"] == "archam_tilaklar"
                assert (await (await c.post("/api/admin/settings", json={"newsChannel": "x y"}, headers=H(1))).json())["ok"] is False
                await c.post("/api/admin/settings", json={"newsChannel": "https://t.me/yangi_kanal"}, headers=H(1))
                assert (await (await c.post("/api/admin/settings", json={"logChannel": "@archa_log"}, headers=H(1))).json())["ok"]
                assert (await (await c.get("/api/admin/settings", headers=H(1))).json())["logChannel"]
                assert (await (await c.post("/api/admin/log/askadmin", json={}, headers=H(1))).json())["ok"]
                assert (await (await c.get("/api/state", headers=H(5))).json())["me"]["channel"] == "yangi_kanal"
                # tayyor kanal postlari: ro'yxat, qo'lda joylash, avtomatik rejim
                n = await (await c.get("/api/admin/news", headers=H(1))).json()
                assert len(n["items"]) == len(channel_posts.POSTS) and not any(x["sent"] for x in n["items"]) and n["auto"] is False
                assert (await c.get("/api/admin/news", headers=H(6))).status == 403
                assert (await (await c.post("/api/admin/news/askadmin", headers=H(1))).json())["ok"] is True
                # post yozuvchi: faqat kanal postlari ochiq, qolgan hamma narsa yopiq
                assert (await c.get("/api/admin/role", headers=H(7))).status == 403
                assert (await (await c.post("/api/admin/posters", json={"id": "999999"}, headers=H(1))).json())["ok"] is False
                assert (await (await c.post("/api/admin/posters", json={"id": "7"}, headers=H(1))).json())["ok"] is True
                assert (await (await c.get("/api/admin/role", headers=H(7))).json())["role"] == "poster"
                assert (await (await c.get("/api/admin/role", headers=H(1))).json())["role"] == "admin"
                assert (await (await c.get("/api/admin/news", headers=H(7))).json())["ok"] is True
                assert (await (await c.post("/api/admin/news/auto", json={"on": False}, headers=H(7))).json())["ok"] is True
                for path in ("/api/admin/overview", "/api/admin/orders", "/api/admin/settings", "/api/admin/users", "/api/admin/admins"):
                    assert (await c.get(path, headers=H(7))).status == 403, path
                assert (await c.post("/api/admin/settings", json={"totalOn": False}, headers=H(7))).status == 403
                assert (await c.post("/api/admin/posters", json={"id": "8"}, headers=H(7))).status == 403
                assert (await (await c.get("/api/state", headers=H(7))).json())["me"]["poster"] is True
                assert [p["id"] for p in (await (await c.get("/api/admin/admins", headers=H(1))).json())["posters"]] == [7]
                await c.post("/api/admin/posters/7/delete", headers=H(1))
                # panel orqali qo'shilgan admin: cheklar va moliya yopiq, faqat bosh admin ko'radi
                await svc.set_admins(frozenset({6}))
                assert (await (await c.get("/api/admin/role", headers=H(6))).json())["boss"] is False
                assert (await (await c.get("/api/admin/role", headers=H(1))).json())["boss"] is True
                for path in ("/api/admin/finance", "/api/admin/orders", "/api/admin/funnel", "/api/admin", "/api/admin/finance/day"):
                    assert (await c.get(path, headers=H(6))).status == 403, path
                assert (await c.get("/api/admin/receipt/1", headers=H(6))).status == 403
                ov = await (await c.get("/api/admin/overview", headers=H(6))).json()
                assert ov["ok"] and ov["boss"] is False and ov["stats"]["uzs"] == 0
                assert (await c.get("/api/admin/finance", headers=H(1))).status == 200
                assert (await (await c.get("/api/admin/overview", headers=H(1))).json())["boss"] is True
                await svc.set_admins(frozenset())
                assert (await c.get("/api/admin/news", headers=H(7))).status == 403
                assert (await c.post("/api/admin/news/askadmin", headers=H(6))).status == 403
                assert (await (await c.post("/api/admin/news/3/send", headers=H(1))).json())["ok"] is True
                n = await (await c.get("/api/admin/news", headers=H(1))).json()
                assert [x["id"] for x in n["items"] if x["sent"]] == [3]
                assert (await (await c.post("/api/admin/news/99/send", headers=H(1))).json())["ok"] is False
                assert (await (await c.post("/api/admin/settings", json={"newsHour": 30}, headers=H(1))).json())["ok"] is False
                # post matnini tahrirlash: **qalin** → <b>, asl holiga qaytarish, uzunlik chegarasi
                n = await (await c.get("/api/admin/news", headers=H(1))).json()
                assert n["items"][0]["raw"].startswith("🎄 **Do'stlaringiz tilaklari")
                r = await (await c.post("/api/admin/news/1/edit", json={"text": "**Yangi** matn <x>", "button": "Och"}, headers=H(1))).json()
                assert r["ok"] is True
                n = await (await c.get("/api/admin/news", headers=H(1))).json()
                one = n["items"][0]
                assert one["text"] == "<b>Yangi</b> matn &lt;x&gt;" and one["button"] == "Och" and one["edited"] is True
                assert one["raw"] == "**Yangi** matn <x>"
                assert (await (await c.post("/api/admin/news/1/edit", json={"text": "a" * 1100, "button": "Och"}, headers=H(1))).json())["ok"] is False
                assert (await (await c.post("/api/admin/news/1/edit", json={"text": "", "button": "Och"}, headers=H(1))).json())["ok"] is False
                await c.post("/api/admin/news/1/edit", json={"reset": True}, headers=H(1))
                n = await (await c.get("/api/admin/news", headers=H(1))).json()
                assert n["items"][0]["edited"] is False and n["items"][0]["button"] == "🎄 Archa ochish — bepul"
                await c.post("/api/admin/settings", json={"newsAuto": True, "newsHour": 9}, headers=H(1))
                st = await (await c.get("/api/admin/settings", headers=H(1))).json()
                assert st["newsAuto"] is True and st["newsHour"] == 9
                monkeypatch.setattr(Api, "total_min", 500)
                assert (await (await c.get("/api/state", headers=H(5))).json())["total"] is None

                # chegirmani o'chirish
                await c.post("/api/admin/settings", json={"sale": {"pct": 0}}, headers=H(1))
                assert (await (await c.get("/api/state?t=5", headers=H(8))).json())["sale"] is None
        finally:
            await db.close()

    asyncio.run(run())


def test_admin_grants(tmp_path, monkeypatch):
    """Admin bloggerga premium shar sovg'a qiladi: paketga qo'shiladi, to'lovsiz osiladi, qaytarib olinadi."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "g.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(5))
                await c.get("/api/state?t=5", headers=H(9))
                await db.conn.execute("UPDATE users SET username = 'blogerjon' WHERE user_id = 9")
                await db.conn.commit()

                assert (await c.get("/api/admin/grants", headers=H(9))).status == 403
                bad = await (await c.post("/api/admin/grant", json={"user": "@yoq", "items": {"yulduz": 1}}, headers=H(1))).json()
                assert not bad["ok"]
                bad = await (await c.post("/api/admin/grant", json={"user": "9", "items": {"red": 2}}, headers=H(1))).json()
                assert not bad["ok"]
                r = await (await c.post("/api/admin/grant", json={"user": "https://t.me/Blogerjon",
                                                                   "items": {"yulduz": 2, "salyut": 1, "red": 5},
                                                                   "note": "Instagram video"}, headers=H(1))).json()
                assert r["ok"] and r["total"] == 3
                assert await db.credits(9) == {"yulduz": 2, "salyut": 1}

                # bloger to'lovsiz osadi
                w = await (await c.post("/api/wish", json={"owner": 5, "kind": "yulduz", "text": "Baxtli bo'ling!",
                                                            "pay": "credit"}, headers=H(9))).json()
                assert w["ok"] and w["credits"] == {"yulduz": 1, "salyut": 1}

                g = await (await c.get("/api/admin/grants", headers=H(1))).json()
                item = g["items"][0]
                assert item["note"] == "Instagram video" and item["used"] == 1 and item["left"] == 2
                assert len(g["kinds"]) >= 14

                rv = await (await c.post(f"/api/admin/grant/{item['id']}/revoke", json={}, headers=H(1))).json()
                assert rv["ok"] and rv["taken"] == 2 and await db.credits(9) == {}
                again = await (await c.post(f"/api/admin/grant/{item['id']}/revoke", json={}, headers=H(1))).json()
                assert not again["ok"]
        finally:
            await db.close()

    asyncio.run(run())


def test_reject_reasons(tmp_path, monkeypatch):
    """Rad etishda sabab tanlanadi: odamga mos, premiumga undovchi xabar va tugmalar boradi."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "r.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")
    monkeypatch.setenv("WEBAPP_URL", "https://archa.example")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        sent = []

        async def fake_send(uid, text, markup=None):
            sent.append((uid, text, markup))
            return True
        svc.send = fake_send
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(5))
                body = {"owner": 5, "kind": "kristall", "text": "Baxtli bo'ling!"}
                o1 = (await (await c.post("/api/wish", json=body, headers=H(6))).json())["order"]
                o2 = (await (await c.post("/api/wish", json=body, headers=H(6))).json())["order"]
                o3 = (await (await c.post("/api/wish", json=body, headers=H(6))).json())["order"]

                r = await (await c.post(f"/api/admin/order/{o1}", json={"decision": "no", "reason": "amount"}, headers=H(1))).json()
                assert r["ok"]
                uid, text, kb = sent[-1]
                assert uid == 6 and "Kristall o'yinchoq" in text and "so'm" in text and "paket" in text
                btns = [b for row in kb.inline_keyboard for b in row]
                assert "?t=5" in btns[0].web_app.url and btns[1].url == "https://t.me/alisheranvar"

                await c.post(f"/api/admin/order/{o2}", json={"decision": "no", "reason": "other", "note": "Karta <egasi>"}, headers=H(1))
                assert "Karta &lt;egasi&gt;" in sent[-1][1] and "Malika" in sent[-1][1]

                # username o'chirilsa — faqat «Qayta urinish»
                assert (await (await c.post("/api/admin/settings", json={"support": ""}, headers=H(1))).json())["ok"]
                assert not (await (await c.post("/api/admin/settings", json={"support": "a b"}, headers=H(1))).json())["ok"]
                await c.post(f"/api/admin/order/{o3}", json={"decision": "no"}, headers=H(1))
                assert "pul tushmadi" in sent[-1][1] and len(sent[-1][2].inline_keyboard[0]) == 1
        finally:
            await db.close()

    asyncio.run(run())


def test_subscription_gate(tmp_path, monkeypatch):
    """Majburiy kanalga obuna bo'lmagan odam ilovada hech narsani ko'rmaydi (archalar ham)."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "sub.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        from archa.service import Channel
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        subscribed = {5}

        async def missing(uid, fresh=False):
            return [] if uid in subscribed else [Channel("@kanal", "Kanal", "https://t.me/kanal")]
        svc.missing_channels = missing
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(5))
                st = await (await c.get("/api/state?t=5", headers=H(6))).json()
                assert st["ok"] and st["sub"]["tree"] == "Malika" and st["sub"]["channels"][0]["title"] == "Kanal"
                assert "view" not in st and "myTree" not in st
                st = await (await c.get("/api/state", headers=H(6))).json()
                assert st["sub"]["tree"] is None
                subscribed.add(6)
                st = await (await c.get("/api/state?t=5", headers=H(6))).json()
                assert "sub" not in st and st["view"]["title"] == "Malika"
        finally:
            await db.close()

    asyncio.run(run())


def test_not_a_receipt(tmp_path, monkeypatch):
    """«Bu chek emas»: yumshoq xabar; 2 martadan keyin kartaga to'lov bir kunga yopiladi."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "nr.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        sent = []

        async def fake_send(uid, text, markup=None):
            sent.append(text)
            return True
        svc.send = fake_send
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(5))
                body = {"owner": 5, "kind": "kristall", "text": "Baxtli bo'ling!"}
                for _ in range(2):
                    r = await (await c.post("/api/wish", json=body, headers=H(6))).json()
                    assert r["ok"] and r["card"]
                    await c.post(f"/api/admin/order/{r['order']}", json={"decision": "no", "reason": "notreceipt"}, headers=H(1))
                    assert "bu chek emas" in sent[-1] and "Malika" in sent[-1]
                r = await (await c.post("/api/wish", json=body, headers=H(6))).json()
                assert not r["ok"] and r["code"] == "card"
                # boshqa odamga ta'sir qilmaydi
                assert (await (await c.post("/api/wish", json=body, headers=H(7))).json())["card"]
        finally:
            await db.close()

    asyncio.run(run())


def test_card_brand_and_bundles(tmp_path, monkeypatch):
    """Karta turi (Uzcard/Humo) va aralash to'plam: sotib olinadi, tasdiqlangach har bir shar hisobga tushadi."""
    from archa.logic import card_brand
    assert card_brand("8600 1234 5678 9012") == "uzcard"
    assert card_brand("5614 6821 1591 4998") == "uzcard"
    assert card_brand("9860 1234 5678 9012") == "humo"
    assert card_brand("4111 1111 1111 1111") == ""
    assert card_brand("4111 1111 1111 1111", "humo") == "humo"

    monkeypatch.setenv("DB_PATH", str(tmp_path / "b.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "9860 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        sent = []

        async def fake_send(uid, text, markup=None):
            sent.append(text)
            return True
        svc.send = fake_send
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                st = await (await c.get("/api/state", headers=H(6))).json()
                bundles = st["catalog"]["bundles"]
                assert [b["id"] for b in bundles] == ["dost", "katta"]
                dost = bundles[0]
                assert dost["qty"] == 5 and dost["uzs"] < dost["full"]
                r = await (await c.post("/api/pack", json={"pack": "b-dost"}, headers=H(6))).json()
                assert r["ok"] and r["card"]["brand"] == "humo" and r["amount"] == dost["uzs"]
                adm = await (await c.get("/api/admin", headers=H(1))).json()
                assert adm["ok"]
                assert await svc.approve_order(r["order"])
                st = await (await c.get("/api/state", headers=H(6))).json()
                assert st["me"]["credits"] == {"naqsh": 2, "kristall": 2, "musiqa": 1}
                assert "Do'stlar to'plami" in sent[-1]

                # admin: karta turini qo'lda tanlash va to'plamlarni saqlash
                await c.post("/api/admin/settings", json={"cardType": "uzcard"}, headers=H(1))
                s = await (await c.get("/api/admin/settings", headers=H(1))).json()
                assert s["cardType"] == "uzcard" and s["cardBrand"] == "uzcard"
                bad = await (await c.post("/api/admin/bundles", json={"bundles": [{"id": "x", "title": "", "items": {}, "uzs": 0}]}, headers=H(1))).json()
                assert not bad["ok"]
                good = await (await c.post("/api/admin/bundles", json={"bundles": [
                    {"id": "mini", "title": "Mini", "items": {"yurak": 2}, "uzs": 9000}]}, headers=H(1))).json()
                assert good["ok"]
                st = await (await c.get("/api/state", headers=H(6))).json()
                assert [b["id"] for b in st["catalog"]["bundles"]] == ["mini"]
                assert not (await (await c.post("/api/pack", json={"pack": "b-dost"}, headers=H(6))).json())["ok"]
        finally:
            await db.close()

    asyncio.run(run())


def test_theme_bundles(tmp_path, monkeypatch):
    """Bezak to'plami: odamda yo'q premium bezaklar chegirma bilan, tasdiqlangach hammasi uniki."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "tb.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        sent = []

        async def fake_send(uid, text, markup=None):
            sent.append(text)
            return True
        svc.send = fake_send
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Vali"}, headers=H(5))
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert st["catalog"]["themeBundles"] == {"tree": 30, "bg": 30, "all": 45}
                prem = [f"{p}:{x['id']}" for p in ("tree", "bg") for x in st["catalog"]["themes"][p] if x["premium"]]
                full = sum(svc.prices[x].uzs for x in prem)
                # bittasini oldin sotib olgan — to'plam narxi qolganlaridan
                r = await (await c.post("/api/theme", json={"item": prem[0]}, headers=H(5))).json()
                assert await svc.approve_order(r["order"])
                r = await (await c.post("/api/theme", json={"item": "all:all", "apply": [prem[1]]}, headers=H(5))).json()
                rest = full - svc.prices[prem[0]].uzs
                assert r["ok"] and r["amount"] == int(rest * 0.55 / 1000 + 0.5) * 1000
                assert await svc.approve_order(r["order"])
                st = await (await c.get("/api/state", headers=H(5))).json()
                assert set(st["me"]["themes"]) == set(prem)
                assert prem[1].split(":")[1] in st["myTree"]["theme"].values()
                assert "Hammasi birga" in sent[-1]
                r = await (await c.post("/api/theme", json={"item": "all:tree"}, headers=H(5))).json()
                assert r["code"] == "owned"
                # admin chegirmani o'zgartiradi
                assert (await (await c.post("/api/admin/settings", json={"themePct": {"all": 50}}, headers=H(1))).json())["ok"]
                assert not (await (await c.post("/api/admin/settings", json={"themePct": {"all": 95}}, headers=H(1))).json())["ok"]
                st = await (await c.get("/api/state", headers=H(6))).json()
                assert st["catalog"]["themeBundles"]["all"] == 50
        finally:
            await db.close()

    asyncio.run(run())


def test_story_image(tmp_path, monkeypatch):
    """Story rasmi: 1080×1920 JPEG, keshlanadi; nom o'zgarsa qayta chiziladi."""
    from archa.share import story_title
    assert story_title("Malika") == "Malikaning archasi"
    assert story_title("Bizning archa") == "Bizning archa"
    monkeypatch.setenv("DB_PATH", str(tmp_path / "s.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "archam_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                assert (await c.get("/story/5.jpg")).status == 404
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(5))
                await c.post("/api/wish", json={"owner": 5, "kind": "red", "text": "Baxtli bo'ling!"}, headers=H(6))
                r = await c.get("/story/5.jpg")
                assert r.status == 200 and r.content_type == "image/jpeg"
                from PIL import Image
                import io as _io
                assert Image.open(_io.BytesIO(await r.read())).size == (1080, 1920)
                files = list((tmp_path / "story").glob("5-*.jpg"))
                assert len(files) == 1
                await c.get("/story/5.jpg")
                assert list((tmp_path / "story").glob("5-*.jpg")) == files   # keshdan
                assert (await (await c.post("/api/track", json={"event": "story"}, headers=H(5))).json())["ok"]
                r = await c.get("/card/5.jpg")   # «Do'stlarga yuborish» rasmi
                assert r.status == 200 and r.content_type == "image/jpeg"
                assert Image.open(_io.BytesIO(await r.read())).size == (1080, 1240)
                assert len(list((tmp_path / "card").glob("5-*.jpg"))) == 1
                assert (await c.get("/card/7.jpg")).status == 404
                assert svc.own_link() == "https://t.me/archam_bot?start=new" or svc.own_link().startswith("https://t.me/archam_bot/")
        finally:
            await db.close()

    asyncio.run(run())


def test_referral_regions_letter(tmp_path, monkeypatch):
    """Do'st chaqirish (10 ta — 1 shar), viloyat reytingi, o'zimga maktub, kanal posti."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "r.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "archam_bot")
        await svc.load_settings()
        assert svc.regions_on is False   # konkurs bekor qilingan — standart holatda o'chiq
        await svc.set_regions_on(True)   # admin paneldan qayta yoqilgan holat
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(1))
                st = await (await c.get("/api/state", headers=H(1))).json()
                assert st["me"]["ref"]["goal"] == 10 and st["me"]["ref"]["avail"] == 0
                assert st["me"]["letter"] is None and st["me"]["letterAt"].startswith("2099-12-31T23:59")
                # 10 do'st 1-ning archasi orqali kirib, o'z archasini ochadi
                for uid in range(100, 110):
                    await c.get("/api/state?t=1", headers=H(uid))
                    if uid < 109:
                        await c.post("/api/tree", json={"title": f"D{uid}"}, headers=H(uid))
                r = await (await c.get("/api/ref", headers=H(1))).json()
                assert r["ref"]["count"] == 9 and r["ref"]["avail"] == 0
                assert not (await (await c.post("/api/ref/claim", json={"kind": "kristall"}, headers=H(1))).json())["ok"]
                await c.post("/api/tree", json={"title": "D109"}, headers=H(109))
                await c.post("/api/tree", json={"title": "D109 yangi"}, headers=H(109))   # qayta nomlash — hisob emas
                r = await (await c.get("/api/ref", headers=H(1))).json()
                assert r["ref"]["count"] == 10 and r["ref"]["avail"] == 1 and len(r["ref"]["friends"]) == 10
                assert not (await (await c.post("/api/ref/claim", json={"kind": "yulduz"}, headers=H(1))).json())["ok"]
                r = await (await c.post("/api/ref/claim", json={"kind": "kristall"}, headers=H(1))).json()
                assert r["ok"] and r["credits"]["kristall"] == 1 and r["ref"]["avail"] == 0
                assert not (await (await c.post("/api/ref/claim", json={"kind": "naqsh"}, headers=H(1))).json())["ok"]

                # viloyatlar: 1 — Samarqand, 100 — Andijon; tilaklar ochko beradi
                assert not (await (await c.post("/api/region", json={"region": "mars"}, headers=H(1))).json())["ok"]
                await c.post("/api/region", json={"region": "samarqand"}, headers=H(1))
                await c.post("/api/region", json={"region": "andijon"}, headers=H(100))
                await c.post("/api/wish", json={"owner": 1, "kind": "red", "text": "Baxtli bo'ling!"}, headers=H(101))
                await c.post("/api/wish", json={"owner": 1, "kind": "red", "text": "Omad!"}, headers=H(102))
                await c.post("/api/wish", json={"owner": 100, "kind": "red", "text": "Salom!"}, headers=H(101))
                g = await (await c.get("/api/regions", headers=H(1))).json()
                assert g["board"][0]["id"] == "samarqand" and g["board"][0]["points"] == 2 and g["mine"] == 2
                assert g["board"][1]["id"] == "andijon" and len(g["board"]) == 14   # chet el reytingda yo'q

                # shaxslar bellashuvi: bepul — faqat archasi bor do'stdan; premium — narxidan (25 000 → 13)
                await c.get("/api/state?t=100", headers=H(300))
                await c.post("/api/wish", json={"owner": 100, "kind": "red", "text": "Soxta akkaunt"}, headers=H(300))
                await db.add_wish(100, 103, {"author_name": "D", "kind": "kaptar", "premium": True, "text": "Seni sevaman"})
                k = await (await c.get("/api/contest", headers=H(1))).json()
                assert [(x["id"], x["points"]) for x in k["top"]] == [(100, 14), (1, 2)]
                assert k["me"]["place"] == 2 and k["me"]["gap"] == 13 and k["top"][0]["name"] == "User100"
                assert {"uzs": 25000, "pts": 13} in k["tiers"] and k["prizes"]
                k2 = await (await c.get("/api/contest?offset=1", headers=H(1))).json()
                assert k2["offset"] == 1 and [x["place"] for x in k2["top"]] == [2] and k2["top"][0]["me"]
                assert logic.short_name("Dilnoza Rahimova") == "Dilnoza R." and logic.wish_points(29900) == 15
                await svc._broadcast_open()

                # o'zimga maktub: bitta, qisqasi rad
                assert not (await (await c.post("/api/letter", json={"text": "qisqa"}, headers=H(1))).json())["ok"]
                r = await (await c.post("/api/letter", json={"text": "Salom, kelajakdagi men! Orzularing ushaldimi?"},
                                        headers=H(1))).json()
                assert r["ok"] and r["letter"]["at"].startswith("2099-12-31T18:59")
                assert (await (await c.post("/api/letter", json={"text": "Ikkinchi xat bo'lmaydi-da"},
                                            headers=H(1))).json())["code"] == "exists"
                assert not await db.due_letters("2099-12-31T18:58:00+00:00")
                assert len(await db.due_letters("2099-12-31T19:00:00+00:00")) == 1
                await db.conn.execute("UPDATE letters SET deliver_at = '2000-01-01T00:00:00+00:00'")
                await svc._send_self_letters()
                assert (await db.letter(1))["sent"] == 1

                # kanal: dev rejimda post yoziladi
                assert (await (await c.post("/api/channel", headers=H(1))).json())["ok"]
                assert await svc.post_tree(1, -1001, None) == "ok"
                assert len(await db.channel_posts(1)) == 1
                assert "Malikaning archasi" in svc.post_caption("Malika", 3)
        finally:
            await db.close()

    asyncio.run(run())


def test_romantic_balls(tmp_path, monkeypatch):
    """Juftliklar: maktubga javob, uzuk savoli, medalyon tarixi, «Ikkimiz» (2 kishi)."""
    import io
    from PIL import Image
    monkeypatch.setenv("DB_PATH", str(tmp_path / "rom.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")

    def jpg():
        buf = io.BytesIO()
        Image.new("RGB", (40, 40), (200, 30, 30)).save(buf, "JPEG")
        return buf.getvalue()

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        sent = []

        async def spy(uid, text, markup=None):
            sent.append((uid, text))
            return True
        svc.send = spy
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(5))
                await c.post("/api/tree", json={"title": "Aziz"}, headers=H(1))
                w = {"owner": 5, "text": "Seni sevaman!"}
                # uzuk: savol va ikkita turli javob shart
                assert (await (await c.post("/api/wish", json={**w, "kind": "uzuk", "askQ": "Qayerga boramiz?",
                                                               "askA": ["Samarqand", ""]}, headers=H(1))).json())["code"] == "ask"
                ring = await (await c.post("/api/wish", json={**w, "kind": "uzuk", "askQ": "Qayerga boramiz?",
                                                              "askA": ["Samarqand", "Dengizga"]}, headers=H(1))).json()
                assert ring["ok"]
                letter = await (await c.post("/api/wish", json={**w, "kind": "maktub"}, headers=H(1))).json()
                assert letter["ok"]
                # medalyon: suratsiz bo'lmaydi, 5 tagacha
                assert (await (await c.post("/api/wish", json={**w, "kind": "medalyon", "timeline": []}, headers=H(1))).json())["code"] == "timeline"
                ids = []
                for _ in range(2):
                    f = FormData()
                    f.add_field("type", "photo")
                    f.add_field("file", jpg(), filename="s.jpg", content_type="image/jpeg")
                    ids.append((await (await c.post("/api/media", data=f, headers=H(1))).json())["id"])
                loc = await (await c.post("/api/wish", json={**w, "kind": "medalyon", "timeline": [
                    {"photo": ids[0], "date": "2023-05-12", "caption": "Birinchi uchrashuv"},
                    {"photo": ids[1], "date": "", "caption": ""}]}, headers=H(1))).json()
                assert loc["ok"]
                # ikkimiz: faqat bitta juft qo'shiladi
                duo = await (await c.post("/api/wish", json={**w, "kind": "ikkimiz"}, headers=H(1))).json()
                assert duo["ok"] and duo["group"]
                wish = await db.wish(duo["wish"])
                code = wish["group_code"]
                assert (await (await c.post("/api/group/join", json={"code": code, "text": "Men ham!"}, headers=H(2))).json())["ok"]
                r = await (await c.post("/api/group/join", json={"code": code, "text": "Men ham!"}, headers=H(3))).json()
                assert r["code"] == "full"

                # ochilmaguncha javob yozib/tanlab bo'lmaydi
                assert (await c.post(f"/api/wish/{ring['wish']}/pick", json={"n": 1}, headers=H(5))).status == 404
                svc.open_at = svc.open_at.replace(year=2000)
                st = await (await c.get("/api/state", headers=H(5))).json()
                orns = {o["kind"]: o for o in st["myTree"]["ornaments"]}
                assert orns["uzuk"]["ask"] == {"q": "Qayerga boramiz?", "a": ["Samarqand", "Dengizga"], "pick": 0}
                assert orns["maktub"]["canReply"] and orns["maktub"]["reply"] is None
                assert orns["medalyon"]["photos"] == 2 and orns["medalyon"]["story"][0] == {"d": "2023-05-12", "c": "Birinchi uchrashuv"}
                assert orns["ikkimiz"]["group"][0]["text"] == "Men ham!"
                assert (await c.get(f"/api/wish/{loc['wish']}/media/photo?i=1", headers=H(5))).status == 200

                # uzuk: egasi tanlaydi — muallifga xabar, ikkinchi marta yo'q
                assert (await (await c.post(f"/api/wish/{ring['wish']}/pick", json={"n": 3}, headers=H(5))).json())["code"] == "pick"
                assert (await (await c.post(f"/api/wish/{ring['wish']}/pick", json={"n": 2}, headers=H(5))).json())["ok"]
                assert sent[-1][0] == 1 and "Dengizga" in sent[-1][1]
                assert (await (await c.post(f"/api/wish/{ring['wish']}/pick", json={"n": 1}, headers=H(5))).json())["code"] == "done"
                assert (await c.post(f"/api/wish/{ring['wish']}/pick", json={"n": 1}, headers=H(7))).status == 404
                # muallif tanlangan javobni ko'radi
                v = await (await c.get("/api/state?t=5", headers=H(1))).json()
                assert any(o.get("picked") == "Dengizga" for o in v["view"]["ornaments"])

                # maktub: bir marta javob — muallif archasiga maktub bo'lib osiladi
                r = await (await c.post(f"/api/wish/{letter['wish']}/reply", json={"text": "Men ham seni!"}, headers=H(5))).json()
                assert r["ok"] and r["hung"]
                assert (await (await c.post(f"/api/wish/{letter['wish']}/reply", json={"text": "Yana"}, headers=H(5))).json())["code"] == "done"
                mine = await (await c.get("/api/state", headers=H(1))).json()
                back = next(o for o in mine["myTree"]["ornaments"] if o["kind"] == "maktub")
                assert back["text"] == "Men ham seni!" and back["isReply"] and not back["canReply"]
                assert (await (await c.post(f"/api/wish/{back['id']}/reply", json={"text": "Uchinchi"}, headers=H(1))).json())["code"] == "done"
                # muallifning archasi yo'q — javob bot orqali boradi
                await c.post("/api/tree", json={"title": "Zarina"}, headers=H(6))
                svc.open_at = svc.open_at.replace(year=2099)
                l2 = await (await c.post("/api/wish", json={"owner": 6, "kind": "maktub", "text": "Salom!"}, headers=H(1))).json()
                await db.conn.execute("DELETE FROM trees WHERE owner_id = 1")
                await db.conn.commit()
                svc.open_at = svc.open_at.replace(year=2000)
                r = await (await c.post(f"/api/wish/{l2['wish']}/reply", json={"text": "Rahmat!"}, headers=H(6))).json()
                assert r["ok"] and not r["hung"] and sent[-1][0] == 1 and "Rahmat!" in sent[-1][1]
        finally:
            await db.close()

    asyncio.run(run())


def test_finance_and_ad_links(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "f.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")
    assert logic.ad_source("ad7") == "ad7" and logic.ad_source("t5") is None and logic.ad_source("ad") is None
    assert logic.ad_roi(200, 246) == 23 and logic.ad_roi(0, 5) is None

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                assert (await c.post("/api/admin/expense", json={"amount": 5, "cat": "server"}, headers=H(5))).status == 403
                bad = await (await c.post("/api/admin/expense", json={"amount": "0", "cat": "server"}, headers=H(1))).json()
                assert not bad["ok"]
                r = await (await c.post("/api/admin/expense", json={"amount": "20 000", "cat": "reklama",
                                                                    "note": "@kanal"}, headers=H(1))).json()
                ad = r["expense"]
                assert ad["amount"] == 20000 and ad["link"].endswith(f"start=ad{ad['id']}") and ad["joined"] == 0
                srv = (await (await c.post("/api/admin/expense", json={"amount": 5000, "cat": "server"}, headers=H(1))).json())["expense"]
                assert "link" not in srv

                # reklama havolasi orqali yangi odam keldi, archa ochdi va to'ladi
                await c.get("/api/state", headers={"Authorization": "dev 9:Reklamadan", "X-Dev-Start": f"ad{ad['id']}"})
                await c.post("/api/tree", json={"title": "Sardor"}, headers=H(9))
                o = await (await c.post("/api/theme", json={"item": "bg:kamin"}, headers=H(9))).json()
                assert await svc.approve_order(o["order"])
                # Vali (reklamadan emas) reklamadan kelgan odamning archasiga premium sovg'a oldi — reklamaga yoziladi
                await c.get("/api/state?t=9", headers=H(10))
                w = await (await c.post("/api/wish", json={"owner": 9, "kind": "kristall", "text": "Baxtli bo'ling!"},
                                        headers=H(10))).json()
                assert await svc.approve_order(w["order"])
                gift = svc.prices["kristall"].uzs
                # eski foydalanuvchi havolani keyin bossa — reklamaga yozilmaydi
                await c.get("/api/state", headers=H(1))
                await c.get("/api/state", headers={"Authorization": "dev 1:Admin", "X-Dev-Start": f"ad{ad['id']}"})

                f = await (await c.get("/api/admin/finance", headers=H(1))).json()
                paid = (await db.stats())["uzs"]
                assert f["income"] == paid and f["expense"] == 25000 and f["profit"] == paid - 25000
                a = f["ads"][0]
                assert a["joined"] == 1 and a["trees"] == 1 and a["paid"] == 2 and a["revenue"] == paid
                assert a["treeRev"] == gift and a["selfRev"] == paid - gift
                assert a["perUser"] == 20000 and a["roi"] == logic.ad_roi(20000, paid)
                assert [x["id"] for x in f["other"]] == [srv["id"]] and len(f["daily"]) == 14
                assert f["daily"][-1]["expense"] == 25000 and f["daily"][-1]["income"] == paid
                assert (await (await c.get("/api/admin/overview", headers=H(1))).json())["expense"] == 25000
                u = await (await c.get(f"/api/admin/users?src=ad{ad['id']}", headers=H(1))).json()
                assert [x["id"] for x in u["items"]] == [9] and u["total"] == 1 and u["src"]["title"] == "@kanal"
                assert u["items"][0]["treePaid"] == gift and u["items"][0]["paid"] == paid - gift and "daily" not in u

                assert (await (await c.post(f"/api/admin/expense/{srv['id']}/delete", json={}, headers=H(1))).json())["ok"]
                f = await (await c.get("/api/admin/finance?days=7", headers=H(1))).json()
                assert f["expense"] == 20000 and len(f["daily"]) == 7 and not f["other"]
        finally:
            await db.close()

    asyncio.run(run())


def test_gift_boxes(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "b.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")
    assert logic.box_gift(20)[1] == "Sport mashina" and logic.box_gift(21) is None and logic.box_gift("x") is None
    assert logic.box_price(25) == 79900 and logic.box_points(0) >= 2

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Malika"}, headers=H(5))
                st = await (await c.get("/api/state", headers=H(6))).json()
                assert len(st["catalog"]["boxes"]["gifts"]) == 30
                assert (await (await c.post("/api/box", json={"owner": 5, "gift": 20}, headers=H(5))).json())["code"] == "self"
                assert (await (await c.post("/api/box", json={"owner": 5, "gift": 21}, headers=H(6))).json())["code"] == "gift"
                r = await (await c.post("/api/box", json={"owner": 5, "gift": 20, "note": "Orzularingga yet!"},
                                        headers=H(6))).json()
                assert r["ok"] and r["amount"] == 39900 and "Sport mashina" in r["title"]
                assert await svc.approve_order(r["order"])
                assert await svc.approve_order(r["order"]) is False
                # yuboruvchi o'z qutisini ko'radi, begona — faqat rangini
                v6 = (await (await c.get("/api/state?t=5", headers=H(6))).json())["view"]["boxes"]
                assert v6[0]["mine"] and v6[0]["title"] == "Sport mashina" and v6[0]["tier"] == "t4"
                v7 = (await (await c.get("/api/state?t=5", headers=H(7))).json())["view"]["boxes"]
                assert "gift" not in v7[0] and "from" not in v7[0]
                mine = (await (await c.get("/api/state", headers=H(5))).json())["myTree"]["boxes"]
                assert mine[0]["from"] and "gift" not in mine[0] and not mine[0]["canOpen"]
                # bellashuv: quti ochko beradi
                board, _ = await svc.contest_board()
                assert board[0]["id"] == 5 and board[0]["points"] == logic.box_points(20)
                # 1-yanvargacha ochilmaydi
                bid = mine[0]["id"]
                assert (await (await c.post(f"/api/box/{bid}/open", headers=H(5))).json())["code"] == "early"
                assert (await c.post(f"/api/box/{bid}/open", headers=H(6))).status == 404
                from datetime import datetime, timezone
                svc.open_at = datetime(2000, 1, 1, tzinfo=timezone.utc)
                o = await (await c.post(f"/api/box/{bid}/open", headers=H(5))).json()
                assert o["box"]["title"] == "Sport mashina" and o["box"]["note"] == "Orzularingga yet!"
                mine = (await (await c.get("/api/state", headers=H(5))).json())["myTree"]["boxes"]
                assert mine[0]["opened"] and mine[0]["gift"] == 20
                assert (await (await c.post("/api/box", json={"owner": 5, "gift": 0}, headers=H(6))).json())["code"] == "closed"
        finally:
            await db.close()

    asyncio.run(run())


def test_tabriknoma_in_bot(tmp_path, monkeypatch):
    """Tabriknoma botning o'zida: dizayn → ism → tayyor matn → imzo → rasm; premium — to'lovdan keyin."""
    import datetime as dt

    from aiogram import Bot, Dispatcher
    from aiogram.client.session.base import BaseSession
    from aiogram.methods import AnswerCallbackQuery, SendMessage, SendPhoto
    from aiogram.types import CallbackQuery, Chat, Message, Update, User

    from archa.bot import router
    from archa.tabrik import router as tab_router

    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")
    monkeypatch.setenv("ADMIN_IDS", "1")
    monkeypatch.setenv("WEBAPP_URL", "https://archa.test")
    sent = []

    class Fake(BaseSession):
        async def make_request(self, bot, method, timeout=None):
            sent.append(method)
            if isinstance(method, (SendMessage, SendPhoto)):
                return Message(message_id=len(sent), date=dt.datetime.now(), chat=Chat(id=method.chat_id, type="private"))
            return True

        async def stream_content(self, *a, **k):
            yield b""

        async def close(self):
            pass

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        bot = Bot("1:x", session=Fake())
        svc = Service(bot, db, config, "test_bot")
        Api(svc)   # svc.payments ulanadi
        dp = Dispatcher()
        dp["svc"] = svc
        dp.include_router(tab_router)
        dp.include_router(router)
        n = [0]
        user = User(id=7, is_bot=False, first_name="Alisher")
        chat = Chat(id=7, type="private")

        async def text(t):
            n[0] += 1
            msg = Message(message_id=n[0], date=dt.datetime.now(), chat=chat, from_user=user, text=t)
            await dp.feed_update(bot, Update(update_id=n[0], message=msg))

        async def tap(data):
            n[0] += 1
            msg = Message(message_id=n[0], date=dt.datetime.now(), chat=chat, from_user=user)
            cq = CallbackQuery(id=str(n[0]), from_user=user, chat_instance="c", data=data, message=msg)
            await dp.feed_update(bot, Update(update_id=n[0], callback_query=cq))

        def last(kind):
            return [m for m in sent if isinstance(m, kind)][-1]

        try:
            await text("/start")
            kb = last(SendMessage).reply_markup.inline_keyboard
            assert any(b.callback_data == "tab:new" for row in kb for b in row)
            assert "tabriknoma" in last(SendMessage).text

            await tap("tab:new")
            assert "Tabriknoma yasash" in last(SendPhoto).caption
            await tap("tab:bg:sodda_krem")
            assert "kimga" in last(SendMessage).text
            await text("Onajon")
            await tap("tab:tx:ona")
            assert "Imzo" in last(SendMessage).text
            photos = len([m for m in sent if isinstance(m, SendPhoto)])
            await tap("tab:sg:me")
            card = last(SendPhoto)
            assert len([m for m in sent if isinstance(m, SendPhoto)]) == photos + 1
            assert "Onajon" in card.caption
            assert card.reply_markup.inline_keyboard[0][0].url == "https://t.me/test_bot?start=tab"
            assert "tayyor" in last(SendMessage).text

            # Boshqa dizayn: matn saqlanadi, darhol qayta chiziladi
            await tap("tab:re")
            await tap("tab:bg:sodda_kok")
            assert last(SendPhoto).caption.startswith("🎄 <b>Onajon")

            # Premium: to'lov taklifi, buyurtma; tasdiqlangach ochiladi
            await tap("tab:bg:salyut")
            assert "Premium tabriknoma" in last(SendMessage).text
            order = await db.latest_card_order(7)
            assert order and order["kind"] == logic.TABRIK_ITEM and order["amount"] == 9900
            from archa.bot import _after
            assert "tabriknoma" in _after(order)
            assert await svc.approve_order(order["id"])
            assert logic.TABRIK_ITEM in await db.owned_themes(7)
            await tap("tab:bg:salyut")
            assert last(SendPhoto).caption.startswith("🎄 <b>Onajon")

            # /start tab — forward qilingan rasmdagi tugma
            await text("/start tab")
            assert "Tabriknoma yasash" in last(SendPhoto).caption
            # holatda buyruq o'tib ketadi
            await tap("tab:bg:sodda_yashil")
            await text("/start")
            assert "Salom" in last(SendMessage).text
        finally:
            await db.close()
            await bot.session.close()

    asyncio.run(run())


def test_render_tabrik():
    from archa import share
    for bg, _t in logic.TABRIK_FREE + logic.TABRIK_PREMIUM:
        jpg = share.render_tabrik(share.STATIC / "tabrik" / f"{bg}.jpg", bg, "Onajon ✨", "Baxt 🎄" * 40, "Ali", "bot", 2027)
        assert jpg[:2] == b"\xff\xd8"
    assert share._plain("Salom ✨ oʻgʻil") == "Salom oʻgʻil"


def test_daily_countdown(tmp_path, monkeypatch):
    """Har kuni bir marta hammaga «Yangi yilga N kun qoldi» — tugmalar bilan; bloklaganlarga emas."""
    import datetime as dt

    from aiogram import Bot
    from aiogram.client.session.base import BaseSession
    from aiogram.methods import SendPhoto
    from aiogram.types import Chat, Message, PhotoSize

    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2027-01-01T00:00:00")
    monkeypatch.setenv("WEBAPP_URL", "https://archa.test")
    monkeypatch.setenv("BOT_MODE", "own")
    sent = []

    class Fake(BaseSession):
        async def make_request(self, bot, method, timeout=None):
            sent.append(method)
            return Message(message_id=1, date=dt.datetime.now(), chat=Chat(id=method.chat_id, type="private"),
                           photo=[PhotoSize(file_id="PIC", file_unique_id="u", width=1, height=1)])

        async def stream_content(self, *a, **k):
            yield b""

        async def close(self):
            pass

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        bot = Bot("1:x", session=Fake())
        svc = Service(bot, db, config, "test_bot")
        try:
            for uid in (11, 12, 13):
                await db.upsert_user(uid, f"U{uid}", None)
            await svc.mark_blocked(13)
            days = svc.countdown_days()
            svc.backup_loop  # avtomatik yuborilmaydi: faqat admin bosadi
            job = await svc.start_countdown(test_uid=11)          # sinov — faqat o'ziga
            await svc._countdown_task
            assert job["total"] == 1 and job["sent"] == 1 and job["done"]
            assert await db.get_setting("countdown_last", "") == ""   # sinov holatni yozmaydi
            sent.clear()
            job = await svc.start_countdown()
            await svc._countdown_task
            msgs = [m for m in sent if isinstance(m, SendPhoto) and m.chat_id in (11, 12)]
            assert len(msgs) == 2 and f"{days} kun" in msgs[0].caption
            assert [m.photo for m in msgs].count("PIC") == 1   # rasm bir marta yuklanadi, keyin file_id
            last_run = json.loads(await db.get_setting("countdown_last", ""))
            assert last_run["sent"] == 2 and last_run["total"] == 2 and last_run["days"] == days
            assert last_run["idx"] == 2 and not last_run["running"]
            datas = [b.callback_data for row in msgs[0].reply_markup.inline_keyboard for b in row]
            assert "tab:new" in datas
            assert await svc.start_countdown() == "Bugungi eslatma hammaga yuborib bo'lingan."
            st = await svc.countdown_status()
            assert not st["stalled"] and not st["running"]
            # server o'rtada qayta ishga tushgan: to'xtagan joyidan davom etadi
            today = svc.today()
            await db.set_setting("countdown_ids", json.dumps({"day": today, "ids": [11, 12]}))
            await db.set_setting("countdown_last", json.dumps(
                {"day": today, "days": days, "total": 2, "sent": 1, "blocked": 0, "failed": 0, "idx": 1, "running": True}))
            assert (await svc.countdown_status())["stalled"]
            sent.clear()
            job = await svc.start_countdown()
            await svc._countdown_task
            assert [m.chat_id for m in sent if isinstance(m, SendPhoto)] == [12]
            assert job["sent"] == 2 and job["total"] == 2
            last = dt.datetime(2026, 12, 31, 10, 0, tzinfo=config.tz)
            assert "Ertaga" in svc.countdown_message(svc.countdown_days(last))[0]
        finally:
            await db.close()
            await bot.session.close()

    asyncio.run(run())


def test_i18n_tables():
    """Har bir bot matni 5 tilda bor va {o'rinlar} bir xil; Telegram tilini aniqlash."""
    import re
    from archa import i18n
    assert i18n.detect("ru") == "ru" and i18n.detect("uk") == "ru" and i18n.detect("en") == "uz" and i18n.detect(None) == "uz"
    assert i18n.detect("kk-KZ") == "kk"
    ph = lambda s: sorted(re.findall(r"\{(\w+)\}", s))  # noqa: E731
    for key, row in i18n.T.items():
        assert set(row) == set(i18n.LANGS), key
        for lang, text in row.items():
            assert ph(text) == ph(row["uz"]), (key, lang)
    for item in i18n.READY.values():
        assert set(item) - {"label"} == set(i18n.LANGS) and set(item["label"]) == set(i18n.LANGS)
    assert i18n.t("ru", "cd_head", days=5).startswith("⏳ До Нового года")


def test_bot_language(tmp_path, monkeypatch):
    """/start: til Telegram'dan aniqlanadi; «🌐 Til» bilan almashadi va ilova /api/lang bilan bir xil qiymat."""
    import datetime as dt

    from aiogram import Bot, Dispatcher
    from aiogram.client.session.base import BaseSession
    from aiogram.methods import SendMessage, SendPhoto
    from aiogram.types import CallbackQuery, Chat, Message, Update, User

    from archa.bot import router
    from archa.tabrik import router as tab_router

    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("WEBAPP_URL", "https://archa.test")
    sent = []

    class Fake(BaseSession):
        async def make_request(self, bot, method, timeout=None):
            sent.append(method)
            if isinstance(method, (SendMessage, SendPhoto)):
                return Message(message_id=len(sent), date=dt.datetime.now(), chat=Chat(id=method.chat_id, type="private"))
            return True

        async def stream_content(self, *a, **k):
            yield b""

        async def close(self):
            pass

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        bot = Bot("1:x", session=Fake())
        svc = Service(bot, db, config, "test_bot")
        dp = Dispatcher()
        dp["svc"] = svc
        router._parent_router = tab_router._parent_router = None   # oldingi testdagi Dispatcher'dan uzamiz
        dp.include_router(tab_router)
        dp.include_router(router)
        n = [0]
        user = User(id=9, is_bot=False, first_name="Олег", language_code="ru")
        chat = Chat(id=9, type="private")

        async def text(t):
            n[0] += 1
            await dp.feed_update(bot, Update(update_id=n[0], message=Message(
                message_id=n[0], date=dt.datetime.now(), chat=chat, from_user=user, text=t)))

        async def tap(data):
            n[0] += 1
            msg = Message(message_id=n[0], date=dt.datetime.now(), chat=chat, from_user=user)
            await dp.feed_update(bot, Update(update_id=n[0], callback_query=CallbackQuery(
                id=str(n[0]), from_user=user, chat_instance="c", data=data, message=msg)))

        def last_msg():
            return [m for m in sent if isinstance(m, SendMessage)][-1]

        await text("/start")
        assert await db.get_lang(9) == "ru"
        m = last_msg()
        assert m.text.startswith("Привет, Олег!")
        labels = [b.text for row in m.reply_markup.inline_keyboard for b in row]
        assert "🎁 Сделать открытку" in labels and "🌐 Русский" in labels
        await tap("lang:menu")
        assert "Выберите язык" in last_msg().text
        await tap("lang:set:kk")
        assert await db.get_lang(9) == "kk" and last_msg().text.startswith("Сәлем")
        await text("/start")   # qayta kirsa — tanlangan til saqlanadi (Telegram tili ru bo'lsa ham)
        assert await db.get_lang(9) == "kk"
        await tap("tab:new")
        cap = [m for m in sent if isinstance(m, SendPhoto)][-1].caption
        assert "Құттықтау" in cap
        # kunlik eslatma ham o'z tilida
        assert svc.countdown_message(5, "kk")[0].startswith("⏳ Жаңа жылға")
        # ilova: avtomatik til tanlangan tilni bosib ketmaydi
        await db.set_lang(9, "ru", only_empty=True)
        assert await db.get_lang(9) == "kk"
        # botda o'zi tanlagan — ilova qayta so'ramaydi; faqat avtomatik til bo'lsa so'raydi
        assert await db.lang_asked(9)
        await db.upsert_user(77, "Yangi", None)
        await db.set_lang(77, "ru", only_empty=True)
        assert not await db.lang_asked(77)
        await db.set_lang(77, "ru")
        assert await db.lang_asked(77)
        await db.close()

    asyncio.run(run())


def test_online_now():
    """«Hozir onlayn»: ilova signali va bot xabari, ikkalasida bo'lgan bir marta sanaladi; eskisi tushib qoladi."""
    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            svc.touch(1, "app"); svc.touch(2, "app"); svc.touch(2, "bot"); svc.touch(3, "bot")
            on = svc.online_now()
            assert on["total"] == 3 and on["app"] == 2
            assert on["bot"] == (None if config.shared else 2)
            svc.on_app[1] -= svc.ONLINE_WINDOW + 1          # 2 daqiqadan oldin ko'ringan
            await svc.online_tick()
            assert svc.online_now()["total"] == 2 and svc.on_hist[-1] == 2
            peak = json.loads(await db.get_setting("online_peak", ""))
            assert peak["n"] == 2 and peak["day"] == svc.today()
        finally:
            await db.close()
    asyncio.run(run())


def test_visited_trees():
    """Do'stlarim archalari: ko'rilgan va tilak qoldirilgan archalar, o'ziniki emas, oxirgisi birinchi."""
    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        try:
            for t in ("wishes WHERE owner_id", "visits WHERE viewer_id", "trees WHERE owner_id"):
                await db.conn.execute(f"DELETE FROM {t} BETWEEN 9101 AND 9104")   # sinov bazasi ishga tushirishlar orasida saqlanadi
            for u in (9101, 9102, 9103, 9104):
                await db.upsert_user(u, f"U{u}", None)
                await db.create_tree(u, f"T{u}")
            await db.conn.execute("INSERT INTO wishes (owner_id, author_id, kind, premium, text, created_at) "
                                  "VALUES (9103, 9101, 'red', 0, 'x', '2026-12-01T10:00:00')")
            await db.conn.commit()
            await db.visit(9101, 9102)
            await db.visit(9101, 9101)
            await db.visit(9101, 9102)   # takror — bitta qator
            rows = await db.visited_trees(9101)
            assert [r["owner_id"] for r in rows] == [9102, 9103]
            assert not rows[0]["mine"] and rows[1]["mine"] and rows[1]["n"] == 1
            assert await db.visited_trees(9104) == []
        finally:
            await db.close()
    asyncio.run(run())


def test_channel_gate_limit():
    """Majburiy kanal: a'zo bo'lmagan → a'zo bo'lgan odam bir marta sanaladi; limitga yetsa kanal chiqadi."""
    from types import SimpleNamespace

    class FakeBot:
        def __init__(self):
            self.members: set[int] = set()

        async def get_chat_member(self, ref, uid):
            return SimpleNamespace(status="member" if uid in self.members else "left")

        async def get_chat(self, ref):
            return SimpleNamespace(title="Kanal", username=ref.lstrip("@"), invite_link=None)

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        try:
            bot = FakeBot()
            svc = Service(bot, db, config, "test_bot")
            ref = "@gate_test"
            await svc.channel_added(ref)
            await svc.set_channels((ref,))
            await svc.set_channel_limit(ref, 2)
            bot.members.add(9201)                       # oldindan a'zo — sanalmaydi
            assert await svc.missing_channels(9201, fresh=True) == []
            assert len(await svc.missing_channels(9202, fresh=True)) == 1
            bot.members.add(9202)
            assert await svc.missing_channels(9202, fresh=True) == []
            assert await svc.missing_channels(9202, fresh=True) == []   # ikkinchi marta sanalmaydi
            st = await svc.channel_stats(ref)
            assert st["passed"] == 1 and st["today"] == 1 and st["limit"] == 2
            await svc.missing_channels(9203, fresh=True)
            bot.members.add(9203)
            await svc.missing_channels(9203, fresh=True)
            assert ref not in svc.channel_refs
            assert svc.ch_stopped[0]["ref"] == ref and svc.ch_stopped[0]["n"] == 2
            await svc.channel_added(ref)                # qayta qo'shilsa noldan
            assert (await svc.channel_stats(ref))["passed"] == 0
        finally:
            await db.set_setting("channels", "")
            await db.set_setting("ch_meta", "{}")
            await db.set_setting("ch_stopped", "[]")
            await db.close()
    asyncio.run(run())


def test_profile_frames(tmp_path, monkeypatch):
    """Profilimni bezash: rasm yuklash, bepul ramka tayyorlanadi, premium — yopiq, bio 70 belgidan oshmaydi."""
    import base64
    import io
    from PIL import Image
    monkeypatch.setenv("ARCHA_DEV", "1")
    monkeypatch.setenv("ARCHA_BOT_TOKEN", "1:x")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "p.db"))
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                st = await (await c.get("/api/profile", headers=H(7))).json()
                assert st["ok"] and not st["photo"] and not st["open"] and len(st["frames"]) == 20
                assert len(st["bio"]) <= 70 and "t7" in st["bio"]
                r = await (await c.post("/api/profile/frame", json={"frame": 11}, headers=H(7))).json()
                assert r["code"] == "nophoto"
                buf = io.BytesIO()
                Image.new("RGB", (640, 480), (90, 120, 160)).save(buf, "JPEG")
                data = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
                assert (await (await c.post("/api/profile/photo", json={"data": data}, headers=H(7))).json())["ok"]
                assert (await c.get("/api/profile/photo", headers=H(7))).status == 200
                r = await (await c.post("/api/profile/frame", json={"frame": 1}, headers=H(7))).json()
                assert r["code"] == "locked"
                r = await (await c.post("/api/profile/frame", json={"frame": 11}, headers=H(7))).json()
                assert r["ok"]
                name = r["url"].rsplit("/", 1)[1]
                f = await c.get(f"/framed/{name}")
                assert f.status == 200 and Image.open(io.BytesIO(await f.read())).size == (800, 800)
                assert (await c.get("/framed/..%2Fp.db")).status == 404
                r = await (await c.post("/api/profile/frame", json={"frame": 1}, headers=H(1))).json()
                assert r["code"] == "nophoto"   # admin uchun premium ochiq, lekin rasmi yo'q
        finally:
            await db.close()
    asyncio.run(run())


def test_rename_tree(tmp_path, monkeypatch):
    """Ismni o'zgartirish: archasi bo'lmasa — xato, bo'sh/nojo'ya ism rad etiladi, yangi ism saqlanadi."""
    monkeypatch.setenv("ARCHA_DEV", "1")
    monkeypatch.setenv("ARCHA_BOT_TOKEN", "1:x")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "r.db"))

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                r = await (await c.post("/api/tree/title", json={"title": "Ali"}, headers=H(7))).json()
                assert r["code"] == "notree"
                await db.upsert_user(7, "Ali", None)
                await db.create_tree(7, "Ali")
                r = await (await c.post("/api/tree/title", json={"title": "   "}, headers=H(7))).json()
                assert r["code"] == "empty"
                r = await (await c.post("/api/tree/title", json={"title": "Alisher aka"}, headers=H(7))).json()
                assert r["ok"] and r["tree"]["title"] == "Alisher aka"
                assert (await db.get_tree(7))["title"] == "Alisher aka"
        finally:
            await db.close()

    asyncio.run(run())


def test_promo_link(tmp_path, monkeypatch):
    """Post sovg'asi: admin havola yaratadi; archasiz — rad, archali — bitta o'yinchoq, qayta — yo'q, limit to'lsa — yopiladi."""
    monkeypatch.setenv("ARCHA_DEV", "1")
    monkeypatch.setenv("ARCHA_BOT_TOKEN", "1:x")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "pr.db"))
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                assert (await c.post("/api/admin/promo", json={"limit": 2}, headers=H(5))).status == 403
                r = await (await c.post("/api/admin/promo", json={"limit": 2, "note": "post"}, headers=H(1))).json()
                code = r["code"]
                assert r["ok"] and code in r["link"]
                st = await (await c.get(f"/api/promo?code={code}", headers=H(7))).json()
                assert st["status"] == "ok" and not st["tree"] and "kristall" in st["kinds"]
                r = await (await c.post("/api/promo", json={"code": code, "kind": "kristall"}, headers=H(7))).json()
                assert r["code"] == "notree"
                for uid in (7, 8, 9):
                    await db.upsert_user(uid, f"U{uid}", None)
                    await db.create_tree(uid, f"U{uid}")
                r = await (await c.post("/api/promo", json={"code": code, "kind": "nope"}, headers=H(7))).json()
                assert r["code"] == "kind"
                r = await (await c.post("/api/promo", json={"code": code, "kind": "kristall"}, headers=H(7))).json()
                assert r["ok"] and r["credits"] == {"kristall": 1}
                r = await (await c.post("/api/promo", json={"code": code, "kind": "salyut"}, headers=H(7))).json()
                assert r["code"] == "taken" and await db.credits(7) == {"kristall": 1}
                assert (await (await c.post("/api/promo", json={"code": code, "kind": "salyut"}, headers=H(8))).json())["ok"]
                r = await (await c.post("/api/promo", json={"code": code, "kind": "salyut"}, headers=H(9))).json()
                assert r["code"] == "over"
                lst = await (await c.get("/api/admin/promos", headers=H(1))).json()
                assert lst["items"][0]["claimed"] == 2 and lst["items"][0]["limit"] == 2
                assert (await (await c.post("/api/admin/promo/set", json={"code": code, "limit": 0}, headers=H(1))).json())["ok"]
                assert (await (await c.post("/api/promo", json={"code": code, "kind": "salyut"}, headers=H(9))).json())["ok"]
                await c.post("/api/admin/promo/set", json={"code": code, "active": False}, headers=H(1))
                st = await (await c.get(f"/api/promo?code={code}", headers=H(10))).json()
                assert st["status"] == "over"
                assert (await (await c.get("/api/promo?code=../x", headers=H(7))).json())["code"] == "none"
        finally:
            await db.close()

    asyncio.run(run())


def test_tabrik_card(tmp_path, monkeypatch):
    """Tabrik qutisi: yaratish (archa shart), hammaga — ism bilan ochiladi, statistika, ichidagi o'yinchoq bir marta."""
    monkeypatch.setenv("ARCHA_DEV", "1")
    monkeypatch.setenv("ADMIN_IDS", "1")
    monkeypatch.setenv("ARCHA_BOT_TOKEN", "1:x")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "c.db"))
    monkeypatch.setenv("CARD_NUMBER", "8600 1234 5678 9012")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                post = lambda u, p, j: c.post(p, json=j, headers=H(u))  # noqa: E731
                r = await (await post(7, "/api/card", {"mode": "all", "tpl": "oila"})).json()
                assert r["code"] == "notree"
                await db.upsert_user(7, "Ali", None)
                await db.create_tree(7, "Alisher")
                # 1-quti bepul — darhol yaratiladi
                assert (await (await c.get("/api/cards", headers=H(7))).json())["price"] == 0
                r = await (await post(7, "/api/card", {"mode": "all", "tpl": "oila", "box": "shar"})).json()
                assert r["ok"] and "order" not in r and r["code"] in r["link"]
                assert (await (await c.get("/api/cards", headers=H(7))).json())["price"] == 5000
                # narxni admin paneldan o'zgartirish (Narxlar → Tabrik qutisi)
                await svc.set_price("tq:card", 20, 7000)
                assert (await (await c.get("/api/cards", headers=H(7))).json())["price"] == 7000
                await svc.set_price("tq:card", 20, 5000)
                # «Kattalashtir»: qo'l + murojaat, mitti xat, imzo (admin uchun bepul)
                await db.upsert_user(1, "Admin", None)
                await db.create_tree(1, "Admin")
                hand = {"mode": "one", "to": "Aziza", "tpl": "dost", "box": "yeti", "call": "o'quvchim", "tiny": "", "sign": "Ustoz"}
                assert (await (await post(1, "/api/card", hand)).json())["code"] == "tiny"
                r = await (await post(1, "/api/card", {**hand, "tiny": "Ta'tilda uy vazifasi yo'q!", "big": "SIR BOR!"})).json()
                assert r["ok"] and "order" not in r
                st = await (await c.get(f"/api/card?code={r['code']}", headers=H(8))).json()
                assert (st["box"], st["call"], st["tiny"], st["sign"], st["big"]) == ("yeti", "o'quvchim", "Ta'tilda uy vazifasi yo'q!", "Ustoz", "SIR BOR!")
                assert "yeti" in (await (await c.get("/api/cards", headers=H(7))).json())["hands"]
                # keyingisi 5000 so'm: avval buyurtma, to'lov tasdiqlangach quti yaratiladi
                r = await (await post(7, "/api/card", {"mode": "all", "tpl": "oila", "box": "raketa"})).json()
                assert r["ok"] and r["order"] and r["amount"] == 5000 and r["cardCode"] in r["cardLink"]
                code = r["cardCode"]
                assert (await (await c.get(f"/api/card?code={code}", headers=H(8))).json())["code"] == "none"
                assert await svc.approve_order(r["order"])
                await svc.fulfil(r["order"])   # ikkinchi marta bajarilsa ham quti bitta
                assert code.startswith("q")
                st = await (await c.get(f"/api/card?code={code}", headers=H(8))).json()
                assert st["sender"] == "Alisher" and st["mode"] == "all" and not st["opened"] and "baraka" in st["text"]
                assert (await (await post(8, "/api/card/open", {"code": code, "name": " "})).json())["code"] == "name"
                assert (await (await post(8, "/api/card/open", {"code": code, "name": "Dilnoza"})).json())["name"] == "Dilnoza"
                st = await (await c.get(f"/api/card?code={code}", headers=H(8))).json()
                assert st["opened"] == "Dilnoza"
                await db.upsert_user(8, "Dilnoza", None)
                await db.create_tree(8, "Dilnoza")
                mine = await (await c.get(f"/api/card?code={code}", headers=H(7))).json()
                assert mine["mine"] and mine["stats"] == {"opens": 1, "trees": 1, "replies": 0}
                lst = await (await c.get("/api/cards", headers=H(7))).json()
                lst["items"] = [x for x in lst["items"] if x["code"] == code]
                assert lst["items"][0]["people"][0] == {"name": "Dilnoza", "tree": True, "replied": False}
                # bitta odamga, ichida o'yinchoq
                r = await (await post(7, "/api/card", {"mode": "one", "to": "Sardor", "text": "Salom!", "toy": "kristall"})).json()
                assert r["code"] == "toy"
                await db.add_credits(7, "kristall", 1)
                r = await (await post(7, "/api/card", {"mode": "one", "to": "Sardor", "text": "Salom!", "toy": "kristall"})).json()
                code2 = r["cardCode"]
                assert await svc.approve_order(r["order"])
                assert await db.credits(7) == {}
                assert (await (await post(9, "/api/card/toy", {"code": code2})).json())["code"] == "notree"
                await db.upsert_user(9, "Sardor", None)
                await db.create_tree(9, "Sardor")
                assert (await (await post(9, "/api/card/toy", {"code": code2})).json())["code"] == "none"
                assert (await (await post(9, "/api/card/open", {"code": code2})).json())["name"] == "Sardor"
                r = await (await post(9, "/api/card/toy", {"code": code2})).json()
                assert r["ok"] and r["credits"] == {"kristall": 1}
                assert (await (await post(8, "/api/card/open", {"code": code2})).json())["ok"]
                assert (await (await post(8, "/api/card/toy", {"code": code2})).json())["code"] == "taken"
                assert (await (await c.get("/api/card?code=zz", headers=H(8))).json())["code"] == "none"
                # quti havolasi orqali kelgan yangi odam manbasi yoziladi
                await c.get(f"/api/state?q={code}", headers=H(20))
                g = await db.card_growth()
                assert g["via_card"] == 1 and g["cards"] == 4 and g["card_sales"] == 10000
                assert (await db.conn.execute_fetchall("SELECT referrer_id FROM users WHERE user_id = 20"))[0][0] == 7
                logs = []
                async def cap(text, *a, **k):
                    logs.append(text)
                svc.log, svc.log_chat = cap, "-100"
                await svc.log_joined(20, "new", "ilova · tabrik qutisi")
                assert "tabrik qutisi</b> <code>" + code in logs[0] and "1-odam" in logs[0] and "jami: 1" in logs[0]
                # quti ichida ovozli tabrik va surat — premium; faqat egasi va ochgan odam oladi
                f = FormData()
                f.add_field("type", "photo")
                f.add_field("file", b"\xff\xd8\xff" + b"\0" * 200, filename="s.jpg", content_type="image/jpeg")
                ph = (await (await c.post("/api/media", data=f, headers=H(7))).json())["id"]
                f = FormData()
                f.add_field("type", "audio")
                f.add_field("file", b"ID3" + b"\0" * 300, filename="o.mp3")
                au = (await (await c.post("/api/media", data=f, headers=H(7))).json())["id"]
                cm = {"mode": "all", "tpl": "oila", "box": "konvert", "photo": ph, "audio": au}
                assert (await (await post(7, "/api/card", {**cm, "photo": au})).json())["code"] == "media"
                r = await (await post(7, "/api/card", cm)).json()
                code3 = r["cardCode"]
                assert await svc.approve_order(r["order"])
                st = await (await c.get(f"/api/card?code={code3}", headers=H(8))).json()
                assert st["photo"] and st["audio"]
                assert (await c.get(f"/api/card/media/photo?code={code3}", headers=H(8))).status == 404
                await post(8, "/api/card/open", {"code": code3, "name": "Dilnoza"})
                assert (await c.get(f"/api/card/media/photo?code={code3}", headers=H(8))).status == 200
                assert (await c.get(f"/api/card/media/audio?code={code3}", headers=H(7))).status == 200
        finally:
            await db.close()

    asyncio.run(run())


def test_contest_prizes(tmp_path, monkeypatch):
    """Bellashuv sovg'alari: standart — Telegram Premium (1 yil / 6 oy / 3 oy), eski standart matn yangisiga almashadi."""
    monkeypatch.setenv("ARCHA_DEV", "1")
    monkeypatch.setenv("ARCHA_BOT_TOKEN", "1:x")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "p.db"))
    from archa.service import OLD_CONTEST_PRIZES

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            assert svc.contest_prize(1) == "1 yillik Telegram Premium"
            assert svc.contest_prize(2) == "6 oylik Telegram Premium"
            assert svc.contest_prize(3) == "3 oylik Telegram Premium"
            assert svc.contest_prize(4) == ""
            await db.set_setting("contest_prizes", OLD_CONTEST_PRIZES)
            await svc.load_settings()
            assert svc.contest_prize(1) == "1 yillik Telegram Premium"
            await svc.set_contest_prizes("1-o'rin — iPhone, 2–3-o'rin — kitob")
            await svc.load_settings()
            assert svc.contest_prize(1) == "iPhone" and svc.contest_prize(3) == "kitob"
        finally:
            await db.close()

    asyncio.run(run())


def test_share_link(tmp_path, monkeypatch):
    """Havolani bot nomidan ulashish: faqat o'z botimizning t.me havolasi, tugma va matnda t.me qoladi."""
    monkeypatch.setenv("ARCHA_DEV", "1")
    monkeypatch.setenv("ARCHA_BOT_TOKEN", "1:x")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "sl.db"))

    class FakeBot:
        def __init__(self):
            self.sent = []

        async def save_prepared_inline_message(self, **kw):
            self.sent.append(kw)
            return type("M", (), {"id": "pm1"})()

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "archamapp")
        svc.bot = FakeBot()
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                bad = ["https://t.imem.me/archamapp/archa?startapp=gabc", "https://t.me/otherbot/app?startapp=g1",
                       "https://evil.com/?https://t.me/archamapp", "https://t.me/archamappX"]
                for link in bad:
                    r = await (await c.post("/api/share/link", json={"link": link, "text": "x"}, headers=H(7))).json()
                    assert r["code"] == "link", link
                link = "https://t.me/archamapp/archa?startapp=gb328166ae632"
                r = await (await c.post("/api/share/link", json={"link": link, "text": "Senga <tilak>"}, headers=H(7))).json()
                assert r["ok"] and r["id"] == "pm1"
                res = svc.bot.sent[-1]["result"]
                assert res.reply_markup.inline_keyboard[0][0].url == link
                assert res.reply_markup.inline_keyboard[0][0].text == "🎁 Tilakni ochish"
                assert link in res.input_message_content.message_text
                assert "&lt;tilak&gt;" in res.input_message_content.message_text
        finally:
            await db.close()

    asyncio.run(run())


def test_quiz(tmp_path, monkeypatch):
    """«Meni qanchalik bilasan?»: yaratish, do'stlar yechishi, girlyanda chiroqlari, reyting."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "q.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "archam_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                bank = await (await c.get("/api/quiz/bank")).json()
                qs = bank["themes"][0]["questions"][:10]
                items = [{**q, "ans": i % 4} for i, q in enumerate(qs)]
                r = await (await c.post("/api/quiz", json={"theme": "dostlar", "items": items}, headers=H(1))).json()
                assert r["code"] == "notree"
                await c.post("/api/tree", json={"title": "Alisher"}, headers=H(1))
                bad = await (await c.post("/api/quiz", json={"theme": "dostlar", "items": items[:9]}, headers=H(1))).json()
                assert not bad["ok"]
                r = await (await c.post("/api/quiz", json={"theme": "dostlar", "items": items}, headers=H(1))).json()
                assert r["ok"] and r["link"].endswith("m1")
                st = await (await c.get("/api/state", headers=H(1))).json()
                assert st["myTree"]["quiz"]["plays"] == 0 and st["myTree"]["quiz"]["players"] == []
                # do'st: javoblarsiz savollar
                f = await (await c.get("/api/quiz?o=1", headers=H(2))).json()
                assert f["title"] == "Alisher" and "ans" not in f["items"][0] and not f["done"]
                own = await (await c.post("/api/quiz/answer", json={"o": 1, "i": 0, "pick": 0}, headers=H(1))).json()
                assert own["code"] == "own"
                # 2: hammasini topadi; 3: faqat birinchisini
                for i in range(10):
                    a = await (await c.post("/api/quiz/answer", json={"o": 1, "i": i, "pick": i % 4}, headers=H(2))).json()
                    assert a["ans"] == i % 4
                assert a["done"] and a["result"]["score"] == 10 and a["result"]["rank"] == 1
                again = await (await c.post("/api/quiz/answer", json={"o": 1, "i": 0, "pick": 1}, headers=H(2))).json()
                assert again["again"] and again["score"] == 10
                for i in range(10):
                    a = await (await c.post("/api/quiz/answer", json={"o": 1, "i": i, "pick": 0}, headers=H(3))).json()
                assert a["result"]["rank"] == 2 and a["result"]["ahead"]["gap"] > 0
                assert a["result"]["score"] == 3   # 0, 4, 8-savollar (ans=0)
                st = await (await c.get("/api/state?t=1", headers=H(3))).json()
                assert st["view"]["quiz"]["plays"] == 2 and st["view"]["quiz"]["mine"]["done"]
                o = await (await c.get("/api/quiz", headers=H(1))).json()
                assert o["mine"] and all(o["lit"]) and [b["score"] for b in o["board"]] == [10, 3]
                # test havolasi orqali kelgan yangi odam — manbasi yoziladi, statistikada ko'rinadi
                await c.get("/api/state?m=1", headers=H(7))
                assert (await db.get_user(7))["source"] == "m1" and (await db.get_user(7))["referrer_id"] == 1
                g = await db.quiz_growth()
                assert g["via_quiz"] == 1 and g["quizzes"] == 1 and g["quiz_plays"] == 2 and g["quiz_viral"] == 0
                await c.post("/api/tree", json={"title": "Jasur"}, headers=H(3))
                await c.post("/api/quiz", json={"theme": "oila", "items": items}, headers=H(3))
                assert (await db.quiz_growth())["quiz_viral"] == 1
                # qayta yaratish — natijalar o'chadi
                await c.post("/api/quiz", json={"theme": "aralash", "items": items}, headers=H(1))
                o = await (await c.get("/api/quiz", headers=H(1))).json()
                assert o["board"] == [] and o["quiz"]["theme"] == "aralash"
                await c.post("/api/quiz/delete", headers=H(1))
                assert (await (await c.get("/api/quiz?o=1", headers=H(2))).json())["code"] == "noquiz"
        finally:
            await db.close()

    asyncio.run(run())


def test_delete_tree(tmp_path, monkeypatch):
    """Archani butunlay o'chirish: tilaklar, test, tashriflar o'chadi; keyin yangisi noldan ochiladi."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "d.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "archam_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                r = await (await c.post("/api/tree/delete", json={"confirm": "delete"}, headers=H(1))).json()
                assert r["code"] == "notree"
                await c.post("/api/tree", json={"title": "Alisher"}, headers=H(1))
                await db.conn.execute("INSERT INTO wishes (owner_id,author_id,kind,premium,text,created_at) "
                                      "VALUES (1,2,'red',0,'x',datetime('now'))")
                await db.conn.execute("INSERT INTO wishes (owner_id,author_id,kind,premium,text,created_at) "
                                      "VALUES (5,1,'red',0,'mening tilagim',datetime('now'))")
                await db.conn.commit()
                await db.quiz_save(1, "dostlar", [])
                await db.own_theme(1, "bg:qor")
                r = await (await c.post("/api/tree/delete", json={}, headers=H(1))).json()
                assert r["code"] == "confirm" and await db.get_tree(1)
                r = await (await c.post("/api/tree/delete", json={"confirm": "delete"}, headers=H(1))).json()
                assert r["ok"] and r["wishes"] == 1
                assert not await db.get_tree(1) and not await db.quiz(1)
                st = await (await c.get("/api/state", headers=H(1))).json()
                assert st["myTree"] is None
                # o'zi boshqaga yozgan tilak va xaridlar qoladi
                assert (await db._one("SELECT COUNT(*) AS n FROM wishes WHERE owner_id = 5"))["n"] == 1
                assert "bg:qor" in await db.owned_themes(1)
                await c.post("/api/tree", json={"title": "Alisher 2"}, headers=H(1))
                st = await (await c.get("/api/state", headers=H(1))).json()
                assert st["myTree"]["title"] == "Alisher 2" and st["myTree"]["count"] == 0
        finally:
            await db.close()

    asyncio.run(run())


def test_quiz_i18n():
    """Test savollari to'plami har tilda o'zbekchasi bilan bir xil tuzilishda; bot xabarlari tarjima qilingan."""
    from archa import i18n, quiz
    base = quiz.BANKS["uz"]["themes"]
    assert set(quiz.BANKS) == {"uz", "ru", "kk", "ky", "kaa"}
    for lang, b in quiz.BANKS.items():
        assert [t["key"] for t in b["themes"]] == [t["key"] for t in base]
        for t, u in zip(b["themes"], base):
            assert len(t["questions"]) == len(u["questions"])
            for q, uq in zip(t["questions"], u["questions"]):
                assert len(q["a"]) == len(uq["a"])
                assert "{ism}" in q["q"] or "{ism}" not in uq["q"]
                assert [a["e"] for a in q["a"]] == [a["e"] for a in uq["a"]]
    assert quiz.bank("ru")["themes"][0]["title"] == "Друзья" and quiz.bank("xx") is quiz.BANK
    for k in ("quiz_in", "quiz_done", "quiz_owner", "card_paid", "b:" + quiz.badge(10)):
        for lang in i18n.LANGS:
            assert i18n.T[k].get(lang), (k, lang)


def test_broadcast_langs(tmp_path, monkeypatch):
    """Statistikada tillar kesimi; e'lon bitta tilga yoki har tilga alohida matn bilan."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("WEBAPP_URL", "https://archa.example")
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        got: list[tuple[int, str, str]] = []

        async def deliver(uid, text, markup=None, photo=None):
            got.append((uid, text, markup.inline_keyboard[0][0].text if markup else ""))
            return "ok"
        svc.deliver = deliver
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                for uid in (1, 2, 3, 4):
                    await c.get("/api/state", headers=H(uid))
                await db.set_lang(2, "ru")
                await db.set_lang(3, "ru")
                await db.set_lang(4, "kk")
                ov = await (await c.get("/api/admin/overview", headers=H(1))).json()
                assert ov["stats"]["langs"] == {"ru": 2, "uz": 1, "kk": 1}
                aud = await (await c.get("/api/admin/audiences", headers=H(1))).json()
                assert next(a for a in aud["items"] if a["key"] == "all")["langs"]["ru"] == 2
                assert [x["code"] for x in aud["langs"]] == ["uz", "ru", "kk", "ky", "kaa"]

                async def send(**f):
                    form = FormData()
                    for k, v in f.items():
                        form.add_field(k, v)
                    r = await (await c.post("/api/admin/broadcast", data=form, headers=H(1))).json()
                    if r["ok"]:
                        while not (await (await c.get("/api/admin/broadcast", headers=H(1))).json())["job"]["done"]:
                            await asyncio.sleep(0.02)
                    return r

                r = await send(text="Привет", lang="ru", button="1")
                assert r["ok"] and r["job"]["total"] == 2
                assert sorted(got) == [(2, "Привет", "🎄 Открыть ёлку"), (3, "Привет", "🎄 Открыть ёлку")]
                got.clear()
                r = await send(texts=json.dumps({"uz": "Salom", "ru": "Привет", "ky": ""}), button="1")
                assert r["ok"] and r["job"]["byLang"] == {"uz": 1, "ru": 2, "kk": 1}
                # kk matni yo'q — o'zbekchasi ketadi, tugma esa o'z tilida
                assert dict((u, (t, b)) for u, t, b in got) == {
                    1: ("Salom", "🎄 Archani ochish"), 2: ("Привет", "🎄 Открыть ёлку"),
                    3: ("Привет", "🎄 Открыть ёлку"), 4: ("Salom", "🎄 Шыршаны ашу")}
                got.clear()
                r = await send(texts=json.dumps({"uz": "Salom", "ru": "Привет"}), test="1")
                assert r["job"]["total"] == 2 and [t for _, t, _ in got] == ["Salom", "Привет"]
                assert (await send(text="x", lang="zz"))["ok"] is False
        finally:
            await db.close()

    asyncio.run(run())


def test_revoke_order(tmp_path, monkeypatch):
    """Chek kelmasdan xato tasdiqlangan karta to'lovi qaytariladi: berilgan narsa olinadi, odamga xabar."""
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
                await c.post("/api/tree", json={"title": "Vali"}, headers=H(2))
                r = await (await c.post("/api/wish", json={"owner": 2, "kind": "kristall", "text": "Omad!", "pay": "card"},
                                        headers=H(3))).json()
                assert r["ok"] and await svc.approve_order(r["order"])
                st = await (await c.get("/api/state", headers=H(2))).json()
                assert any(o["kind"] == "kristall" for o in st["myTree"]["ornaments"])
                pk = await (await c.post("/api/pack", json={"pack": svc.packs[0].id}, headers=H(3))).json()
                assert await svc.approve_order(pk["order"])
                th = await (await c.post("/api/theme", json={"item": "bg:kamin"}, headers=H(2))).json()
                assert await svc.approve_order(th["order"])
                assert (await db.get_tree(2))["bg"] == "kamin"
                assert (await c.post(f"/api/admin/order/{r['order']}", json={"decision": "revoke"}, headers=H(2))).status == 403
                rv = await (await c.post(f"/api/admin/order/{r['order']}", json={"decision": "revoke"}, headers=H(1))).json()
                assert rv["ok"] and rv["took"]["wish"] == 1
                st = await (await c.get("/api/state", headers=H(2))).json()
                assert not any(o["kind"] == "kristall" for o in st["myTree"]["ornaments"])
                assert (await c.post(f"/api/admin/order/{r['order']}", json={"decision": "revoke"}, headers=H(1))).status == 409
                rv = await (await c.post(f"/api/admin/order/{pk['order']}", json={"decision": "revoke"}, headers=H(1))).json()
                assert rv["took"]["credits"] == svc.packs[0].qty and await db.credits(3) == {}
                rv = await (await c.post(f"/api/admin/order/{th['order']}", json={"decision": "revoke"}, headers=H(1))).json()
                assert rv["took"]["themes"] == 1 and "bg:kamin" not in await db.owned_themes(2)
                assert (await db.get_tree(2))["bg"] == "xona"
                hist = await (await c.get("/api/admin/orders", headers=H(1))).json()
                assert all(o["revoked"] and o["status"] == "rejected" for o in hist["history"])
                assert (await db.stats())["uzs"] == 0
        finally:
            await db.close()

    asyncio.run(run())



def test_public_stats(tmp_path, monkeypatch):
    """Vidjet uchun ochiq statistika: faqat sonlar, pul yo'q, avtorizatsiyasiz."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "test_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                await c.post("/api/tree", json={"title": "Vali"}, headers=H(2))
                await db.set_lang(2, "ru")
                st = await (await c.get("/api/public/stats")).json()
                assert st["ok"] and st["users"] == 1 and st["trees"] == 1 and st["langs"] == {"ru": 1}
                assert len(st["week"]) == 7 and st["week"][-1]["n"] == 1
                assert not {"uzs", "stars", "review", "expense"} & set(st)
        finally:
            await db.close()

    asyncio.run(run())


def test_postbot_post_broadcast(tmp_path, monkeypatch):
    """PostBot orqali botga qo'yilgan post saqlanadi va e'londa aynan nusxa (tugmalari bilan) ketadi."""
    import types
    from aiogram.types import InlineKeyboardButton as KB, InlineKeyboardMarkup as KM
    monkeypatch.setenv("DB_PATH", str(tmp_path / "p.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")
    monkeypatch.setenv("WEBAPP_URL", "https://archa.example")

    class FakeBot:
        def __init__(self):
            self.copies = []

        async def copy_message(self, chat_id, from_chat_id, message_id, reply_markup=None):
            self.copies.append((chat_id, from_chat_id, message_id, reply_markup))

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "archam_bot")
        try:
            async with TestClient(TestServer(Api(svc).app())) as c:
                for uid in (1, 2, 3):
                    await c.post("/api/tree", json={"title": f"U{uid}"}, headers=H(uid))
                msg = types.SimpleNamespace(
                    chat=types.SimpleNamespace(id=1), message_id=77, content_type="photo", text=None,
                    caption="Rek", html_text="<b>Rek</b>", via_bot=types.SimpleNamespace(username="PostBot"),
                    from_user=types.SimpleNamespace(id=1),
                    reply_markup=KM(inline_keyboard=[[KB(text="Kanal", url="https://t.me/kanal", style="success"), KB(text="👍", callback_data="like")]]))
                d = await svc.save_post_draft(msg)
                assert d["kb"] == [[{"text": "Kanal", "url": "https://t.me/kanal", "style": "success"}]] and d["lost"] == 1
                p = await (await c.get("/api/admin/post", headers=H(1))).json()
                assert p["post"]["via"] == "PostBot" and p["post"]["preview"] == "Rek"
                svc.bot = FakeBot()
                form = FormData()
                for k, v in (("post", "1"), ("segment", "all"), ("button", "1")):
                    form.add_field(k, v)
                bc = await (await c.post("/api/admin/broadcast", data=form, headers=H(1))).json()
                assert bc["ok"], bc
                while (await (await c.get("/api/admin/broadcast", headers=H(1))).json())["job"]["done"] is False:
                    await asyncio.sleep(0.05)
                copies = svc.bot.copies
                assert sorted(x[0] for x in copies) == [1, 2, 3] and all(x[1:3] == (1, 77) for x in copies)
                rows = copies[0][3].inline_keyboard
                assert rows[0][0].url == "https://t.me/kanal" and rows[0][0].style == "success" and len(rows) == 2   # post tugmasi + «Archani ochish»
                await c.post("/api/admin/post/delete", json={}, headers=H(1))
                form = FormData()
                form.add_field("post", "1")
                assert not (await (await c.post("/api/admin/broadcast", data=form, headers=H(1))).json())["ok"]
        finally:
            await db.close()

    asyncio.run(run())


def test_channel_open_only(tmp_path, monkeypatch):
    """«Tilaklar ochilganda majburiy» kanal ochilishgacha so'ralmaydi, ochilgach so'raladi; oddiy kanal doim so'raladi."""
    import types
    from datetime import datetime, timedelta, timezone
    monkeypatch.setenv("DB_PATH", str(tmp_path / "o.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")

    class FakeBot:
        async def get_chat(self, ref):
            return types.SimpleNamespace(title=ref, username=ref.lstrip("@"), invite_link=None)

        async def get_chat_member(self, ref, uid):
            return types.SimpleNamespace(status="left")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "archam_bot")
        try:
            await svc.load_settings()
            await svc.set_channels(("@doim", "@yangi"))
            async with TestClient(TestServer(Api(svc).app())) as c:
                r = await (await c.post("/api/admin/channel/open", json={"ref": "@yangi", "on": True}, headers=H(1))).json()
                assert r["ok"]
                st = await (await c.get("/api/admin/settings", headers=H(1))).json()
                assert [x["openOnly"] for x in st["channels"]] == [False, True] and st["opened"] is False
            svc.bot = FakeBot()
            # ilovaga kirish uchun faqat oddiy kanal; tilak o'qish kanali 00:00 gacha so'ralmaydi
            assert [ch.ref for ch in await svc.missing_channels(5)] == ["@doim"]
            assert await svc.missing_channels(5, scope="read") == []
            svc.open_at = datetime.now(timezone.utc) - timedelta(seconds=1)   # 00:00 bo'ldi
            assert [ch.ref for ch in await svc.missing_channels(5)] == ["@doim"]   # ilova baribir ochiq
            assert [ch.ref for ch in await svc.missing_channels(5, scope="read")] == ["@yangi"]
            # archa egasi: tilak bor, lekin obunasiz matni berilmaydi
            await svc.set_channels(("@yangi",))
            async with TestClient(TestServer(Api(svc).app())) as c:
                svc.open_at = datetime.now(timezone.utc) + timedelta(days=1)
                svc.bot = None
                await c.post("/api/tree", json={"title": "Ali"}, headers=H(5))
                r = await (await c.post("/api/wish", json={"owner": 5, "kind": "red", "text": "Baxtli bo'ling"}, headers=H(6))).json()
                assert r["ok"], r
                svc.bot = FakeBot()
                svc.open_at = datetime.now(timezone.utc) - timedelta(seconds=1)
                st = await (await c.get("/api/state", headers=H(5))).json()
                t = st["tree"] if "tree" in st else st["myTree"]
                assert t["readSub"] and t["readSub"][0]["title"] == "@yangi"
                o = t["ornaments"][0]
                assert o["subLock"] and not o["open"] and "text" not in o
        finally:
            await db.close()

    asyncio.run(run())


def test_join_request_counts(tmp_path, monkeypatch):
    """Yopiq kanal: bot zayavka havolasini yaratadi; so'rov yuborgan odam a'zo hisoblanadi."""
    import types
    monkeypatch.setenv("DB_PATH", str(tmp_path / "j.db"))
    monkeypatch.setenv("OPEN_AT", "2099-01-01T00:00:00")
    monkeypatch.setenv("ADMIN_IDS", "1")

    class FakeBot:
        links = 0

        async def get_chat(self, ref):
            return types.SimpleNamespace(title="Yopiq", username=None, invite_link=None, id=-1001234567)

        async def create_chat_invite_link(self, ref, name=None, creates_join_request=False):
            assert creates_join_request
            FakeBot.links += 1
            return types.SimpleNamespace(invite_link="https://t.me/+abc")

        async def get_chat_member(self, ref, uid):
            return types.SimpleNamespace(status="left")

    async def run():
        config = load_config()
        db = Database(config.db_path)
        await db.connect()
        svc = Service(None, db, config, "archam_bot")
        try:
            await svc.load_settings()
            await svc.set_channels(("-1001234567",))
            svc.bot = FakeBot()
            miss = await svc.missing_channels(7, fresh=True)
            assert [c.url for c in miss] == ["https://t.me/+abc"]
            assert not await svc.join_requested(-1009999, None, 7)   # begona kanal yozilmaydi
            assert await svc.join_requested(-1001234567, None, 7)
            assert await svc.missing_channels(7, fresh=True) == []
            svc._channels = None
            await svc.channels()
            assert FakeBot.links == 1   # havola bir marta yaratiladi
        finally:
            await db.close()

    asyncio.run(run())
