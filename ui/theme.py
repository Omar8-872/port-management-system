"""Light / dark theme.

Every colour in the app is a *token*.  The legacy modules hard-code hex values
(e.g. ``bg="#ffffff"``); ``recolor`` maps those legacy values to tokens so old
code keeps working and follows the active palette automatically.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from . import settings

LIGHT = {
    "bg": "#eef2f7", "surface": "#ffffff", "surface_alt": "#f7f9fc",
    "header": "#0b2545", "header_text": "#c9d6e2", "header_hover": "#16396b",
    "border": "#d6dee8", "text": "#1f2937", "text_strong": "#0f172a",
    "muted": "#64748b", "faint": "#94a3b8",
    "btn": "#e2e8f0", "btn_active": "#cbd5e1",
    "accent": "#1d6fa5", "accent_active": "#155a87", "accent_soft": "#dbeafe",
    "on_accent": "#ffffff", "sel_bg": "#dbeafe", "sel_fg": "#1e3a8a",
    "tab": "#dbe4ee", "tab_hover": "#e8eef5", "heading": "#e8eef5",
    "input": "#ffffff", "input_disabled": "#eef2f7",
    "danger": "#b91c1c", "danger_bg": "#fee2e2", "danger_active": "#fecaca",
    "success": "#166534", "success_bg": "#dcfce7",
    "notice_bg": "#fef3c7", "notice_border": "#f59e0b", "notice_text": "#92400e",
    "nav_bg": "#0b2545", "nav_text": "#c9d6e2", "nav_active": "#1d6fa5",
    "nav_hover": "#16396b",
}

DARK = {
    "bg": "#0f1720", "surface": "#18232f", "surface_alt": "#1d2a38",
    "header": "#0a1118", "header_text": "#9fb3c8", "header_hover": "#1c2c3d",
    "border": "#2b3a4a", "text": "#e5ecf3", "text_strong": "#ffffff",
    "muted": "#93a4b7", "faint": "#6b7c8f",
    "btn": "#27384a", "btn_active": "#34495e",
    "accent": "#3b9bd8", "accent_active": "#2f85bd", "accent_soft": "#1b3a55",
    "on_accent": "#06121c", "sel_bg": "#1f4e79", "sel_fg": "#ffffff",
    "tab": "#1d2a38", "tab_hover": "#27384a", "heading": "#223244",
    "input": "#101a24", "input_disabled": "#17212c",
    "danger": "#fca5a5", "danger_bg": "#4a1f24", "danger_active": "#612a30",
    "success": "#86efac", "success_bg": "#143524",
    "notice_bg": "#3b2f12", "notice_border": "#d97706", "notice_text": "#fcd34d",
    "nav_bg": "#0a1118", "nav_text": "#9fb3c8", "nav_active": "#1f6fa8",
    "nav_hover": "#1c2c3d",
}

PALETTES = {"light": LIGHT, "dark": DARK}

# Legacy hard-coded hex (lower-case) -> token.
LEGACY = {
    "#ffffff": "surface", "white": "surface", "#fff": "surface",
    "#eef2f7": "bg", "#f3f6fa": "bg", "#f1f5f9": "bg", "#eaf0f6": "heading",
    "#f7f9fc": "surface_alt",
    "#e2e8f0": "btn", "#cbd5e1": "btn_active",
    "#d6dee8": "border", "#dbe2ec": "border", "#d7e0ea": "border",
    "#dfe6f0": "border", "#e7edf4": "tab",
    "#1f2937": "text", "#1d2939": "text", "#0f172a": "text_strong",
    "#334155": "text", "#475569": "muted",
    "#64748b": "muted", "#667085": "muted", "#94a3b8": "faint",
    "#0b2545": "header", "#0f2a3d": "header", "#173a5e": "header",
    "#c9d6e2": "header_text", "#dbe7f2": "header_text", "#9db4d6": "header_text",
    "#1d6fa5": "accent", "#155a87": "accent_active", "#2563eb": "accent",
    "#1d4ed8": "accent_active", "#1e40af": "accent_active", "#17467f": "accent_active",
    "#087f8c": "accent", "#066a75": "accent_active",
    "#dbeafe": "sel_bg", "#e8f0fe": "accent_soft", "#cfe0f7": "accent_soft",
    "#d8edf0": "sel_bg", "#1e3a8a": "sel_fg",
    "#dbe4ee": "tab", "#e8eef5": "heading", "#dbe7f2 ": "header_text",
    "#b91c1c": "danger", "#b42318": "danger", "#fee2e2": "danger_bg",
    "#fecaca": "danger_active",
    "#166534": "success", "#15803d": "success",
    "#fef3c7": "notice_bg", "#f59e0b": "notice_border", "#92400e": "notice_text",
    "#b45309": "notice_text", "#a8c8cc": "btn_active",
}

COLOR_OPTIONS = {
    "bg", "background", "fg", "foreground", "highlightbackground",
    "highlightcolor", "activebackground", "activeforeground", "selectbackground",
    "selectforeground", "insertbackground", "disabledforeground", "troughcolor",
    "fieldbackground", "bordercolor", "lightcolor", "darkcolor",
}

_mode = "light"


def mode() -> str:
    return _mode


def palette() -> dict:
    return PALETTES[_mode]


def c(token: str) -> str:
    return PALETTES[_mode][token]


def set_mode(new_mode: str) -> None:
    global _mode
    _mode = new_mode if new_mode in PALETTES else "light"
    settings.set_value("theme", _mode)


def recolor(value):
    """Map one legacy colour string to the active palette (unknown -> unchanged)."""
    if isinstance(value, str):
        token = LEGACY.get(value.strip().lower())
        if token:
            return PALETTES[_mode][token]
    return value


FOREGROUND_OPTIONS = {
    "fg", "foreground", "activeforeground", "disabledforeground",
    "insertbackground", "selectforeground",
}
_WHITES = {"#ffffff", "white", "#fff"}
# Dark navy used as *text* colour in the legacy views must stay readable in dark mode.
_NAVY_TEXT = {"#0b2545", "#0f2a3d", "#173a5e", "#1e3a8a"}


def recolor_kwargs(kw: dict) -> dict:
    for key in list(kw):
        if key in COLOR_OPTIONS:
            value = kw[key]
            # White *text* is intentional (on buttons / dark headers): keep it white.
            if key in FOREGROUND_OPTIONS and isinstance(value, str) and value.strip().lower() in _WHITES:
                continue
            if key in FOREGROUND_OPTIONS and isinstance(value, str) \
                    and value.strip().lower() in _NAVY_TEXT:
                kw[key] = PALETTES[_mode]["text_strong"]
                continue
            kw[key] = recolor(value)
    return kw


# --------------------------------------------------------------------------- #
# ttk styles (single source of truth: replaces the per-module style functions)
# --------------------------------------------------------------------------- #
FONT = "Segoe UI"


def font(size: int = 10, bold: bool = False):
    return (FONT, size, "bold") if bold else (FONT, size)


def apply(root: tk.Misc) -> None:
    p = palette()
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    root.configure(bg=p["bg"])
    # Defaults for *classic* tk widgets created without explicit colours.  These must be
    # class-specific: a global "*Background"/"*Font" would also override ttk styles.
    for cls in ("Frame", "Toplevel", "Canvas", "Label", "Labelframe", "Checkbutton",
                "Radiobutton", "Scale", "Message", "Menubutton"):
        root.option_add(f"*{cls}.background", p["bg"])
    for cls in ("Label", "Checkbutton", "Radiobutton", "Message", "Menubutton", "Labelframe"):
        root.option_add(f"*{cls}.foreground", p["text"])
    for cls in ("Label", "Button", "Checkbutton", "Radiobutton", "Entry", "Spinbox",
                "Listbox", "Menu", "Text", "Message", "Menubutton", "Labelframe"):
        root.option_add(f"*{cls}.font", font(10))
    for cls in ("Entry", "Spinbox", "Listbox", "Text"):
        root.option_add(f"*{cls}.background", p["input"])
        root.option_add(f"*{cls}.foreground", p["text"])
        root.option_add(f"*{cls}.selectBackground", p["sel_bg"])
        root.option_add(f"*{cls}.selectForeground", p["sel_fg"])
    root.option_add("*Entry.insertBackground", p["text"])
    root.option_add("*Menu.background", p["surface"])
    root.option_add("*Menu.foreground", p["text"])
    root.option_add("*Menu.activeBackground", p["sel_bg"])
    root.option_add("*Menu.activeForeground", p["sel_fg"])
    root.option_add("*Text.background", p["input"])
    root.option_add("*Text.foreground", p["text"])
    root.option_add("*Text.insertBackground", p["text"])
    root.option_add("*Text.relief", "flat")
    root.option_add("*Text.highlightThickness", 1)
    root.option_add("*Text.highlightBackground", p["border"])
    root.option_add("*TCombobox*Listbox.background", p["input"])
    root.option_add("*TCombobox*Listbox.foreground", p["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["sel_bg"])
    root.option_add("*TCombobox*Listbox.selectForeground", p["sel_fg"])
    root.option_add("*TCombobox*Listbox.font", font(10))

    s = style.configure
    m = style.map
    s(".", font=font(10), background=p["bg"], foreground=p["text"],
      bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"],
      troughcolor=p["surface_alt"], focuscolor=p["accent"],
      selectbackground=p["sel_bg"], selectforeground=p["sel_fg"])

    # frames
    for name, bg in (("TFrame", "bg"), ("App.TFrame", "bg"),
                     ("Toolbar.TFrame", "bg"), ("Card.TFrame", "surface"),
                     ("Panel.TFrame", "surface"), ("Header.TFrame", "header"),
                     ("Nav.TFrame", "nav_bg")):
        s(name, background=p[bg])
    s("Card.TFrame", background=p["surface"])

    # labels
    s("TLabel", background=p["bg"], foreground=p["text"])
    s("Muted.TLabel", background=p["bg"], foreground=p["muted"], font=font(9))
    s("Card.TLabel", background=p["surface"], foreground=p["text"])
    s("Panel.TLabel", background=p["surface"], foreground=p["text"])
    s("CardMuted.TLabel", background=p["surface"], foreground=p["muted"], font=font(9))
    s("MetricTitle.TLabel", background=p["surface"], foreground=p["muted"], font=font(9))
    s("MetricValue.TLabel", background=p["surface"], foreground=p["text_strong"],
      font=font(19, True))
    s("HeaderTitle.TLabel", background=p["header"], foreground="#ffffff", font=font(20, True))
    s("HeaderSubtitle.TLabel", background=p["header"], foreground=p["header_text"])
    s("Title.TLabel", background=p["header"], foreground="#ffffff", font=font(21, True))
    s("Subtitle.TLabel", background=p["header"], foreground=p["header_text"])
    s("Status.TLabel", background=p["bg"], foreground=p["muted"])
    s("ErrorStatus.TLabel", background=p["bg"], foreground=p["danger"])

    # buttons
    s("TButton", padding=(12, 7), font=font(9, True), background=p["btn"],
      foreground=p["text"], borderwidth=0, focusthickness=0, relief="flat")
    m("TButton", background=[("disabled", p["surface_alt"]), ("active", p["btn_active"])],
      foreground=[("disabled", p["faint"])])
    s("Accent.TButton", background=p["accent"], foreground=p["on_accent"])
    m("Accent.TButton", background=[("disabled", p["btn"]), ("active", p["accent_active"])],
      foreground=[("disabled", p["faint"])])
    s("Danger.TButton", background=p["danger_bg"], foreground=p["danger"])
    m("Danger.TButton", background=[("disabled", p["btn"]), ("active", p["danger_active"])],
      foreground=[("disabled", p["faint"])])
    s("Ghost.TButton", background=p["bg"], foreground=p["muted"])
    m("Ghost.TButton", background=[("active", p["btn"])], foreground=[("active", p["text"])])
    s("Header.TButton", background=p["header_hover"], foreground="#ffffff", padding=(12, 7))
    m("Header.TButton", background=[("active", p["accent"])])

    # notebook (inner tabs inside a module)
    s("TNotebook", background=p["bg"], borderwidth=0, tabmargins=(0, 3, 0, 0))
    s("TNotebook.Tab", padding=(18, 9), font=font(10, True), background=p["tab"],
      foreground=p["muted"], borderwidth=0)
    m("TNotebook.Tab", background=[("selected", p["surface"]), ("active", p["tab_hover"])],
      foreground=[("selected", p["accent"])])

    # tree
    s("Treeview", background=p["surface"], fieldbackground=p["surface"],
      foreground=p["text"], rowheight=30, borderwidth=0, font=font(9))
    s("Treeview.Heading", background=p["heading"], foreground=p["text"], font=font(9, True),
      padding=(8, 8), relief="flat")
    m("Treeview.Heading", background=[("active", p["tab_hover"])])
    m("Treeview", background=[("selected", p["sel_bg"])], foreground=[("selected", p["sel_fg"])])

    # inputs
    s("TEntry", fieldbackground=p["input"], foreground=p["text"], padding=6,
      insertcolor=p["text"], bordercolor=p["border"])
    m("TEntry", fieldbackground=[("disabled", p["input_disabled"])],
      bordercolor=[("focus", p["accent"])])
    s("TCombobox", fieldbackground=p["input"], background=p["btn"], foreground=p["text"],
      padding=5, arrowcolor=p["text"], arrowsize=13, bordercolor=p["border"])
    m("TCombobox", fieldbackground=[("readonly", p["input"]), ("disabled", p["input_disabled"])],
      foreground=[("readonly", p["text"])], bordercolor=[("focus", p["accent"])],
      selectbackground=[("readonly", p["input"])], selectforeground=[("readonly", p["text"])])
    s("TSpinbox", fieldbackground=p["input"], foreground=p["text"], arrowcolor=p["text"])
    s("TCheckbutton", background=p["bg"], foreground=p["text"])
    s("TRadiobutton", background=p["bg"], foreground=p["text"])
    s("TLabelframe", background=p["bg"], bordercolor=p["border"])
    s("TLabelframe.Label", background=p["bg"], foreground=p["muted"], font=font(9, True))
    s("TSeparator", background=p["border"])
    s("TScrollbar", background=p["btn"], troughcolor=p["surface_alt"], bordercolor=p["border"],
      arrowcolor=p["text"], relief="flat")
    m("TScrollbar", background=[("active", p["btn_active"])])
    s("TProgressbar", background=p["accent"], troughcolor=p["btn"])
    s("TPanedwindow", background=p["bg"])
