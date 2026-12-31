"""SQLite (aiosqlite): foydalanuvchilar, archalar, tilaklar, buyurtmalar."""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id     INTEGER PRIMARY KEY,
    full_name   TEXT NOT NULL DEFAULT '',
    username    TEXT,
    referrer_id INTEGER,          -- kimning archasi orqali kelgan
    subscribed  INTEGER NOT NULL DEFAULT 0,
    blocked     INTEGER NOT NULL DEFAULT 0,  -- botni bloklagan
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_users_ref ON users (referrer_id);

CREATE TABLE IF NOT EXISTS trees (
    owner_id   INTEGER PRIMARY KEY,
    title      TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS wishes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id     INTEGER NOT NULL,
    author_id    INTEGER NOT NULL,
    author_name  TEXT,            -- NULL — anonim
    kind         TEXT NOT NULL,   -- shar turi
    premium      INTEGER NOT NULL DEFAULT 0,
    text         TEXT NOT NULL,
    advice_kind  TEXT,
    advice_text  TEXT,
    riddle_q     TEXT,
    riddle_a     TEXT,            -- normallashtirilgan javob
    riddle_tries INTEGER NOT NULL DEFAULT 0,
    unlocked_at  TEXT,            -- topishmoq yechilib, muddatidan oldin ochilgan
    hidden       INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_wishes_owner ON wishes (owner_id, id);
CREATE INDEX IF NOT EXISTS idx_wishes_author ON wishes (author_id, owner_id);

CREATE TABLE IF NOT EXISTS orders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    buyer_id    INTEGER NOT NULL,
    owner_id    INTEGER NOT NULL,
    kind        TEXT NOT NULL,
    method      TEXT NOT NULL,    -- stars | card
    amount      INTEGER NOT NULL, -- stars yoki so'm
    status      TEXT NOT NULL,    -- pending | review | paid | rejected | cancelled
    draft       TEXT NOT NULL,    -- tilak (JSON), to'lov tasdiqlangach osiladi
    receipt     TEXT,             -- chek: fayl yo'li (data/receipts) yoki Telegram file_id
    charge_id   TEXT,             -- Stars: telegram_payment_charge_id
    wish_id     INTEGER,
    created_at  TEXT NOT NULL,
    paid_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_orders_buyer ON orders (buyer_id, status);

-- Shar paketlari: sotib olingan, hali osilmagan premium sharlar
CREATE TABLE IF NOT EXISTS credits (
    user_id INTEGER NOT NULL,
    kind    TEXT NOT NULL,
    qty     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, kind)
);

-- Admin sovg'a qilgan premium sharlar (bloggerlar va h.k.): credits ga qo'shiladi, bu yerda tarixi
CREATE TABLE IF NOT EXISTS grants (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    items      TEXT NOT NULL,          -- JSON: {"yulduz": 2, "salyut": 1}
    note       TEXT NOT NULL DEFAULT '',
    by_id      INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    revoked    INTEGER NOT NULL DEFAULT 0   -- qaytarib olingan sharlar soni (-1: olinadigani qolmagan)
);

-- Sotib olingan premium bezaklar (fon / archa): "bg:kamin", "tree:atlas"
CREATE TABLE IF NOT EXISTS owned_themes (
    user_id INTEGER NOT NULL,
    item    TEXT NOT NULL,
    PRIMARY KEY (user_id, item)
);

-- Payme tranzaksiyalari (Merchant API): holat 1 yaratildi, 2 bajarildi, -1/-2 bekor
CREATE TABLE IF NOT EXISTS payme_tx (
    id           TEXT PRIMARY KEY,
    order_id     INTEGER NOT NULL,
    amount       INTEGER NOT NULL,   -- tiyin
    state        INTEGER NOT NULL,
    reason       INTEGER,
    pay_time     INTEGER NOT NULL,   -- Payme yuborgan vaqt (ms)
    create_time  INTEGER NOT NULL,
    perform_time INTEGER NOT NULL DEFAULT 0,
    cancel_time  INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_payme_order ON payme_tx (order_id, state);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Savdo voronkasi: kim qaysi bosqichga yetdi (kuniga bir marta yoziladi)
CREATE TABLE IF NOT EXISTS events (
    user_id INTEGER NOT NULL,
    event   TEXT NOT NULL,     -- form | pick | preview | checkout
    kind    TEXT NOT NULL DEFAULT '',
    day     TEXT NOT NULL,
    UNIQUE (user_id, event, day)
);

-- Jamoaviy shar: do'stlar bitta tilakka o'z qatorini qo'shadi
CREATE TABLE IF NOT EXISTS group_lines (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    wish_id    INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    name       TEXT NOT NULL,
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (wish_id, user_id)
);

-- Botda hali yo'q do'stga oldindan yozilgan tilak: do'st havolani ochib archa yaratganda osiladi
CREATE TABLE IF NOT EXISTS gifts (
    code       TEXT PRIMARY KEY,
    author_id  INTEGER NOT NULL,
    draft      TEXT NOT NULL,          -- JSON: tilak (add_wish bilan bir xil)
    paid_with  TEXT,                   -- credit | admin | NULL (bepul)
    created_at TEXT NOT NULL,
    claimed_by INTEGER,
    claimed_at TEXT,
    wish_id    INTEGER
);
CREATE INDEX IF NOT EXISTS gifts_author ON gifts(author_id);

-- Do'st chaqirish sovg'asi: har N ta do'st (archa ochgan) uchun bitta premium shar; n — nechanchi sovg'a
CREATE TABLE IF NOT EXISTS ref_rewards (
    user_id    INTEGER NOT NULL,
    n          INTEGER NOT NULL,
    kind       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, n)
);

