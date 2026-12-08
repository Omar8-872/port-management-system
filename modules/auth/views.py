from __future__ import annotations

import tkinter as tk
from typing import Optional

from ui import assets, i18n, icons, rtl, theme
from ui.widgets import FlatButton, IconEntry, center_window

from .models import Session

WIDTH, HEIGHT = 980, 640
HERO_W = 470

DEMO_ACCOUNTS = (
    ("manager", "manager123", "Manager (admin)"),
    ("officer", "officer123", "Officer (read-only)"),
)


def _render_hero(width: int, height: int):
    """Crop-to-fill the supplied port photo and add a navy gradient for legibility."""
    try:
        from PIL import Image
    except ImportError:  # pragma: no cover - Pillow is optional
        # No Pillow: use the ready-made picture (gradient already applied); Tk can load PNG itself.
        return assets.photo("login_hero_baked.png")
    src_path = assets.path("login_hero.jpg")
    if not src_path.exists():
        return None
    src = Image.open(src_path).convert("RGB")
    scale = max(width / src.width, height / src.height)
    resized = src.resize((int(src.width * scale) + 1, int(src.height * scale) + 1), Image.LANCZOS)
    left = max(int((resized.width - width) * 0.30), 0)  # keep the ship in frame
    img = resized.crop((left, 0, left + width, height)).convert("RGBA")

    navy = (8, 24, 48)
    gradient = Image.new("RGBA", (width, height))
    px = gradient.load()
    for y in range(height):
        t = y / height
        alpha = int(40 + 215 * max(0.0, (t - 0.38) / 0.62) ** 1.2)
        for x in range(width):
            px[x, y] = navy + (min(alpha, 245),)
    img.alpha_composite(gradient)
    return assets.photo_from_pil(img.convert("RGB"))


