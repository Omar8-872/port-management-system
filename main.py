from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import messagebox

import ui
from ui import i18n, theme
from ui.shell import Page, Shell

# ---------------------------------------------------------------------------
# Authentication / session
# ---------------------------------------------------------------------------
from modules.auth.models import Session, User
from modules.auth import admin_panel
from modules.auth.views import LoginDialog

# ---------------------------------------------------------------------------
# Role #2: Ships & Containers (core domain, unchanged)
# ---------------------------------------------------------------------------
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)
from modules.ships_containers.service import ContainerService, ShipService
from modules.ships_containers.views import ShipsContainersView

# ---------------------------------------------------------------------------
# Role #3: Storage Management (integrated from team deliverable)
# ---------------------------------------------------------------------------
from modules.storage_management.repository import InMemoryStorageRepository
from core import sqlite_store
from modules.storage_management.service import StorageManagementService
from modules.storage_management.views import StorageManagementView

# ---------------------------------------------------------------------------
# Customs (integrated from team deliverable)
# ---------------------------------------------------------------------------
from modules.customs.database import Database as CustomsDatabase
from modules.customs.port_link import PortLink, link_demo_data
from modules.customs.database import seed_all_demo
from modules.customs.service import CustomsService
from modules.customs.views import CustomsView

# ---------------------------------------------------------------------------
# Home dashboard
# ---------------------------------------------------------------------------
from modules.dashboard.views import DashboardView

# ---------------------------------------------------------------------------
# Database reports / overview
# ---------------------------------------------------------------------------
from modules.database_reports.overview import OverviewService
from modules.database_reports.views import ReportsView

# ---------------------------------------------------------------------------
# Delivery / truck exit workflow
# ---------------------------------------------------------------------------
from modules.delivery_testing.delivery import DeliveryService
from modules.delivery_testing.views import DeliveryView


