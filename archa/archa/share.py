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


NOTO = {"Fraunces_600SemiBold.ttf": "NotoSerif_600SemiBold.ttf", "Manrope_700Bold.ttf": "NotoSans_700Bold.ttf",
        "Manrope_800ExtraBold.ttf": "NotoSans_800ExtraBold.ttf"}   # kirill va qoraqalpoqcha ǵ uchun


def _cyr(*texts: str) -> bool:
    """Fraunces kirillni umuman bilmaydi, Manrope — әғқңұ ni, ikkalasi qoraqalpoqcha ǵ ni: bunday matnga Noto olinadi."""
    return any(0x0370 <= ord(ch) <= 0x052F or ch in "ǴǵĞğ" for t in texts for ch in t or "")


@lru_cache(maxsize=32)
def _font(name: str, size: int, cyr: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / (NOTO.get(name, name) if cyr else name)), size)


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
    cyr = _cyr(head)   # kirillcha ism — Noto (Fraunces'da kirill yo'q)
    while size > 56 and d.textlength(head, font=_font("Fraunces_600SemiBold.ttf", size, cyr)) > SW - 260:
        size -= 4
    center(245, head, _font("Fraunces_600SemiBold.ttf", size, cyr), INK)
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


# ------------------------------------------------------------------ tabriknoma (botda yasaladi)
# Har bir fonning matn uchun bo'sh joyi (yuqori va pastki chegara, ulushda) va ranglari.
TABRIK_LAYOUT = {
    "sodda_yashil": (0.10, 0.56, INK, GOLD, False),
    "sodda_krem": (0.12, 0.70, (36, 52, 40), (160, 50, 50), False),
    "sodda_kok": (0.18, 0.66, INK, (214, 222, 240), False),
    "yashil": (0.10, 0.60, INK, GOLD, True),
    "krem": (0.20, 0.74, (36, 52, 40), (150, 110, 40), False),
    "qizil": (0.17, 0.64, INK, GOLD, True),
    "salyut": (0.25, 0.60, INK, GOLD, True),
    "oltin": (0.22, 0.74, INK, GOLD, True),
    "shimol": (0.13, 0.50, INK, GOLD, True),
    "sovga": (0.08, 0.50, INK, GOLD, True),
}


def _wrap(d: ImageDraw.ImageDraw, text: str, font, width: float) -> list[str]:
    lines: list[str] = []
    for para in text.splitlines() or [""]:
        cur = ""
        for word in para.split():
            test = f"{cur} {word}".strip()
            if d.textlength(test, font=font) <= width or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return [ln for ln in lines if ln.strip()] or [""]


def _plain(s: str) -> str:
    """Shriftda yo'q belgilar (emoji va h.k.) rasmda kvadrat bo'lib chiqmasin."""
    import unicodedata
    out = "".join(ch for ch in s if ord(ch) <= 0xFFFF and unicodedata.category(ch) not in ("So", "Sk", "Cs", "Co", "Mn", "Cf"))
    return "\n".join(" ".join(line.split()) for line in out.splitlines()).strip()


def render_tabrik(bg_path: Path, layout: str, to: str, text: str, sign: str, bot: str, year: int,
                  lang: str = "uz") -> bytes:
    """Tabriknoma rasmi: fon + «YANGI YIL · yil», «Ism,», tabrik matni, imzo va pastda bot nomi."""
    from archa import i18n
    img = Image.open(bg_path).convert("RGBA")
    w, h = img.size
    y0, y1, ink, accent, dark = TABRIK_LAYOUT.get(layout, TABRIK_LAYOUT["sodda_yashil"])
    top, bottom = y0 * h, y1 * h
    to, text, sign = _plain(to), _plain(text), _plain(sign)
    head = f"{to}," if to else i18n.t(lang, "img_happy")
    body = text
    chip = f"{i18n.t(lang, 'img_year')}  ·  {year}"
    foot = i18n.t(lang, "img_foot", bot=bot)
    cyr = _cyr(head, body, sign, chip, foot)
    _f = lambda name, size: _font(name, size, cyr)  # noqa: E731
    # o'lchamni joyga sig'guncha kichraytiramiz
    for hs, bs in ((104, 50), (96, 46), (88, 43), (80, 40), (72, 37), (64, 34), (58, 31), (52, 28)):
        fh, fb = _f("Fraunces_600SemiBold.ttf", hs), _f("Manrope_700Bold.ttf", bs)
        d = ImageDraw.Draw(img)
        hl = _wrap(d, head, fh, w - 200)
        bl = _wrap(d, body, fb, w - 220) if body else []
        fs = _f("Fraunces_600SemiBold.ttf", round(bs * 1.15))
        total = 40 + 34 + len(hl) * hs * 1.12 + (30 + len(bl) * bs * 1.45 if bl else 0) + (34 + bs * 1.3 if sign else 0)
        if total <= bottom - top:
            break
    y = top + (bottom - top - total) / 2
    if dark:   # matn ostiga yumshoq soya — har qanday fonda o'qiladi
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((70, y - 50, w - 70, y + total + 50), 60, fill=(0, 0, 0, 120))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(50)))
    d = ImageDraw.Draw(img)

    def center(yy: float, s: str, font, fill) -> None:
        d.text(((w - d.textlength(s, font=font)) / 2, yy), s, font=font, fill=fill)

    fc = _f("Manrope_800ExtraBold.ttf", 30)
    center(y, chip, fc, accent)
    cw = d.textlength(chip, font=fc)
    d.line([((w - cw) / 2 - 90, y + 19), ((w - cw) / 2 - 24, y + 19)], fill=accent, width=2)
    d.line([((w + cw) / 2 + 24, y + 19), ((w + cw) / 2 + 90, y + 19)], fill=accent, width=2)
    y += 40 + 34
    for ln in hl:
        center(y, ln, fh, ink)
        y += hs * 1.12
    if bl:
        y += 30
        for ln in bl:
            center(y, ln, fb, ink)
            y += bs * 1.45
    if sign:
        y += 34
        center(y, f"— {sign}", fs, accent)
    if bot:
        shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade)
        for i in range(150):
            sd.line([(0, h - 1 - i), (w, h - 1 - i)], fill=(4, 10, 9, int(150 * (1 - i / 150))))
        img.alpha_composite(shade)
        d = ImageDraw.Draw(img)
        center(h - 70, foot, _f("Manrope_700Bold.ttf", 30), (232, 226, 210))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=88, optimize=True, progressive=True)
    return buf.getvalue()


