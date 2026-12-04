"""Admin panel: 🧩 Jumboqlar — Aql chempionati (Mini App) boshqaruvi."""
from __future__ import annotations

import csv
import html
import io
import json
from datetime import date, datetime
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message

from bot.config import Config
from bot.db import Database
from bot.handlers.admin.common import AdminStates, IsAdmin, show
from bot.keyboards import cancel_kb, ikb
from bot.services.game import SLOT_TITLES, Game

router = Router(name="admin_puzzles")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

SAMPLE = Path(__file__).resolve().parents[3] / "docs" / "jumboqlar_namuna.json"
STATUS = {
    "not_set": "⚪️ Boshlanish sanasi belgilanmagan",
    "before": "🕒 Hali boshlanmagan",
    "running": "🟢 Davom etmoqda",
    "finished": "🏁 Yakunlangan",
}


def _kb():
    return ikb([
        [("📤 Jumboqlarni yuklash (JSON)", "gm:import"), ("📄 Namuna fayl", "gm:sample")],
        [("📅 Boshlanish sanasi", "gm:start"), ("🎥 Bloggerlar", "gm:bloggers")],
        [("📋 Jumboqlar ro'yxati", "gm:list"), ("🗑 Jumboqni o'chirish", "gm:delete")],
        [("🏆 Top ro'yxat (CSV)", "gm:top")],
        [("⬅️ Orqaga", "adm:main")],
    ])


async def _text(db: Database, config: Config) -> str:
    game = Game(db, config.tz)
    puzzles = await game.puzzles()
    start = game.start_date()
    end = game.end_at()
    lines = [
        "🧩 <b>Aql chempionati</b>\n",
        f"Holat: <b>{STATUS[game.status()]}</b>",
        f"📅 Boshlanish: <b>{start.strftime('%d.%m.%Y') if start else '—'}</b>"
        + (f" · yakun: <b>{end.strftime('%d.%m.%Y %H:%M')}</b>" if end else ""),
        f"📆 Kunlar: <b>{game.days}</b> · bugun: <b>{game.day_number() or '—'}</b>",
        f"🧩 Jumboqlar: <b>{len(puzzles)}</b>",
        f"📱 Ro'yxatdan o'tganlar (raqam bilan): <b>{await game.players_count()}</b>",
        f"🎥 Bloggerlar: <b>{len(game.blogger_ids())}</b>",
        f"🌐 Mini App: <b>{'ulangan' if config.webapp_url else 'WEBAPP_URL berilmagan'}</b>",
    ]
    return "\n".join(lines)


@router.callback_query(F.data == "gm:main")
async def main(call: CallbackQuery, state: FSMContext, db: Database, config: Config) -> None:
    await state.clear()
    await show(call, await _text(db, config), _kb())


async def _done(message: Message, state: FSMContext, db: Database, config: Config, note: str) -> None:
    await state.clear()
    await message.answer(f"{note}\n\n" + await _text(db, config), reply_markup=_kb())


# --------------------------------------------------------------------- import
@router.callback_query(F.data == "gm:sample")
async def sample(call: CallbackQuery) -> None:
    await call.answer()
    await call.message.answer_document(
        FSInputFile(SAMPLE, filename="jumboqlar_namuna.json"),
        caption="📄 Namuna: shu tuzilishda jumboqlarni yozib, «Jumboqlarni yuklash» orqali yuboring.\n\n"
        "slot: quick (13:00, 5 ball), main (20:00, 10 ball), super (20 ball).\n"
        "Bir xil «code» bilan qayta yuklansa — jumboq yangilanadi.",
    )


@router.callback_query(F.data == "gm:import")
async def ask_import(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.game_import)
    await show(call, "📤 Jumboqlar JSON faylini yuboring (namunadagi tuzilishda).", cancel_kb())


@router.message(AdminStates.game_import, F.document)
async def do_import(message: Message, state: FSMContext, bot: Bot, db: Database, config: Config) -> None:
    if (message.document.file_size or 0) > 2_000_000:
        await message.answer("⚠️ Fayl juda katta (2 MB gacha).", reply_markup=cancel_kb())
        return
    buffer = io.BytesIO()
    await bot.download(message.document, destination=buffer)
    try:
        data = json.loads(buffer.getvalue().decode("utf-8-sig"))
        added, updated = await Game(db, config.tz).import_puzzles(data)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        await message.answer(f"⚠️ JSON o'qilmadi: {html.escape(str(exc))}", reply_markup=cancel_kb())
        return
    except ValueError as exc:
        await message.answer(f"⚠️ {html.escape(str(exc))}", reply_markup=cancel_kb())
        return
    await _done(message, state, db, config, f"✅ Yuklandi: {added} ta yangi, {updated} ta yangilandi.")


@router.message(AdminStates.game_import)
async def import_not_file(message: Message) -> None:
    await message.answer("⚠️ JSON faylni hujjat sifatida yuboring.", reply_markup=cancel_kb())


# ---------------------------------------------------------------- sozlamalar
@router.callback_query(F.data == "gm:start")
async def ask_start(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.game_start)
    await show(
        call,
        "📅 Turnirning 1-kuni sanasini yuboring.\n\nFormat: <code>01.12.2026</code>\n"
        "Ixtiyoriy: kunlar sonini ham yozing — <code>01.12.2026 10</code>\n"
        "Turnir oxirgi kunning yarim tunida yopiladi.",
        cancel_kb(),
    )


