"""SQLite (aiosqlite) ustidagi ma'lumotlar qatlami."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id     INTEGER PRIMARY KEY,
    full_name   TEXT,
    username    TEXT,
    referrer_id INTEGER,
    is_blocked  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);

-- Har bir foydalanuvchi faqat bir marta taklif qilingan bo'lishi mumkin.
CREATE TABLE IF NOT EXISTS referrals (
    referred_id  INTEGER PRIMARY KEY,
    referrer_id  INTEGER NOT NULL,
    contest_id   INTEGER NOT NULL,
    confirmed    INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL,
    confirmed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_ref_referrer ON referrals (contest_id, referrer_id, confirmed);

CREATE TABLE IF NOT EXISTS channels (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL UNIQUE,
    title       TEXT NOT NULL,
    invite_link TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS admins (
    user_id INTEGER PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Bot "obuna bo'ling" deb so'ragan, lekin hali obuna bo'lmagan foydalanuvchilar
CREATE TABLE IF NOT EXISTS sub_pending (
    user_id INTEGER NOT NULL,
    chat_id INTEGER NOT NULL,
    PRIMARY KEY (user_id, chat_id)
);

-- Bot orqali kanalga obuna bo'lganlar
CREATE TABLE IF NOT EXISTS channel_joins (
    user_id   INTEGER NOT NULL,
    chat_id   INTEGER NOT NULL,
    joined_at TEXT NOT NULL,
    PRIMARY KEY (user_id, chat_id)
);
CREATE INDEX IF NOT EXISTS idx_joins_chat ON channel_joins (chat_id, joined_at);

-- E'lon ostidagi "alert" tugmalari matni (callback_data 64 baytdan oshmasligi uchun).
CREATE TABLE IF NOT EXISTS alerts (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL
);

-- ============================================================ Aql chempionati
-- Jumboqlar. Vaqtlar soat:daqiqa ko'rinishida, sana esa turnir boshlanish sanasi + (day - 1).
CREATE TABLE IF NOT EXISTS puzzles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            TEXT NOT NULL UNIQUE,
    day             INTEGER NOT NULL,
    slot            TEXT NOT NULL,             -- quick | main | super
    title           TEXT NOT NULL,
    body            TEXT NOT NULL,
    image           TEXT NOT NULL DEFAULT '',
    answers         TEXT NOT NULL,             -- JSON ro'yxat: to'g'ri javob variantlari
    hint            TEXT NOT NULL DEFAULT '',
    points          INTEGER NOT NULL,
    opens           TEXT NOT NULL,             -- "13:00"
    closes          TEXT NOT NULL,             -- "15:30"
    closes_next_day INTEGER NOT NULL DEFAULT 0
);

-- Javoblar: (user_id, puzzle_id) PRIMARY KEY — har jumboqqa bitta urinish.
CREATE TABLE IF NOT EXISTS answers (
    user_id     INTEGER NOT NULL,
    puzzle_id   INTEGER NOT NULL,
    answer      TEXT NOT NULL,
    correct     INTEGER NOT NULL,
    hint_used   INTEGER NOT NULL DEFAULT 0,
    bonus       INTEGER NOT NULL DEFAULT 0,
    points      INTEGER NOT NULL DEFAULT 0,
    correct_no  INTEGER,                       -- nechanchi bo'lib to'g'ri topgani
    elapsed     REAL NOT NULL DEFAULT 0,       -- jumboq ochilgandan javobgacha (soniya)
    answered_at TEXT NOT NULL,
    PRIMARY KEY (user_id, puzzle_id)
);
CREATE INDEX IF NOT EXISTS idx_answers_puzzle ON answers (puzzle_id, correct);

-- Ochilgan ishoralar (har biri bitta taklif qilingan do'st hisobidan)
CREATE TABLE IF NOT EXISTS hint_opens (
    user_id   INTEGER NOT NULL,
    puzzle_id INTEGER NOT NULL,
    opened_at TEXT NOT NULL,
    PRIMARY KEY (user_id, puzzle_id)
);

-- G'oliblar bilan yozishma (admin <-> g'olib)
CREATE TABLE IF NOT EXISTS winner_msgs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    from_admin INTEGER NOT NULL,
    admin_id   INTEGER,
    text       TEXT NOT NULL,
    seen       INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_winner_msgs_user ON winner_msgs (user_id, id);
"""

