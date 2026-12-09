"""Admin panelidan yuklanadigan fon va archalar: rasmni qayta ishlash va katalogga qo'shish.

Fon — istalgan rasm (1080×1240 ga kesiladi). Archa — shaffof fonli PNG/WebP: chetlari kesiladi,
sahnaga joylanadi, tagiga yumshoq soya qo'shiladi, shar joylari (slots) shoxlar ichidan hisoblanadi.
Fayllar data/themes/ da, ro'yxat settings["custom_themes"] da saqlanadi.
"""
from __future__ import annotations

import io
import json
import re
import secrets
from pathlib import Path
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from archa import logic
from archa.config import Price

if TYPE_CHECKING:
    from archa.service import Service

W, H = 1080, 1240
SW, SH = 216, 248          # kichik nusxa (tanlash oynasi)
MW, MH = 270, 310          # niqob o'lchami (frontend treeMask bilan bir xil)
FILE_RE = re.compile(r"^(bg|tree)-u[0-9a-f]{8}(-s)?\.webp$")
MAX_CUSTOM = 12            # har bir turdan


class ThemeError(ValueError):
    pass


def _open(data: bytes) -> Image.Image:
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception as exc:  # noqa: BLE001
        raise ThemeError("Rasm o'qilmadi — PNG, JPG yoki WebP yuklang.") from exc
    if im.width < 400 or im.height < 400:
        raise ThemeError("Rasm juda kichik — kamida 800×900 piksel bo'lsin.")
    return ImageOps.exif_transpose(im)


def _webp(im: Image.Image, quality: int) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=quality, method=6)
    return buf.getvalue()


def process_bg(data: bytes) -> tuple[bytes, bytes, str]:
    """-> (katta webp, kichik webp, sarlavha rangi #rrggbb)."""
    im = ImageOps.fit(_open(data).convert("RGB"), (W, H), Image.LANCZOS)
    top = im.crop((0, 0, W, int(H * 0.03))).resize((1, 1), Image.BOX).getpixel((0, 0))
    return _webp(im, 80), _webp(im.resize((SW, SH), Image.LANCZOS), 78), "#%02x%02x%02x" % top


def process_tree(data: bytes, want: int = 0) -> tuple[bytes, bytes, dict]:
    """-> (katta webp, kichik webp, {"tip", "slots"})."""
    src = _open(data)
    if src.mode not in ("RGBA", "LA", "PA") and not (src.mode == "P" and "transparency" in src.info):
        raise ThemeError("Archa rasmi shaffof fonli bo'lsin (PNG yoki WebP, orqa foni yo'q).")
    src = src.convert("RGBA")
    alpha = src.getchannel("A").point(lambda v: 0 if v < 12 else v)   # mayda shovqin
    src.putalpha(alpha)
    box = alpha.point(lambda v: 255 if v > 128 else 0).getbbox()
    if not box:
        raise ThemeError("Rasmda archa topilmadi — fon to'liq shaffof.")
    tree = src.crop(box)
    if tree.getchannel("A").point(lambda v: 255 if v > 128 else 0).histogram()[255] > tree.width * tree.height * 0.97:
        raise ThemeError("Archa rasmi shaffof fonli bo'lsin — bu rasmda orqa fon bor.")
    scale = min(W * 0.86 / tree.width, H * 0.93 / tree.height)
    tree = tree.resize((max(1, round(tree.width * scale)), max(1, round(tree.height * scale))), Image.LANCZOS)
    bottom = int(H * 0.975)
    x0, y0 = (W - tree.width) // 2, bottom - tree.height
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.alpha_composite(tree, (x0, y0))

    # yerga tushgan yumshoq soya — archa fonga «qo'yilgandek» ko'rinsin
    solid = canvas.getchannel("A").point(lambda v: 255 if v > 128 else 0)
    base = solid.crop((0, bottom - 40, W, bottom)).getbbox()
    bx0, bx1 = (base[0], base[2]) if base else (x0, x0 + tree.width)
    cx, bw = (bx0 + bx1) / 2, bx1 - bx0
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).ellipse([cx - bw * 0.9, bottom - 26, cx + bw * 0.9, bottom + 22], fill=150)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(sh.filter(ImageFilter.GaussianBlur(18)))
    shadow.alpha_composite(canvas)
    return _webp(shadow, 86), _webp(shadow.resize((SW, SH), Image.LANCZOS), 80), tree_meta(solid, want)


def tree_meta(solid: Image.Image, want: int = 0) -> dict:
    """Shar joylari: shoxlar ichida, chetdan uzoqda; to'ldirish tartibi — eng uzoq nuqta.
    want — kamida shuncha joy kerak (katta sig'imli archa): oraliq zichlashadi, sharlar kichrayadi."""
    m = solid.resize((MW, MH))
    full = [[m.getpixel((x, y)) > 0 for x in range(MW)] for y in range(MH)]
    er_img = m.filter(ImageFilter.MinFilter(9))
    er = [[er_img.getpixel((x, y)) > 0 for x in range(MW)] for y in range(MH)]
    rows_on = [y for y in range(MH) if any(full[y])]
    top, bot = rows_on[0], rows_on[-1]
    widths = [sum(r) for r in full]
    widest = max(range(max(1, bot - 5)), key=lambda y: widths[y])
    ystart = top + int((bot - top) * 0.17)
    yend = max(ystart + 20, min(widest - 4, bot - int((bot - top) * 0.12)))
    for gap in (24, 22, 20, 18, 16.5, 15, 13.5, 12):
        cands = _cands(er, ystart, yend, gap)
        if len(cands) >= want:
            break
    if len(cands) < 8:
        raise ThemeError("Archa shakli juda ingichka — sharlar uchun joy yetmaydi. Boshqa rasm tanlang.")
    return {"tip": round(top / MH, 4), "slots": spread(cands)}


