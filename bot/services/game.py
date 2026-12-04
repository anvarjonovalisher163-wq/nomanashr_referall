"""Aql chempionati: jumboqlar jadvali, javob tekshirish, ballar, ishoralar va reyting."""
from __future__ import annotations

import asyncio
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from bot.db import Database, now_iso

SLOTS = ("quick", "main", "super")
SLOT_TITLES = {"quick": "Tezkor jumboq", "main": "Asosiy jumboq", "super": "Super jumboq"}
# Slot bo'yicha standart qiymatlar: ball, ochilish, yopilish, yopilish ertasi kunimi
SLOT_DEFAULTS = {
    "quick": (5, "13:00", "15:30", False),
    "main": (10, "20:00", "10:00", True),
    "super": (20, "20:00", "23:59", False),
}

_answer_lock = asyncio.Lock()


# ------------------------------------------------------------------ yordamchi
_APOSTROPHES = "ʻʼ‘’`´ʹ′"


def normalize(text: str) -> str:
    """Javobni solishtirish uchun: kichik harf, apostroflar bir xil, tinish belgilarsiz."""
    text = unicodedata.normalize("NFKC", text or "").lower()
    for ch in _APOSTROPHES:
        text = text.replace(ch, "'")
    text = re.sub(r"[^\w' ]+", " ", text)
    text = text.replace("'", "")
    return re.sub(r"\s+", " ", text).strip()


def _hm(value: str) -> time:
    hours, minutes = value.strip().split(":")
    return time(int(hours), int(minutes))


@dataclass
class Puzzle:
    id: int
    code: str
    day: int
    slot: str
    title: str
    body: str
    image: str
    answers: list[str]
    hint: str
    points: int
    opens: str
    closes: str
    closes_next_day: bool

    @classmethod
    def from_row(cls, row) -> "Puzzle":
        return cls(
            id=row["id"], code=row["code"], day=row["day"], slot=row["slot"], title=row["title"],
            body=row["body"], image=row["image"] or "", answers=json.loads(row["answers"] or "[]"),
            hint=row["hint"] or "", points=row["points"], opens=row["opens"], closes=row["closes"],
            closes_next_day=bool(row["closes_next_day"]),
        )


