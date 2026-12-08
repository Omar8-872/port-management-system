"""Generate the logo set and the login hero image (run: python3 tools/make_assets.py)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
sys.path.insert(0, str(ROOT))


def gradient(size, top, bottom):
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (0.65 * y + 0.35 * x) / size
            px[x, y] = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
    return img


def make_logo(size=1024):
    ss = size
    base = gradient(ss, (11, 37, 69), (29, 111, 165))
    mask = Image.new("L", (ss, ss), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, ss - 1, ss - 1], radius=int(ss * 0.23), fill=255)
    badge = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    badge.paste(base, (0, 0), mask)

    d = ImageDraw.Draw(badge)
    u = ss / 64.0
    white = (255, 255, 255, 255)

    # anchor (upper part of the badge)
    d.ellipse([29 * u, 7 * u, 39 * u, 17 * u], outline=white, width=int(3.0 * u))
    d.line([34 * u, 17 * u, 34 * u, 41 * u], fill=white, width=int(3.4 * u))
    d.line([26 * u, 23 * u, 42 * u, 23 * u], fill=white, width=int(3.4 * u))
    d.arc([16 * u, 22 * u, 52 * u, 50 * u], 15, 165, fill=white, width=int(3.4 * u))
    # flukes
    d.polygon([(14.5 * u, 35 * u), (21 * u, 36 * u), (17 * u, 41.5 * u)], fill=white)
    d.polygon([(53.5 * u, 35 * u), (47 * u, 36 * u), (51 * u, 41.5 * u)], fill=white)

    # cargo strip: three containers along the bottom
    colors = [(228, 87, 46, 255), (245, 158, 11, 255), (56, 189, 248, 255)]
    x = 12.0
    for col in colors:
        d.rounded_rectangle([x * u, 49 * u, (x + 12.5) * u, 58 * u], radius=1.3 * u, fill=col)
        for k in (1, 2):
            xx = x + 12.5 * k / 3
            d.line([xx * u, 50.5 * u, xx * u, 56.5 * u], fill=(0, 0, 0, 55), width=max(1, int(0.55 * u)))
        x += 13.5
    return badge


def main():
    ASSETS.mkdir(exist_ok=True)
    logo = make_logo(1024)
    logo.resize((512, 512), Image.LANCZOS).save(ASSETS / "logo.png")
    for s in (256, 128, 64, 40, 32):
        logo.resize((s, s), Image.LANCZOS).save(ASSETS / f"logo_{s}.png")
    logo.resize((256, 256), Image.LANCZOS).save(
        ASSETS / "app.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    )

    src = ASSETS / "login_hero_source.jpg"
    if src.exists():
        hero = Image.open(src).convert("RGB")
        hero.save(ASSETS / "login_hero.jpg", quality=92)
    print("assets written to", ASSETS)


if __name__ == "__main__":
    main()
