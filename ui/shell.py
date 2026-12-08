"""Application shell: header bar, sidebar navigation, page stack and status bar."""
from __future__ import annotations

import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import filedialog, messagebox
from typing import Callable, Dict, List, Optional

from . import assets, i18n, icons, rtl, state, tables, theme
from .widgets import Avatar, Badge, FlatButton, NavItem

SIDEBAR_W = 236
SIDEBAR_COLLAPSED_W = 64


@dataclass
class Page:
    key: str
    title: str
    icon: str
    factory: Callable[[tk.Misc], tk.Widget]


class Shell(tk.Frame):
    """Owns the chrome around the module views and switches between them."""

    def __init__(
        self,
        master: tk.Misc,
        pages: List[Page],
        username: str,
        role_label: str,
        read_only: bool,
        on_logout: Callable[[], None],
        on_toggle_theme: Callable[[], None],
        on_toggle_lang: Callable[[], None],
        start_key: Optional[str] = None,
        collapsed: bool = False,
        account_actions: Optional[List[tuple]] = None,
    ) -> None:
        super().__init__(master, bg=theme.c("bg"))
        self.pages = pages
        self.username = username
        self.role_label = role_label
        self.read_only = read_only
        self._on_logout = on_logout
        self._on_theme = on_toggle_theme
        self._on_lang = on_toggle_lang
        self._account_actions = account_actions or []  # [(label, icon, callback), ...]
        self._views: Dict[str, tk.Widget] = {}
        self._nav: Dict[str, NavItem] = {}
        self.current_key: Optional[str] = None
        self.collapsed = collapsed

        self.rowconfigure(1, weight=1)
        self.columnconfigure(1, weight=1)

        self._build_header()
        self._build_sidebar()
        self._build_content()
        self._build_status_bar()

        rtl.apply(self)
        self.show(start_key or pages[0].key)

    # ------------------------------------------------------------------ #
    # Chrome
    # ------------------------------------------------------------------ #
    def _build_header(self) -> None:
        pal = theme.palette()
        header = tk.Frame(self, bg=pal["header"])
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        inner = tk.Frame(header, bg=pal["header"])
        inner.pack(fill="x", padx=18, pady=10)
        self.header = header

        logo = assets.photo("logo_40.png")
        if logo is not None:
            tk.Label(inner, image=logo, bg=pal["header"]).pack(side="left")
        titles = tk.Frame(inner, bg=pal["header"])
        titles.pack(side="left", padx=(12, 0))
        tk.Label(titles, text="Port Management System", bg=pal["header"], fg="#ffffff",
                 font=theme.font(15, True), anchor="w").pack(anchor="w")
        self.page_title = tk.Label(titles, text="", bg=pal["header"], fg=pal["header_text"],
                                   font=theme.font(9), anchor="w")
        self.page_title.pack(anchor="w")

        # right side (packed right-to-left): sign out, language, theme, user chip
        self.logout_btn = FlatButton(inner, text="Sign out", icon="logout", variant="header",
                                     command=self._on_logout, padx=12, pady=6, size=9)
        self.logout_btn.pack(side="right")
        self.lang_btn = FlatButton(inner, text="English" if i18n.is_rtl() else "العربية",
                                   icon="globe", variant="header", command=self._on_lang,
                                   padx=10, pady=6, size=9)
        self.lang_btn.pack(side="right", padx=(0, 8))
        self.theme_btn = FlatButton(inner, text="Light" if theme.mode() == "dark" else "Dark",
                                    icon="sun" if theme.mode() == "dark" else "moon",
                                    variant="header", command=self._on_theme, padx=10,
                                    pady=6, size=9)
        self.theme_btn.pack(side="right", padx=(0, 8))

        for label, icon, callback in self._account_actions:
            FlatButton(inner, text=label, icon=icon, variant="header", command=callback,
                       padx=10, pady=6, size=9).pack(side="right", padx=(0, 8))

        chip = tk.Frame(inner, bg=pal["header"])
        chip.pack(side="right", padx=(0, 18))
        Avatar(chip, self.username).pack(side="left")
        who = tk.Frame(chip, bg=pal["header"])
        who.pack(side="left", padx=(8, 0))
        tk.Label(who, text=self.username, bg=pal["header"], fg="#ffffff",
                 font=theme.font(10, True), anchor="w").pack(anchor="w")
        Badge(who, self.role_label, "notice" if self.read_only else "success").pack(anchor="w")

    def _build_sidebar(self) -> None:
        pal = theme.palette()
        width = SIDEBAR_COLLAPSED_W if self.collapsed else SIDEBAR_W
        side = tk.Frame(self, bg=pal["nav_bg"], width=width)
        side.grid(row=1, column=0, sticky="ns")
        side.grid_propagate(False)
        side.pack_propagate(False)
        self.sidebar = side

        tk.Frame(side, bg=pal["nav_bg"], height=10).pack()
        for index, page in enumerate(self.pages, start=1):
            item = NavItem(side, page.key, page.title, page.icon, self.show,
                           shortcut=f"Ctrl+{index}")
            item.pack(fill="x", pady=1)
            item.set_collapsed(self.collapsed)
            self._nav[page.key] = item

        bottom = tk.Frame(side, bg=pal["nav_bg"])
        bottom.pack(side="bottom", fill="x", pady=10)
        self.collapse_btn = FlatButton(
            bottom, text="" if self.collapsed else "Collapse menu",
            icon="menu", variant="nav", command=self.toggle_sidebar, size=9, bold=False,
            padx=14, pady=8)
        self.collapse_btn.pack(fill="x", padx=6)
        self._sync_collapse_button()

    def _build_content(self) -> None:
        self.content = tk.Frame(self, bg=theme.c("bg"))
        self.content.grid(row=1, column=1, sticky="nsew")
        self.content.rowconfigure(0, weight=1)
        self.content.columnconfigure(0, weight=1)

    def _build_status_bar(self) -> None:
        pal = theme.palette()
        bar = tk.Frame(self, bg=pal["surface"], highlightthickness=1,
                       highlightbackground=pal["border"])
        bar.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.status_var = tk.StringVar()
        self.status_label = tk.Label(bar, textvariable=self.status_var, bg=pal["surface"],
                                     fg=pal["muted"], font=theme.font(9), anchor="w")
        self.status_label.pack(side="left", padx=14, pady=5)
        self.clock_var = tk.StringVar()
        tk.Label(bar, textvariable=self.clock_var, bg=pal["surface"], fg=pal["muted"],
                 font=theme.font(9)).pack(side="right", padx=14)
        self.export_btn = FlatButton(bar, text="Export table (Ctrl+E)", icon="download",
                                     variant="secondary", command=self.export_current,
                                     size=8, padx=10, pady=2)
        self.export_btn.pack(side="right")
        self._tick()

    def export_current(self) -> None:
        """Save the table on screen as CSV."""
        tree = tables.visible_tree(self._views[self.current_key])
        if tree is None:
            self.status_var.set(i18n.t("There is no table on this page to export."))
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile=f"{self.current_key}.csv")
        if not path:
            return
        try:
            count = tables.export(tree, path)
        except OSError as error:
            messagebox.showerror("Export failed", str(error))
            return
        self.status_var.set(i18n.t(f"{count} rows exported."))

    def _tick(self) -> None:
        self.clock_var.set(time.strftime("%Y-%m-%d  %H:%M"))
        self._clock_job = self.after(30_000, self._tick)

    def destroy(self) -> None:
        job = getattr(self, "_clock_job", None)
        if job:
            try:
                self.after_cancel(job)
            except tk.TclError:
                pass
        super().destroy()

    # ------------------------------------------------------------------ #
    # Navigation
    # ------------------------------------------------------------------ #
    def page(self, key: str) -> Page:
        for page in self.pages:
            if page.key == key:
                return page
        raise KeyError(key)

    def view(self, key: str) -> Optional[tk.Widget]:
        return self._views.get(key)

    def show(self, key: str) -> None:
        page = self.page(key)
        fresh = key not in self._views
        if fresh:
            frame = tk.Frame(self.content, bg=theme.c("bg"))
            frame.grid(row=0, column=0, sticky="nsew")
            view = page.factory(frame)
            view.pack(fill="both", expand=True, padx=14, pady=(10, 8))
            tables.enhance(view)
            rtl.apply(frame)
            self._views[key] = frame
            frame._view = view  # type: ignore[attr-defined]
            self._adopt_status(key, frame, view)
        frame = self._views[key]
        frame.tkraise()
        if not fresh:
            self._refresh(frame._view)  # type: ignore[attr-defined]
        self.current_key = key
        for k, item in self._nav.items():
            item.set_active(k == key)
        self.page_title.configure(text=page.title)
        self._update_status()

    # -- one status bar ------------------------------------------------- #
    def _adopt_status(self, key: str, frame: tk.Frame, view: tk.Widget) -> None:
        """Views with their own status line hand it over to the shell's bar."""
        hand_over = getattr(view, "use_external_status", None)
        frame._status = hand_over() if callable(hand_over) else None  # type: ignore[attr-defined]
        if frame._status is not None:  # type: ignore[attr-defined]
            frame._status.trace_add(  # type: ignore[attr-defined]
                "write", lambda *_: self._update_status() if key == self.current_key else None)

    def _update_status(self) -> None:
        frame = self._views[self.current_key]
        var = frame._status  # type: ignore[attr-defined]
        error = False
        if var is None:
            text = ("Read-only access: viewing and filtering only."
                    if self.read_only else "Admin access: all actions are available.")
        else:
            text = var.get()
            error = getattr(frame._view, "status_error", False)  # type: ignore[attr-defined]
        self.status_var.set(i18n.t(text))
        self.status_label.configure(fg=theme.c("danger" if error else "muted"))

    # -- keep typed values across a rebuild ----------------------------- #
    def capture_state(self) -> dict:
        return {key: state.capture(frame._view)  # type: ignore[attr-defined]
                for key, frame in self._views.items()}

    def restore_state(self, saved: dict) -> None:
        current = self.current_key
        for key, values in saved.items():
            self.show(key)
            view = self._views[key]._view  # type: ignore[attr-defined]
            state.restore(view, values, lambda v=view: self._refresh(v))
        self.show(current)

    @staticmethod
    def _refresh(view: tk.Widget) -> None:
        for name in ("refresh", "refresh_all"):
            fn = getattr(view, name, None)
            if callable(fn):
                try:
                    fn()
                except tk.TclError:
                    pass
                return

    def show_next(self, step: int = 1) -> None:
        keys = [p.key for p in self.pages]
        index = (keys.index(self.current_key) + step) % len(keys)
        self.show(keys[index])

    def show_index(self, index: int) -> None:
        if 0 <= index < len(self.pages):
            self.show(self.pages[index].key)

    def toggle_sidebar(self) -> None:
        self.collapsed = not self.collapsed
        self.sidebar.configure(width=SIDEBAR_COLLAPSED_W if self.collapsed else SIDEBAR_W)
        for item in self._nav.values():
            item.set_collapsed(self.collapsed)
        self._sync_collapse_button()

    def _sync_collapse_button(self) -> None:
        """The button must stay visible when collapsed: it is the way back."""
        has_icon = icons.get("menu", theme.c("nav_text"), 16) is not None
        if self.collapsed:
            text = "" if has_icon else icons.glyph("menu")
        else:
            text = i18n.t("Collapse menu")
        self.collapse_btn.configure(text=text, padx=14 if not self.collapsed else 10)

    def refresh_current(self) -> None:
        if self.current_key in self._views:
            self._refresh(self._views[self.current_key]._view)  # type: ignore[attr-defined]
