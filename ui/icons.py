"""Vector-style icons drawn with Pillow and tinted at runtime.

Each icon is drawn once on a 64x64 grid (4x supersampled), then recoloured to the
colour the caller asks for, so the same icon works in the light and dark theme.
"""
from __future__ import annotations

import base64
import io
import tkinter as tk
from typing import Callable, Dict, Tuple

try:  # Pillow is optional: without it the app simply shows no icons.
    from PIL import Image, ImageDraw
    AVAILABLE = True
except ImportError:  # pragma: no cover
    Image = ImageDraw = None  # type: ignore
    AVAILABLE = False

_GRID = 64
_SS = 4  # supersampling
_cache: Dict[Tuple[str, str, int], tk.PhotoImage] = {}
_cache_interp = None
_masks: Dict[str, Image.Image] = {}


def _new():
    img = Image.new("L", (_GRID * _SS, _GRID * _SS), 0)
    return img, ImageDraw.Draw(img)


def _p(*pts):
    return [v * _SS for v in pts]


def _line(d, pts, w=5):
    d.line([v * _SS for v in pts], fill=255, width=int(w * _SS), joint="curve")
    # round caps
    r = w * _SS / 2
    for i in (0, len(pts) - 2):
        x, y = pts[i] * _SS, pts[i + 1] * _SS
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)


def _rrect(d, box, r=4, fill=255, outline=None, width=0):
    d.rounded_rectangle([v * _SS for v in box], radius=r * _SS, fill=fill,
                        outline=outline, width=int(width * _SS))


def _poly(d, pts, fill=255):
    d.polygon([v * _SS for v in pts], fill=fill)


def _ell(d, box, fill=255, outline=None, width=0):
    d.ellipse([v * _SS for v in box], fill=fill, outline=outline, width=int(width * _SS))


def _cut(d, fn):
    fn(d, 0)  # fill with 0 (erase)


# ------------------------------------------------------------------ drawings
def _ship(d):
    _poly(d, [6, 38, 58, 38, 50, 52, 14, 52])
    _rrect(d, (18, 24, 46, 35), 2)
    _rrect(d, (26, 14, 38, 24), 2)
    _rrect(d, (31, 6, 34, 14), 1)


def _container(d):
    _rrect(d, (6, 14, 58, 50), 4)
    for x in (18, 30, 42):
        d.rectangle([v * _SS for v in (x, 18, x + 3, 46)], fill=0)


def _warehouse(d):
    _poly(d, [32, 6, 60, 24, 60, 56, 4, 56, 4, 24])
    d.rectangle([v * _SS for v in (20, 34, 44, 56)], fill=0)
    for y in (38, 44, 50):
        d.rectangle([v * _SS for v in (23, y, 41, y + 2)], fill=255)


def _customs(d):
    _poly(d, [32, 4, 56, 12, 56, 32, 50, 46, 32, 60, 14, 46, 8, 32, 8, 12])
    _line_erase = lambda pts, w: d.line([v * _SS for v in pts], fill=0, width=int(w * _SS), joint="curve")
    _line_erase([20, 31, 29, 40, 45, 22], 5)


def _reports(d):
    _rrect(d, (8, 36, 20, 56), 2)
    _rrect(d, (26, 22, 38, 56), 2)
    _rrect(d, (44, 8, 56, 56), 2)


def _delivery(d):
    _rrect(d, (4, 16, 38, 44), 3)
    _poly(d, [40, 24, 52, 24, 60, 34, 60, 44, 40, 44])
    _ell(d, (10, 40, 24, 54), 255)
    _ell(d, (44, 40, 58, 54), 255)
    _ell(d, (14, 44, 20, 50), 0)
    _ell(d, (48, 44, 54, 50), 0)


def _logout(d):
    _line(d, [26, 10, 10, 10, 10, 54, 26, 54], 5)
    _line(d, [24, 32, 54, 32], 5)
    _line(d, [44, 20, 56, 32, 44, 44], 5)


def _sun(d):
    _ell(d, (20, 20, 44, 44))
    import math
    for i in range(8):
        a = math.pi * i / 4
        x1, y1 = 32 + 17 * math.cos(a), 32 + 17 * math.sin(a)
        x2, y2 = 32 + 25 * math.cos(a), 32 + 25 * math.sin(a)
        _line(d, [x1, y1, x2, y2], 4)


