"""Ulashish rasmi: archa (fon + archa + osilgan sharlar) JPEG ko'rinishida.

Telegram'da «Do'stlarga yuborish» bosilganda havola o'rniga shu rasm va «✍️ Tilak yozish» tugmasi boradi
(Bot API savePreparedInlineMessage + WebApp.shareMessage). Tilak matni ko'rinmaydi — faqat sharlar.
"""
from __future__ import annotations

import hashlib
import io
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

STATIC = Path(__file__).parent / "static" / "img"
FONTS = Path(__file__).parent / "fonts"   # Fraunces, Manrope — SIL OFL 1.1
W, H = 1080, 1240
STAGE = 0.91                 # app.css: .t-stage { transform: scale(.91); transform-origin: 50% 98% }


@lru_cache(maxsize=1)
def _builtin_meta() -> dict:
    return json.loads((STATIC / "themes" / "themes.json").read_text())


@lru_cache(maxsize=64)
def _image(path: str) -> Image.Image:
    return Image.open(path).convert("RGBA")


def key(bg: str, tree: str, kinds: list[str]) -> str:
    # v3 — sharlar rasmi yangilandi (eski ulashish rasmlari qayta chiziladi)
    return hashlib.sha1(f"v3|{bg}|{tree}|{','.join(kinds)}".encode()).hexdigest()[:12]


def render(bg_path: Path, tree_path: Path, slots: list[dict], kinds: list[str]) -> bytes:
    """kinds — sharlar turi (id bo'yicha tartibda), frontend assignSlots bilan bir xil joylashadi."""
    canvas = _image(str(bg_path)).copy()
    stage = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    stage.alpha_composite(_image(str(tree_path)))
    free = list(range(len(slots)))
    draw = ImageDraw.Draw(stage)
    for kind in kinds:
        if not free:
            break
        k = 0
        if kind == "yulduz":   # oltin yulduz — eng tepaga
            k = min(range(len(free)), key=lambda i: slots[free[i]]["y"])
        slot = slots[free.pop(k)]
        ball_path = STATIC / f"ball-{kind}.png"
        if not ball_path.is_file():
            continue
        star = kind == "yulduz"
        w = max(26, slot["r"] * H * 2 * (1.3 if star else 1.0))
        hgt = w * (1 if star else 175 / 150)
        cap_y = slot["y"] * H - (hgt / 2 if star else hgt - w / 2)
        x = slot["x"] * W
        draw.line([(x, cap_y - w * 0.45), (x, cap_y + 4)], fill=(232, 210, 160, 230), width=2)
        ball = _image(str(ball_path)).resize((round(w), round(hgt)), Image.LANCZOS)
        shadow = Image.new("RGBA", ball.size, (0, 0, 0, 0))
        shadow.putalpha(ball.getchannel("A").point(lambda v: v * 0.45))
        stage.alpha_composite(shadow, (round(x - w / 2 + 3), round(cap_y + 6)))
        stage.alpha_composite(ball, (round(x - w / 2), round(cap_y)))
    small = stage.resize((round(W * STAGE), round(H * STAGE)), Image.LANCZOS)
    ox, oy = round(W * 0.5 * (1 - STAGE)), round(H * 0.98 * (1 - STAGE))
    canvas.alpha_composite(small, (ox, oy))
    buf = io.BytesIO()
    canvas.convert("RGB").save(buf, "JPEG", quality=84, optimize=True, progressive=True)
    return buf.getvalue()


# ------------------------------------------------------------------ story
SW, SH = 1080, 1920
GOLD, INK = (241, 211, 145), (246, 240, 226)


@lru_cache(maxsize=16)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def story_title(title: str) -> str:
    """«Malika» -> «Malikaning archasi» (nomda «archa» bo'lsa — o'zgarmaydi)."""
    t = " ".join(title.split())[:40] or "Mening"
    return t if "archa" in t.lower() else f"{t}ning archasi"


