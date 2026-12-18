"""SQLite (aiosqlite) ustidagi ma'lumotlar qatlami."""
from __future__ import annotations

import json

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

CREATE TABLE IF NOT EXISTS winners (
    contest_id INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    place      INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (contest_id, user_id)
);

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

-- Yopiq kanalga qo'shilish so'rovi yuborganlar (so'rov bilan qo'shiladigan kanal) — obuna deb hisoblanadi
CREATE TABLE IF NOT EXISTS join_requests (
    user_id    INTEGER NOT NULL,
    chat_id    INTEGER NOT NULL,
    created_at TEXT NOT NULL,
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

-- Yuborilgan e'lonlar statistikasi
CREATE TABLE IF NOT EXISTS broadcasts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    segment    TEXT NOT NULL DEFAULT '',
    kind       TEXT NOT NULL DEFAULT 'text',
    preview    TEXT NOT NULL DEFAULT '',
    buttons    TEXT NOT NULL DEFAULT '[]',   -- [{text, kind, value}] (tekis ro'yxat, indeks = tugma raqami)
    total      INTEGER NOT NULL DEFAULT 0,
    sent       INTEGER NOT NULL DEFAULT 0,
    blocked    INTEGER NOT NULL DEFAULT 0,
    failed     INTEGER NOT NULL DEFAULT 0,
    skipped    INTEGER NOT NULL DEFAULT 0,
    stopped    INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
-- kimga yetdi / kim bloklagan (status: sent | blocked | failed)
CREATE TABLE IF NOT EXISTS broadcast_sends (
    bid     INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    status  TEXT NOT NULL,
    PRIMARY KEY (bid, user_id)
);
CREATE TABLE IF NOT EXISTS broadcast_clicks (
    bid        INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    btn        INTEGER NOT NULL,
    n          INTEGER NOT NULL DEFAULT 1,
    clicked_at TEXT NOT NULL,
    PRIMARY KEY (bid, user_id, btn)
);
CREATE INDEX IF NOT EXISTS idx_bclicks ON broadcast_clicks (bid, clicked_at);
-- bot foydalanuvchisi kanalga qo'shildi (bot admin bo'lgan har qanday kanal; e'lon samarasini sanash uchun)
CREATE TABLE IF NOT EXISTS chan_joins (
    user_id   INTEGER NOT NULL,
    chat_id   INTEGER NOT NULL,
    joined_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chan_joins ON chan_joins (chat_id, user_id);

-- E'lon ostidagi "alert" tugmalari matni (callback_data 64 baytdan oshmasligi uchun).
CREATE TABLE IF NOT EXISTS alerts (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL
);
"""

DEFAULT_SETTINGS: dict[str, str] = {
    "contest_id": "1",
    "contest_active": "0",
    "contest_drawn": "0",
    "required_refs": "5",
    "winners_count": "3",  # bitta o'yinda (kunda) tanlanadigan g'oliblar soni
    "rounds": "1",  # o'yinlar (kunlar) soni: g'oliblar shuncha kun, har kuni bir martadan aniqlanadi
    "round_done": "0",  # joriy konkursda o'tkazilgan o'yinlar soni
    "draw_at": "",
    "bot_enabled": "1",
    "check_sub_on_draw": "1",
    "notify_new_users": "1",
    "log_actions": "1",  # log kanalga foydalanuvchilarning barcha harakatlari
    "log_chat_id": "",
    "export_interval": "30",  # daqiqa; 0 — avtomatik eksport o'chiq
    "export_last_at": "",
    # 0 — do'st havola orqali botga kirishi bilan taklif sanaladi; 1 — kanallarga obuna bo'lgach
    "ref_requires_sub": "0",
    "announce_results": "1",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Channel:
    id: int
    chat_id: int
    title: str
    invite_link: str
    kind: str = "telegram"  # telegram | instagram

    @property
    def is_instagram(self) -> bool:
        return self.kind == "instagram"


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
        async with self._conn.execute("PRAGMA table_info(channels)") as cur:
            columns = {row[1] async for row in cur}
        if "base_count" not in columns:
            # Kanal botga qo'shilgan paytdagi obunachilar soni
            await self._conn.execute("ALTER TABLE channels ADD COLUMN base_count INTEGER")
        if "kind" not in columns:
            # telegram — obuna get_chat_member orqali tekshiriladi;
            # instagram — tekshirib bo'lmaydi, «Tekshirish» bosilgach bajarilgan hisoblanadi
            await self._conn.execute("ALTER TABLE channels ADD COLUMN kind TEXT NOT NULL DEFAULT 'telegram'")
        async with self._conn.execute("PRAGMA table_info(winners)") as cur:
            columns = {row[1] async for row in cur}
        if "round" not in columns:
            # Qaysi o'yinda (kunda) yutgani
            await self._conn.execute("ALTER TABLE winners ADD COLUMN round INTEGER NOT NULL DEFAULT 1")
        for key, value in DEFAULT_SETTINGS.items():
            await self._conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (key, value)
            )
        await self._conn.commit()

        async with self._conn.execute("SELECT key, value FROM settings") as cur:
            self._settings = {row["key"]: row["value"] async for row in cur}
        async with self._conn.execute("SELECT user_id FROM admins") as cur:
            self._admins = {row["user_id"] async for row in cur}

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
        noref   — obuna bo'lgan, lekin hech kimni taklif qilmagan
        partial — taklif qilgan, lekin N ga yetmagan
        pool    — N ga yetgan (konkurs ishtirokchisi)
        """
        refs = (
            "(SELECT COUNT(*) FROM referrals x WHERE x.referrer_id = u.user_id "
            "AND x.contest_id = ? AND x.confirmed = 1)"
        )
        required = max(self.get_int("required_refs"), 1)
        queries = {
            "all": ("SELECT user_id FROM users u WHERE is_blocked = 0", ()),
            "unsub": ("SELECT user_id FROM users u WHERE is_blocked = 0 AND (sub_ok IS NULL OR sub_ok = 0)", ()),
            "noref": (
                f"SELECT user_id FROM users u WHERE is_blocked = 0 AND sub_ok = 1 AND {refs} = 0",
                (self.contest_id,),
            ),
            "partial": (
                f"SELECT user_id FROM users u WHERE is_blocked = 0 AND {refs} BETWEEN 1 AND ?",
                (self.contest_id, required - 1),
            ),
            "pool": (
                f"SELECT user_id FROM users u WHERE is_blocked = 0 AND {refs} >= ?",
                (self.contest_id, required),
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
            "pool": len(await self.pool(cid, self.get_int("required_refs"))),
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

    async def pool(self, contest_id: int, required: int) -> list[int]:
        """Konkurs ishtirokchilari: kamida `required` ta tasdiqlangan do'st taklif qilganlar."""
        async with self.conn.execute(
            "SELECT r.referrer_id FROM referrals r JOIN users u ON u.user_id = r.referrer_id "
            "WHERE r.contest_id = ? AND r.confirmed = 1 "
            "GROUP BY r.referrer_id HAVING COUNT(*) >= ? ORDER BY MIN(r.created_at)",
            (contest_id, max(required, 1)),
        ) as cur:
            return [row[0] async for row in cur]

    async def pool_details(self, contest_id: int, required: int) -> list[aiosqlite.Row]:
        async with self.conn.execute(
            "SELECT u.user_id, u.full_name, u.username, COUNT(*) AS cnt "
            "FROM referrals r JOIN users u ON u.user_id = r.referrer_id "
            "WHERE r.contest_id = ? AND r.confirmed = 1 "
            "GROUP BY r.referrer_id HAVING COUNT(*) >= ? ORDER BY cnt DESC",
            (contest_id, max(required, 1)),
        ) as cur:
            return await cur.fetchall()

    async def top(self, contest_id: int, limit: int = 10) -> list[aiosqlite.Row]:
        async with self.conn.execute(
            "SELECT u.user_id, u.full_name, u.username, COUNT(*) AS cnt "
            "FROM referrals r JOIN users u ON u.user_id = r.referrer_id "
            "WHERE r.contest_id = ? AND r.confirmed = 1 "
            "GROUP BY r.referrer_id ORDER BY cnt DESC, MIN(r.confirmed_at) LIMIT ?",
            (contest_id, limit),
        ) as cur:
            return await cur.fetchall()

    # ----------------------------------------------------------------- winners
    async def add_winners(self, contest_id: int, round_no: int, user_ids: list[int]) -> None:
        """O'yin g'oliblarini qo'shadi (oldingi o'yinlarning g'oliblari saqlanib qoladi)."""
        async with self.conn.execute(
            "SELECT COALESCE(MAX(place), 0) FROM winners WHERE contest_id = ?", (contest_id,)
        ) as cur:
            last_place = (await cur.fetchone())[0]
        await self.conn.executemany(
            "INSERT OR IGNORE INTO winners (contest_id, user_id, place, created_at, round) VALUES (?, ?, ?, ?, ?)",
            [
                (contest_id, uid, last_place + i, now_iso(), round_no)
                for i, uid in enumerate(user_ids, start=1)
            ],
        )
        await self.conn.commit()

    async def winners(self, contest_id: int, round_no: int | None = None) -> list[aiosqlite.Row]:
        sql = (
            "SELECT w.place, w.round, w.user_id, u.full_name, u.username FROM winners w "
            "LEFT JOIN users u ON u.user_id = w.user_id WHERE w.contest_id = ?"
        )
        args: tuple = (contest_id,)
        if round_no is not None:
            sql += " AND w.round = ?"
            args += (round_no,)
        async with self.conn.execute(sql + " ORDER BY w.round, w.place", args) as cur:
            return await cur.fetchall()

    # ---------------------------------------------------------------- channels
    async def channels(self) -> list[Channel]:
        async with self.conn.execute("SELECT * FROM channels ORDER BY id") as cur:
            return [
                Channel(row["id"], row["chat_id"], row["title"], row["invite_link"], row["kind"] or "telegram")
                async for row in cur
            ]

    async def add_channel(
        self, chat_id: int, title: str, invite_link: str, base_count: int | None = None,
        kind: str = "telegram",
    ) -> None:
        await self.conn.execute(
            "INSERT INTO channels (chat_id, title, invite_link, base_count, kind) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET title = excluded.title, kind = excluded.kind, "
            "invite_link = excluded.invite_link, base_count = COALESCE(channels.base_count, excluded.base_count)",
            (chat_id, title, invite_link, base_count, kind),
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

    async def track_subscriptions(self, user_id: int, missing: set[int]) -> set[int]:
        """Bot so'ragan kanallardan qaysilariga foydalanuvchi obuna bo'lganini yozib boradi."""
        await self.set_sub_ok(user_id, not missing)
        async with self.conn.execute("SELECT chat_id FROM sub_pending WHERE user_id = ?", (user_id,)) as cur:
            pending = {row[0] async for row in cur}
        joined = pending - missing
        new_pending = missing - pending
        if not joined and not new_pending:
            return set()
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
        return joined

    async def add_join_request(self, user_id: int, chat_id: int) -> None:
        await self.conn.execute("INSERT OR IGNORE INTO join_requests (user_id, chat_id, created_at) VALUES (?, ?, ?)",
                                (user_id, chat_id, now_iso()))
        await self.conn.commit()

    async def requested_chat_ids(self, user_id: int) -> set[int]:
        async with self.conn.execute("SELECT chat_id FROM join_requests WHERE user_id = ?", (user_id,)) as cur:
            return {row[0] async for row in cur}

    async def joined_chat_ids(self, user_id: int) -> set[int]:
        async with self.conn.execute("SELECT chat_id FROM channel_joins WHERE user_id = ?", (user_id,)) as cur:
            return {row[0] async for row in cur}

    async def mark_joined(self, user_id: int, chat_ids: list[int]) -> None:
        """Tekshirib bo'lmaydigan (Instagram) sahifalarni foydalanuvchi uchun bajarilgan deb belgilaydi."""
        if not chat_ids:
            return
        now = now_iso()
        await self.conn.executemany(
            "INSERT OR IGNORE INTO channel_joins (user_id, chat_id, joined_at) VALUES (?, ?, ?)",
            [(user_id, chat_id, now) for chat_id in chat_ids],
        )
        await self.conn.executemany(
            "DELETE FROM sub_pending WHERE user_id = ? AND chat_id = ?", [(user_id, c) for c in chat_ids]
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

    # ------------------------------------------------------------ e'lon statistikasi
    async def bc_create(self, segment: str, kind: str, preview: str, buttons: list, total: int) -> int:
        cur = await self.conn.execute(
            "INSERT INTO broadcasts (segment, kind, preview, buttons, total, started_at) VALUES (?, ?, ?, ?, ?, ?)",
            (segment, kind, preview[:400], json.dumps(buttons, ensure_ascii=False), total, now_iso()))
        await self.conn.commit()
        return int(cur.lastrowid)

    async def bc_sends(self, bid: int, rows: list[tuple[int, str]]) -> None:
        if rows:
            await self.conn.executemany("INSERT OR REPLACE INTO broadcast_sends (bid, user_id, status) VALUES (?, ?, ?)",
                                        [(bid, u, s) for u, s in rows])
            await self.conn.commit()

    async def bc_finish(self, bid: int, sent: int, blocked: int, failed: int, skipped: int, stopped: bool) -> None:
        await self.conn.execute("UPDATE broadcasts SET sent = ?, blocked = ?, failed = ?, skipped = ?, stopped = ?, "
                                "finished_at = ? WHERE id = ?", (sent, blocked, failed, skipped, int(stopped), now_iso(), bid))
        await self.conn.commit()

    async def bc_get(self, bid: int):
        async with self.conn.execute("SELECT * FROM broadcasts WHERE id = ?", (bid,)) as cur:
            return await cur.fetchone()

    async def bc_click(self, bid: int, user_id: int, btn: int) -> bool:
        """Tugma bosildi. -> birinchi marta bosdimi."""
        cur = await self.conn.execute("UPDATE broadcast_clicks SET n = n + 1 WHERE bid = ? AND user_id = ? AND btn = ?",
                                      (bid, user_id, btn))
        first = cur.rowcount == 0
        if first:
            await self.conn.execute("INSERT OR IGNORE INTO broadcast_clicks (bid, user_id, btn, clicked_at) VALUES (?, ?, ?, ?)",
                                    (bid, user_id, btn, now_iso()))
        await self.conn.commit()
        return first

    async def bc_list(self, limit: int = 50) -> list:
        async with self.conn.execute(
            "SELECT b.*, (SELECT COUNT(DISTINCT user_id) FROM broadcast_clicks c WHERE c.bid = b.id) AS clickers, "
            "(SELECT COALESCE(SUM(n), 0) FROM broadcast_clicks c WHERE c.bid = b.id) AS clicks "
            "FROM broadcasts b ORDER BY b.id DESC LIMIT ?", (limit,)) as cur:
            return await cur.fetchall()

    async def bc_btn_stats(self, bid: int) -> list:
        async with self.conn.execute("SELECT btn, COUNT(*) AS users, SUM(n) AS clicks FROM broadcast_clicks WHERE bid = ? "
                                     "GROUP BY btn", (bid,)) as cur:
            return await cur.fetchall()

    async def bc_clickers(self, bid: int, limit: int = 1000) -> list:
        async with self.conn.execute(
            "SELECT c.*, u.full_name, u.username FROM broadcast_clicks c LEFT JOIN users u ON u.user_id = c.user_id "
            "WHERE c.bid = ? ORDER BY c.clicked_at DESC LIMIT ?", (bid, limit)) as cur:
            return await cur.fetchall()

    async def bc_by_status(self, bid: int, status: str, limit: int = 300) -> list:
        async with self.conn.execute(
            "SELECT s.user_id, u.full_name, u.username FROM broadcast_sends s LEFT JOIN users u ON u.user_id = s.user_id "
            "WHERE s.bid = ? AND s.status = ? LIMIT ?", (bid, status, limit)) as cur:
            return await cur.fetchall()

    async def chan_join(self, user_id: int, chat_id: int) -> None:
        await self.conn.execute("INSERT INTO chan_joins (user_id, chat_id, joined_at) VALUES (?, ?, ?)",
                                (user_id, chat_id, now_iso()))
        await self.conn.commit()

    _JOINED = ("SELECT user_id, chat_id, joined_at AS at FROM chan_joins UNION ALL "
               "SELECT user_id, chat_id, joined_at FROM channel_joins UNION ALL "
               "SELECT user_id, chat_id, created_at FROM join_requests")

    async def bc_joined(self, bid: int, chat_id: int, since: str) -> tuple[set[int], int]:
        """E'londan keyin kanalga qo'shilganlar: (tugmani bosib qo'shilganlar, e'lon yetgan jami qo'shilganlar)."""
        async with self.conn.execute(
            f"SELECT DISTINCT j.user_id FROM ({self._JOINED}) j JOIN broadcast_sends s ON s.user_id = j.user_id AND s.bid = ? "
            "WHERE j.chat_id = ? AND j.at >= ?", (bid, chat_id, since)) as cur:
            all_ids = {r[0] async for r in cur}
        return all_ids, len(all_ids)

    async def bc_left_after(self, bid: int) -> int:
        """E'lon yetib borganlardan keyin botni bloklaganlar."""
        async with self.conn.execute(
            "SELECT COUNT(*) FROM broadcast_sends s JOIN users u ON u.user_id = s.user_id "
            "WHERE s.bid = ? AND s.status = 'sent' AND u.is_blocked = 1", (bid,)) as cur:
            row = await cur.fetchone()
        return int(row[0] or 0)

    async def get_alert(self, alert_id: int) -> str | None:
        async with self.conn.execute("SELECT text FROM alerts WHERE id = ?", (alert_id,)) as cur:
            row = await cur.fetchone()
        return row["text"] if row else None
