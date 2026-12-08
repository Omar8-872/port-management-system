"""Reusable themed widgets: FlatButton (icon + hover), IconEntry, Card helpers."""
from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from . import icons, theme

c = theme.c


class FlatButton(tk.Label):
    """Flat button with icon, hover/pressed/disabled states and keyboard support."""

    VARIANTS = {
        # variant: (bg, fg, hover bg)
        "primary": ("accent", "on_accent", "accent_active"),
        "secondary": ("btn", "text", "btn_active"),
        "ghost": ("bg", "muted", "btn"),
        "danger": ("danger_bg", "danger", "danger_active"),
        "header": ("header_hover", "on_header", "accent"),
        "nav": ("nav_bg", "nav_text", "nav_hover"),
    }

    def __init__(self, master, text: str = "", command: Optional[Callable[[], None]] = None,
                 icon: Optional[str] = None, variant: str = "secondary",
                 size: int = 10, bold: bool = True, padx: int = 14, pady: int = 7,
                 icon_size: int = 16, **kw) -> None:
        self._variant = variant
        self._icon_name = icon
        self._icon_size = icon_size
        self._command = command
        self._disabled = False
        bg, fg, _ = self._colors()
        super().__init__(
            master, text=text, bg=bg, fg=fg, font=theme.font(size, bold),
            padx=padx, pady=pady, cursor="hand2", takefocus=True,
            compound="left", highlightthickness=2, highlightbackground=bg,
            highlightcolor=c("accent"), **kw,
        )
        self._set_icon(fg)
        self.bind("<Enter>", lambda _e: self._paint(hover=True))
        self.bind("<Leave>", lambda _e: self._paint())
        self.bind("<ButtonPress-1>", lambda _e: self._paint(pressed=True))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Return>", lambda _e: self.invoke())
        self.bind("<space>", lambda _e: self.invoke())

    # -- colours -------------------------------------------------------------
    def _colors(self):
        bg_t, fg_t, hover_t = self.VARIANTS[self._variant]
        pal = theme.palette()
        fg = "#ffffff" if fg_t == "on_header" else pal[fg_t]
        return pal[bg_t], fg, pal[hover_t]

    def _set_icon(self, fg: str) -> None:
        if self._icon_name:
            img = icons.get(self._icon_name, fg, self._icon_size)
            if img is not None:
                tk.Label.configure(self, image=img)
                # tk keeps a weak reference only; hold ours.
                self._img = img
                if self.cget("text"):
                    tk.Label.configure(self, compound="right" if _rtl() else "left")

    def _paint(self, hover: bool = False, pressed: bool = False) -> None:
        bg, fg, hover_bg = self._colors()
        if self._disabled:
            bg, fg = c("btn"), c("faint")
        elif hover or pressed:
            bg = hover_bg
        tk.Label.configure(self, bg=bg, fg=fg, highlightbackground=bg)
        self._set_icon(fg)

    def _release(self, event) -> None:
        inside = 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()
        self._paint(hover=inside)
        if inside:
            self.invoke()

    # -- API -------------------------------------------------------------------
    def invoke(self) -> None:
        if not self._disabled and self._command:
            self._command()

    def set_enabled(self, enabled: bool) -> None:
        self._disabled = not enabled
        tk.Label.configure(self, cursor="hand2" if enabled else "arrow")
        self._paint()

    def set_command(self, command: Callable[[], None]) -> None:
        self._command = command


def _rtl() -> bool:
    from . import i18n
    return i18n.is_rtl()


class IconEntry(tk.Frame):
    """Text field with a leading icon and optional trailing action button."""

    def __init__(self, master, icon: str, textvariable: tk.StringVar, show: str = "",
                 trailing: Optional[tuple] = None, width: int = 28, bg_token: str = "surface") -> None:
        super().__init__(master, bg=c("input"), highlightthickness=1,
                         highlightbackground=c("border"), highlightcolor=c("accent"))
        self._icon_name = icon
        self.icon = tk.Label(self, bg=c("input"), image=icons.get(icon, c("muted"), 18) or "")
        self.icon.pack(side="left", padx=(10, 4))
        self.entry = tk.Entry(
            self, textvariable=textvariable, show=show, relief="flat", width=width,
            bg=c("input"), fg=c("text"), insertbackground=c("text"), font=theme.font(11),
            highlightthickness=0, disabledbackground=c("input_disabled"),
        )
        self.entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 6))
        self.trailing = None
        if trailing:
            icon_name, command = trailing
            self.trailing = tk.Label(self, bg=c("input"), cursor="hand2",
                                     image=icons.get(icon_name, c("muted"), 18) or "")
            self.trailing.pack(side="right", padx=(0, 10))
            self.trailing.bind("<Button-1>", lambda _e: command())
        self.entry.bind("<FocusIn>", lambda _e: self._focus(True))
        self.entry.bind("<FocusOut>", lambda _e: self._focus(False))

    def _focus(self, on: bool) -> None:
        self.configure(highlightbackground=c("accent") if on else c("border"),
                       highlightthickness=2 if on else 1)
        self.icon.configure(image=icons.get(self._icon_name, c("accent") if on else c("muted"), 18) or "")

    def set_trailing_icon(self, name: str) -> None:
        if self.trailing is not None:
            self.trailing.configure(image=icons.get(name, c("muted"), 18) or "")

    def focus_entry(self) -> None:
        self.entry.focus_set()