@router.message(AdminStates.game_start, F.text)
async def set_start(message: Message, state: FSMContext, db: Database, config: Config) -> None:
    parts = message.text.split()
    try:
        day = datetime.strptime(parts[0], "%d.%m.%Y").date()
    except (ValueError, IndexError):
        try:
            day = date.fromisoformat(parts[0])
        except (ValueError, IndexError):
            await message.answer("⚠️ Sana noto'g'ri. Misol: <code>01.12.2026</code>", reply_markup=cancel_kb())
            return
    if len(parts) > 1:
        if not parts[1].isdigit() or not 1 <= int(parts[1]) <= 31:
            await message.answer("⚠️ Kunlar soni 1–31 bo'lsin.", reply_markup=cancel_kb())
            return
        await db.set("game_days", parts[1])
    await db.set("game_start", day.isoformat())
    await _done(message, state, db, config, "✅ Sana saqlandi.")


@router.callback_query(F.data == "gm:bloggers")
async def ask_bloggers(call: CallbackQuery, state: FSMContext, db: Database) -> None:
    await state.set_state(AdminStates.game_bloggers)
    current = db.get("blogger_ids") or "—"
    await show(
        call,
        "🎥 «Bloggerlar» reytingi uchun bloggerlarning Telegram ID raqamlarini yuboring "
        "(vergul yoki bo'sh joy bilan). Tozalash uchun <code>0</code> yuboring.\n\n"
        f"Hozir: <code>{html.escape(current)}</code>",
        cancel_kb(),
    )


@router.message(AdminStates.game_bloggers, F.text)
async def set_bloggers(message: Message, state: FSMContext, db: Database, config: Config) -> None:
    raw = message.text.replace(",", " ").split()
    if raw == ["0"]:
        await db.set("blogger_ids", "")
        await _done(message, state, db, config, "✅ Bloggerlar ro'yxati tozalandi.")
        return
    if not raw or not all(x.isdigit() for x in raw):
        await message.answer("⚠️ Faqat ID raqamlarini yuboring.", reply_markup=cancel_kb())
        return
    await db.set("blogger_ids", ",".join(dict.fromkeys(raw)))
    await _done(message, state, db, config, "✅ Bloggerlar saqlandi.")


# --------------------------------------------------------------------- ro'yxat
@router.callback_query(F.data == "gm:list")
async def list_puzzles(call: CallbackQuery, db: Database, config: Config) -> None:
    game = Game(db, config.tz)
    stats = await game.puzzle_stats()
    if not stats:
        await show(call, "📋 Hali jumboq yuklanmagan.", ikb([[("⬅️ Orqaga", "gm:main")]]))
        return
    states = {"upcoming": "🕒", "open": "🟢", "closed": "✅"}
    lines = ["📋 <b>Jumboqlar</b> (javob berdi / topdi)\n"]
    for no, (p, total, correct) in enumerate(stats, start=1):
        lines.append(
            f"{states[game.puzzle_state(p)]} <b>№{no}</b> · {p.day}-kun · {SLOT_TITLES[p.slot]} {p.opens} · "
            f"{p.points} ball — <code>{html.escape(p.code)}</code>\n"
            f"    {html.escape(p.title[:60])} — {total} / {correct}"
        )
    text = "\n".join(lines)
    if len(text) > 3900:
        text = text[:3900] + "\n…"
    await show(call, text, ikb([[("⬅️ Orqaga", "gm:main")]]))


@router.callback_query(F.data == "gm:delete")
async def ask_delete(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.game_delete)
    await show(call, "🗑 O'chiriladigan jumboqning <b>code</b> qiymatini yuboring (masalan <code>3-main</code>).\n"
               "Javob berilgan jumboqni o'chirib bo'lmaydi.", cancel_kb())


@router.message(AdminStates.game_delete, F.text)
async def do_delete(message: Message, state: FSMContext, db: Database, config: Config) -> None:
    ok = await Game(db, config.tz).delete_puzzle(message.text.strip())
    note = "✅ Jumboq o'chirildi." if ok else "⚠️ Topilmadi yoki unga javob berilgan."
    await _done(message, state, db, config, note)


# --------------------------------------------------------------------- top CSV
@router.callback_query(F.data == "gm:top")
async def export_top(call: CallbackQuery, db: Database, config: Config) -> None:
    game = Game(db, config.tz)
    rows = await game.standings()
    if not rows:
        await call.answer("Hali ball to'plagan o'yinchi yo'q.", show_alert=True)
        return
    await call.answer()
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["O'rin", "ID", "Ism", "Username", "Telefon", "Ball", "Topgan", "Vaqt (s)", "Manzil", "G'olib"])
    for row in rows:
        player = await game.player(row["user_id"])
        writer.writerow([
            row["place"], row["user_id"], row["name"], f"@{player['username']}" if player["username"] else "",
            player["phone"] or "", row["points"], row["solved"], round(row["spent"] or 0),
            player["address"] or "", "ha" if row["place"] <= game.top else "",
        ])
    data = buffer.getvalue().encode("utf-8-sig")
    name = f"aql_chempionati_{datetime.now(config.tz).strftime('%Y%m%d_%H%M')}.csv"
    await call.message.answer_document(
        BufferedInputFile(data, filename=name),
        caption=f"🏆 Jami {len(rows)} o'yinchi. Birinchi {game.top} tasi — g'oliblar.",
    )