def render_story(tree_jpg: Path, title: str, count: int, bot: str, year: int) -> bytes:
    """Telegram story uchun 9:16 rasm: archa rasmi + ism, savol, tilaklar soni, bot nomi.
    Matnlar chetdan qirqilmaydigan va Telegram yozuvi tagida qolmaydigan joyda turadi."""
    src = Image.open(tree_jpg).convert("RGB")
    k = SH / src.height
    back = src.resize((round(src.width * k), SH), Image.LANCZOS)
    x0 = (back.width - SW) // 2
    back = back.crop((x0, 0, x0 + SW, SH)).filter(ImageFilter.GaussianBlur(38))
    back = Image.blend(back, Image.new("RGB", (SW, SH), (6, 14, 12)), 0.55).convert("RGBA")
    tree = src.convert("RGBA")
    mask = Image.new("L", tree.size, 255)
    md = ImageDraw.Draw(mask)
    for i in range(160):   # yuqori va pastki chetlar fonga singib ketadi
        md.line([(0, i), (SW, i)], fill=int(255 * i / 160))
        md.line([(0, tree.height - 1 - i), (SW, tree.height - 1 - i)], fill=int(255 * i / 160))
    tree.putalpha(mask)
    back.alpha_composite(tree, (0, 360))
    shade = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(520):
        sd.line([(0, y), (SW, y)], fill=(4, 10, 9, int(170 * (1 - y / 520))))
    for y in range(560):
        sd.line([(0, SH - 1 - y), (SW, SH - 1 - y)], fill=(4, 10, 9, int(215 * (1 - y / 560))))
    back.alpha_composite(shade)
    d = ImageDraw.Draw(back)

    def center(y: float, text: str, font, fill) -> None:
        d.text(((SW - d.textlength(text, font=font)) / 2, y), text, font=font, fill=fill)

    f = _font("Manrope_800ExtraBold.ttf", 30)
    chip = f"YANGI YIL  ·  {year}"
    w = d.textlength(chip, font=f) + 70
    d.rounded_rectangle(((SW - w) / 2, 150, (SW + w) / 2, 210), 30, outline=GOLD, width=3, fill=(0, 0, 0, 90))
    center(160, chip, f, GOLD)
    head = story_title(title)
    size = 100
    while size > 56 and d.textlength(head, font=_font("Fraunces_600SemiBold.ttf", size)) > SW - 260:
        size -= 4
    center(245, head, _font("Fraunces_600SemiBold.ttf", size), INK)
    center(245 + size + 30, "Archamda sening sharing qani?", _font("Manrope_800ExtraBold.ttf", 44), GOLD)
    note = f"{count} ta tilak osildi  ·  1-yanvarda ochiladi" if count else "Birinchi tilakni sen yoz!  ·  1-yanvarda ochiladi"
    center(1540, note, _font("Manrope_700Bold.ttf", 36), (214, 224, 220))
    if bot:
        f = _font("Manrope_800ExtraBold.ttf", 40)
        cta = f"Tilak yozish:  @{bot}"
        w = d.textlength(cta, font=f) + 90
        d.rounded_rectangle(((SW - w) / 2, 1605, (SW + w) / 2, 1695), 45, fill=(255, 255, 255))
        center(1625, cta, f, (16, 38, 32))
    buf = io.BytesIO()
    back.convert("RGB").save(buf, "JPEG", quality=88, optimize=True, progressive=True)
    return buf.getvalue()


# ------------------------------------------------------------------ do'stlarga yuboriladigan rasm
def card_note(count: int) -> str:
    return f"{count} ta tilak osildi — seniki qani?" if count else "Archam hali bo'sh — birinchi tilakni sen os!"


def render_card(tree_jpg: Path, count: int, bot: str) -> bytes:
    """«Do'stlarga yuborish» rasmi: archa + yuqorida belgi, pastda tilaklar soni va bot nomi."""
    img = Image.open(tree_jpg).convert("RGBA")
    w, h = img.size
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(300):
        sd.line([(0, h - 1 - y), (w, h - 1 - y)], fill=(4, 10, 9, int(225 * (1 - y / 300))))
    for y in range(170):
        sd.line([(0, y), (w, y)], fill=(4, 10, 9, int(120 * (1 - y / 170))))
    img.alpha_composite(shade)
    d = ImageDraw.Draw(img)

    def center(y: float, text: str, font, fill) -> None:
        d.text(((w - d.textlength(text, font=font)) / 2, y), text, font=font, fill=fill)

    f = _font("Manrope_800ExtraBold.ttf", 28)
    chip = "YILDA BIR MARTA  ·  1-YANVAR 00:00"
    cw = d.textlength(chip, font=f) + 64
    d.rounded_rectangle(((w - cw) / 2, 44, (w + cw) / 2, 100), 28, outline=GOLD, width=3, fill=(0, 0, 0, 110))
    center(55, chip, f, GOLD)
    note = card_note(count)
    size = 54
    while size > 34 and d.textlength(note, font=_font("Manrope_800ExtraBold.ttf", size)) > w - 120:
        size -= 2
    center(h - 150, note, _font("Manrope_800ExtraBold.ttf", size), INK)
    if bot:
        center(h - 76, f"@{bot}", _font("Manrope_700Bold.ttf", 32), (190, 205, 198))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=86, optimize=True, progressive=True)
    return buf.getvalue()