-- Post uchun sovg'a havolasi: bosgan har kimga bitta premium shar (limit 0 — cheksiz)
CREATE TABLE IF NOT EXISTS promos (
    code       TEXT PRIMARY KEY,
    note       TEXT NOT NULL DEFAULT '',
    limit_n    INTEGER NOT NULL DEFAULT 0,
    active     INTEGER NOT NULL DEFAULT 1,
    by_id      INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS promo_claims (
    code       TEXT NOT NULL,
    user_id    INTEGER NOT NULL,
    kind       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (code, user_id)
);

-- Tabrik qutisi: havola (startapp=q…) — ochgan odam ismini yozadi, quti ochiladi
CREATE TABLE IF NOT EXISTS cards (
    code        TEXT PRIMARY KEY,
    owner_id    INTEGER NOT NULL,
    mode        TEXT NOT NULL,              -- one (bitta odamga) | all (hammaga)
    to_name     TEXT NOT NULL DEFAULT '',
    tpl         TEXT NOT NULL DEFAULT '',   -- logic.CARD_TPLS kaliti; '' — o'zi yozgan
    text        TEXT NOT NULL,
    box         TEXT NOT NULL,
    toy_kind    TEXT,                       -- ichidagi premium o'yinchoq (faqat «bitta odamga»)
    toy_taken_by INTEGER,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cards_owner ON cards (owner_id);
CREATE TABLE IF NOT EXISTS card_opens (
    code       TEXT NOT NULL,
    user_id    INTEGER NOT NULL,
    name       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (code, user_id)
);

-- O'zimga maktub: kelasi yangi yil arafasida bot egasiga yuboradi (har kimga bitta)
CREATE TABLE IF NOT EXISTS letters (
    user_id    INTEGER PRIMARY KEY,
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    deliver_at TEXT NOT NULL,        -- UTC ISO
    sent       INTEGER NOT NULL DEFAULT 0
);

-- Kanal/guruhga joylangan archa postlari (tilaklar soni yangilanib turadi)
CREATE TABLE IF NOT EXISTS channel_posts (
    chat_id    INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    owner_id   INTEGER NOT NULL,
    title      TEXT NOT NULL DEFAULT '',
    shown      INTEGER NOT NULL DEFAULT 0,   -- captionda ko'rsatilgan tilaklar soni
    created_at TEXT NOT NULL,
    PRIMARY KEY (chat_id, message_id)
);
CREATE INDEX IF NOT EXISTS channel_posts_owner ON channel_posts(owner_id);

-- Rasxodlar (reklama, bloger, server...): sof foyda = tushum − rasxod. Reklamaning kuzatish havolasi: ?startapp=ad<id>
CREATE TABLE IF NOT EXISTS expenses (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    amount     INTEGER NOT NULL,        -- so'm
    category   TEXT NOT NULL,           -- reklama | bloger | server | dizayn | boshqa
    note       TEXT NOT NULL DEFAULT '',
    day        TEXT NOT NULL,           -- Toshkent sanasi YYYY-MM-DD
    by_id      INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

-- Sovg'a qutilari: do'st archa tagiga qo'ygan quti, ichidagi sovg'a 1-yanvarda ochiladi
CREATE TABLE IF NOT EXISTS boxes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id    INTEGER NOT NULL,       -- archa egasi
    sender_id   INTEGER NOT NULL,
    sender_name TEXT NOT NULL DEFAULT '',
    gift        INTEGER NOT NULL,       -- logic.GIFTS id
    tier        TEXT NOT NULL,          -- t1..t5
    note        TEXT NOT NULL DEFAULT '',
    order_id    INTEGER,
    hidden      INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    opened_at   TEXT
);
CREATE INDEX IF NOT EXISTS idx_boxes_owner ON boxes (owner_id);

-- Ko'rilgan do'st archalari: ilovada «Do'stlarim archalari» ro'yxati (oxirgi ko'rilgan vaqt)
CREATE TABLE IF NOT EXISTS visits (
    viewer_id  INTEGER NOT NULL,
    owner_id   INTEGER NOT NULL,
    at         TEXT NOT NULL,
    PRIMARY KEY (viewer_id, owner_id)
);

-- Zayavkali (yopiq) kanalga qo'shilish so'rovlari: so'rov yuborgan — a'zo hisoblanadi
CREATE TABLE IF NOT EXISTS join_requests (
    user_id    INTEGER NOT NULL,
    chat_id    INTEGER NOT NULL,
    at         TEXT NOT NULL,
    PRIMARY KEY (user_id, chat_id)
);

-- Majburiy kanal: tekshiruvda a'zo bo'lmagan (passed=0) va keyin a'zo bo'lgan (passed=1) foydalanuvchilar
CREATE TABLE IF NOT EXISTS gate (
    ref        TEXT NOT NULL,
    user_id    INTEGER NOT NULL,
    passed     INTEGER NOT NULL DEFAULT 0,
    at         TEXT NOT NULL,
    PRIMARY KEY (ref, user_id)
);
CREATE INDEX IF NOT EXISTS idx_gate_passed ON gate (ref, passed, at);

-- «Meni qanchalik bilasan?» testi: har egada bitta test (qayta yaratilsa — eski natijalar o'chadi)
CREATE TABLE IF NOT EXISTS quizzes (
    owner_id   INTEGER PRIMARY KEY,
    theme      TEXT NOT NULL,            -- quiz_bank mavzusi | aralash | own
    items      TEXT NOT NULL,            -- JSON: [{tag, q, a:[{e,t}×4], ans}]
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_plays (
    owner_id   INTEGER NOT NULL,
    player_id  INTEGER NOT NULL,
    name       TEXT NOT NULL DEFAULT '',
    picks      TEXT NOT NULL DEFAULT '[]',   -- JSON: har savolga tanlangan javob (-1 — hali javob yo'q)
    score      INTEGER NOT NULL DEFAULT 0,
    done       INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    done_at    TEXT,
    PRIMARY KEY (owner_id, player_id)
);

-- Secret Santa: do'stlar guruhi (davra). Taqdir tanlagach har kimga bitta odam (target) tushadi
CREATE TABLE IF NOT EXISTS santa_groups (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    code       TEXT NOT NULL UNIQUE,
    title      TEXT NOT NULL,
    owner_id   INTEGER NOT NULL,
    drawn_at   TEXT,
    revealed   INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
-- a'zo: target — kimning Santasi; sent — sovg'a (wish:ID | box:ID | bot:ID);
-- g_* — shu odam o'z Santasini topish o'yini (urinishlar, xato ismlar, topdimi)
CREATE TABLE IF NOT EXISTS santa_members (
    group_id   INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    name       TEXT NOT NULL DEFAULT '',
    joined_at  TEXT NOT NULL,
    target_id  INTEGER,
    sent       TEXT,
    gift_title TEXT NOT NULL DEFAULT '',
    g_tries    INTEGER NOT NULL DEFAULT 0,
    g_wrong    TEXT NOT NULL DEFAULT '',
    g_found    INTEGER NOT NULL DEFAULT 0,
    w_kind     TEXT,
    w_gift     INTEGER,
    w_note     TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (group_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_santa_user ON santa_members (user_id);
-- Santa pochtasi: Santa va u sovg'a qiladigan odam o'rtasida anonim xatlar (bot yetkazadi)
CREATE TABLE IF NOT EXISTS santa_mail (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id   INTEGER NOT NULL,
    santa_id   INTEGER NOT NULL,
    target_id  INTEGER NOT NULL,
    from_santa INTEGER NOT NULL,
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_santa_mail ON santa_mail (group_id, santa_id);
-- Notanish Santa qopi: to'langan sovg'a; tarqatish kuni target tanlanib, archasiga qo'yiladi
CREATE TABLE IF NOT EXISTS santa_sack (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL UNIQUE,
    name         TEXT NOT NULL DEFAULT '',
    order_id     INTEGER,
    gift         TEXT NOT NULL,          -- JSON: {"type": "toy"|"box", "kind"|"gift", "text"|"note"}
    amount       INTEGER NOT NULL,
    target_id    INTEGER,
    ref          TEXT,
    bot_ref      TEXT,                   -- juft topilmadi: bot unga xuddi shunday sovg'a qo'ydi (wish:ID | box:ID)
    created_at   TEXT NOT NULL,
    delivered_at TEXT
);
"""


def _day_start() -> str:
    """Toshkent vaqti bilan bugungi kun boshi (UTC ISO) — «bugun» hisoblari uchun."""
    from datetime import timedelta
    tash = datetime.now(timezone.utc) + timedelta(hours=5)
    start = tash.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(hours=5)
    return start.isoformat(timespec="seconds")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA busy_timeout=5000")
        await self._conn.executescript(SCHEMA)
        cols = {r[1] for r in await (await self._conn.execute("PRAGMA table_info(orders)")).fetchall()}
        if "pack_qty" not in cols:   # paket buyurtmasi: nechta shar (0 — oddiy bitta tilak)
            await self._conn.execute("ALTER TABLE orders ADD COLUMN pack_qty INTEGER NOT NULL DEFAULT 0")
        if "reject_reason" not in cols:   # rad etilganda admin tanlagan sabab (notreceipt — chek o'rniga boshqa rasm)
            await self._conn.execute("ALTER TABLE orders ADD COLUMN reject_reason TEXT")
        wcols = {r[1] for r in await (await self._conn.execute("PRAGMA table_info(wishes)")).fetchall()}
        # media fayl nomi, kapsula sanasi, jamoa kodi; medalyon sanalari/izohlari (JSON), uzuk savoli (JSON), maktubga javob
        for col in ("audio", "photo", "video", "open_on", "group_code", "story", "ask", "reply"):
            if col not in wcols:
                await self._conn.execute(f"ALTER TABLE wishes ADD COLUMN {col} TEXT")
        # sirli shar urinishlari, topildi, kapsula/pochta xabari yuborildi; uzuk: tanlangan javob (1/2);
        # reply_of — bu maktub qaysi tilakka javob (javobga yana javob yozilmaydi)
        for col in ("guess_tries", "guessed", "notified", "pick", "reply_of"):
            if col not in wcols:
                await self._conn.execute(f"ALTER TABLE wishes ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0")
        ccols = {r[1] for r in await (await self._conn.execute("PRAGMA table_info(cards)")).fetchall()}
        for col in ("audio", "photo", "call", "tiny", "sign", "big"):   # ovoz / surat (fayl nomi); «Kattalashtir»: murojaat, mitti xat, imzo
            if col not in ccols:
                await self._conn.execute(f"ALTER TABLE cards ADD COLUMN {col} TEXT")
        kcols = {r[1] for r in await (await self._conn.execute("PRAGMA table_info(santa_sack)")).fetchall()}
        if kcols and "bot_ref" not in kcols:
            await self._conn.execute("ALTER TABLE santa_sack ADD COLUMN bot_ref TEXT")
        scols = {r[1] for r in await (await self._conn.execute("PRAGMA table_info(santa_members)")).fetchall()}
        if scols and "w_kind" not in scols:   # Santadan istak (o'yinchoq yoki quti + izoh)
            await self._conn.execute("ALTER TABLE santa_members ADD COLUMN w_kind TEXT")
            await self._conn.execute("ALTER TABLE santa_members ADD COLUMN w_gift INTEGER")
            await self._conn.execute("ALTER TABLE santa_members ADD COLUMN w_note TEXT NOT NULL DEFAULT ''")
        ucols = {r[1] for r in await (await self._conn.execute("PRAGMA table_info(users)")).fetchall()}
        if "region" not in ucols:   # viloyatlar bellashuvi (logic.REGIONS kaliti)
            await self._conn.execute("ALTER TABLE users ADD COLUMN region TEXT")
        if "source" not in ucols:   # qaysi reklama havolasi orqali kelgan: "ad7" (faqat birinchi kirishda yoziladi)
            await self._conn.execute("ALTER TABLE users ADD COLUMN source TEXT")
            await self._conn.execute("CREATE INDEX IF NOT EXISTS idx_users_source ON users (source)")
        if "lang" not in ucols:   # interfeys tili (i18n.LANGS); NULL — hali tanlanmagan, o'zbekcha
            await self._conn.execute("ALTER TABLE users ADD COLUMN lang TEXT")
        if "lang_asked" not in ucols:   # 1 — tilni o'zi tanlagan (ilova bir marta so'raydi)
            await self._conn.execute("ALTER TABLE users ADD COLUMN lang_asked INTEGER NOT NULL DEFAULT 0")
        tcols = {r[1] for r in await (await self._conn.execute("PRAGMA table_info(trees)")).fetchall()}
        for col in ("bg", "style", "want"):   # fon, archa ko'rinishi, egasi xohlagan shar (NULL — standart)
            if col not in tcols:
                await self._conn.execute(f"ALTER TABLE trees ADD COLUMN {col} TEXT")
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()

    @property
    def conn(self) -> aiosqlite.Connection:
        assert self._conn is not None, "Database.connect() chaqirilmagan"
        return self._conn

    async def _one(self, sql: str, *args) -> aiosqlite.Row | None:
        async with self.conn.execute(sql, args) as cur:
            return await cur.fetchone()

    async def _all(self, sql: str, *args) -> list[aiosqlite.Row]:
        async with self.conn.execute(sql, args) as cur:
            return list(await cur.fetchall())

    async def _scalar(self, sql: str, *args) -> int:
        row = await self._one(sql, *args)
        return int(row[0] or 0) if row else 0

    # --------------------------------------------------------------- settings
    async def get_setting(self, key: str, default: str | None = "") -> str | None:
        row = await self._one("SELECT value FROM settings WHERE key = ?", key)
        return row["value"] if row else default

    async def set_setting(self, key: str, value: str) -> None:
        await self.conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        await self.conn.commit()

    # ------------------------------------------------------------------ users
    async def upsert_user(self, user_id: int, full_name: str, username: str | None,
                          referrer_id: int | None = None, source: str | None = None) -> bool:
        """Foydalanuvchini qo'shadi yoki ismini yangilaydi. -> "new" (yangi) | "back" (bloklagan edi, qaytdi) | "".
        source — reklama havolasi ("ad7"), faqat yangi foydalanuvchiga yoziladi."""
        ref = referrer_id if referrer_id and referrer_id != user_id else None
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO users (user_id, full_name, username, referrer_id, source, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, full_name, username, ref, source or None, now_iso()),
        )
        created = cur.rowcount > 0
        back = False
        if not created:
            cur = await self.conn.execute("UPDATE users SET blocked = 0 WHERE user_id = ? AND blocked = 1", (user_id,))
            back = cur.rowcount > 0
            await self.conn.execute(
                "UPDATE users SET full_name = ?, username = ? WHERE user_id = ?",
                (full_name, username, user_id),
            )
        await self.conn.commit()
        return "new" if created else "back" if back else ""

    async def get_lang(self, user_id: int) -> str | None:
        row = await self._one("SELECT lang FROM users WHERE user_id = ?", user_id)
        return row[0] if row else None

    async def lang_asked(self, user_id: int) -> bool:
        row = await self._one("SELECT lang_asked FROM users WHERE user_id = ?", user_id)
        return bool(row and row[0])

    async def set_lang(self, user_id: int, lang: str, only_empty: bool = False) -> None:
        """only_empty — Telegram tilidan avtomatik (tanlangan tilni bosmaydi); aks holda odam o'zi tanladi."""
        if only_empty:
            await self.conn.execute("UPDATE users SET lang = ? WHERE user_id = ? AND lang IS NULL", (lang, user_id))
        else:
            await self.conn.execute("UPDATE users SET lang = ?, lang_asked = 1 WHERE user_id = ?", (lang, user_id))
        await self.conn.commit()

    async def langs_of(self, ids: list[int]) -> dict[int, str]:
        """Tarqatma uchun: {user_id: til} (tanlamaganlar — ro'yxatda yo'q)."""
        out: dict[int, str] = {}
        for i in range(0, len(ids), 500):
            part = ids[i:i + 500]
            rows = await self._all(f"SELECT user_id, lang FROM users WHERE lang IS NOT NULL AND user_id IN "
                                   f"({','.join('?' * len(part))})", *part)
            out.update({r[0]: r[1] for r in rows})
        return out

    async def get_user(self, user_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM users WHERE user_id = ?", user_id)

    async def find_user(self, q: str) -> aiosqlite.Row | None:
        """Telegram ID, @username yoki t.me/username bo'yicha."""
        q = q.strip().rsplit("/", 1)[-1].lstrip("@")
        if q.isdigit():
            return await self.get_user(int(q))
        return await self._one("SELECT * FROM users WHERE username = ? COLLATE NOCASE", q) if q else None

    async def set_subscribed(self, user_id: int, value: bool) -> None:
        await self.conn.execute("UPDATE users SET subscribed = ? WHERE user_id = ?", (int(value), user_id))
        await self.conn.commit()

    async def user_count(self) -> int:
        return await self._scalar("SELECT COUNT(*) FROM users") or 0

    async def set_blocked(self, user_id: int) -> bool:
        """Bloklagan deb belgilaydi. Avval bloklanmagan bo'lsa True (yangi hodisa)."""
        cur = await self.conn.execute("UPDATE users SET blocked = 1 WHERE user_id = ? AND blocked = 0", (user_id,))
        await self.conn.commit()
        return cur.rowcount > 0

    # ------------------------------------------------------------------ trees
    async def get_tree(self, owner_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM trees WHERE owner_id = ?", owner_id)

    async def create_tree(self, owner_id: int, title: str) -> None:
        await self.conn.execute(
            "INSERT INTO trees (owner_id, title, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(owner_id) DO UPDATE SET title = excluded.title",
            (owner_id, title, now_iso()),
        )
        await self.conn.commit()

    async def set_theme(self, owner_id: int, part: str, theme_id: str) -> None:
        col = "bg" if part == "bg" else "style"
        await self.conn.execute(f"UPDATE trees SET {col} = ? WHERE owner_id = ?", (theme_id, owner_id))
        await self.conn.commit()

    async def owned_themes(self, user_id: int) -> set[str]:
        return {r["item"] for r in await self._all("SELECT item FROM owned_themes WHERE user_id = ?", user_id)}

    async def own_theme(self, user_id: int, item: str) -> None:
        await self.conn.execute("INSERT OR IGNORE INTO owned_themes (user_id, item) VALUES (?, ?)", (user_id, item))
        await self.conn.commit()

    async def tree_owner_ids(self) -> list[int]:
        rows = await self._all(
            "SELECT t.owner_id FROM trees t JOIN users u ON u.user_id = t.owner_id WHERE u.blocked = 0"
        )
        return [r["owner_id"] for r in rows]

    # ----------------------------------------------------------------- wishes
    async def add_wish(self, owner_id: int, author_id: int, data: dict) -> int:
        cur = await self.conn.execute(
            "INSERT INTO wishes (owner_id, author_id, author_name, kind, premium, text, advice_kind, advice_text, "
            "riddle_q, riddle_a, audio, photo, video, open_on, group_code, story, ask, reply_of, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                owner_id, author_id, data.get("author_name"), data["kind"], int(bool(data.get("premium"))),
                data["text"], data.get("advice_kind"), data.get("advice_text"),
                data.get("riddle_q"), data.get("riddle_a"), data.get("audio"), data.get("photo"),
                data.get("video"), data.get("open_on"), data.get("group_code"), data.get("story"), data.get("ask"),
                int(data.get("reply_of") or 0), now_iso(),
            ),
        )
        await self.conn.commit()
        return int(cur.lastrowid)

    async def wishes(self, owner_id: int) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM wishes WHERE owner_id = ? ORDER BY id", owner_id)

    async def wish(self, wish_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM wishes WHERE id = ?", wish_id)

    async def wish_count(self, owner_id: int) -> int:
        return await self._scalar("SELECT COUNT(*) FROM wishes WHERE owner_id = ? AND hidden = 0", owner_id)

    async def free_wish_count(self, author_id: int) -> int:
        return await self._scalar("SELECT COUNT(*) FROM wishes WHERE author_id = ? AND premium = 0", author_id)

    async def visit(self, viewer_id: int, owner_id: int) -> None:
        await self.conn.execute(
            "INSERT INTO visits (viewer_id, owner_id, at) VALUES (?, ?, ?) "
            "ON CONFLICT(viewer_id, owner_id) DO UPDATE SET at = excluded.at", (viewer_id, owner_id, now_iso()))
        await self.conn.commit()

    # ------------------------------------------------------- zayavkali kanallar
    async def add_join_request(self, user_id: int, chat_id: int) -> None:
        await self.conn.execute("INSERT OR IGNORE INTO join_requests (user_id, chat_id, at) VALUES (?, ?, ?)",
                                (user_id, chat_id, now_iso()))
        await self.conn.commit()

    async def has_join_request(self, user_id: int, chat_id: int) -> bool:
        async with self.conn.execute("SELECT 1 FROM join_requests WHERE user_id = ? AND chat_id = ?",
                                     (user_id, chat_id)) as cur:
            return await cur.fetchone() is not None

    # ------------------------------------------------------- majburiy kanal hisobi
    async def gate_missing(self, ref: str, user_id: int) -> None:
        await self.conn.execute("INSERT OR IGNORE INTO gate (ref, user_id, passed, at) VALUES (?, ?, 0, ?)",
                                (ref, user_id, now_iso()))
        await self.conn.commit()

    async def gate_pass(self, ref: str, user_id: int) -> bool:
        """Oldin a'zo bo'lmagan foydalanuvchi endi a'zo — True (bir marta sanaladi)."""
        cur = await self.conn.execute("UPDATE gate SET passed = 1, at = ? WHERE ref = ? AND user_id = ? AND passed = 0",
                                      (now_iso(), ref, user_id))
        await self.conn.commit()
        return cur.rowcount > 0

    async def gate_pending(self) -> list[aiosqlite.Row]:
        return await self._all("SELECT ref, user_id FROM gate WHERE passed = 0")

    async def gate_count(self, ref: str, since: str = "") -> int:
        return await self._scalar("SELECT COUNT(*) FROM gate WHERE ref = ? AND passed = 1 AND at >= ?", ref, since)

    async def gate_reset(self, ref: str) -> None:
        await self.conn.execute("DELETE FROM gate WHERE ref = ?", (ref,))
        await self.conn.commit()

    async def visited_trees(self, viewer_id: int, limit: int = 40) -> list[aiosqlite.Row]:
        """Ko'rgan yoki tilak qoldirgan do'st archalari — oxirgi ko'rilgani birinchi."""
        return await self._all(
            "SELECT t.owner_id, t.title, MAX(x.at) AS at, "
            "(SELECT COUNT(*) FROM wishes w WHERE w.owner_id = t.owner_id AND w.hidden = 0) AS n, "
            "EXISTS(SELECT 1 FROM wishes w WHERE w.owner_id = t.owner_id AND w.author_id = ?) AS mine "
            "FROM (SELECT owner_id, at FROM visits WHERE viewer_id = ? "
            "      UNION ALL SELECT owner_id, created_at FROM wishes WHERE author_id = ?) x "
            "JOIN trees t ON t.owner_id = x.owner_id WHERE x.owner_id != ? "
            "GROUP BY t.owner_id ORDER BY at DESC LIMIT ?", viewer_id, viewer_id, viewer_id, viewer_id, limit)

    async def free_wish_exists(self, owner_id: int, author_id: int) -> bool:
        return bool(await self._scalar(
            "SELECT COUNT(*) FROM wishes WHERE owner_id = ? AND author_id = ? AND premium = 0", owner_id, author_id
        ))

    async def riddle_attempt(self, wish_id: int, solved: bool) -> None:
        if solved:
            await self.conn.execute("UPDATE wishes SET unlocked_at = ? WHERE id = ?", (now_iso(), wish_id))
        else:
            await self.conn.execute("UPDATE wishes SET riddle_tries = riddle_tries + 1 WHERE id = ?", (wish_id,))
        await self.conn.commit()

    async def delete_wish(self, wish_id: int) -> None:
        await self.conn.execute("DELETE FROM wishes WHERE id = ?", (wish_id,))
        await self.conn.commit()

    async def hide_wish(self, wish_id: int, hidden: bool = True) -> None:
        await self.conn.execute("UPDATE wishes SET hidden = ? WHERE id = ?", (int(hidden), wish_id))
        await self.conn.commit()

    # ----------------------------------------------------------------- orders
    async def create_order(self, buyer_id: int, owner_id: int, kind: str, method: str, amount: int,
                           draft: dict, status: str = "pending", pack_qty: int = 0) -> int:
        cur = await self.conn.execute(
            "INSERT INTO orders (buyer_id, owner_id, kind, method, amount, status, draft, created_at, pack_qty) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (buyer_id, owner_id, kind, method, amount, status, json.dumps(draft, ensure_ascii=False), now_iso(),
             pack_qty),
        )
        await self.conn.commit()
        return int(cur.lastrowid)

    async def order(self, order_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM orders WHERE id = ?", order_id)

    async def latest_card_order(self, buyer_id: int) -> aiosqlite.Row | None:
        """Chek kutilayotgan oxirgi karta buyurtmasi."""
        return await self._one(
            "SELECT * FROM orders WHERE buyer_id = ? AND method = 'card' AND status = 'pending' ORDER BY id DESC LIMIT 1",
            buyer_id,
        )

    async def set_order(self, order_id: int, **fields) -> None:
        cols = ", ".join(f"{k} = ?" for k in fields)
        await self.conn.execute(f"UPDATE orders SET {cols} WHERE id = ?", (*fields.values(), order_id))
        await self.conn.commit()

    async def fake_receipts(self, buyer_id: int, hours: int = 24) -> int:
        """Oxirgi N soatda «Bu chek emas» deb rad etilgan buyurtmalar soni."""
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
        return await self._scalar("SELECT COUNT(*) FROM orders WHERE buyer_id = ? AND reject_reason = 'notreceipt' "
                                  "AND created_at >= ?", buyer_id, since) or 0

    async def claim_order(self, order_id: int, from_status: tuple[str, ...], **fields) -> bool:
        """Holat hali `from_status` da bo'lsa yangilaydi (ikki marta tasdiqlashdan himoya)."""
        cols = ", ".join(f"{k} = ?" for k in fields)
        marks = ", ".join("?" for _ in from_status)
        cur = await self.conn.execute(
            f"UPDATE orders SET {cols} WHERE id = ? AND status IN ({marks})",
            (*fields.values(), order_id, *from_status),
        )
        await self.conn.commit()
        return cur.rowcount > 0

    # ------------------------------------------------------------------ payme
    async def payme_tx(self, tx_id: str) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM payme_tx WHERE id = ?", tx_id)

    async def payme_active(self, order_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM payme_tx WHERE order_id = ? AND state IN (1, 2) LIMIT 1", order_id)

    async def payme_add(self, tx_id: str, order_id: int, amount: int, pay_time: int, create_time: int) -> None:
        await self.conn.execute(
            "INSERT INTO payme_tx (id, order_id, amount, state, pay_time, create_time) VALUES (?, ?, ?, 1, ?, ?)",
            (tx_id, order_id, amount, pay_time, create_time))
        await self.conn.commit()

    async def payme_set(self, tx_id: str, **fields) -> None:
        cols = ", ".join(f"{k} = ?" for k in fields)
        await self.conn.execute(f"UPDATE payme_tx SET {cols} WHERE id = ?", (*fields.values(), tx_id))
        await self.conn.commit()

    async def payme_range(self, start: int, end: int) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM payme_tx WHERE create_time BETWEEN ? AND ? ORDER BY create_time",
                               start, end)

    # ---------------------------------------------------------------- paketlar
    async def credits(self, user_id: int) -> dict[str, int]:
        rows = await self._all("SELECT kind, qty FROM credits WHERE user_id = ? AND qty > 0", user_id)
        return {r["kind"]: r["qty"] for r in rows}

    async def add_credits(self, user_id: int, kind: str, qty: int) -> None:
        await self.conn.execute(
            "INSERT INTO credits (user_id, kind, qty) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id, kind) DO UPDATE SET qty = qty + excluded.qty", (user_id, kind, qty))
        await self.conn.commit()

    async def use_credit(self, user_id: int, kind: str) -> bool:
        """Paketdan bitta sharni oladi (atomar: ikki marta ishlatib bo'lmaydi)."""
        cur = await self.conn.execute(
            "UPDATE credits SET qty = qty - 1 WHERE user_id = ? AND kind = ? AND qty > 0", (user_id, kind))
        await self.conn.commit()
        return cur.rowcount > 0

    async def revoke_effects(self, order) -> dict:
        """Xato tasdiqlangan buyurtmaning natijasini qaytarib oladi. -> nima olindi (admin uchun)."""
        out: dict = {"wish": 0, "credits": 0, "themes": 0, "box": 0, "card": 0}
        d = json.loads(order["draft"] or "{}")
        uid, kind = order["buyer_id"], order["kind"]

        async def take(k: str, q: int) -> None:
            out["credits"] += await self.take_credits(uid, k, q)

        async def unown(item: str) -> None:
            cur = await self.conn.execute("DELETE FROM owned_themes WHERE user_id = ? AND item = ?", (uid, item))
            out["themes"] += cur.rowcount
            part, _, tid = item.partition(":")
            if part in ("bg", "tree"):   # qo'yilgan bo'lsa — bepul standartga qaytadi
                col = "bg" if part == "bg" else "style"
                from archa.logic import DEFAULT_THEME
                await self.conn.execute(f"UPDATE trees SET {col} = ? WHERE owner_id = ? AND {col} = ?",
                                        (DEFAULT_THEME[part], uid, tid))

        if kind == "bundle":
            for k, q in (d.get("items") or {}).items():
                await take(k, int(q))
        elif kind == "tbundle":
            for item in d.get("themes") or []:
                await unown(item)
        elif kind == "box":
            cur = await self.conn.execute("DELETE FROM boxes WHERE order_id = ?", (order["id"],))
            out["box"] = cur.rowcount
        elif kind == "tq":
            card = await self._one("SELECT toy FROM cards WHERE code = ?", d.get("code") or "")
            if card:
                await self.conn.execute("DELETE FROM cards WHERE code = ?", (d["code"],))
                out["card"] = 1
                if card["toy"]:   # qutiga solingan o'z o'yinchog'i egasiga qaytadi
                    await self.conn.execute(
                        "INSERT INTO credits (user_id, kind, qty) VALUES (?, ?, 1) "
                        "ON CONFLICT(user_id, kind) DO UPDATE SET qty = qty + 1", (uid, card["toy"]))
        elif order["pack_qty"]:
            await take(kind, order["pack_qty"])
        elif ":" in kind:
            await unown(kind)
        elif order["wish_id"]:
            cur = await self.conn.execute("DELETE FROM wishes WHERE id = ?", (order["wish_id"],))
            out["wish"] = cur.rowcount
        await self.conn.commit()
        return out

    async def take_credits(self, user_id: int, kind: str, qty: int) -> int:
        """Ishlatilmagan sharlardan ko'pi bilan qty tasini oladi; nechtasi olinganini qaytaradi."""
        have = await self._scalar("SELECT qty FROM credits WHERE user_id = ? AND kind = ?", user_id, kind) or 0
        n = min(have, qty)
        if n:
            await self.conn.execute("UPDATE credits SET qty = qty - ? WHERE user_id = ? AND kind = ?", (n, user_id, kind))
            await self.conn.commit()
        return n

    # --------------------------------------------------------- admin sovg'alari
    async def add_grant(self, user_id: int, items: dict[str, int], note: str, by_id: int) -> int:
        for kind, qty in items.items():
            await self.conn.execute(
                "INSERT INTO credits (user_id, kind, qty) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id, kind) DO UPDATE SET qty = qty + excluded.qty", (user_id, kind, qty))
        cur = await self.conn.execute(
            "INSERT INTO grants (user_id, items, note, by_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, json.dumps(items), note, by_id, now_iso()))
        await self.conn.commit()
        return cur.lastrowid

    async def grants(self, limit: int = 100) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT g.*, u.full_name, u.username, a.full_name AS by_name FROM grants g "
            "LEFT JOIN users u ON u.user_id = g.user_id LEFT JOIN users a ON a.user_id = g.by_id "
            "ORDER BY g.id DESC LIMIT ?", limit)

    async def grant(self, grant_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM grants WHERE id = ?", grant_id)

    async def mark_revoked(self, grant_id: int, n: int) -> None:
        await self.conn.execute("UPDATE grants SET revoked = ? WHERE id = ?", (n or -1, grant_id))
        await self.conn.commit()

    async def gifted_used(self, user_id: int) -> int:
        """Shu odam umrida osgan premium sharlar soni (sovg'a sharlari ishlatilganini ko'rish uchun)."""
        return await self._scalar("SELECT COUNT(*) FROM wishes WHERE author_id = ? AND premium = 1", user_id) or 0

    # ------------------------------------------------------------------ savdo
    async def track(self, user_id: int, event: str, kind: str, day: str) -> None:
        await self.conn.execute("INSERT OR IGNORE INTO events (user_id, event, kind, day) VALUES (?, ?, ?, ?)",
                                (user_id, event, kind, day))
        await self.conn.commit()

    async def funnel(self, since: str) -> dict:
        out = {}
        for ev in ("form", "pick", "preview", "checkout"):
            out[ev] = await self._scalar("SELECT COUNT(DISTINCT user_id) FROM events WHERE event = ? AND day >= ?", ev, since) or 0
        out["paid"] = await self._scalar(
            "SELECT COUNT(DISTINCT buyer_id) FROM orders WHERE status = 'paid' AND pack_qty = 0 AND substr(paid_at, 1, 10) >= ?",
            since) or 0
        return out

    async def sales(self, since: str) -> tuple[int, int, list[aiosqlite.Row]]:
        """(so'm, soni, [(kind, n)]) — `since` (YYYY-MM-DD) dan beri to'langan buyurtmalar."""
        uzs = await self._scalar("SELECT SUM(amount) FROM orders WHERE status = 'paid' AND method != 'stars' "
                                 "AND substr(paid_at, 1, 10) >= ?", since) or 0
        n = await self._scalar("SELECT COUNT(*) FROM orders WHERE status = 'paid' AND substr(paid_at, 1, 10) >= ?", since) or 0
        top = await self._all("SELECT kind, COUNT(*) AS n FROM orders WHERE status = 'paid' AND substr(paid_at, 1, 10) >= ? "
                              "GROUP BY kind ORDER BY n DESC LIMIT 6", since)
        return uzs, n, top

    async def reviewing(self, buyer_id: int, owner_id: int) -> list[str]:
        """Chek yuborilgan, admin hali tasdiqlamagan sharlar (shu archaga)."""
        rows = await self._all("SELECT kind FROM orders WHERE buyer_id = ? AND owner_id = ? AND status = 'review' "
                               "AND pack_qty = 0 ORDER BY id", buyer_id, owner_id)
        return [r["kind"] for r in rows]

    async def has_paid_premium(self, user_id: int) -> bool:
        return bool(await self._scalar(
            "SELECT 1 FROM orders WHERE buyer_id = ? AND status IN ('paid', 'review') AND pack_qty = 0 LIMIT 1", user_id))

    async def premium_proof(self, owner_id: int) -> tuple[int, str | None]:
        row = await self._one("SELECT COUNT(*) AS n, MAX(created_at) AS last FROM wishes "
                              "WHERE owner_id = ? AND premium = 1 AND hidden = 0", owner_id)
        return (row["n"] or 0, row["last"]) if row else (0, None)

    async def set_want(self, owner_id: int, kind: str | None) -> None:
        await self.conn.execute("UPDATE trees SET want = ? WHERE owner_id = ?", (kind, owner_id))
        await self.conn.commit()

    # ------------------------------------------------------------------ yangi sharlar
    async def wish_by_group(self, code: str) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM wishes WHERE group_code = ?", code)

    async def group_lines(self, wish_id: int) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM group_lines WHERE wish_id = ? ORDER BY id", wish_id)

    async def add_group_line(self, wish_id: int, user_id: int, name: str, text: str) -> bool:
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO group_lines (wish_id, user_id, name, text, created_at) VALUES (?, ?, ?, ?, ?)",
            (wish_id, user_id, name, text, now_iso()))
        await self.conn.commit()
        return cur.rowcount > 0

    async def set_reply(self, wish_id: int, text: str) -> bool:
        """Maktubga javob — faqat bir marta."""
        cur = await self.conn.execute("UPDATE wishes SET reply = ? WHERE id = ? AND reply IS NULL", (text, wish_id))
        await self.conn.commit()
        return cur.rowcount > 0

    async def set_pick(self, wish_id: int, n: int) -> bool:
        """Uzuk: javob tanlash — faqat bir marta."""
        cur = await self.conn.execute("UPDATE wishes SET pick = ? WHERE id = ? AND pick = 0", (n, wish_id))
        await self.conn.commit()
        return cur.rowcount > 0

    async def guess(self, wish_id: int, ok: bool) -> None:
        await self.conn.execute(
            "UPDATE wishes SET guess_tries = guess_tries + 1, guessed = MAX(guessed, ?) WHERE id = ?", (int(ok), wish_id))
        await self.conn.commit()

    async def tree_author_names(self, owner_id: int) -> list[str]:
        rows = await self._all(
            "SELECT DISTINCT author_name FROM wishes WHERE owner_id = ? AND author_name IS NOT NULL", owner_id)
        return [r["author_name"] for r in rows]

    async def recent_names(self, limit: int = 60) -> list[str]:
        rows = await self._all("SELECT full_name FROM users WHERE full_name != '' ORDER BY rowid DESC LIMIT ?", limit)
        return [r["full_name"] for r in rows]

    async def due_capsules(self, today: str) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT * FROM wishes WHERE open_on IS NOT NULL AND open_on <= ? AND notified = 0 AND hidden = 0", today)

    async def mail_wishes(self, kinds: tuple[str, ...]) -> list[aiosqlite.Row]:
        marks = ",".join("?" * len(kinds))
        return await self._all(
            f"SELECT * FROM wishes WHERE kind IN ({marks}) AND notified = 0 AND hidden = 0 AND open_on IS NULL", *kinds)

    async def set_notified(self, wish_id: int) -> None:
        await self.conn.execute("UPDATE wishes SET notified = 1 WHERE id = ?", (wish_id,))
        await self.conn.commit()

    # ------------------------------------------------------------------ gifts
    async def add_gift(self, code: str, author_id: int, draft: dict, paid_with: str | None) -> None:
        await self.conn.execute(
            "INSERT INTO gifts (code, author_id, draft, paid_with, created_at) VALUES (?, ?, ?, ?, ?)",
            (code, author_id, json.dumps(draft, ensure_ascii=False), paid_with, now_iso()))
        await self.conn.commit()

    async def gift(self, code: str) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM gifts WHERE code = ?", code)

    async def gifts_of(self, author_id: int) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT g.*, t.title AS owner_title FROM gifts g LEFT JOIN trees t ON t.owner_id = g.claimed_by "
            "WHERE g.author_id = ? ORDER BY g.created_at DESC LIMIT 50", author_id)

    async def pending_gifts(self, author_id: int) -> int:
        return await self._scalar(
            "SELECT COUNT(*) FROM gifts WHERE author_id = ? AND claimed_by IS NULL", author_id)

    async def claim_gift(self, code: str, owner_id: int) -> bool:
        """Atomar: bitta sovg'ani faqat bir kishi oladi, muallif o'zi ololmaydi."""
        cur = await self.conn.execute(
            "UPDATE gifts SET claimed_by = ?, claimed_at = ? WHERE code = ? AND claimed_by IS NULL AND author_id != ?",
            (owner_id, now_iso(), code, owner_id))
        await self.conn.commit()
        return cur.rowcount > 0

    async def set_gift_wish(self, code: str, wish_id: int) -> None:
        await self.conn.execute("UPDATE gifts SET wish_id = ? WHERE code = ?", (wish_id, code))
        await self.conn.commit()

    async def delete_gift(self, code: str, author_id: int) -> aiosqlite.Row | None:
        row = await self._one(
            "SELECT * FROM gifts WHERE code = ? AND author_id = ? AND claimed_by IS NULL", code, author_id)
        if row:
            await self.conn.execute("DELETE FROM gifts WHERE code = ? AND claimed_by IS NULL", (code,))
            await self.conn.commit()
        return row

    # ------------------------------------------------------------------ stats
    # -------------------------------------------------------- do'st chaqirish
    async def ref_friends(self, user_id: int, limit: int = 0) -> list[aiosqlite.Row]:
        """Havolasi orqali kelib, o'z archasini ochgan do'stlar (eng yangisi birinchi)."""
        sql = ("SELECT u.user_id, u.full_name, t.created_at FROM users u JOIN trees t ON t.owner_id = u.user_id "
               "WHERE u.referrer_id = ? ORDER BY t.created_at DESC")
        return await self._all(sql + (f" LIMIT {int(limit)}" if limit else ""), user_id)

    async def ref_count(self, user_id: int) -> int:
        return await self._scalar(
            "SELECT COUNT(*) FROM users u JOIN trees t ON t.owner_id = u.user_id WHERE u.referrer_id = ?", user_id)

    async def ref_claimed(self, user_id: int) -> int:
        return await self._scalar("SELECT COUNT(*) FROM ref_rewards WHERE user_id = ?", user_id)

    async def add_ref_reward(self, user_id: int, n: int, kind: str) -> bool:
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO ref_rewards (user_id, n, kind, created_at) VALUES (?, ?, ?, ?)",
            (user_id, n, kind, now_iso()))
        if cur.rowcount > 0:
            await self.conn.execute(
                "INSERT INTO credits (user_id, kind, qty) VALUES (?, ?, 1) "
                "ON CONFLICT(user_id, kind) DO UPDATE SET qty = qty + 1", (user_id, kind))
        await self.conn.commit()
        return cur.rowcount > 0

    # ------------------------------------------------------------ post sovg'asi (promo havola)
    async def promo_create(self, code: str, limit_n: int, note: str, by_id: int) -> None:
        await self.conn.execute(
            "INSERT INTO promos (code, note, limit_n, by_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (code, note, limit_n, by_id, now_iso()))
        await self.conn.commit()

    async def promo(self, code: str) -> aiosqlite.Row | None:
        return await self._one(
            "SELECT p.*, (SELECT COUNT(*) FROM promo_claims c WHERE c.code = p.code) AS claimed "
            "FROM promos p WHERE p.code = ?", code)

    async def promos(self) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT p.*, (SELECT COUNT(*) FROM promo_claims c WHERE c.code = p.code) AS claimed, "
            "(SELECT COUNT(*) FROM promo_claims c WHERE c.code = p.code AND c.created_at >= ?) AS today "
            "FROM promos p ORDER BY p.created_at DESC LIMIT 50", _day_start())

    async def promo_set(self, code: str, active: bool | None = None, limit_n: int | None = None) -> None:
        if active is not None:
            await self.conn.execute("UPDATE promos SET active = ? WHERE code = ?", (int(active), code))
        if limit_n is not None:
            await self.conn.execute("UPDATE promos SET limit_n = ? WHERE code = ?", (limit_n, code))
        await self.conn.commit()

    async def promo_taken(self, code: str, user_id: int) -> bool:
        return bool(await self._one("SELECT 1 FROM promo_claims WHERE code = ? AND user_id = ?", code, user_id))

    async def promo_claim(self, code: str, user_id: int, kind: str) -> bool:
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO promo_claims (code, user_id, kind, created_at) VALUES (?, ?, ?, ?)",
            (code, user_id, kind, now_iso()))
        if cur.rowcount > 0:
            await self.conn.execute(
                "INSERT INTO credits (user_id, kind, qty) VALUES (?, ?, 1) "
                "ON CONFLICT(user_id, kind) DO UPDATE SET qty = qty + 1", (user_id, kind))
        await self.conn.commit()
        return cur.rowcount > 0

    # ------------------------------------------------------------ «Meni qanchalik bilasan?»
    async def quiz(self, owner_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM quizzes WHERE owner_id = ?", owner_id)

    async def quiz_save(self, owner_id: int, theme: str, items: list[dict]) -> None:
        """Testni yaratadi yoki almashtiradi — eski natijalar o'chadi (savollar boshqa)."""
        await self.conn.execute("DELETE FROM quiz_plays WHERE owner_id = ?", (owner_id,))
        await self.conn.execute(
            "INSERT INTO quizzes (owner_id, theme, items, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(owner_id) DO UPDATE SET theme = excluded.theme, items = excluded.items, "
            "created_at = excluded.created_at", (owner_id, theme, json.dumps(items, ensure_ascii=False), now_iso()))
        await self.conn.commit()

    async def delete_tree(self, owner_id: int) -> dict:
        """Archani butunlay o'chiradi: tilaklar, sovg'a qutilari, test va natijalari, tashriflar.
        Xaridlar (kreditlar, sotib olingan temalar) va foydalanuvchi o'zi boshqalarga yozgan tilaklar qoladi."""
        n = await self._one("SELECT (SELECT COUNT(*) FROM wishes WHERE owner_id = ?) AS w, "
                            "(SELECT COUNT(*) FROM boxes WHERE owner_id = ?) AS b", owner_id, owner_id)
        for sql in ("DELETE FROM wishes WHERE owner_id = ?", "DELETE FROM boxes WHERE owner_id = ?",
                    "DELETE FROM quiz_plays WHERE owner_id = ?", "DELETE FROM quizzes WHERE owner_id = ?",
                    "DELETE FROM visits WHERE owner_id = ?", "DELETE FROM trees WHERE owner_id = ?"):
            await self.conn.execute(sql, (owner_id,))
        await self.conn.commit()
        return {"wishes": n["w"] if n else 0, "boxes": n["b"] if n else 0}

    async def quiz_delete(self, owner_id: int) -> None:
        await self.conn.execute("DELETE FROM quiz_plays WHERE owner_id = ?", (owner_id,))
        await self.conn.execute("DELETE FROM quizzes WHERE owner_id = ?", (owner_id,))
        await self.conn.commit()

    async def quiz_play(self, owner_id: int, player_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM quiz_plays WHERE owner_id = ? AND player_id = ?", owner_id, player_id)

    async def quiz_answer(self, owner_id: int, player_id: int, name: str, n: int, i: int, pick: int,
                          right: bool) -> aiosqlite.Row | None:
        """i-savolga javob yozadi (bir marta). Hammasiga javob berilsa — done=1. -> yangilangan qator
        yoki None (bu savolga allaqachon javob berilgan / test tugagan)."""
        await self.conn.execute(
            "INSERT OR IGNORE INTO quiz_plays (owner_id, player_id, name, picks, created_at) VALUES (?, ?, ?, ?, ?)",
            (owner_id, player_id, name, json.dumps([-1] * n), now_iso()))
        row = await self.quiz_play(owner_id, player_id)
        picks = json.loads(row["picks"])
        if row["done"] or not 0 <= i < len(picks) or picks[i] != -1:
            await self.conn.commit()
            return None
        picks[i] = pick
        done = all(p != -1 for p in picks)
        await self.conn.execute(
            "UPDATE quiz_plays SET picks = ?, score = score + ?, done = ?, done_at = ? "
            "WHERE owner_id = ? AND player_id = ?",
            (json.dumps(picks), int(right), int(done), now_iso() if done else None, owner_id, player_id))
        await self.conn.commit()
        return await self.quiz_play(owner_id, player_id)

    async def quiz_play_any(self, player_id: int) -> int | None:
        """Bu odam birinchi bo'lib kimning testini yechgan (o'z testini shundan keyin tuzgan bo'lsa — virallik)."""
        return await self._scalar("SELECT owner_id FROM quiz_plays WHERE player_id = ? AND done = 1 ORDER BY done_at LIMIT 1",
                                  player_id) or None

    async def quiz_board(self, owner_id: int) -> list[aiosqlite.Row]:
        """Tugatganlar: ball bo'yicha, teng bo'lsa — kim oldin tugatgan."""
        return await self._all(
            "SELECT player_id, name, score, picks, done_at FROM quiz_plays WHERE owner_id = ? AND done = 1 "
            "ORDER BY score DESC, done_at", owner_id)

    # ------------------------------------------------------------ tabrik qutisi
    async def card_create(self, code: str, owner_id: int, mode: str, to_name: str, tpl: str, text: str,
                          box: str, toy_kind: str | None, audio: str | None = None, photo: str | None = None,
                          call: str | None = None, tiny: str | None = None, sign: str | None = None,
                          big: str | None = None) -> None:
        await self.conn.execute(
            "INSERT INTO cards (code, owner_id, mode, to_name, tpl, text, box, toy_kind, audio, photo, call, tiny, sign, big, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (code, owner_id, mode, to_name, tpl, text, box, toy_kind, audio, photo, call, tiny, sign, big, now_iso()))
        await self.conn.commit()

    async def has_card(self, owner_id: int) -> bool:
        return bool(await self._scalar("SELECT 1 FROM cards WHERE owner_id = ? LIMIT 1", owner_id))

    async def card(self, code: str) -> aiosqlite.Row | None:
        return await self._one(
            "SELECT c.*, t.title AS owner_title FROM cards c LEFT JOIN trees t ON t.owner_id = c.owner_id "
            "WHERE c.code = ?", code)

    async def card_opened(self, code: str, user_id: int) -> str | None:
        row = await self._one("SELECT name FROM card_opens WHERE code = ? AND user_id = ?", code, user_id)
        return row["name"] if row else None

    async def card_open(self, code: str, user_id: int, name: str) -> bool:
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO card_opens (code, user_id, name, created_at) VALUES (?, ?, ?, ?)",
            (code, user_id, name, now_iso()))
        await self.conn.commit()
        return cur.rowcount > 0

    async def card_take_toy(self, code: str, user_id: int) -> str | None:
        """Qutidagi o'yinchoqni oladi (bir marta, egasidan boshqa odam): hisobiga tushadi."""
        row = await self._one("SELECT toy_kind FROM cards WHERE code = ? AND owner_id != ?", code, user_id)
        if not row or not row["toy_kind"]:
            return None
        cur = await self.conn.execute(
            "UPDATE cards SET toy_taken_by = ? WHERE code = ? AND toy_taken_by IS NULL", (user_id, code))
        if cur.rowcount > 0:
            await self.conn.execute(
                "INSERT INTO credits (user_id, kind, qty) VALUES (?, ?, 1) "
                "ON CONFLICT(user_id, kind) DO UPDATE SET qty = qty + 1", (user_id, row["toy_kind"]))
        await self.conn.commit()
        return row["toy_kind"] if cur.rowcount > 0 else None

    _CARD_FLAGS = (
        "EXISTS(SELECT 1 FROM trees t WHERE t.owner_id = o.user_id AND t.created_at >= o.created_at) AS tree, "
        "EXISTS(SELECT 1 FROM wishes w WHERE w.author_id = o.user_id AND w.owner_id = c.owner_id "
        "AND w.created_at >= o.created_at) AS replied ")

    async def cards_of(self, owner_id: int) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT c.*, (SELECT COUNT(*) FROM card_opens o WHERE o.code = c.code) AS opens "
            "FROM cards c WHERE c.owner_id = ? ORDER BY c.created_at DESC LIMIT 30", owner_id)

    async def card_openers(self, code: str, limit: int = 50) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT o.user_id, o.name, o.created_at, " + self._CARD_FLAGS +
            "FROM card_opens o JOIN cards c ON c.code = o.code WHERE o.code = ? "
            "ORDER BY o.created_at DESC LIMIT ?", code, limit)

    async def card_totals(self, code: str) -> dict[str, int]:
        row = await self._one(
            "SELECT COUNT(*) AS opens, COALESCE(SUM(tree), 0) AS trees, COALESCE(SUM(replied), 0) AS replies FROM ("
            "SELECT " + self._CARD_FLAGS + "FROM card_opens o JOIN cards c ON c.code = o.code WHERE o.code = ?)", code)
        return {"opens": row["opens"], "trees": row["trees"], "replies": row["replies"]}

    # ------------------------------------------------------------ viloyatlar
    async def set_region(self, user_id: int, region: str | None) -> None:
        await self.conn.execute("UPDATE users SET region = ? WHERE user_id = ?", (region, user_id))
        await self.conn.commit()

    async def region_points(self, premium_pts: int) -> dict[str, int]:
        """Viloyat ochkosi: shu viloyatdagilar archasiga osilgan sharlar (premium — premium_pts)."""
        rows = await self._all(
            "SELECT u.region AS r, SUM(CASE WHEN w.premium = 1 THEN ? ELSE 1 END) AS p "
            "FROM wishes w JOIN users u ON u.user_id = w.owner_id "
            "WHERE w.hidden = 0 AND u.region IS NOT NULL GROUP BY u.region", premium_pts)
        return {r["r"]: int(r["p"] or 0) for r in rows}

    async def tree_points(self, owner_id: int, premium_pts: int) -> int:
        return await self._scalar(
            "SELECT SUM(CASE WHEN premium = 1 THEN ? ELSE 1 END) FROM wishes WHERE owner_id = ? AND hidden = 0",
            premium_pts, owner_id)

    async def people_points(self, kind_pts: dict[str, int], free_pts: int = 1) -> list[aiosqlite.Row]:
        """Shaxslar bellashuvi: har bir archa egasining ochkosi (kamayish tartibida).
        Premium — turi bo'yicha (narxidan); bepul — faqat yozgan odamning o'z archasi bo'lsa (soxta akkauntlarga qarshi)."""
        cases = " ".join(f"WHEN '{k}' THEN {int(v)}" for k, v in kind_pts.items() if k.isidentifier())
        prem = f"CASE w.kind {cases} ELSE 5 END" if cases else "5"
        return await self._all(
            f"SELECT t.owner_id, u.full_name, t.created_at, SUM(CASE WHEN COALESCE(w.reply_of, 0) != 0 THEN ? WHEN w.premium = 1 THEN {prem} "
            "WHEN EXISTS (SELECT 1 FROM trees a WHERE a.owner_id = w.author_id) THEN ? ELSE 0 END) AS points "
            "FROM wishes w JOIN trees t ON t.owner_id = w.owner_id LEFT JOIN users u ON u.user_id = t.owner_id "
            "WHERE w.hidden = 0 AND w.author_id != w.owner_id "
            "GROUP BY t.owner_id HAVING points > 0 ORDER BY points DESC, t.created_at ASC", free_pts, free_pts)

    async def region_people(self) -> dict[str, int]:
        rows = await self._all("SELECT region, COUNT(*) AS n FROM users WHERE region IS NOT NULL GROUP BY region")
        return {r["region"]: int(r["n"]) for r in rows}

    # --------------------------------------------------------- o'zimga maktub
    async def letter(self, user_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM letters WHERE user_id = ?", user_id)

    async def add_letter(self, user_id: int, text: str, deliver_at: str) -> bool:
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO letters (user_id, text, created_at, deliver_at) VALUES (?, ?, ?, ?)",
            (user_id, text, now_iso(), deliver_at))
        await self.conn.commit()
        return cur.rowcount > 0

    async def due_letters(self, now: str, limit: int = 200) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM letters WHERE sent = 0 AND deliver_at <= ? LIMIT ?", now, limit)

    async def mark_letter(self, user_id: int, sent: int = 1) -> None:
        await self.conn.execute("UPDATE letters SET sent = ? WHERE user_id = ?", (sent, user_id))
        await self.conn.commit()

    async def letters_count(self) -> int:
        return await self._scalar("SELECT COUNT(*) FROM letters")

    # ------------------------------------------------------------- kanal posti
    async def add_channel_post(self, chat_id: int, message_id: int, owner_id: int, title: str, shown: int) -> None:
        await self.conn.execute(
            "INSERT OR REPLACE INTO channel_posts (chat_id, message_id, owner_id, title, shown, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)", (chat_id, message_id, owner_id, title, shown, now_iso()))
        await self.conn.commit()

    async def channel_posts(self, owner_id: int) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM channel_posts WHERE owner_id = ?", owner_id)

    async def set_post_shown(self, chat_id: int, message_id: int, shown: int) -> None:
        await self.conn.execute("UPDATE channel_posts SET shown = ? WHERE chat_id = ? AND message_id = ?",
                                (shown, chat_id, message_id))
        await self.conn.commit()

    async def drop_channel_post(self, chat_id: int, message_id: int) -> None:
        await self.conn.execute("DELETE FROM channel_posts WHERE chat_id = ? AND message_id = ?", (chat_id, message_id))
        await self.conn.commit()

    async def total_wishes(self) -> int:
        return await self._scalar("SELECT COUNT(*) FROM wishes") or 0

    async def stats(self) -> dict[str, int]:
        return {
            "users": await self._scalar("SELECT COUNT(*) FROM users"),
            "subscribed": await self._scalar("SELECT COUNT(*) FROM users WHERE subscribed = 1"),
            "trees": await self._scalar("SELECT COUNT(*) FROM trees"),
            "wishes": await self._scalar("SELECT COUNT(*) FROM wishes"),
            "premium": await self._scalar("SELECT COUNT(*) FROM wishes WHERE premium = 1"),
            "packs": await self._scalar("SELECT COUNT(*) FROM orders WHERE status = 'paid' AND pack_qty > 0"),
            "stars": await self._scalar("SELECT SUM(amount) FROM orders WHERE status = 'paid' AND method = 'stars'"),
            "uzs": await self._scalar("SELECT SUM(amount) FROM orders WHERE status = 'paid' AND method != 'stars'"),
            "review": await self._scalar("SELECT COUNT(*) FROM orders WHERE status = 'review'"),
            "blocked": await self._scalar("SELECT COUNT(*) FROM users WHERE blocked = 1"),
            "users_today": await self._scalar("SELECT COUNT(*) FROM users WHERE created_at >= ?", _day_start()),
            "trees_today": await self._scalar("SELECT COUNT(*) FROM trees WHERE created_at >= ?", _day_start()),
            "wishes_today": await self._scalar("SELECT COUNT(*) FROM wishes WHERE created_at >= ?", _day_start()),
            "hidden": await self._scalar("SELECT COUNT(*) FROM wishes WHERE hidden = 1"),
        }

    # ------------------------------------------------------------------ admin
    _SEGMENTS = {
        "all": "SELECT user_id FROM users WHERE blocked = 0",
        "owners": "SELECT u.user_id FROM users u JOIN trees t ON t.owner_id = u.user_id WHERE u.blocked = 0",
        "no_tree": "SELECT u.user_id FROM users u LEFT JOIN trees t ON t.owner_id = u.user_id "
                   "WHERE u.blocked = 0 AND t.owner_id IS NULL",
        "empty": "SELECT u.user_id FROM users u JOIN trees t ON t.owner_id = u.user_id WHERE u.blocked = 0 "
                 "AND NOT EXISTS (SELECT 1 FROM wishes w WHERE w.owner_id = u.user_id)",
    }

    async def app_wish_bulk(self, segment: str, kind: str, premium: bool, text: str, author: str) -> list[aiosqlite.Row]:
        """Auditoriyadagi har bir archaga ilova nomidan tilak osadi (author_id = 0).
        Aynan shu matnli ilova tilagi bor archaga qayta osilmaydi. -> kimlarga osildi (user_id, full_name, username, title)."""
        rows = await self._all(
            "SELECT t.owner_id AS user_id, u.full_name, u.username, t.title FROM trees t JOIN users u ON u.user_id = t.owner_id "
            f"WHERE t.owner_id IN ({self._SEGMENTS[segment]}) "
            "AND NOT EXISTS (SELECT 1 FROM wishes w WHERE w.owner_id = t.owner_id AND w.author_id = 0 AND w.text = ?) "
            "ORDER BY t.owner_id", text)
        now = now_iso()
        await self.conn.executemany(
            "INSERT INTO wishes (owner_id, author_id, author_name, kind, premium, text, reply_of, created_at) "
            "VALUES (?, 0, ?, ?, ?, ?, 0, ?)", [(r["user_id"], author, kind, int(premium), text, now) for r in rows])
        await self.conn.commit()
        return rows

    async def segment_ids(self, key: str, lang: str = "") -> list[int]:
        if not lang:
            return [r[0] for r in await self._all(self._SEGMENTS[key])]
        return [r[0] for r in await self._all(
            f"SELECT user_id FROM users WHERE user_id IN ({self._SEGMENTS[key]}) AND COALESCE(lang, 'uz') = ?", lang)]

    async def lang_counts(self, key: str | None = None) -> dict[str, int]:
        """{til: odam soni}; tilni tanlamaganlar — o'zbekcha. key — e'lon auditoriyasi (blokdagilarsiz), None — hamma."""
        where = f"WHERE user_id IN ({self._SEGMENTS[key]})" if key else ""
        return {r[0]: r[1] for r in await self._all(
            f"SELECT COALESCE(lang, 'uz') AS l, COUNT(*) FROM users {where} GROUP BY l ORDER BY COUNT(*) DESC")}

    async def segment_count(self, key: str) -> int:
        return await self._scalar(f"SELECT COUNT(*) FROM ({self._SEGMENTS[key]})")

    async def recent_wishes(self, limit: int = 40, wish_id: int | None = None) -> list[aiosqlite.Row]:
        sql = ("SELECT w.*, a.full_name AS author_full, a.username AS author_username, t.title AS tree_title "
               "FROM wishes w LEFT JOIN users a ON a.user_id = w.author_id LEFT JOIN trees t ON t.owner_id = w.owner_id ")
        if wish_id:
            return await self._all(sql + "WHERE w.id = ?", wish_id)
        return await self._all(sql + "ORDER BY w.id DESC LIMIT ?", limit)

    async def orders_history(self, limit: int = 30) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT o.*, b.full_name AS buyer_name, b.username AS buyer_username, t.title AS tree_title "
            "FROM orders o LEFT JOIN users b ON b.user_id = o.buyer_id LEFT JOIN trees t ON t.owner_id = o.owner_id "
            "WHERE o.status IN ('paid', 'rejected') ORDER BY o.id DESC LIMIT ?", limit)

    async def users_export(self) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT u.user_id, u.full_name, u.username, u.created_at, u.subscribed, u.blocked, u.referrer_id, "
            "t.title AS tree, (SELECT COUNT(*) FROM wishes w WHERE w.owner_id = u.user_id) AS wishes, "
            "(SELECT COUNT(*) FROM wishes w WHERE w.author_id = u.user_id) AS hung, "
            "(SELECT COUNT(*) FROM users r WHERE r.referrer_id = u.user_id) AS invited "
            "FROM users u LEFT JOIN trees t ON t.owner_id = u.user_id ORDER BY u.created_at")

    async def users_by_ids(self, ids: list[int]) -> dict[int, aiosqlite.Row]:
        if not ids:
            return {}
        marks = ",".join("?" * len(ids))
        return {r["user_id"]: r for r in await self._all(f"SELECT * FROM users WHERE user_id IN ({marks})", *ids)}

    async def orders_for_review(self, limit: int = 50) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT o.*, b.full_name AS buyer_name, b.username AS buyer_username, t.title AS tree_title "
            "FROM orders o LEFT JOIN users b ON b.user_id = o.buyer_id LEFT JOIN trees t ON t.owner_id = o.owner_id "
            "WHERE o.status = 'review' ORDER BY o.id LIMIT ?", limit)

    # ------------------------------------------------- foydalanuvchilar (kanal statistikasidek)
    @staticmethod
    def _users_where(q: str = "", ref: int = 0, inv: bool = False, src: str = "") -> tuple[str, list]:
        conds, args = [], []
        if src:
            conds.append("u.source = ?")
            args.append(src)
        if q:
            like = f"%{q.lstrip('@')}%"
            conds.append("(u.full_name LIKE ? OR u.username LIKE ? OR CAST(u.user_id AS TEXT) = ?)")
            args += [like, like, q]
        if ref:
            conds.append("u.referrer_id = ?")
            args.append(ref)
        if inv:
            conds.append("EXISTS (SELECT 1 FROM users r WHERE r.referrer_id = u.user_id)")
        return ("WHERE " + " AND ".join(conds)) if conds else "", args

    async def users_page(self, offset: int = 0, limit: int = 50, q: str = "",
                         ref: int = 0, inv: bool = False, src: str = "") -> list[aiosqlite.Row]:
        """inv=True — eng ko'p odam taklif qilganlar tartibida; ref — shu odam taklif qilganlar; src — shu reklamadan kelganlar."""
        where, args = self._users_where(q, ref, inv, src)
        order = "invited DESC, joined_n DESC, u.user_id" if inv else "u.created_at DESC, u.user_id DESC"
        return await self._all(
            "SELECT u.user_id, u.full_name, u.username, u.created_at, u.blocked, u.subscribed, u.referrer_id, "
            "r.full_name AS ref_name, t.title AS tree, "
            "(SELECT COUNT(*) FROM wishes w WHERE w.owner_id = u.user_id) AS wishes, "
            "(SELECT COUNT(*) FROM wishes w WHERE w.author_id = u.user_id) AS hung, "
            "(SELECT COUNT(*) FROM users i WHERE i.referrer_id = u.user_id) AS invited, "
            "(SELECT COUNT(*) FROM users i WHERE i.referrer_id = u.user_id AND i.subscribed = 1) AS joined_n, "
            "(SELECT COUNT(*) FROM users i JOIN trees it ON it.owner_id = i.user_id "
            " WHERE i.referrer_id = u.user_id) AS inv_trees, "
            "(SELECT COALESCE(SUM(amount), 0) FROM orders o WHERE o.buyer_id = u.user_id AND o.status = 'paid' "
            " AND o.method != 'stars') AS paid, "
            "(SELECT COALESCE(SUM(amount), 0) FROM orders o WHERE o.owner_id = u.user_id AND o.buyer_id != u.user_id "
            " AND o.status = 'paid' AND o.method != 'stars') AS tree_paid "
            f"FROM users u LEFT JOIN users r ON r.user_id = u.referrer_id LEFT JOIN trees t ON t.owner_id = u.user_id "
            f"{where} ORDER BY {order} LIMIT ? OFFSET ?", *args, limit, offset)

    async def users_count(self, q: str = "", ref: int = 0, inv: bool = False, src: str = "") -> int:
        where, args = self._users_where(q, ref, inv, src)
        return await self._scalar(f"SELECT COUNT(*) FROM users u {where}", *args)

    async def users_daily(self, days: int = 30) -> dict[str, int]:
        """Toshkent sanasi bo'yicha har kuni qo'shilganlar."""
        rows = await self._all(
            "SELECT date(created_at, '+5 hours') AS d, COUNT(*) AS n FROM users "
            "WHERE created_at >= datetime('now', ?) GROUP BY d", f"-{days + 1} days")
        return {r["d"]: r["n"] for r in rows}

    async def growth_daily(self, what: str, days: int = 30) -> dict[str, list[int]]:
        """Archalar yoki tilaklar, Toshkent sanasi bo'yicha: {kun: [jami, premium]}."""
        table, prem = ("wishes", "SUM(premium)") if what == "wishes" else ("trees", "0")
        rows = await self._all(
            f"SELECT date(created_at, '+5 hours') AS d, COUNT(*), {prem} FROM {table} "
            "WHERE created_at >= datetime('now', ?) GROUP BY d", f"-{days + 1} days")
        return {r[0]: [int(r[1] or 0), int(r[2] or 0)] for r in rows}

    async def users_summary(self) -> dict[str, int]:
        return {
            "total": await self._scalar("SELECT COUNT(*) FROM users"),
            "today": await self._scalar("SELECT COUNT(*) FROM users WHERE created_at >= ?", _day_start()),
            "week": await self._scalar("SELECT COUNT(*) FROM users WHERE created_at >= datetime('now', '-7 days')"),
            "via_friend": await self._scalar("SELECT COUNT(*) FROM users WHERE referrer_id IS NOT NULL"),
            "with_tree": await self._scalar("SELECT COUNT(*) FROM trees"),
            "blocked": await self._scalar("SELECT COUNT(*) FROM users WHERE blocked = 1"),
            **await self.card_growth(),
            **await self.quiz_growth(),
        }

    async def count_source(self, source: str) -> int:
        return await self._scalar("SELECT COUNT(*) FROM users WHERE source = ?", source)

    async def card_growth(self) -> dict[str, int]:
        """Tabrik qutisi orqali o'sish: nechta quti, necha marta ochildi, nechta yangi odam keldi
        (manbasi quti kodi), ulardan nechtasi archa yaratdi va qancha to'ladi."""
        new = "SELECT user_id FROM users WHERE source LIKE 'q%'"
        return {
            "cards": await self._scalar("SELECT COUNT(*) FROM cards"),
            "card_opens": await self._scalar("SELECT COUNT(*) FROM card_opens"),
            "via_card": await self._scalar(f"SELECT COUNT(*) FROM ({new})"),
            "via_card_today": await self._scalar("SELECT COUNT(*) FROM users WHERE source LIKE 'q%' AND created_at >= ?", _day_start()),
            "card_trees": await self._scalar(f"SELECT COUNT(*) FROM trees WHERE owner_id IN ({new})"),
            "card_paid": await self._scalar(f"SELECT COALESCE(SUM(amount), 0) FROM orders WHERE status = 'paid' "
                                            f"AND method != 'stars' AND buyer_id IN ({new})"),
            "card_sales": await self._scalar("SELECT COALESCE(SUM(amount), 0) FROM orders WHERE status = 'paid' AND kind = 'tq'"),
        }

    async def quiz_growth(self) -> dict[str, int]:
        """«Meni qanchalik bilasan?»: nechta test, nechta yechim, test havolasi orqali nechta yangi odam keldi,
        ulardan nechtasi archa yaratdi, yechganlardan nechtasi o'z testini tuzdi (virallik)."""
        new = "SELECT user_id FROM users WHERE source LIKE 'm%'"
        day = _day_start()
        return {
            "quizzes": await self._scalar("SELECT COUNT(*) FROM quizzes"),
            "quizzes_today": await self._scalar("SELECT COUNT(*) FROM quizzes WHERE created_at >= ?", day),
            "quiz_plays": await self._scalar("SELECT COUNT(*) FROM quiz_plays WHERE done = 1"),
            "quiz_plays_today": await self._scalar("SELECT COUNT(*) FROM quiz_plays WHERE done = 1 AND done_at >= ?", day),
            "quiz_started": await self._scalar("SELECT COUNT(*) FROM quiz_plays WHERE done = 0"),
            "via_quiz": await self._scalar(f"SELECT COUNT(*) FROM ({new})"),
            "via_quiz_today": await self._scalar("SELECT COUNT(*) FROM users WHERE source LIKE 'm%' AND created_at >= ?", day),
            "quiz_trees": await self._scalar(f"SELECT COUNT(*) FROM trees WHERE owner_id IN ({new})"),
            "quiz_viral": await self._scalar("SELECT COUNT(*) FROM quizzes WHERE owner_id IN "
                                             "(SELECT player_id FROM quiz_plays WHERE done = 1)"),
        }

    # --------------------------------------------------------------- moliya
    _PAID_DAY = "substr(datetime(COALESCE(paid_at, created_at), '+5 hours'), 1, 10)"   # Toshkent sanasi

    async def add_expense(self, amount: int, category: str, note: str, day: str, by_id: int) -> int:
        cur = await self.conn.execute(
            "INSERT INTO expenses (amount, category, note, day, by_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (amount, category, note, day, by_id, now_iso()))
        await self.conn.commit()
        return int(cur.lastrowid)

    async def expense(self, expense_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM expenses WHERE id = ?", expense_id)

    async def del_expense(self, expense_id: int) -> bool:
        cur = await self.conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        await self.conn.commit()
        return cur.rowcount > 0

    async def expenses(self, since: str = "") -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM expenses WHERE day >= ? ORDER BY day DESC, id DESC", since)

    async def expense_total(self, since: str = "") -> int:
        return await self._scalar("SELECT SUM(amount) FROM expenses WHERE day >= ?", since)

    async def income_total(self, since: str = "") -> tuple[int, int]:
        """-> (so'm, stars) — tasdiqlangan to'lovlar, Toshkent sanasi bo'yicha."""
        row = await self._one(
            "SELECT SUM(CASE WHEN method != 'stars' THEN amount END), SUM(CASE WHEN method = 'stars' THEN amount END) "
            f"FROM orders WHERE status = 'paid' AND {self._PAID_DAY} >= ?", since)
        return int(row[0] or 0), int(row[1] or 0)

    async def daily_money(self, since: str) -> dict[str, list[int]]:
        """{kun: [tushum, rasxod]} — grafik uchun."""
        out: dict[str, list[int]] = {}
        for r in await self._all(f"SELECT {self._PAID_DAY} AS d, SUM(amount) FROM orders WHERE status = 'paid' "
                                 f"AND method != 'stars' AND {self._PAID_DAY} >= ? GROUP BY d", since):
            out.setdefault(r[0], [0, 0])[0] = int(r[1] or 0)
        for r in await self._all("SELECT day, SUM(amount) FROM expenses WHERE day >= ? GROUP BY day", since):
            out.setdefault(r[0], [0, 0])[1] = int(r[1] or 0)
        return out

    async def day_orders(self, day: str) -> list[aiosqlite.Row]:
        """Bir kunlik tasdiqlangan so'm to'lovlari (Toshkent sanasi) — moliya kun tafsiloti."""
        return await self._all(f"SELECT kind, method, amount, pack_qty, draft FROM orders WHERE status = 'paid' "
                               f"AND method != 'stars' AND {self._PAID_DAY} = ?", day)

    async def source_stats(self) -> dict[str, dict[str, int]]:
        """Reklama havolalari: {"ad7": {joined, trees, paid, revenue}}."""
        out: dict[str, dict[str, int]] = {}
        for r in await self._all(
                "SELECT source, COUNT(*), SUM(EXISTS(SELECT 1 FROM trees t WHERE t.owner_id = u.user_id)) "
                "FROM users u WHERE source IS NOT NULL GROUP BY source"):
            out[r[0]] = {"joined": int(r[1] or 0), "trees": int(r[2] or 0), "paid": 0, "revenue": 0, "selfRev": 0, "treeRev": 0}
        # To'lov reklamaga yoziladi: to'lovchi o'zi reklamadan kelgan bo'lsa — o'ziniki; bo'lmasa,
        # reklamadan kelgan odamning archasiga sovg'a olingan bo'lsa — o'sha archa egasiniki (har to'lov bir marta).
        for r in await self._all(
                "SELECT COALESCE(b.source, w.source) AS src, COUNT(DISTINCT o.buyer_id), SUM(o.amount), "
                "SUM(CASE WHEN b.source IS NOT NULL THEN o.amount ELSE 0 END) "
                "FROM orders o LEFT JOIN users b ON b.user_id = o.buyer_id LEFT JOIN users w ON w.user_id = o.owner_id "
                "WHERE o.status = 'paid' AND o.method != 'stars' AND COALESCE(b.source, w.source) IS NOT NULL GROUP BY src"):
            if r[0] in out:
                own = int(r[3] or 0)
                out[r[0]].update(paid=int(r[1] or 0), revenue=int(r[2] or 0), selfRev=own, treeRev=int(r[2] or 0) - own)
        return out

    # ------------------------------------------------------------ sovg'a qutilari
    async def add_box(self, owner_id: int, sender_id: int, sender_name: str, gift: int, tier: str,
                      note: str, order_id: int | None = None) -> int:
        cur = await self.conn.execute(
            "INSERT INTO boxes (owner_id, sender_id, sender_name, gift, tier, note, order_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (owner_id, sender_id, sender_name, gift, tier, note, order_id, now_iso()))
        await self.conn.commit()
        return cur.lastrowid

    async def boxes(self, owner_id: int) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM boxes WHERE owner_id = ? AND hidden = 0 ORDER BY id", owner_id)

    async def box(self, box_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM boxes WHERE id = ?", box_id)

    async def box_by_order(self, order_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM boxes WHERE order_id = ?", order_id)

    async def open_box(self, box_id: int) -> bool:
        cur = await self.conn.execute("UPDATE boxes SET opened_at = ? WHERE id = ? AND opened_at IS NULL",
                                      (now_iso(), box_id))
        await self.conn.commit()
        return cur.rowcount > 0

    async def hide_box(self, box_id: int) -> None:
        await self.conn.execute("UPDATE boxes SET hidden = 1 WHERE id = ?", (box_id,))
        await self.conn.commit()

    async def box_gifts(self) -> list[aiosqlite.Row]:
        """Bellashuv uchun: har bir archa egasining qutilari (o'ziga o'zi qo'yganlari hisoblanmaydi)."""
        return await self._all("SELECT owner_id, gift FROM boxes WHERE hidden = 0 AND sender_id != owner_id")

    async def wipe_wishes_and_revenue(self, premium_themes: set[str]) -> dict[str, int]:
        """Tabriklar va daromadni tozalaydi (foydalanuvchilar va archalar qoladi)."""
        counts = {
            "wishes": await self._scalar("SELECT COUNT(*) FROM wishes"),
            "orders": await self._scalar("SELECT COUNT(*) FROM orders"),
        }
        for table in ("wishes", "orders", "payme_tx", "credits", "owned_themes", "gifts", "group_lines", "events", "grants", "boxes"):
            await self.conn.execute(f"DELETE FROM {table}")
        # sotib olingan bezaklar o'chdi — premium fon/archa qo'yilgan archalar standartga qaytadi
        for part, col in (("bg", "bg"), ("tree", "style")):
            ids = [i.split(":", 1)[1] for i in premium_themes if i.startswith(part + ":")]
            if ids:
                marks = ",".join("?" * len(ids))
                await self.conn.execute(f"UPDATE trees SET {col} = NULL WHERE {col} IN ({marks})", ids)
        await self.conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('wishes', 'orders', 'boxes')")
        await self.conn.commit()
        return counts

    async def top_inviters(self, limit: int = 10) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT r.referrer_id AS user_id, o.full_name, o.username, COUNT(*) AS n "
            "FROM users r JOIN users o ON o.user_id = r.referrer_id "
            "WHERE r.subscribed = 1 GROUP BY r.referrer_id ORDER BY n DESC LIMIT ?",
            limit,
        )

    # ------------------------------------------------------------ Secret Santa
    async def santa_create(self, code: str, title: str, owner_id: int, name: str) -> int:
        cur = await self.conn.execute("INSERT INTO santa_groups (code, title, owner_id, created_at) VALUES (?, ?, ?, ?)",
                                      (code, title, owner_id, now_iso()))
        gid = int(cur.lastrowid)
        await self.conn.execute("INSERT INTO santa_members (group_id, user_id, name, joined_at) VALUES (?, ?, ?, ?)",
                                (gid, owner_id, name, now_iso()))
        await self.conn.commit()
        return gid

    async def santa_group(self, code: str) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM santa_groups WHERE code = ?", code)

    async def santa_group_by_id(self, gid: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM santa_groups WHERE id = ?", gid)

    async def santa_owned(self, owner_id: int) -> int:
        return await self._scalar("SELECT COUNT(*) FROM santa_groups WHERE owner_id = ?", owner_id)

    async def santa_groups_of(self, user_id: int) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT g.*, m.target_id, m.sent, (SELECT COUNT(*) FROM santa_members x WHERE x.group_id = g.id) AS n "
            "FROM santa_members m JOIN santa_groups g ON g.id = m.group_id WHERE m.user_id = ? ORDER BY g.id DESC", user_id)

    async def santa_members(self, gid: int) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM santa_members WHERE group_id = ? ORDER BY joined_at, user_id", gid)

    async def santa_member(self, gid: int, user_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM santa_members WHERE group_id = ? AND user_id = ?", gid, user_id)

    async def santa_santa_of(self, gid: int, target_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM santa_members WHERE group_id = ? AND target_id = ?", gid, target_id)

    async def santa_join(self, gid: int, user_id: int, name: str) -> bool:
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO santa_members (group_id, user_id, name, joined_at) "
            "SELECT ?, ?, ?, ? WHERE EXISTS (SELECT 1 FROM santa_groups WHERE id = ? AND drawn_at IS NULL)",
            (gid, user_id, name, now_iso(), gid))
        await self.conn.commit()
        return cur.rowcount > 0

    async def santa_leave(self, gid: int, user_id: int) -> None:
        await self.conn.execute("DELETE FROM santa_members WHERE group_id = ? AND user_id = ? AND "
                                "(SELECT drawn_at FROM santa_groups WHERE id = ?) IS NULL", (gid, user_id, gid))
        await self.conn.commit()

    async def santa_delete(self, gid: int) -> None:
        for t in ("santa_members", "santa_mail"):
            await self.conn.execute(f"DELETE FROM {t} WHERE group_id = ?", (gid,))
        await self.conn.execute("DELETE FROM santa_groups WHERE id = ?", (gid,))
        await self.conn.commit()

    async def santa_set_targets(self, gid: int, pairs: dict[int, int]) -> bool:
        """Taqdir: bir marta (drawn_at bo'sh bo'lsa) — hammaga target yoziladi."""
        cur = await self.conn.execute("UPDATE santa_groups SET drawn_at = ? WHERE id = ? AND drawn_at IS NULL",
                                      (now_iso(), gid))
        if cur.rowcount == 0:
            await self.conn.commit()
            return False
        for santa, target in pairs.items():
            await self.conn.execute("UPDATE santa_members SET target_id = ? WHERE group_id = ? AND user_id = ?",
                                    (target, gid, santa))
        await self.conn.commit()
        return True

    async def santa_undrawn(self) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM santa_groups WHERE drawn_at IS NULL")

    async def santa_mark_sent(self, gid: int, santa_id: int, ref: str, title: str, only_empty: bool = False) -> bool:
        sql = "UPDATE santa_members SET sent = ?, gift_title = ? WHERE group_id = ? AND user_id = ?"
        if only_empty:
            sql += " AND sent IS NULL"
        cur = await self.conn.execute(sql, (ref, title, gid, santa_id))
        await self.conn.commit()
        return cur.rowcount > 0

    async def santa_unsend(self, refs: list[str]) -> None:
        for ref in refs:
            await self.conn.execute("UPDATE santa_members SET sent = NULL, gift_title = '' WHERE sent = ?", (ref,))
        await self.conn.commit()

    async def santa_late(self) -> list[aiosqlite.Row]:
        """Taqdir tanlagan, lekin sovg'a qo'ymagan Santalar."""
        return await self._all(
            "SELECT m.*, g.title AS group_title FROM santa_members m JOIN santa_groups g ON g.id = m.group_id "
            "WHERE g.drawn_at IS NOT NULL AND m.target_id IS NOT NULL AND m.sent IS NULL")

    async def santa_set_wish(self, gid: int, user_id: int, kind: str | None, gift: int | None, note: str) -> None:
        await self.conn.execute("UPDATE santa_members SET w_kind = ?, w_gift = ?, w_note = ? WHERE group_id = ? AND user_id = ?",
                                (kind, gift, note, gid, user_id))
        await self.conn.commit()

    async def santa_guess(self, gid: int, user_id: int, wrong: str | None) -> None:
        if wrong is None:
            await self.conn.execute("UPDATE santa_members SET g_tries = g_tries + 1, g_found = 1 "
                                    "WHERE group_id = ? AND user_id = ?", (gid, user_id))
        else:
            await self.conn.execute("UPDATE santa_members SET g_tries = g_tries + 1, "
                                    "g_wrong = CASE g_wrong WHEN '' THEN ? ELSE g_wrong || ',' || ? END "
                                    "WHERE group_id = ? AND user_id = ?", (wrong, wrong, gid, user_id))
        await self.conn.commit()

    async def santa_unrevealed(self) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM santa_groups WHERE drawn_at IS NOT NULL AND revealed = 0")

    async def santa_set_revealed(self, gid: int) -> None:
        await self.conn.execute("UPDATE santa_groups SET revealed = 1 WHERE id = ?", (gid,))
        await self.conn.commit()

    async def santa_add_mail(self, gid: int, santa_id: int, target_id: int, from_santa: bool, text: str) -> None:
        await self.conn.execute("INSERT INTO santa_mail (group_id, santa_id, target_id, from_santa, text, created_at) "
                                "VALUES (?, ?, ?, ?, ?, ?)", (gid, santa_id, target_id, int(from_santa), text, now_iso()))
        await self.conn.commit()

    async def santa_thread(self, gid: int, santa_id: int) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM santa_mail WHERE group_id = ? AND santa_id = ? ORDER BY id", gid, santa_id)

    # Notanish Santa qopi
    async def sack_add(self, user_id: int, name: str, order_id: int | None, gift: dict, amount: int) -> bool:
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO santa_sack (user_id, name, order_id, gift, amount, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, name, order_id, json.dumps(gift, ensure_ascii=False), amount, now_iso()))
        await self.conn.commit()
        return cur.rowcount > 0

    async def santa_admin(self, q: str = "", limit: int = 300) -> tuple[list[aiosqlite.Row], list[aiosqlite.Row]]:
        """Admin: davralar (yangisi oldin) va ularning a'zolari (ism, username bilan)."""
        where, args = "", []
        if q:
            where = "WHERE g.code = ? OR g.title LIKE ? OR g.owner_id IN (SELECT user_id FROM users WHERE username = ? OR full_name LIKE ?)"
            args = [q.lower(), f"%{q}%", q.lstrip("@"), f"%{q}%"]
        groups = await self._all(
            "SELECT g.*, (SELECT COUNT(*) FROM santa_members x WHERE x.group_id = g.id) AS n, "
            "(SELECT COUNT(*) FROM santa_members x WHERE x.group_id = g.id AND x.sent IS NOT NULL) AS sent_n "
            f"FROM santa_groups g {where} ORDER BY g.id DESC LIMIT ?", *args, limit)
        ids = [g["id"] for g in groups]
        members = await self._all(
            "SELECT m.*, u.username, u.full_name FROM santa_members m LEFT JOIN users u ON u.user_id = m.user_id "
            f"WHERE m.group_id IN ({','.join('?' * len(ids))}) ORDER BY m.joined_at, m.user_id", *ids) if ids else []
        return groups, members

    async def santa_mail_of(self, gids: list[int]) -> list[aiosqlite.Row]:
        """Admin: davralardagi Santa xatlari (eskisi oldin)."""
        if not gids:
            return []
        return await self._all(f"SELECT * FROM santa_mail WHERE group_id IN ({','.join('?' * len(gids))}) ORDER BY id", *gids)

    async def santa_stats(self) -> dict:
        one = await self._one(
            "SELECT (SELECT COUNT(*) FROM santa_groups) AS groups, "
            "(SELECT COUNT(*) FROM santa_groups WHERE drawn_at IS NOT NULL) AS drawn, "
            "(SELECT COUNT(*) FROM santa_groups WHERE drawn_at IS NULL AND "
            " (SELECT COUNT(*) FROM santa_members x WHERE x.group_id = santa_groups.id) >= 3) AS ready, "
            "(SELECT COUNT(*) FROM santa_members) AS members, "
            "(SELECT COUNT(DISTINCT user_id) FROM santa_members) AS people, "
            "(SELECT COUNT(*) FROM santa_members WHERE sent IS NOT NULL) AS sent, "
            "(SELECT COUNT(*) FROM santa_members WHERE sent LIKE 'bot:%') AS bot, "
            "(SELECT COUNT(*) FROM santa_members WHERE target_id IS NOT NULL) AS paired, "
            "(SELECT COUNT(*) FROM santa_sack) AS sack, "
            "(SELECT COUNT(*) FROM santa_sack WHERE delivered_at IS NOT NULL) AS sack_done, "
            "(SELECT COUNT(*) FROM santa_sack WHERE bot_ref IS NOT NULL) AS sack_bot, "
            "(SELECT COALESCE(SUM(amount), 0) FROM santa_sack) AS sack_uzs, "
            "(SELECT COUNT(*) FROM santa_mail) AS mail")
        return dict(one) if one else {}

    async def gift_refs(self, refs: list[str]) -> dict[str, dict]:
        """Admin: «wish:ID» / «bot:ID» / «box:ID» -> {kind, text, gift, when}."""
        out: dict[str, dict] = {}
        wids = sorted({int(r.split(":")[1]) for r in refs if r and r.split(":")[0] in ("wish", "bot") and r.split(":")[1].isdigit()})
        bids = sorted({int(r.split(":")[1]) for r in refs if r and r.startswith("box:") and r.split(":")[1].isdigit()})
        for i in range(0, len(wids), 500):
            part = wids[i:i + 500]
            for w in await self._all(f"SELECT id, kind, text, created_at FROM wishes WHERE id IN ({','.join('?' * len(part))})", *part):
                d = {"kind": w["kind"], "text": w["text"], "when": w["created_at"]}
                out[f"wish:{w['id']}"] = out[f"bot:{w['id']}"] = d
        for i in range(0, len(bids), 500):
            part = bids[i:i + 500]
            for x in await self._all(f"SELECT id, gift, note, created_at FROM boxes WHERE id IN ({','.join('?' * len(part))})", *part):
                out[f"box:{x['id']}"] = {"gift": x["gift"], "text": x["note"], "when": x["created_at"]}
        return out

    async def sack_admin(self) -> list[aiosqlite.Row]:
        return await self._all(
            "SELECT s.*, u.username, u.full_name, t.full_name AS target_name, t.username AS target_user "
            "FROM santa_sack s LEFT JOIN users u ON u.user_id = s.user_id LEFT JOIN users t ON t.user_id = s.target_id "
            "ORDER BY s.id DESC LIMIT 500")

    async def sack_entry(self, user_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM santa_sack WHERE user_id = ?", user_id)

    async def sack_count(self) -> int:
        return await self._scalar("SELECT COUNT(*) FROM santa_sack")

    async def sack_all(self) -> list[aiosqlite.Row]:
        return await self._all("SELECT * FROM santa_sack ORDER BY id")

    async def sack_received(self, user_id: int) -> aiosqlite.Row | None:
        return await self._one("SELECT * FROM santa_sack WHERE target_id = ?", user_id)

    async def sack_bot(self, sack_id: int, ref: str) -> None:
        await self.conn.execute("UPDATE santa_sack SET bot_ref = ? WHERE id = ?", (ref, sack_id))
        await self.conn.commit()

    async def random_tree_owner(self, exclude: int) -> int | None:
        return await self._scalar("SELECT owner_id FROM trees WHERE owner_id != ? AND owner_id > 0 ORDER BY RANDOM() LIMIT 1", exclude)

    async def sack_set_target(self, sack_id: int, target_id: int) -> None:
        await self.conn.execute("UPDATE santa_sack SET target_id = ? WHERE id = ?", (target_id, sack_id))
        await self.conn.commit()

    async def sack_delivered(self, sack_id: int, ref: str) -> None:
        await self.conn.execute("UPDATE santa_sack SET ref = ?, delivered_at = ? WHERE id = ?", (ref, now_iso(), sack_id))
        await self.conn.commit()

    async def sack_remove_order(self, order_id: int) -> int:
        cur = await self.conn.execute("DELETE FROM santa_sack WHERE order_id = ? AND target_id IS NULL", (order_id,))
        await self.conn.commit()
        return cur.rowcount

