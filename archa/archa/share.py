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

from PIL import Image, ImageDraw

STATIC = Path(__file__).parent / "static" / "img"
W, H = 1080, 1240
STAGE = 0.91                 # app.css: .t-stage { transform: scale(.91); transform-origin: 50% 98% }


@lru_cache(maxsize=1)
def _builtin_meta() -> dict:
    return json.loads((STATIC / "themes" / "themes.json").read_text())


@lru_cache(maxsize=64)
def _image(path: str) -> Image.Image:
    return Image.open(path).convert("RGBA")


def key(bg: str, tree: str, kinds: list[str]) -> str:
    # v2 — sharlar rasmi yangilandi (eski ulashish rasmlari qayta chiziladi)
    return hashlib.sha1(f"v2|{bg}|{tree}|{','.join(kinds)}".encode()).hexdigest()[:12]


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