def spread(cands: list[dict], order: list[dict] | None = None) -> list[dict]:
    """To'ldirish tartibi: har keyingi joy — oldingilardan eng uzoq nuqta (har qanday sonda tekis)."""
    rest = list(cands)
    if not order:
        cx = sum(c["x"] for c in rest) / len(rest)
        cy = sum(c["y"] for c in rest) / len(rest)
        first = min(rest, key=lambda c: (c["x"] - cx) ** 2 + (c["y"] - cy) ** 2)
        order = [first]
        rest.remove(first)
    order = list(order)
    while rest:
        best = max(rest, key=lambda c: min((c["x"] - o["x"]) ** 2 + ((c["y"] - o["y"]) * 1.15) ** 2 for o in order))
        order.append(best)
        rest.remove(best)
    return order


def _cands(er: list[list[bool]], ystart: int, yend: int, gap: float) -> list[dict]:
    rows = max(6, min(int(11 * 24 / gap), round((yend - ystart) / (17 * gap / 24))))
    shrink = gap / 24
    cands = []
    for k in range(rows):
        y = int(ystart + (yend - ystart) * k / (rows - 1))
        xs = [x for x in range(MW) if er[y][x]]
        if len(xs) < 4:
            continue
        x0, x1 = xs[0], xs[-1]
        span = x1 - x0
        n = max(1, int(span / gap))
        for j in range(n):
            t = (j + 0.5 + (0.25 if k % 2 else 0)) / n
            x = x0 + span * min(t, 0.98)
            if er[y][int(x)]:
                r = (0.022 + 0.009 * k / (rows - 1)) * max(0.72, shrink)
                cands.append({"x": round(x / MW, 4), "y": round(y / MH, 4), "r": round(r, 4), "row": k})
    return cands


class CustomThemes:
    def __init__(self, svc: Service) -> None:
        self.svc = svc
        self.items: dict[str, list[dict]] = {"bg": [], "tree": []}

    def dir(self) -> Path:
        d = Path(self.svc.config.db_path).resolve().parent / "themes"
        d.mkdir(parents=True, exist_ok=True)
        return d

    async def load(self) -> None:
        raw = await self.svc.db.get_setting("custom_themes", "")
        data = json.loads(raw) if raw else {}
        self.items = {p: [x for x in data.get(p, []) if isinstance(x, dict) and x.get("id")] for p in ("bg", "tree")}
        self._apply()

    def _apply(self) -> None:
        logic.set_custom_themes({p: [(x["id"], x["title"], bool(x["premium"])) for x in v] for p, v in self.items.items()})
        for part, items in self.items.items():
            for x in items:
                if x["premium"]:
                    key = f"{part}:{x['id']}"
                    if key not in self.svc.prices:
                        self.svc.prices[key] = Price(0, int(x.get("uzs") or 12000))

    async def _save(self) -> None:
        await self.svc.db.set_setting("custom_themes", json.dumps(self.items, ensure_ascii=False))
        self._apply()

    def catalog_extra(self, part: str, tid: str) -> dict:
        """Frontend uchun: fayl manzili va archa niqobi / sarlavha rangi."""
        for x in self.items.get(part, []):
            if x["id"] == tid:
                out = {"src": "/themes/"}
                if part == "tree":
                    out["meta"] = x["meta"]
                else:
                    out["top"] = x.get("top")
                return out
        return {}

    async def add(self, part: str, title: str, premium: bool, uzs: int, data: bytes) -> dict:
        if part not in ("bg", "tree"):
            raise ThemeError("Turini tanlang: fon yoki archa.")
        title = " ".join(title.split())[:40]
        if len(title) < 2:
            raise ThemeError("Nomini yozing.")
        if len(self.items[part]) >= MAX_CUSTOM:
            raise ThemeError(f"Ko'pi bilan {MAX_CUSTOM} ta qo'shsa bo'ladi — avval eskisini o'chiring.")
        if premium and not 1000 <= uzs <= 10_000_000:
            raise ThemeError("Narxni so'mda yozing (1 000 dan yuqori).")
        import asyncio
        tid = "u" + secrets.token_hex(4)
        if part == "bg":
            big, small, top = await asyncio.to_thread(process_bg, data)
            item = {"id": tid, "title": title, "premium": premium, "uzs": uzs, "top": top}
        else:
            big, small, meta = await asyncio.to_thread(process_tree, data)
            item = {"id": tid, "title": title, "premium": premium, "uzs": uzs, "meta": meta}
        (self.dir() / f"{part}-{tid}.webp").write_bytes(big)
        (self.dir() / f"{part}-{tid}-s.webp").write_bytes(small)
        self.items[part].append(item)
        if premium:
            self.svc.prices[f"{part}:{tid}"] = Price(0, uzs)
        await self._save()
        return item

    async def remove(self, part: str, tid: str) -> bool:
        before = len(self.items.get(part, []))
        self.items[part] = [x for x in self.items.get(part, []) if x["id"] != tid]
        if len(self.items[part]) == before:
            return False
        await self._save()   # fayllar qoladi: kimdir sotib olgan bo'lsa, eski havolalar buzilmasin
        return True