def _moon(d):
    _ell(d, (10, 8, 56, 54))
    _ell(d, (26, 2, 66, 42), 0)


def _globe(d):
    _ell(d, (6, 6, 58, 58), 0, outline=255, width=5)
    _ell(d, (20, 6, 44, 58), 0, outline=255, width=4)
    _line(d, [8, 32, 56, 32], 4)
    _line(d, [12, 18, 52, 18], 3)
    _line(d, [12, 46, 52, 46], 3)


def _user(d):
    _ell(d, (20, 6, 44, 30))
    _rrect(d, (8, 36, 56, 60), 12)


def _lock(d):
    _rrect(d, (10, 28, 54, 58), 6)
    d.arc([v * _SS for v in (18, 6, 46, 40)], 180, 360, fill=255, width=5 * _SS)
    _line(d, [20, 22, 20, 30], 5)
    _line(d, [44, 22, 44, 30], 5)
    _ell(d, (28, 36, 36, 44), 0)


def _eye(d):
    _poly(d, [4, 32, 18, 18, 32, 14, 46, 18, 60, 32, 46, 46, 32, 50, 18, 46])
    _ell(d, (23, 23, 41, 41), 0)
    _ell(d, (28, 28, 36, 36), 255)


def _eye_off(d):
    _eye(d)
    _line(d, [10, 56, 54, 8], 6)


def _refresh(d):
    d.arc([v * _SS for v in (10, 10, 54, 54)], 30, 300, fill=255, width=6 * _SS)
    _poly(d, [42, 4, 58, 20, 38, 24])


def _plus(d):
    _line(d, [32, 10, 32, 54], 7)
    _line(d, [10, 32, 54, 32], 7)


def _edit(d):
    _poly(d, [42, 8, 56, 22, 24, 54, 8, 56, 10, 40])


def _trash(d):
    _rrect(d, (10, 14, 54, 20), 2)
    _rrect(d, (24, 6, 40, 14), 2)
    _rrect(d, (14, 22, 50, 58), 4)
    for x in (24, 31, 38):
        d.rectangle([v * _SS for v in (x, 28, x + 3, 52)], fill=0)


def _search(d):
    _ell(d, (6, 6, 42, 42), 0, outline=255, width=6)
    _line(d, [38, 38, 56, 56], 7)


def _download(d):
    _line(d, [32, 6, 32, 38], 6)
    _line(d, [18, 26, 32, 40, 46, 26], 6)
    _line(d, [10, 52, 54, 52], 6)


def _check(d):
    _line(d, [12, 34, 26, 48, 54, 16], 8)


def _alert(d):
    _poly(d, [32, 6, 60, 56, 4, 56])
    d.line([v * _SS for v in (32, 24, 32, 40)], fill=0, width=5 * _SS)
    _ell(d, (29, 45, 35, 51), 0)


def _home(d):
    _poly(d, [32, 6, 60, 32, 52, 32, 52, 56, 12, 56, 12, 32, 4, 32])
    d.rectangle([v * _SS for v in (26, 36, 38, 56)], fill=0)


def _anchor(d):
    _ell(d, (26, 4, 38, 16), 0, outline=255, width=5)
    _line(d, [32, 16, 32, 56], 5)
    _line(d, [20, 26, 44, 26], 5)
    d.arc([v * _SS for v in (6, 22, 58, 66)], 0, 180, fill=255, width=5 * _SS)


def _save(d):
    _rrect(d, (8, 8, 56, 56), 5)
    d.rectangle([v * _SS for v in (18, 8, 44, 24)], fill=0)
    d.rectangle([v * _SS for v in (36, 11, 41, 21)], fill=255)
    d.rectangle([v * _SS for v in (16, 34, 48, 56)], fill=0)


def _close(d):
    _line(d, [14, 14, 50, 50], 7)
    _line(d, [50, 14, 14, 50], 7)


def _link(d):  # assign / link
    _rrect(d, (4, 22, 34, 42), 10, 0, outline=255, width=6)
    _rrect(d, (30, 22, 60, 42), 10, 0, outline=255, width=6)