def center_window(win: tk.Misc, width: int, height: int) -> None:
    win.update_idletasks()
    x = (win.winfo_screenwidth() - width) // 2
    y = max((win.winfo_screenheight() - height) // 2 - 20, 0)
    win.geometry(f"{width}x{height}+{x}+{y}")


class NavItem(tk.Frame):
    """Sidebar entry: icon + label, hover and active states, collapsible."""

    def __init__(self, master, key: str, text: str, icon: str,
                 command: Callable[[str], None], shortcut: str = "") -> None:
        pal = theme.palette()
        super().__init__(master, bg=pal["nav_bg"], cursor="hand2", takefocus=True,
                         highlightthickness=2, highlightbackground=pal["nav_bg"],
                         highlightcolor=pal["accent"])
        self.key = key
        self._icon_name = icon
        self._command = command
        self._active = False
        self._collapsed = False
        self.full_text = text
        self.shortcut = shortcut

        self.marker = tk.Frame(self, width=4, bg=pal["nav_bg"])
        self.marker.pack(side="left", fill="y")
        picture = icons.get(icon, pal["nav_text"], 20)
        self.icon_lbl = tk.Label(self, bg=pal["nav_bg"], padx=14, pady=11,
                                 image=picture or "")
        if picture is None:  # no Pillow: show a text symbol instead of an empty gap
            self.icon_lbl.configure(text=icons.glyph(icon), fg=pal["nav_text"],
                                    font=theme.font(14), width=2)
        self.icon_lbl.pack(side="left")
        self.text_lbl = tk.Label(self, text=text, bg=pal["nav_bg"], fg=pal["nav_text"],
                                 font=theme.font(10, True), anchor="w")
        self.text_lbl.pack(side="left", fill="x", expand=True, padx=(0, 12))
        if shortcut:
            self.hint = tk.Label(self, text=shortcut, bg=pal["nav_bg"], fg=pal["faint"],
                                 font=theme.font(8))
            self.hint.pack(side="right", padx=(0, 12))
        else:
            self.hint = None

        for w in self._widgets():
            w.bind("<Enter>", lambda _e: self._paint(hover=True), add="+")
            w.bind("<Leave>", lambda _e: self._paint(), add="+")
            w.bind("<Button-1>", lambda _e: self.invoke(), add="+")
        self.bind("<Return>", lambda _e: self.invoke())
        self.bind("<space>", lambda _e: self.invoke())

    def _widgets(self):
        items = [self, self.icon_lbl, self.text_lbl, self.marker]
        if self.hint is not None:
            items.append(self.hint)
        return items

    def invoke(self) -> None:
        self._command(self.key)

    def set_active(self, active: bool) -> None:
        self._active = active
        self._paint()

    @property
    def active(self) -> bool:
        return self._active

    def set_collapsed(self, collapsed: bool) -> None:
        self._collapsed = collapsed
        if collapsed:
            self.text_lbl.pack_forget()
            if self.hint is not None:
                self.hint.pack_forget()
        else:
            self.text_lbl.pack(side="left", fill="x", expand=True, padx=(0, 12))
            if self.hint is not None:
                self.hint.pack(side="right", padx=(0, 12))

    @property
    def collapsed(self) -> bool:
        return self._collapsed

    def _paint(self, hover: bool = False) -> None:
        pal = theme.palette()
        if self._active:
            bg, fg, marker = pal["nav_active"], "#ffffff", "#ffffff"
        elif hover:
            bg, fg, marker = pal["nav_hover"], "#ffffff", pal["nav_hover"]
        else:
            bg, fg, marker = pal["nav_bg"], pal["nav_text"], pal["nav_bg"]
        for w in (self, self.icon_lbl, self.text_lbl):
            w.configure(bg=bg)
        self.configure(highlightbackground=bg)
        self.text_lbl.configure(fg=fg)
        if self.hint is not None:
            self.hint.configure(bg=bg, fg="#cfe3f3" if self._active else pal["faint"])
        self.marker.configure(bg=marker)
        img = icons.get(self._icon_name, fg, 20)
        if img is not None:
            self.icon_lbl.configure(image=img)


class Badge(tk.Label):
    """Small pill label (role / status)."""

    def __init__(self, master, text: str, kind: str = "success", **kw) -> None:
        bg, fg = {
            "success": ("success_bg", "success"),
            "notice": ("notice_bg", "notice_text"),
            "danger": ("danger_bg", "danger"),
            "info": ("accent_soft", "accent"),
        }[kind]
        pal = theme.palette()
        super().__init__(master, text=text, bg=pal[bg], fg=pal[fg],
                         font=theme.font(8, True), padx=8, pady=2, **kw)


class Avatar(tk.Canvas):
    """Round initial badge for the signed-in user."""

    def __init__(self, master, name: str, size: int = 34, bg_color: str | None = None) -> None:
        pal = theme.palette()
        super().__init__(master, width=size, height=size, highlightthickness=0, bd=0,
                         bg=bg_color or pal["header"])
        self.create_oval(1, 1, size - 1, size - 1, fill=pal["accent"], outline="")
        letter = (name or "?").strip()[:1].upper() or "?"
        self.create_text(size / 2, size / 2, text=letter, fill="#ffffff", font=theme.font(12, True))