class Game:
    """Turnir holati. Barcha vaqtlar `tz` vaqt zonasida hisoblanadi."""

    def __init__(self, db: Database, tz: ZoneInfo) -> None:
        self.db = db
        self.tz = tz

    # -------------------------------------------------------------- sozlamalar
    @property
    def top(self) -> int:
        return max(self.db.get_int("game_top"), 1)

    @property
    def days(self) -> int:
        return max(self.db.get_int("game_days"), 1)

    def start_date(self) -> date | None:
        raw = self.db.get("game_start")
        try:
            return date.fromisoformat(raw) if raw else None
        except ValueError:
            return None

    def now(self) -> datetime:
        return datetime.now(self.tz)

    def end_at(self) -> datetime | None:
        """Turnir yopiladigan vaqt: oxirgi kun yarim tuni."""
        start = self.start_date()
        if not start:
            return None
        return datetime.combine(start + timedelta(days=self.days), time(0, 0), self.tz)

    def day_number(self, now: datetime | None = None) -> int:
        """Bugun turnirning nechanchi kuni (0 — boshlanmagan, days+1 — tugagan)."""
        start = self.start_date()
        if not start:
            return 0
        delta = ((now or self.now()).date() - start).days + 1
        return max(0, min(delta, self.days + 1))

    def status(self, now: datetime | None = None) -> str:
        """not_set | before | running | finished"""
        start = self.start_date()
        if not start:
            return "not_set"
        now = now or self.now()
        if now < datetime.combine(start, time(0, 0), self.tz):
            return "before"
        if now >= self.end_at():
            return "finished"
        return "running"

    def blogger_ids(self) -> list[int]:
        return [int(x) for x in re.split(r"[,\s]+", self.db.get("blogger_ids")) if x.lstrip("-").isdigit()]

    # ---------------------------------------------------------------- jumboqlar
    def opens_at(self, p: Puzzle) -> datetime | None:
        start = self.start_date()
        if not start:
            return None
        return datetime.combine(start + timedelta(days=p.day - 1), _hm(p.opens), self.tz)

    def closes_at(self, p: Puzzle) -> datetime | None:
        start = self.start_date()
        if not start:
            return None
        day = start + timedelta(days=p.day - 1 + (1 if p.closes_next_day else 0))
        closes = datetime.combine(day, _hm(p.closes), self.tz)
        if not p.closes_next_day and p.closes == "23:59":
            closes += timedelta(seconds=59)
        return min(closes, self.end_at())

    def puzzle_state(self, p: Puzzle, now: datetime | None = None) -> str:
        """upcoming | open | closed"""
        now = now or self.now()
        opens, closes = self.opens_at(p), self.closes_at(p)
        if opens is None or now < opens:
            return "upcoming"
        if now >= closes:
            return "closed"
        return "open"

    async def puzzles(self) -> list[Puzzle]:
        order = "CASE slot WHEN 'quick' THEN 0 WHEN 'main' THEN 1 ELSE 2 END"
        async with self.db.conn.execute(f"SELECT * FROM puzzles ORDER BY day, {order}, opens, id") as cur:
            return [Puzzle.from_row(row) async for row in cur]

    async def puzzle(self, puzzle_id: int) -> Puzzle | None:
        async with self.db.conn.execute("SELECT * FROM puzzles WHERE id = ?", (puzzle_id,)) as cur:
            row = await cur.fetchone()
        return Puzzle.from_row(row) if row else None

    async def import_puzzles(self, data: dict) -> tuple[int, int]:
        """JSON dan jumboqlarni qo'shadi yoki yangilaydi (code bo'yicha). (qo'shildi, yangilandi)."""
        items = data.get("puzzles") if isinstance(data, dict) else data
        if not isinstance(items, list) or not items:
            raise ValueError("«puzzles» ro'yxati topilmadi yoki bo'sh.")
        prepared = []
        for i, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"{i}-element obyekt emas.")
            slot = str(item.get("slot", "")).strip().lower()
            if slot not in SLOTS:
                raise ValueError(f"{i}-jumboq: slot quick, main yoki super bo'lishi kerak.")
            try:
                day = int(item["day"])
            except (KeyError, TypeError, ValueError):
                raise ValueError(f"{i}-jumboq: «day» (kun raqami) kerak.") from None
            if not 1 <= day <= 31:
                raise ValueError(f"{i}-jumboq: kun 1–31 oralig'ida bo'lsin.")
            answers = item.get("answers")
            if isinstance(answers, str):
                answers = [answers]
            answers = [str(a) for a in (answers or []) if normalize(str(a))]
            title, body = str(item.get("title", "")).strip(), str(item.get("text", item.get("body", ""))).strip()
            if not title or not body or not answers:
                raise ValueError(f"{i}-jumboq: title, text va answers to'ldirilishi shart.")
            points, opens, closes, _ = SLOT_DEFAULTS[slot]
            opens = str(item.get("opens", opens)).strip()
            closes = str(item.get("closes", closes)).strip()
            for value in (opens, closes):
                try:
                    _hm(value)
                except ValueError:
                    raise ValueError(f"{i}-jumboq: vaqt «HH:MM» ko'rinishida bo'lsin ({value}).") from None
            # Yopilish vaqti ochilishdan oldin bo'lsa — ertasi kuni yopiladi (masalan 20:00 → 10:00)
            next_day = bool(item.get("closes_next_day", _hm(closes) <= _hm(opens)))
            code = str(item.get("code") or f"{day}-{slot}").strip()
            prepared.append((
                code, day, slot, title, body, str(item.get("image", "")).strip(),
                json.dumps(answers, ensure_ascii=False), str(item.get("hint", "")).strip(),
                int(item.get("points", points)), opens, closes, int(next_day),
            ))
        added = updated = 0
        for row in prepared:
            async with self.db.conn.execute("SELECT 1 FROM puzzles WHERE code = ?", (row[0],)) as cur:
                exists = await cur.fetchone() is not None
            await self.db.conn.execute(
                "INSERT INTO puzzles (code, day, slot, title, body, image, answers, hint, points, opens, closes, "
                "closes_next_day) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(code) DO UPDATE SET "
                "day = excluded.day, slot = excluded.slot, title = excluded.title, body = excluded.body, "
                "image = excluded.image, answers = excluded.answers, hint = excluded.hint, "
                "points = excluded.points, opens = excluded.opens, closes = excluded.closes, "
                "closes_next_day = excluded.closes_next_day",
                row,
            )
            updated += exists
            added += not exists
        await self.db.conn.commit()
        if isinstance(data, dict) and data.get("start"):
            date.fromisoformat(str(data["start"]))
            await self.db.set("game_start", str(data["start"]))
        return added, updated

    async def delete_puzzle(self, code: str) -> bool:
        cur = await self.db.conn.execute(
            "DELETE FROM puzzles WHERE code = ? AND id NOT IN (SELECT puzzle_id FROM answers)", (code,)
        )
        await self.db.conn.commit()
        return cur.rowcount > 0

    async def puzzle_stats(self) -> list[tuple[Puzzle, int, int]]:
        async with self.db.conn.execute(
            "SELECT puzzle_id, COUNT(*), SUM(correct) FROM answers GROUP BY puzzle_id"
        ) as cur:
            counts = {row[0]: (row[1], row[2] or 0) async for row in cur}
        return [(p, *counts.get(p.id, (0, 0))) for p in await self.puzzles()]

    async def answer_counts(self, puzzle_id: int) -> tuple[int, int]:
        async with self.db.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(correct), 0) FROM answers WHERE puzzle_id = ?", (puzzle_id,)
        ) as cur:
            row = await cur.fetchone()
        return int(row[0]), int(row[1])

    # ---------------------------------------------------------------- o'yinchi
    async def player(self, user_id: int):
        async with self.db.conn.execute(
            "SELECT user_id, full_name, username, phone, game_name, address, sub_ok FROM users WHERE user_id = ?",
            (user_id,),
        ) as cur:
            return await cur.fetchone()

    async def set_name(self, user_id: int, name: str) -> None:
        await self.db.conn.execute("UPDATE users SET game_name = ? WHERE user_id = ?", (name, user_id))
        await self.db.conn.commit()

    async def set_phone(self, user_id: int, phone: str) -> None:
        await self.db.conn.execute(
            "UPDATE users SET phone = ?, game_joined_at = COALESCE(game_joined_at, ?) WHERE user_id = ?",
            (phone, now_iso(), user_id),
        )
        await self.db.conn.commit()

    async def set_address(self, user_id: int, address: str) -> None:
        await self.db.conn.execute("UPDATE users SET address = ? WHERE user_id = ?", (address, user_id))
        await self.db.conn.commit()

    async def players_count(self) -> int:
        async with self.db.conn.execute("SELECT COUNT(*) FROM users WHERE phone IS NOT NULL") as cur:
            return int((await cur.fetchone())[0])

    async def my_answers(self, user_id: int) -> dict[int, dict]:
        async with self.db.conn.execute("SELECT * FROM answers WHERE user_id = ?", (user_id,)) as cur:
            return {row["puzzle_id"]: dict(row) async for row in cur}

    # ---------------------------------------------------------------- ishoralar
    async def hints(self, user_id: int) -> tuple[int, int]:
        """(taklif orqali olingan ishoralar, ishlatilgan ishoralar)."""
        async with self.db.conn.execute(
            "SELECT COUNT(*) FROM referrals WHERE referrer_id = ? AND confirmed = 1", (user_id,)
        ) as cur:
            earned = int((await cur.fetchone())[0])
        async with self.db.conn.execute("SELECT COUNT(*) FROM hint_opens WHERE user_id = ?", (user_id,)) as cur:
            used = int((await cur.fetchone())[0])
        return earned, used

    async def hint_opened(self, user_id: int, puzzle_id: int) -> bool:
        async with self.db.conn.execute(
            "SELECT 1 FROM hint_opens WHERE user_id = ? AND puzzle_id = ?", (user_id, puzzle_id)
        ) as cur:
            return await cur.fetchone() is not None

    async def open_hint(self, user_id: int, p: Puzzle) -> str:
        """Ishorani ochadi. Xato bo'lsa ValueError (sababi bilan)."""
        async with _answer_lock:
            if await self.hint_opened(user_id, p.id):
                return p.hint
            if not p.hint:
                raise ValueError("no_hint")
            if self.puzzle_state(p) != "open":
                raise ValueError("closed")
            if p.id in await self.my_answers(user_id):
                raise ValueError("answered")
            earned, used = await self.hints(user_id)
            if earned - used <= 0:
                raise ValueError("no_hints_left")
            await self.db.conn.execute(
                "INSERT INTO hint_opens (user_id, puzzle_id, opened_at) VALUES (?, ?, ?)",
                (user_id, p.id, now_iso()),
            )
            await self.db.conn.commit()
            return p.hint

    async def friends(self, user_id: int) -> list:
        async with self.db.conn.execute(
            "SELECT r.referred_id, r.confirmed, COALESCE(u.game_name, u.full_name) AS name "
            "FROM referrals r LEFT JOIN users u ON u.user_id = r.referred_id "
            "WHERE r.referrer_id = ? ORDER BY r.confirmed DESC, r.created_at DESC",
            (user_id,),
        ) as cur:
            return await cur.fetchall()

    # ------------------------------------------------------------------ javob
    async def submit(self, user_id: int, p: Puzzle, raw_answer: str) -> dict:
        """Javobni qabul qiladi. Xato bo'lsa ValueError (sababi bilan)."""
        answer = raw_answer.strip()[:200]
        if not normalize(answer):
            raise ValueError("empty")
        async with _answer_lock:
            now = self.now()
            if self.puzzle_state(p, now) != "open":
                raise ValueError("closed")
            if p.id in await self.my_answers(user_id):
                raise ValueError("already")
            rank_before = await self.rank(user_id)
            correct = normalize(answer) in {normalize(a) for a in p.answers}
            hint_used = await self.hint_opened(user_id, p.id)
            correct_no = bonus = points = 0
            if correct:
                _, correct_count = await self.answer_counts(p.id)
                correct_no = correct_count + 1
                bonus = self.db.get_int("game_bonus") if correct_no <= self.top else 0
                penalty = self.db.get_int("game_hint_penalty") if hint_used else 0
                points = max(p.points + bonus - penalty, 0)
            elapsed = max((now - self.opens_at(p)).total_seconds(), 0)
            await self.db.conn.execute(
                "INSERT INTO answers (user_id, puzzle_id, answer, correct, hint_used, bonus, points, correct_no, "
                "elapsed, answered_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, p.id, answer, int(correct), int(hint_used), bonus, points,
                 correct_no or None, elapsed, now_iso()),
            )
            await self.db.conn.commit()
        rank_after = await self.rank(user_id)
        return {
            "correct": correct, "points": points, "base": p.points if correct else 0, "bonus": bonus,
            "hint_used": hint_used, "penalty": self.db.get_int("game_hint_penalty") if (correct and hint_used) else 0,
            "correct_no": correct_no, "rank_before": rank_before, "rank_after": rank_after,
        }

    # ----------------------------------------------------------------- reyting
    async def standings(self, day: int | None = None, only: list[int] | None = None) -> list[dict]:
        """Ballar bo'yicha tartiblangan ro'yxat. Teng ballda — javoblarga ketgan umumiy vaqti kamrog'i."""
        where, args = "u.phone IS NOT NULL", []
        if day:
            where += " AND p.day = ?"
            args.append(day)
        if only is not None:
            if not only:
                return []
            where += f" AND u.user_id IN ({','.join('?' * len(only))})"
            args.extend(only)
        async with self.db.conn.execute(
            "SELECT u.user_id, COALESCE(u.game_name, u.full_name) AS name, SUM(a.points) AS points, "
            "SUM(CASE WHEN a.correct = 1 THEN a.elapsed ELSE 0 END) AS spent, SUM(a.correct) AS solved "
            "FROM answers a JOIN users u ON u.user_id = a.user_id JOIN puzzles p ON p.id = a.puzzle_id "
            f"WHERE {where} GROUP BY u.user_id ORDER BY points DESC, spent ASC, MIN(a.answered_at) ASC",
            args,
        ) as cur:
            rows = [dict(row) async for row in cur]
        for i, row in enumerate(rows, start=1):
            row["place"] = i
        return rows

    async def rank(self, user_id: int) -> int:
        """O'yinchining umumiy o'rni (hali ball yo'q bo'lsa — oxiridan keyingi)."""
        rows = await self.standings()
        for row in rows:
            if row["user_id"] == user_id:
                return row["place"]
        return len(rows) + 1

    async def day_points(self, user_id: int) -> dict[int, tuple[int, int]]:
        """kun -> (asosiy ball, bonus) — Bugun ekranidagi ustunlar uchun."""
        async with self.db.conn.execute(
            "SELECT p.day, SUM(a.points - a.bonus), SUM(a.bonus) FROM answers a "
            "JOIN puzzles p ON p.id = a.puzzle_id WHERE a.user_id = ? GROUP BY p.day",
            (user_id,),
        ) as cur:
            return {row[0]: (max(row[1] or 0, 0), row[2] or 0) async for row in cur}