class PortManagementApp(tk.Tk):
    """Integrated, role-aware desktop application."""

    def __init__(self) -> None:
        super().__init__()
        self.withdraw()  # hide until authentication succeeds
        self.logged_out = False
        self.shell: Shell | None = None
        self.title("Port Management System")
        self.geometry("1280x820")
        self.minsize(1100, 700)
        ui.init(self)

        if not self._authenticate():
            self.destroy()
            return

        self._build_services()
        self._build_shell()
        self._center()
        self.deiconify()
        self._bind_shortcuts()

    def _center(self) -> None:
        self.update_idletasks()
        w, h = 1280, 820
        x = max((self.winfo_screenwidth() - w) // 2, 0)
        y = max((self.winfo_screenheight() - h) // 2 - 20, 0)
        self.geometry(f"{w}x{h}+{x}+{y}")

    # ------------------------------------------------------------------ #
    # Authentication
    # ------------------------------------------------------------------ #
    def _authenticate(self) -> bool:
        session = Session.get()
        env_role = os.environ.get("PORT_ROLE")

        if env_role:
            role = env_role.strip().lower()
            role = {"manager": "admin", "officer": "user"}.get(role, role)
            if role not in ("admin", "user"):
                role = "admin"
            session.user = User(f"env-{role}", role)
            session.access = session.user.permissions()
            return True

        dialog = LoginDialog(self)
        self.wait_window(dialog)
        return dialog.logged_in and session.user is not None

    # ------------------------------------------------------------------ #
    # Shared services
    # ------------------------------------------------------------------ #
    def _build_services(self) -> None:
        session = Session.get()
        self.session = session
        self.user = session.user
        self.access = session.access
        assert self.user is not None and self.access is not None

        # Persistence: with PORT_DB_FILE set (main() sets it) everything is stored in
        # SQLite and survives a restart; without it (tests) data stays in memory.
        if getattr(self, "db_conn", None) is None and os.environ.get("PORT_DB_FILE"):
            self.db_conn = sqlite_store.open_db()
        conn = getattr(self, "db_conn", None)

        # Ships & Containers
        if conn is not None:
            self.ship_repository = sqlite_store.SqliteShipRepository(conn, extras=True)
            self.container_repository = sqlite_store.SqliteContainerRepository(conn, extras=True)
        else:
            self.ship_repository = InMemoryShipRepository()
            self.container_repository = InMemoryContainerRepository()
        self.ship_service = ShipService(self.ship_repository)
        self.container_service = ContainerService(
            self.container_repository, self.ship_repository
        )

        # Storage Management
        self.storage_repository = (sqlite_store.SqliteStorageRepository(conn)
                                   if conn is not None else InMemoryStorageRepository())
        self.storage_service = StorageManagementService(
            self.storage_repository, self.container_service
        )
        self._seed_storage_locations()

        # Customs
        if session.customs_db is None:
            session.customs_db = CustomsDatabase(
                os.environ.get("PORT_CUSTOMS_DB") or ":memory:")
            seed_all_demo(session.customs_db)
        self.customs_db = session.customs_db
        self.customs_service = session.customs_service or CustomsService(
            self.customs_db
        )
        # Customs decisions now move the matching port container (status + storage).
        self.customs_service.port_link = PortLink(
            self.container_service, self.storage_service)
        link_demo_data(self.customs_db, self.customs_service.port_link)

        # Delivery workflow
        self.delivery_service = DeliveryService(self.container_repository, conn)

        # Reports
        self.overview_service = OverviewService(
            ship_repository=self.ship_repository,
            container_repository=self.container_repository,
            storage_service=self.storage_service,
            customs_service=self.customs_service,
        )

    def _seed_storage_locations(self) -> None:
        defaults = (
            ("DRY-01", "Dry cargo", 50, 1_000_000, False),
            ("COLD-01", "Refrigerated", 20, 500_000, True),
            ("HAZ-01", "Hazardous", 10, 300_000, False),
        )
        for location_id, zone, slots, weight, refrigerated in defaults:
            try:
                self.storage_service.add_location(
                    location_id, zone, slots, weight, refrigerated
                )
            except Exception:
                # Location already exists (e.g. service was reused) – safe to skip.
                pass

    # ------------------------------------------------------------------ #
    # Shell
    # ------------------------------------------------------------------ #
    def _pages(self) -> list[Page]:
        role = self.access.role
        return [
            Page("dashboard", "Dashboard", "home",
                 lambda parent: DashboardView(
                     parent, self.overview_service, self.storage_service,
                     self.customs_service)),
            Page("ships", "Ships & Containers", "ship",
                 lambda parent: ShipsContainersView(
                     parent, self.ship_service, self.container_service, role=role)),
            Page("storage", "Storage Management", "warehouse",
                 lambda parent: StorageManagementView(
                     parent, self.storage_service, role=role, show_header=False)),
            Page("customs", "Customs", "customs",
                 lambda parent: CustomsView(
                     parent, self.customs_service,
                     username=self.user.username, role=role)),
            Page("reports", "Database Reports", "reports",
                 lambda parent: ReportsView(parent, self.overview_service)),
            Page("delivery", "Delivery Testing", "delivery",
                 lambda parent: DeliveryView(parent, self.delivery_service, role=role)),
        ]

    def _build_shell(self, start_key: str | None = None, collapsed: bool = False) -> None:
        read_only = self.access.is_read_only
        self.shell = Shell(
            self,
            self._pages(),
            username=self.user.username,
            role_label="Read-only" if read_only else "Admin",
            read_only=read_only,
            on_logout=self._logout,
            on_toggle_theme=self.toggle_theme,
            on_toggle_lang=self.toggle_language,
            start_key=start_key,
            collapsed=collapsed,
            account_actions=self._account_actions(),
        )
        self.shell.pack(fill="both", expand=True)

    def _account_actions(self) -> list:
        """One header button: Admin (users, permissions, backup, audit, password) or,
        for people without admin permissions, Account (just their password)."""
        svc, user = self.customs_service, self.user
        label = admin_panel.button_label(svc, user)
        return [(label, "user", lambda: admin_panel.open_panel(
            self, svc, user, ops_conn=getattr(self, "db_conn", None),
            on_restored=self._after_restore))]

    def _after_restore(self) -> None:
        """A backup was restored: drop cached views so every screen reads the new data."""
        self._rebuild_shell()

    def _rebuild_shell(self) -> None:
        """Re-create the whole UI (theme/language change) without losing data or page."""
        if getattr(self, "_rebuilding", False):
            return  # a repeated shortcut arrived while values are being restored
        self._rebuilding = True
        try:
            self._do_rebuild()
        finally:
            self._rebuilding = False

    def _do_rebuild(self) -> None:
        key = self.shell.current_key if self.shell else None
        collapsed = self.shell.collapsed if self.shell else False
        saved = {}
        if self.shell is not None:
            saved = self.shell.capture_state()
            self.shell.destroy()
        theme.apply(self)
        self.title(i18n.t("Port Management System"))
        self._build_shell(start_key=key, collapsed=collapsed)
        self.shell.restore_state(saved)

    def toggle_theme(self) -> None:
        theme.set_mode("light" if theme.mode() == "dark" else "dark")
        self._rebuild_shell()

    def toggle_language(self) -> None:
        i18n.set_lang("en" if i18n.is_rtl() else "ar")
        self._rebuild_shell()

    def _bind_shortcuts(self) -> None:
        for number in range(1, 10):
            self.bind(f"<Control-Key-{number}>", lambda _e, n=number: self.shell.show_index(n - 1))
        self.bind("<Control-Tab>", lambda _e: self.shell.show_next(1))
        self.bind("<Control-Shift-Tab>", lambda _e: self.shell.show_next(-1))
        self.bind("<Control-ISO_Left_Tab>", lambda _e: self.shell.show_next(-1))
        self.bind("<F5>", lambda _e: self.shell.refresh_current())
        self.bind("<Control-e>", lambda _e: self.shell.export_current())
        self.bind("<Control-b>", lambda _e: self.shell.toggle_sidebar())  # collapse / restore menu
        self.bind("<Control-d>", lambda _e: self.toggle_theme())
        self.bind("<Control-l>", lambda _e: self.toggle_language())

    # ------------------------------------------------------------------ #
    # Session control
    # ------------------------------------------------------------------ #
    def _logout(self) -> None:
        if not messagebox.askyesno(
            "Sign out", "Sign out and return to the login screen?"
        ):
            return
        self.session.logout()
        self.logged_out = True
        self.destroy()


def _enable_hidpi() -> None:
    """Crisp text on Windows high-DPI screens (no-op elsewhere)."""
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def _setup_data_dir() -> None:
    """Keep every database under ./data (override with PORT_DB_FILE / PORT_CUSTOMS_DB)."""
    from pathlib import Path

    data = Path(__file__).resolve().parent / "data"
    data.mkdir(exist_ok=True)
    os.environ.setdefault("PORT_DB_FILE", str(data / "port.db"))
    os.environ.setdefault("PORT_CUSTOMS_DB", str(data / "customs.db"))


def main() -> None:
    _setup_data_dir()
    _enable_hidpi()
    while True:
        app = PortManagementApp()
        app.mainloop()
        if not app.logged_out:
            break


if __name__ == "__main__":
    main()