class LoginDialog(tk.Toplevel):
    """Split-screen sign-in window: port photo on one side, form on the other."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.logged_in = False
        self.withdraw()
        self.title("Port Management System - Sign in")
        self.resizable(False, False)
        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self._show_password = False
        self._error_text = ""
        self._h = HEIGHT

        self._build()
        center_window(self, WIDTH, self._h)
        self.deiconify()
        self.lift()
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass

        self.bind("<Return>", lambda _e: self._attempt_login())
        self.bind("<Escape>", lambda _e: self._cancel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)

    # ------------------------------------------------------------------ #
    # Layout
    # ------------------------------------------------------------------ #
    def _build(self) -> None:
        for child in self.winfo_children():
            child.destroy()
        self.configure(bg=theme.c("surface"))
        self.columnconfigure(0, weight=0, minsize=HERO_W)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        self._build_hero().grid(row=0, column=0, sticky="nsew")
        self._build_form().grid(row=0, column=1, sticky="nsew")
        rtl.apply(self)
        self.username_entry.focus_entry()
        self._fit_height()

    def _fit_height(self) -> None:
        """Grow the window if the form needs more room (large Windows scaling / Arabic fonts)."""
        self.update_idletasks()
        need = self._box.winfo_reqheight() + 150
        if need > self._h:
            self._h = need
            self.geometry(f"{WIDTH}x{self._h}")
            self._build_hero_refresh()

    def _build_hero_refresh(self) -> None:
        for child in self.winfo_children():
            child.destroy()
        self.columnconfigure(0, weight=0, minsize=HERO_W)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_hero().grid(row=0, column=0, sticky="nsew")
        self._build_form().grid(row=0, column=1, sticky="nsew")
        rtl.apply(self)
        self.username_entry.focus_entry()

    def _build_hero(self) -> tk.Canvas:
        canvas = tk.Canvas(self, width=HERO_W, height=self._h, highlightthickness=0, bd=0,
                           bg=theme.LIGHT["header"])
        self._hero_img = _render_hero(HERO_W, self._h)
        if self._hero_img is not None:
            canvas.create_image(0, 0, image=self._hero_img, anchor="nw")
        rtl_on = i18n.is_rtl()
        x = HERO_W - 38 if rtl_on else 38
        anchor = "ne" if rtl_on else "nw"
        text_anchor = "se" if rtl_on else "sw"

        self._hero_logo = assets.photo("logo_64.png")
        if self._hero_logo is not None:
            canvas.create_image(x, 36, image=self._hero_logo, anchor=anchor)
        canvas.create_text(
            x, self._h - 118, anchor=text_anchor, fill="#ffffff",
            font=theme.font(26, True), text=i18n.t("Port Management System"),
            width=HERO_W - 76, justify="right" if rtl_on else "left",
        )
        canvas.create_text(
            x, self._h - 72, anchor=text_anchor, fill="#c9d6e2", font=theme.font(11),
            text=i18n.t("Ships · Containers · Storage · Customs · Delivery"),
            width=HERO_W - 76, justify="right" if rtl_on else "left",
        )
        canvas.create_text(
            x, self._h - 34, anchor=text_anchor, fill="#9db4d6", font=theme.font(9),
            text=i18n.t("One workflow from the quay to the truck gate."),
            width=HERO_W - 76, justify="right" if rtl_on else "left",
        )
        return canvas

    def _build_form(self) -> tk.Frame:
        pal = theme.palette()
        outer = tk.Frame(self, bg=pal["surface"])

        # top bar: language + theme toggles
        top = tk.Frame(outer, bg=pal["surface"])
        top.pack(fill="x", padx=22, pady=(18, 0))
        self.theme_btn = FlatButton(
            top, text="", icon="sun" if theme.mode() == "dark" else "moon",
            variant="ghost", command=self._toggle_theme, padx=10, pady=6)
        self.theme_btn.pack(side="right")
        self.lang_btn = FlatButton(
            top, text="English" if i18n.is_rtl() else "العربية", icon="globe",
            variant="ghost", command=self._toggle_lang, padx=10, pady=6)
        self.lang_btn.pack(side="right", padx=(0, 6))
        for btn in (self.theme_btn, self.lang_btn):
            btn.configure(bg=pal["surface"], highlightbackground=pal["surface"])

        box = tk.Frame(outer, bg=pal["surface"])
        box.place(relx=0.5, rely=0.5, anchor="center", width=380)

        self._box = box
        tk.Label(box, text="Welcome back", bg=pal["surface"], fg=pal["text_strong"],
                 font=theme.font(22, True)).pack(anchor="w", pady=(0, 2))
        tk.Label(box, text="Sign in to Port Management System", bg=pal["surface"],
                 fg=pal["muted"], font=theme.font(10)).pack(anchor="w", pady=(0, 16))

        tk.Label(box, text="Username", bg=pal["surface"], fg=pal["text"],
                 font=theme.font(9, True)).pack(anchor="w", pady=(0, 4))
        self.username_entry = IconEntry(box, "user", self.username_var)
        self.username_entry.pack(fill="x", pady=(0, 14))

        tk.Label(box, text="Password", bg=pal["surface"], fg=pal["text"],
                 font=theme.font(9, True)).pack(anchor="w", pady=(0, 4))
        self.password_entry = IconEntry(
            box, "lock", self.password_var, show="" if self._show_password else "•",
            trailing=("eye_off" if self._show_password else "eye", self._toggle_password))
        self.password_entry.pack(fill="x", pady=(0, 10))

        self.error_label = tk.Label(
            box, text=self._error_text, bg=pal["surface"], fg=pal["danger"],
            font=theme.font(9), anchor="w", justify="left", wraplength=370)
        self.error_label.pack(fill="x", pady=(0, 8))

        self.signin_btn = FlatButton(
            box, text="Sign in", icon="check", variant="primary", size=11, pady=11,
            command=self._attempt_login)
        self.signin_btn.pack(fill="x")

        tk.Frame(box, bg=pal["border"], height=1).pack(fill="x", pady=(16, 10))
        tk.Label(box, text="Demo accounts (click to fill)", bg=pal["surface"],
                 fg=pal["muted"], font=theme.font(9)).pack(anchor="w", pady=(0, 6))
        chips = tk.Frame(box, bg=pal["surface"])
        chips.pack(fill="x")
        for user, password, label in DEMO_ACCOUNTS:
            chip = FlatButton(
                chips, text=f"{user}  ·  {label}", icon="user", variant="secondary",
                size=9, bold=False, padx=10, pady=5, icon_size=14,
                command=lambda u=user, p=password: self._fill(u, p))
            chip.pack(fill="x", pady=2)

        FlatButton(outer, text="Exit", icon="close", variant="ghost", size=9, padx=10, pady=5,
                   icon_size=14, command=self._cancel).configure(bg=pal["surface"])
        exit_btn = outer.winfo_children()[-1]
        exit_btn.configure(highlightbackground=pal["surface"])
        exit_btn.pack(side="bottom", anchor="e", padx=22, pady=(0, 16))
        return outer

    # ------------------------------------------------------------------ #
    # Interactions
    # ------------------------------------------------------------------ #
    def _toggle_theme(self) -> None:
        theme.set_mode("light" if theme.mode() == "dark" else "dark")
        theme.apply(self.master)
        self._rebuild()

    def _toggle_lang(self) -> None:
        i18n.set_lang("en" if i18n.is_rtl() else "ar")
        self._rebuild()

    def _rebuild(self) -> None:
        self.title("Port Management System - Sign in")
        self._build()

    def _toggle_password(self) -> None:
        self._show_password = not self._show_password
        self.password_entry.entry.configure(show="" if self._show_password else "•")
        self.password_entry.set_trailing_icon("eye_off" if self._show_password else "eye")

    def _fill(self, username: str, password: str) -> None:
        self.username_var.set(username)
        self.password_var.set(password)
        self._set_error("")
        self.signin_btn.focus_set()

    def _set_error(self, message: str) -> None:
        self._error_text = i18n.t(message) if message else ""
        self.error_label.configure(text=message)

    def _attempt_login(self) -> None:
        username = self.username_var.get().strip()
        password = self.password_var.get()
        if not username or not password:
            self._set_error("Enter your username and password.")
            (self.username_entry if not username else self.password_entry).focus_entry()
            return
        self.signin_btn.configure(text="Signing in…")
        self.signin_btn.set_enabled(False)
        self.update_idletasks()
        ok = Session.get().login(username, password)
        if ok:
            self.logged_in = True
            self.destroy()
            return
        self.signin_btn.configure(text="Sign in")
        self.signin_btn.set_enabled(True)
        self._set_error("Invalid username or password.")
        self.password_var.set("")
        self.password_entry.focus_entry()

    def _cancel(self) -> None:
        self.logged_in = False
        self.destroy()
