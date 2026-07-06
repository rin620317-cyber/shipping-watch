# -*- coding: utf-8 -*-
"""shipping_watch のアプリアイコンを生成（ダーク地球＋発光ルート）。"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).parent / "static"
OUT.mkdir(exist_ok=True)
BG = (10, 15, 30)          # #0a0f1e
GLOBE = (30, 60, 90)       # muted teal-blue
GRID = (56, 189, 248)      # cyan
TEAL = (45, 212, 191)
RED = (239, 68, 68)
AMBER = (245, 158, 11)


def draw(size, maskable=False):
    S = 512
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 背景（maskableは全面、通常は角丸）
    if maskable:
        d.rectangle([0, 0, S, S], fill=BG + (255,))
    else:
        d.rounded_rectangle([0, 0, S, S], radius=112, fill=BG + (255,))
    cx, cy, r = S // 2, S // 2, 150
    # 地球
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GLOBE + (255,), outline=GRID + (120,), width=3)
    # 緯線・経線
    for dy in (-70, 0, 70):
        rr = int((r ** 2 - dy ** 2) ** 0.5)
        d.line([cx - rr, cy + dy, cx + rr, cy + dy], fill=GRID + (70,), width=2)
    for k in (-0.6, 0, 0.6):
        d.ellipse([cx - int(r * abs(k) if k else 8) - (0 if k else 0), cy - r,
                   cx + int(r * abs(k) if k else 8), cy + r], outline=GRID + (60,), width=2)
    # 発光ルート（弧）
    d.arc([cx - 210, cy - 40, cx + 120, cy + 260], start=200, end=310, fill=GRID + (255,), width=10)
    d.arc([cx - 120, cy - 240, cx + 220, cy + 60], start=30, end=150, fill=TEAL + (230,), width=9)
    # 起点（日本）＋ホットスポット
    d.ellipse([cx + 58, cy - 24, cx + 82, cy], fill=(224, 242, 254, 255))
    d.ellipse([cx - 70, cy + 40, cx - 52, cy + 58], fill=RED + (255,))
    d.ellipse([cx + 20, cy + 70, cx + 36, cy + 86], fill=AMBER + (255,))
    if size != S:
        img = img.resize((size, size), Image.LANCZOS)
    return img


for name, size, mask in [
    ("icon-192.png", 192, False),
    ("icon-512.png", 512, False),
    ("icon-maskable-512.png", 512, True),
    ("apple-touch-icon.png", 180, False),
    ("favicon-64.png", 64, False),
]:
    draw(size, mask).save(OUT / name)
    print("wrote", OUT / name)