def _box_out(d):  # truck exit / package
    _poly(d, [32, 4, 58, 18, 58, 46, 32, 60, 6, 46, 6, 18])
    _line_e = lambda pts, w: d.line([v * _SS for v in pts], fill=0, width=int(w * _SS))
    _line_e([6, 18, 32, 32, 58, 18], 3)
    _line_e([32, 32, 32, 60], 3)


def _db(d):
    _ell(d, (8, 6, 56, 22))
    for y in (22, 36):
        d.rectangle([v * _SS for v in (8, y, 56, y + 14)], fill=255)
        _ell(d, (8, y + 7, 56, y + 21))
    _ell(d, (8, 6, 56, 22), 255)
    _ell(d, (14, 10, 50, 18), 0)


def _menu(d):
    for y in (14, 29, 44):
        _rrect(d, (8, y, 56, y + 7), 3)


def _chevron_left(d):
    _line(d, [40, 10, 20, 32, 40, 54], 7)


def _chevron_right(d):
    _line(d, [24, 10, 44, 32, 24, 54], 7)


DRAWERS: Dict[str, Callable] = {
    "menu": _menu, "chevron_left": _chevron_left, "chevron_right": _chevron_right,
    "ship": _ship, "container": _container, "warehouse": _warehouse,
    "customs": _customs, "reports": _reports, "delivery": _delivery,
    "logout": _logout, "sun": _sun, "moon": _moon, "globe": _globe,
    "user": _user, "lock": _lock, "eye": _eye, "eye_off": _eye_off,
    "refresh": _refresh, "plus": _plus, "edit": _edit, "trash": _trash,
    "search": _search, "download": _download, "check": _check, "alert": _alert,
    "home": _home, "anchor": _anchor, "save": _save, "close": _close,
    "link": _link, "package": _box_out, "database": _db,
}


def names():
    return sorted(DRAWERS)


def mask(name: str) -> Image.Image:
    if name not in _masks:
        if name not in DRAWERS:
            raise KeyError(f"Unknown icon: {name}")
        img, d = _new()
        DRAWERS[name](d)
        _masks[name] = img
    return _masks[name]


def pil_icon(name: str, color: str, size: int = 20) -> Image.Image:
    m = mask(name).resize((size, size), Image.LANCZOS)
    solid = Image.new("RGBA", (size, size), color)
    solid.putalpha(m)
    return solid


def get(name: str, color: str, size: int = 20, gap: int = 0, gap_left: bool = False):
    """Return a cached tk image (Tk needs a live root; the cache keeps references).

    Returns ``None`` when Pillow is not installed so callers can skip the icon.
    """
    if not AVAILABLE:
        return None
    _sync_interpreter()
    key = (name, color, size, gap, gap_left)
    img = _cache.get(key)
    if img is None:
        buf = io.BytesIO()
        picture = pil_icon(name, color, size)
        if gap:  # transparent space between the icon and a button's text
            padded = Image.new("RGBA", (size + gap, size), (0, 0, 0, 0))
            padded.paste(picture, (gap if gap_left else 0, 0))
            picture = padded
        picture.save(buf, "PNG")
        img = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
        _cache[key] = img
    return img


def _sync_interpreter() -> None:
    """Images belong to one Tk interpreter; drop them when a new root appears
    (e.g. after sign-out the app creates a fresh ``tk.Tk``)."""
    global _cache_interp
    root = tk._default_root
    interp = root.tk if root is not None else None
    if interp is not _cache_interp:
        _cache.clear()
        _cache_interp = interp


def clear_cache() -> None:
    _cache.clear()


# Plain-text stand-ins used when Pillow is missing, so icons never disappear.
GLYPHS = {
    "home": "\u2302", "ship": "\u2693", "warehouse": "\u25a6", "customs": "\u2714",
    "reports": "\u25a4", "delivery": "\u279c", "menu": "\u2630", "logout": "\u23fb",
    "globe": "\u25cc", "lock": "\u26bf", "user": "\u263a", "save": "\u2193", "sun": "\u2600", "moon": "\u263e",
}


def glyph(name: str) -> str:
    return GLYPHS.get(name, "\u25cf")
