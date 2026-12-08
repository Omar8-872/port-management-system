"""Locate and load bundled images (logo, login hero)."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
_cache: dict = {}
_cache_interp = None


def _sync_interpreter() -> None:
    global _cache_interp
    root = tk._default_root
    interp = root.tk if root is not None else None
    if interp is not _cache_interp:
        _cache.clear()
        _cache_interp = interp


def path(name: str) -> Path:
    return ASSETS / name


def photo(name: str, size: int | None = None):
    """Load a PNG/GIF as ``tk.PhotoImage`` (optionally resized with Pillow)."""
    _sync_interpreter()
    key = (name, size)
    if key in _cache:
        return _cache[key]
    file = path(name)
    if not file.exists():
        return None
    image = None
    try:
        from PIL import Image
        import base64
        import io

        img = Image.open(file).convert("RGBA")
        if size:
            img = img.resize((size, size), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "PNG")
        image = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
    except ImportError:
        try:
            image = tk.PhotoImage(file=str(file))
        except tk.TclError:
            image = None
    _cache[key] = image
    return image


def clear() -> None:
    _cache.clear()


def window_icon(root: tk.Misc) -> None:
    ico = path("app.ico")
    try:
        if ico.exists() and root.tk.call("tk", "windowingsystem") == "win32":
            root.iconbitmap(default=str(ico))
            return
    except tk.TclError:
        pass
    img = photo("logo_64.png")
    if img is not None:
        try:
            root.iconphoto(True, img)
        except tk.TclError:
            pass


def photo_from_pil(img):
    """Convert a Pillow image to a ``tk.PhotoImage`` (PNG route, no ImageTk needed)."""
    import base64
    import io

    buf = io.BytesIO()
    img.save(buf, "PNG")
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