# ------------------------------------------------------------------ kunlik eslatma rasmi
def render_countdown(bg_path: Path, layout: str, days: int, bot: str, lang: str = "uz") -> bytes:
    """«Yangi yilgacha · 11 · kun qoldi» — katta raqam, fon tabriknoma dizaynlaridan. 1080×1080."""
    from archa import i18n
    t = lambda k: i18n.t(lang, k)  # noqa: E731
    cyr = lang != "uz"
    _f = lambda name, size: _font(name, size, cyr)  # noqa: E731
    src = Image.open(bg_path).convert("RGBA")
    y0, y1, _ink, _accent, _dark = TABRIK_LAYOUT.get(layout, TABRIK_LAYOUT["yashil"])
    w, h = src.width, src.width   # kvadrat: fonning matn joyi markazga tushadi
    mid = (y0 + y1) / 2 * src.height
    top = int(min(max(0, mid - h * 0.42), src.height - h))
    img = src.crop((0, top, w, top + h))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((w * 0.12, h * 0.12, w * 0.88, h * 0.78), fill=(0, 0, 0, 150))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(70)))
    d = ImageDraw.Draw(img)

    def center(yy: float, s: str, font, fill) -> None:
        d.text(((w - d.textlength(s, font=font)) / 2, yy), s, font=font, fill=fill)

    fc = _f("Manrope_800ExtraBold.ttf", 40)
    chip = t("cd_until") if days >= 1 else t("img_year")
    center(150, chip, fc, GOLD)
    cw = d.textlength(chip, font=fc)
    d.line([((w - cw) / 2 - 110, 175), ((w - cw) / 2 - 30, 175)], fill=GOLD, width=3)
    d.line([((w + cw) / 2 + 30, 175), ((w + cw) / 2 + 110, 175)], fill=GOLD, width=3)
    if days >= 1:
        num = str(days)
        size = 400
        while d.textlength(num, font=_f("Fraunces_600SemiBold.ttf", size)) > w - 200:
            size -= 20
        fn = _f("Fraunces_600SemiBold.ttf", size)
        box = d.textbbox((0, 0), num, font=fn)
        nh = box[3] - box[1]
        ny = 250 + (400 - nh) / 2 - box[1]
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.text(((w - gd.textlength(num, font=fn)) / 2, ny), num, font=fn, fill=(255, 210, 120, 170))
        img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(28)))
        d = ImageDraw.Draw(img)
        center(ny, num, fn, (250, 228, 170))
        center(690, t("cd_left"), _f("Manrope_800ExtraBold.ttf", 64), INK)
    else:
        fn = _f("Fraunces_600SemiBold.ttf", 190)
        center(300, t("cd_big"), fn, (250, 228, 170))
        size = 48
        while size > 30 and d.textlength(t("cd_sub"), font=_f("Manrope_800ExtraBold.ttf", size)) > w - 180:
            size -= 2
        center(560, t("cd_sub"), _f("Manrope_800ExtraBold.ttf", size), INK)
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for i in range(170):
        sd.line([(0, h - 1 - i), (w, h - 1 - i)], fill=(4, 10, 9, int(185 * (1 - i / 170))))
    img.alpha_composite(shade)
    d = ImageDraw.Draw(img)
    foot = t("cd_date") + (f"  ·  @{bot}" if bot else "")
    center(h - 90, foot, _f("Manrope_700Bold.ttf", 36), (232, 226, 210))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=88, optimize=True, progressive=True)
    return buf.getvalue()