DEFAULT_SETTINGS: dict[str, str] = {
    "contest_id": "1",
    "bot_enabled": "1",
    "notify_new_users": "1",
    "log_chat_id": "",
    "export_interval": "30",  # daqiqa; 0 — avtomatik eksport o'chiq
    "export_last_at": "",
    # 0 — do'st havola orqali botga kirishi bilan taklif sanaladi; 1 — kanallarga obuna bo'lgach
    "ref_requires_sub": "0",
    # ---- Aql chempionati
    "game_start": "",          # 1-kun sanasi, YYYY-MM-DD
    "game_days": "10",
    "game_top": "22",          # sovg'a oladiganlar va +3 bonus oladigan birinchi to'g'ri javoblar soni
    "game_bonus": "3",
    "game_hint_penalty": "2",
    "game_reminder": "22:00",  # asosiy jumboqni hali yechmaganlarga eslatma; bo'sh — o'chiq
    "game_reminded": "",       # eslatma oxirgi yuborilgan kun
    "blogger_ids": "",         # vergul bilan: «Bloggerlar» reytingi; bloggerlar kitob yutmaydi
    "support_username": "",    # Qoidalar sahifasidagi «Qo'llab-quvvatlash» tugmasi; bo'sh — tugma yashirin
    "game_need_phone": "1",    # 1 — o'ynash uchun telefon raqam so'raladi, 0 — so'ralmaydi
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Channel:
    id: int
    chat_id: int
    title: str
    invite_link: str


@dataclass
class User:
    user_id: int
    full_name: str
    username: str | None
    referrer_id: int | None
    is_blocked: bool


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self._conn: aiosqlite.Connection | None = None
        self._settings: dict[str, str] = {}
        self._admins: set[int] = set()
        self._sub_ok: dict[int, bool] = {}
        self.super_admins: set[int] = set()  # .env dagi adminlar (ishga tushganda o'rnatiladi)

    # ------------------------------------------------------------------ setup
    async def connect(self) -> None:
        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.executescript(SCHEMA)
        # Migratsiya: oxirgi faollik vaqti (eski bazalarda bu ustun yo'q)
        async with self._conn.execute("PRAGMA table_info(users)") as cur:
            columns = {row[1] async for row in cur}
        if "last_seen" not in columns:
            await self._conn.execute("ALTER TABLE users ADD COLUMN last_seen TEXT")
            await self._conn.execute("UPDATE users SET last_seen = created_at")
        await self._conn.execute("CREATE INDEX IF NOT EXISTS idx_users_last_seen ON users (last_seen)")
        if "sub_ok" not in columns:
            # 1 — barcha kanallarga obuna, 0 — obuna emas, NULL — noma'lum (eski foydalanuvchilar)
            await self._conn.execute("ALTER TABLE users ADD COLUMN sub_ok INTEGER")
        # Aql chempionati: o'yinchi ma'lumotlari
        for column in ("phone", "game_name", "address", "game_joined_at"):
            if column not in columns:
                await self._conn.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT")
        # O'yinchi = game_joined_at belgilangan (raqam bergan yoki raqamsiz qo'shilgan)
        await self._conn.execute(
            "UPDATE users SET game_joined_at = COALESCE(game_joined_at, created_at) WHERE phone IS NOT NULL AND game_joined_at IS NULL"
        )
        async with self._conn.execute("PRAGMA table_info(channels)") as cur:
            columns = {row[1] async for row in cur}
        if "base_count" not in columns:
            # Kanal botga qo'shilgan paytdagi obunachilar soni
            await self._conn.execute("ALTER TABLE channels ADD COLUMN base_count INTEGER")
        for key, value in DEFAULT_SETTINGS.items():
            await self._conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value)
            )
        # Bir martalik: asosiy (va super) jumboq 20:00 dan 20:30 ga ko'chdi — rejadagi jumboqlar va tahrirlangan matnlar
        async with self._conn.execute("SELECT 1 FROM settings WHERE key = 'mig_main_2030'") as cur:
            migrated = await cur.fetchone()
        if not migrated:
            await self._conn.execute("UPDATE puzzles SET opens = '20:30' WHERE slot IN ('main', 'super') AND opens = '20:00'")
            for key, old, new in (("about_text", "🗂 20:00 — asosiy", "🗂 20:30 — asosiy"),
                                  ("about_text", "13:00 va 20:00", "13:00 va 20:30")):
                await self._conn.execute("UPDATE settings SET value = REPLACE(value, ?, ?) WHERE key = ?", (old, new, key))
            await self._conn.execute("UPDATE settings SET value = REPLACE(value, '13:00 va 20:00', '13:00 va 20:30')")
            await self._conn.execute("INSERT INTO settings (key, value) VALUES ('mig_main_2030', '1')")
        await self._conn.commit()

        async with self._conn.execute("SELECT key, value FROM settings") as cur:
            self._settings = {row["key"]: row["value"] async for row in cur}
        async with self._conn.execute("SELECT user_id FROM admins") as cur:
            self._admins = {row["user_id"] async for row in cur}

    # ------------------------------------------------- g'oliblar bilan yozishma
    async def wm_add(self, user_id: int, from_admin: bool, text: str, admin_id: int | None = None) -> None:
        await self.conn.execute(
            "INSERT INTO winner_msgs (user_id, from_admin, admin_id, text, seen) VALUES (?, ?, ?, ?, ?)",
            (user_id, int(from_admin), admin_id, text, int(from_admin)),
        )
        await self.conn.commit()

    async def wm_thread(self, user_id: int, limit: int = 200) -> list[dict]:
        async with self.conn.execute(
            "SELECT * FROM (SELECT id, from_admin, admin_id, text, created_at FROM winner_msgs WHERE user_id = ? "
            "ORDER BY id DESC LIMIT ?) ORDER BY id", (user_id, limit),
        ) as cur:
            return [dict(r) async for r in cur]

    async def wm_seen(self, user_id: int) -> None:
        await self.conn.execute("UPDATE winner_msgs SET seen = 1 WHERE user_id = ? AND seen = 0", (user_id,))
        await self.conn.commit()

    async def wm_summary(self) -> dict[int, dict]:
        """user_id -> {unread, total, last}"""
        async with self.conn.execute(
            "SELECT user_id, SUM(CASE WHEN seen = 0 THEN 1 ELSE 0 END) AS unread, COUNT(*) AS total, MAX(id) AS last_id "
            "FROM winner_msgs GROUP BY user_id"
        ) as cur:
            rows = {r["user_id"]: dict(r) async for r in cur}
        for uid, r in rows.items():
            async with self.conn.execute("SELECT text, from_admin, created_at FROM winner_msgs WHERE id = ?", (r["last_id"],)) as cur:
                last = await cur.fetchone()
            r["last"] = dict(last) if last else None
        return rows

    async def wm_has_admin_msg(self, user_id: int) -> bool:
        async with self.conn.execute("SELECT 1 FROM winner_msgs WHERE user_id = ? AND from_admin = 1 LIMIT 1", (user_id,)) as cur:
            return await cur.fetchone() is not None

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()

    @property
    def conn(self) -> aiosqlite.Connection:
        assert self._conn is not None, "Database.connect() chaqirilmagan"
        return self._conn

    # --------------------------------------------------------------- settings
    def get(self, key: str) -> str:
        return self._settings.get(key, DEFAULT_SETTINGS.get(key, ""))

    def get_int(self, key: str) -> int:
        try:
            return int(self.get(key))
        except ValueError:
            return int(DEFAULT_SETTINGS.get(key, "0") or 0)

    def get_bool(self, key: str) -> bool:
        return self.get(key) == "1"

    async def set(self, key: str, value: str | int | bool) -> None:
        if isinstance(value, bool):
            value = "1" if value else "0"
        value = str(value)
        await self.conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        await self.conn.commit()
        self._settings[key] = value

    async def delete_setting(self, key: str) -> None:
        await self.conn.execute("DELETE FROM settings WHERE key = ?", (key,))
        await self.conn.commit()
        self._settings.pop(key, None)

    @property
    def contest_id(self) -> int:
        return self.get_int("contest_id")

    # ------------------------------------------------------------------ admins
    @property
    def db_admins(self) -> set[int]:
        return set(self._admins)

    async def add_admin(self, user_id: int) -> None:
        await self.conn.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (user_id,))
        await self.conn.commit()
        self._admins.add(user_id)

    async def remove_admin(self, user_id: int) -> None:
        await self.conn.execute("DELETE FROM admins WHERE user_id = ?", (user_id,))
        await self.conn.commit()
        self._admins.discard(user_id)

    # ------------------------------------------------------------------- users
    async def get_user(self, user_id: int) -> User | None:
        async with self.conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cur:
            row = await cur.fetchone()
        if not row:
            return None
        return User(
            user_id=row["user_id"],
            full_name=row["full_name"] or "",
            username=row["username"],
            referrer_id=row["referrer_id"],
            is_blocked=bool(row["is_blocked"]),
        )

    async def add_user(
        self, user_id: int, full_name: str, username: str | None, referrer_id: int | None
    ) -> bool:
        """Yangi foydalanuvchini qo'shadi. Yangi bo'lsa True qaytaradi."""
        cur = await self.conn.execute(
            "INSERT OR IGNORE INTO users (user_id, full_name, username, referrer_id, created_at, last_seen) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, full_name, username, referrer_id, now_iso(), now_iso()),
        )
        created = cur.rowcount > 0
        if created and referrer_id:
            await self.conn.execute(
                "INSERT OR IGNORE INTO referrals (referred_id, referrer_id, contest_id, created_at) "
                "VALUES (?, ?, ?, ?)",
                (user_id, referrer_id, self.contest_id, now_iso()),
            )
        await self.conn.commit()
        return created

    async def update_user(self, user_id: int, full_name: str, username: str | None) -> None:
        await self.conn.execute(
            "UPDATE users SET full_name = ?, username = ?, is_blocked = 0 WHERE user_id = ?",
            (full_name, username, user_id),
        )
        await self.conn.commit()

    async def touch(self, user_id: int) -> None:
        """Foydalanuvchining oxirgi faollik vaqtini yangilaydi."""
        await self.conn.execute("UPDATE users SET last_seen = ? WHERE user_id = ?", (now_iso(), user_id))
        await self.conn.commit()

    async def set_blocked(self, user_id: int, blocked: bool = True) -> None:
        await self.conn.execute(
            "UPDATE users SET is_blocked = ? WHERE user_id = ?", (int(blocked), user_id)
        )
        await self.conn.commit()

    async def all_user_ids(self, only_active: bool = True) -> list[int]:
        sql = "SELECT user_id FROM users"
        if only_active:
            sql += " WHERE is_blocked = 0"
        async with self.conn.execute(sql) as cur:
            return [row["user_id"] async for row in cur]

    async def export_users(self) -> list[aiosqlite.Row]:
        """Barcha foydalanuvchilar: kim taklif qilgan va joriy konkursdagi takliflar soni bilan."""
        async with self.conn.execute(
            "SELECT u.user_id, u.full_name, u.username, u.created_at, u.last_seen, u.is_blocked, "
            "u.referrer_id, r.full_name AS referrer_name, r.username AS referrer_username, "
            "(SELECT COUNT(*) FROM referrals x WHERE x.referrer_id = u.user_id "
            " AND x.contest_id = ? AND x.confirmed = 1) AS refs "
            "FROM users u LEFT JOIN users r ON r.user_id = u.referrer_id ORDER BY u.created_at",
            (self.contest_id,),
        ) as cur:
            return await cur.fetchall()

    async def segment_user_ids(self, segment: str) -> list[int]:
        """Varonka bo'yicha foydalanuvchilar guruhi (faqat botni bloklamaganlar).

        all     — hammasi
        unsub   — kanallarga obuna bo'lmagan yoki holati noma'lum (yuborishda qayta tekshiriladi)
        noplay  — obuna bo'lgan, lekin o'yinda ro'yxatdan o'tmagan (telefon yo'q)
        players — o'yinchilar (telefon raqami bor)
        noref   — o'yinchi, lekin hech kimni taklif qilmagan
        """
        refs = (
            "(SELECT COUNT(*) FROM referrals x WHERE x.referrer_id = u.user_id "
            "AND x.contest_id = ? AND x.confirmed = 1)"
        )
        queries = {
            "all": ("SELECT user_id FROM users u WHERE is_blocked = 0", ()),
            "unsub": ("SELECT user_id FROM users u WHERE is_blocked = 0 AND (sub_ok IS NULL OR sub_ok = 0)", ()),
            "noplay": ("SELECT user_id FROM users u WHERE is_blocked = 0 AND sub_ok = 1 AND game_joined_at IS NULL", ()),
            "players": ("SELECT user_id FROM users u WHERE is_blocked = 0 AND game_joined_at IS NOT NULL", ()),
            "noref": (
                f"SELECT user_id FROM users u WHERE is_blocked = 0 AND game_joined_at IS NOT NULL AND {refs} = 0",
                (self.contest_id,),
            ),
        }
        sql, args = queries[segment]
        async with self.conn.execute(sql, args) as cur:
            ids = [row[0] async for row in cur]
        if segment == "unsub" and not await self.channels():
            return []
        if segment == "all":
            return ids
        admins = self._admins | self.super_admins
        return [uid for uid in ids if uid not in admins]

    async def stats(self) -> dict[str, int]:
        async def scalar(sql: str, *args) -> int:
            async with self.conn.execute(sql, args) as cur:
                row = await cur.fetchone()
            return int(row[0] or 0)

        today = datetime.now(timezone.utc).date().isoformat()

        def ago(days: int) -> str:
            return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
        cid = self.contest_id
        return {
            "users": await scalar("SELECT COUNT(*) FROM users"),
            "active": await scalar("SELECT COUNT(*) FROM users WHERE is_blocked = 0"),
            "blocked": await scalar("SELECT COUNT(*) FROM users WHERE is_blocked = 1"),
            "today": await scalar("SELECT COUNT(*) FROM users WHERE created_at >= ?", today),
            "dau": await scalar("SELECT COUNT(*) FROM users WHERE last_seen >= ?", ago(1)),
            "wau": await scalar("SELECT COUNT(*) FROM users WHERE last_seen >= ?", ago(7)),
            "mau": await scalar("SELECT COUNT(*) FROM users WHERE last_seen >= ?", ago(30)),
            "refs_total": await scalar(
                "SELECT COUNT(*) FROM referrals WHERE contest_id = ? AND confirmed = 1", cid
            ),
            "refs_pending": await scalar(
                "SELECT COUNT(*) FROM referrals WHERE contest_id = ? AND confirmed = 0", cid
            ),
            "players": await scalar("SELECT COUNT(*) FROM users WHERE game_joined_at IS NOT NULL"),
            "answers": await scalar("SELECT COUNT(*) FROM answers"),
            "correct": await scalar("SELECT COUNT(*) FROM answers WHERE correct = 1"),
        }

    # --------------------------------------------------------------- referrals
    async def confirm_referral(self, referred_id: int) -> int | None:
        """Taklifni tasdiqlaydi (obuna bo'lgandan keyin). Taklif qiluvchi ID sini qaytaradi."""
        async with self.conn.execute(
            "SELECT referrer_id FROM referrals WHERE referred_id = ? AND confirmed = 0",
            (referred_id,),
        ) as cur:
            row = await cur.fetchone()
        if not row:
            return None
        # Tasdiqlangan taklif joriy konkursga hisoblanadi.
        cur = await self.conn.execute(
            "UPDATE referrals SET confirmed = 1, confirmed_at = ?, contest_id = ? "
            "WHERE referred_id = ? AND confirmed = 0",
            (now_iso(), self.contest_id, referred_id),
        )
        await self.conn.commit()
        return row["referrer_id"] if cur.rowcount else None

    async def ref_count(self, user_id: int, contest_id: int | None = None) -> int:
        cid = contest_id or self.contest_id
        async with self.conn.execute(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id = ? AND contest_id = ? AND confirmed = 1",
            (user_id, cid),
        ) as cur:
            row = await cur.fetchone()
        return int(row[0])

    # ---------------------------------------------------------------- channels
    async def channels(self) -> list[Channel]:
        async with self.conn.execute("SELECT * FROM channels ORDER BY id") as cur:
            return [
                Channel(row["id"], row["chat_id"], row["title"], row["invite_link"])
                async for row in cur
            ]

    async def add_channel(
        self, chat_id: int, title: str, invite_link: str, base_count: int | None = None
    ) -> None:
        await self.conn.execute(
            "INSERT INTO channels (chat_id, title, invite_link, base_count) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET title = excluded.title, "
            "invite_link = excluded.invite_link, base_count = COALESCE(channels.base_count, excluded.base_count)",
            (chat_id, title, invite_link, base_count),
        )
        await self.conn.commit()

    async def channel_base_counts(self) -> dict[int, int | None]:
        async with self.conn.execute("SELECT chat_id, base_count FROM channels") as cur:
            return {row[0]: row[1] async for row in cur}

    async def set_channel_base(self, chat_id: int, count: int) -> None:
        await self.conn.execute(
            "UPDATE channels SET base_count = ? WHERE chat_id = ? AND base_count IS NULL", (count, chat_id)
        )
        await self.conn.commit()

    async def set_sub_ok(self, user_id: int, ok: bool) -> None:
        if self._sub_ok.get(user_id) == ok:
            return
        self._sub_ok[user_id] = ok
        await self.conn.execute("UPDATE users SET sub_ok = ? WHERE user_id = ?", (int(ok), user_id))
        await self.conn.commit()

    async def track_subscriptions(self, user_id: int, missing: set[int]) -> None:
        """Bot so'ragan kanallardan qaysilariga foydalanuvchi obuna bo'lganini yozib boradi."""
        await self.set_sub_ok(user_id, not missing)
        async with self.conn.execute("SELECT chat_id FROM sub_pending WHERE user_id = ?", (user_id,)) as cur:
            pending = {row[0] async for row in cur}
        joined = pending - missing
        new_pending = missing - pending
        if not joined and not new_pending:
            return
        now = now_iso()
        for chat_id in joined:
            await self.conn.execute(
                "INSERT OR IGNORE INTO channel_joins (user_id, chat_id, joined_at) VALUES (?, ?, ?)",
                (user_id, chat_id, now),
            )
            await self.conn.execute(
                "DELETE FROM sub_pending WHERE user_id = ? AND chat_id = ?", (user_id, chat_id)
            )
        for chat_id in new_pending:
            await self.conn.execute(
                "INSERT OR IGNORE INTO sub_pending (user_id, chat_id) VALUES (?, ?)", (user_id, chat_id)
            )
        await self.conn.commit()

    async def join_stats(self) -> dict[int, tuple[int, int]]:
        """chat_id -> (bot orqali jami obuna bo'lganlar, shundan bugun)."""
        today = datetime.now(timezone.utc).date().isoformat()
        async with self.conn.execute(
            "SELECT chat_id, COUNT(*), SUM(joined_at >= ?) FROM channel_joins GROUP BY chat_id", (today,)
        ) as cur:
            return {row[0]: (row[1], row[2] or 0) async for row in cur}

    async def remove_channel(self, channel_id: int) -> None:
        await self.conn.execute("DELETE FROM channels WHERE id = ?", (channel_id,))
        await self.conn.commit()

    # ------------------------------------------------------------------ alerts
    async def add_alert(self, text: str) -> int:
        cur = await self.conn.execute("INSERT INTO alerts (text) VALUES (?)", (text,))
        await self.conn.commit()
        return int(cur.lastrowid)

    async def get_alert(self, alert_id: int) -> str | None:
        async with self.conn.execute("SELECT text FROM alerts WHERE id = ?", (alert_id,)) as cur:
            row = await cur.fetchone()
        return row["text"] if row else None
