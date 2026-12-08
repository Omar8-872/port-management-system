from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from ui import i18n, rtl
from core.exceptions import PortManagementError
from core.models import Container, ContainerStatus, ContainerType, Ship, ShipStatus

from .permissions import RolePermissions
from .service import ALLOWED_TRANSITIONS, ContainerService, ShipService

BG = "#eef2f7"
SURFACE = "#ffffff"
NAVY = "#0f2a3d"
ACCENT = "#1d6fa5"
ACCENT_ACTIVE = "#155a87"
TEXT = "#1f2937"
MUTED = "#64748b"
BORDER = "#d6dee8"
ROW_ALT = "#f7f9fc"
DANGER = "#b91c1c"
DANGER_BG = "#fee2e2"
SUCCESS = "#166534"
NOTICE_BG = "#fef3c7"
NOTICE_BORDER = "#f59e0b"
NOTICE_TEXT = "#92400e"

TYPE_LABELS = {
    ContainerType.STANDARD_20FT: "20 ft Standard",
    ContainerType.STANDARD_40FT: "40 ft Standard",
    ContainerType.REEFER: "Reefer",
    ContainerType.HAZARDOUS: "Hazardous",
    ContainerType.OPEN_TOP: "Open Top",
}

STATUS_LABELS = {
    ContainerStatus.AT_SEA: "At Sea",
    ContainerStatus.DOCKED: "Docked",
    ContainerStatus.IN_WAREHOUSE: "In Warehouse",
    ContainerStatus.IN_CUSTOMS: "In Customs",
    ContainerStatus.CLEARED: "Cleared",
    ContainerStatus.DELIVERED: "Delivered",
}

SHIP_STATUS_LABELS = {
    ShipStatus.ACTIVE: "Active",
    ShipStatus.DECOMMISSIONED: "Decommissioned",
    ShipStatus.PENDING: "Pending",
}


def configure_styles(root: tk.Tk) -> None:
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    root.configure(bg=BG)
    style.configure(".", font=("Segoe UI", 10), background=BG, foreground=TEXT)
    style.configure("App.TFrame", background=BG)
    style.configure("Toolbar.TFrame", background=BG)
    style.configure("Card.TFrame", background=SURFACE)
    style.configure("Header.TFrame", background=NAVY)

    style.configure(
        "HeaderTitle.TLabel",
        background=NAVY,
        foreground="#ffffff",
        font=("Segoe UI", 20, "bold"),
    )
    style.configure(
        "HeaderSubtitle.TLabel",
        background=NAVY,
        foreground="#c9d6e2",
        font=("Segoe UI", 10),
    )

    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 9))
    style.configure("Card.TLabel", background=SURFACE, foreground=TEXT)
    style.configure(
        "CardMuted.TLabel",
        background=SURFACE,
        foreground=MUTED,
        font=("Segoe UI", 9),
    )

    style.configure(
        "TButton",
        padding=(12, 6),
        font=("Segoe UI", 9, "bold"),
        background="#e2e8f0",
        foreground=TEXT,
        borderwidth=0,
    )
    style.map(
        "TButton",
        background=[("disabled", "#e2e8f0"), ("active", "#cbd5e1")],
        foreground=[("disabled", "#94a3b8")],
    )
    style.configure("Accent.TButton", background=ACCENT, foreground="#ffffff")
    style.map(
        "Accent.TButton",
        background=[("disabled", "#cbd5e1"), ("active", ACCENT_ACTIVE)],
        foreground=[("disabled", "#64748b")],
    )
    style.configure("Danger.TButton", background=DANGER_BG, foreground=DANGER)
    style.map(
        "Danger.TButton",
        background=[("disabled", "#e2e8f0"), ("active", "#fecaca")],
        foreground=[("disabled", "#94a3b8")],
    )
    style.configure("Ghost.TButton", background=BG, foreground=MUTED)
    style.map(
        "Ghost.TButton",
        background=[("active", "#e2e8f0")],
        foreground=[("active", TEXT)],
    )

    style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure(
        "TNotebook.Tab",
        padding=(18, 9),
        font=("Segoe UI", 10, "bold"),
        background="#dbe4ee",
        foreground="#475569",
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", SURFACE), ("active", "#e8eef5")],
        foreground=[("selected", ACCENT)],
    )

    style.configure(
        "Treeview",
        background=SURFACE,
        fieldbackground=SURFACE,
        foreground=TEXT,
        rowheight=30,
        borderwidth=0,
        font=("Segoe UI", 9),
    )
    style.configure(
        "Treeview.Heading",
        background="#e8eef5",
        foreground="#334155",
        font=("Segoe UI", 9, "bold"),
        padding=(8, 8),
        relief="flat",
    )
    style.map("Treeview.Heading", background=[("active", "#dbe4ee")])
    style.map(
        "Treeview",
        background=[("selected", "#dbeafe")],
        foreground=[("selected", "#1e3a8a")],
    )

    style.configure("TEntry", fieldbackground="#ffffff", padding=6)
    style.configure("TCombobox", fieldbackground="#ffffff", padding=4)


class BaseDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, title: str, heading: str) -> None:
        super().__init__(parent)
        self.title(title)
        self.configure(bg=BG)
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)
        self.result = False

        self._card = tk.Frame(
            self,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        self._card.pack(fill="both", expand=True, padx=16, pady=16)
        self._card.columnconfigure(1, weight=1)

        tk.Label(
            self._card,
            text=heading,
            bg=SURFACE,
            fg=NAVY,
            font=("Segoe UI", 14, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))

        self._row = 1
        self._error = tk.Label(
            self._card,
            text="",
            bg=SURFACE,
            fg=DANGER,
            font=("Segoe UI", 9),
            wraplength=360,
            justify="left",
        )
        self._error.grid(row=90, column=0, columnspan=2, sticky="w", pady=(8, 0))

        self._button_row = ttk.Frame(self._card, style="Card.TFrame")
        self._button_row.grid(
            row=91, column=0, columnspan=2, sticky="e", pady=(16, 0)
        )

    def add_field(self, label: str, widget: tk.Widget) -> None:
        tk.Label(
            self._card,
            text=label,
            bg=SURFACE,
            fg=TEXT,
            font=("Segoe UI", 9),
        ).grid(row=self._row, column=0, sticky="w", pady=5, padx=(0, 16))
        widget.grid(row=self._row, column=1, sticky="ew", pady=5)
        self._row += 1

    def add_buttons(self, save_command: Callable[[], None], save_text: str = "Save") -> None:
        ttk.Button(
            self._button_row,
            text=save_text,
            style="Accent.TButton",
            command=save_command,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(self._button_row, text="Cancel", command=self.destroy).pack(
            side="left"
        )

    def set_error(self, message: str) -> None:
        self._error.config(text=message)

    def center(self) -> None:
        rtl.apply(self)
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = self.master.winfo_rootx() + (self.master.winfo_width() - width) // 2
        y = self.master.winfo_rooty() + (self.master.winfo_height() - height) // 2
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")


class ShipFormDialog(BaseDialog):
    def __init__(
        self,
        parent: tk.Misc,
        ship_service: ShipService,
        ship: Optional[Ship],
        on_saved: Callable[[], None],
    ) -> None:
        heading = "Edit ship details" if ship else "Add a new ship"
        super().__init__(parent, "Edit Ship" if ship else "Add Ship", heading)
        self._ships = ship_service
        self._ship = ship
        self._on_saved = on_saved

        self._ship_id = tk.StringVar(value=ship.ship_id if ship else "")
        self._name = tk.StringVar(value=ship.name if ship else "")
        self._captain = tk.StringVar(value=ship.captain if ship else "")
        self._capacity = tk.StringVar(
            value=str(ship.max_container_capacity) if ship else ""
        )

        id_entry = ttk.Entry(self._card, textvariable=self._ship_id, width=30)
        if ship:
            id_entry.configure(state="disabled")

        self.add_field("Ship ID / IMO", id_entry)
        self.add_field("Ship name", ttk.Entry(self._card, textvariable=self._name, width=30))
        self.add_field(
            "Captain or carrier",
            ttk.Entry(self._card, textvariable=self._captain, width=30),
        )
        self.add_field(
            "Max container capacity",
            ttk.Entry(self._card, textvariable=self._capacity, width=30),
        )
        self.add_buttons(self._save)
        self.center()

    def _save(self) -> None:
        try:
            capacity = int(self._capacity.get().strip())
        except ValueError:
            self.set_error("Capacity must be a whole number.")
            return

        try:
            if self._ship is None:
                self._ships.add_ship(
                    self._ship_id.get().strip(),
                    self._name.get().strip(),
                    self._captain.get().strip(),
                    capacity,
                )
            else:
                self._ships.update_ship(
                    self._ship.ship_id,
                    name=self._name.get().strip(),
                    captain=self._captain.get().strip(),
                    max_container_capacity=capacity,
                )
        except (PortManagementError, ValueError) as error:
            self.set_error(str(error))
            return

        self.result = True
        self.destroy()
        self._on_saved()


class ContainerFormDialog(BaseDialog):
    def __init__(
        self,
        parent: tk.Misc,
        container_service: ContainerService,
        ship_service: ShipService,
        container: Optional[Container],
        on_saved: Callable[[], None],
    ) -> None:
        heading = "Edit container details" if container else "Add a new container"
        super().__init__(
            parent,
            "Edit Container" if container else "Add Container",
            heading,
        )
        self._containers = container_service
        self._ships = ship_service
        self._container = container
        self._on_saved = on_saved

        self._container_id = tk.StringVar(
            value=container.container_id if container else ""
        )
        self._type = tk.StringVar(
            value=i18n.t(TYPE_LABELS[container.container_type]
                         if container
                         else TYPE_LABELS[ContainerType.STANDARD_20FT])
        )
        self._weight = tk.StringVar(value=str(container.weight) if container else "")
        self._status = tk.StringVar(
            value=i18n.t(STATUS_LABELS[container.status]
                         if container
                         else STATUS_LABELS[ContainerStatus.AT_SEA])
        )
        self._ship = tk.StringVar(value=i18n.t("Unassigned"))
        self._ship_options = self._build_ship_options(container)

        id_entry = ttk.Entry(self._card, textvariable=self._container_id, width=30)
        if container:
            id_entry.configure(state="disabled")

        self.add_field("Container ID", id_entry)
        self.add_field(
            "Type",
            ttk.Combobox(
                self._card,
                textvariable=self._type,
                values=[i18n.t(v) for v in TYPE_LABELS.values()],
                state="readonly",
                width=28,
            ),
        )
        self.add_field(
            "Weight (kg)",
            ttk.Entry(self._card, textvariable=self._weight, width=30),
        )
        self.add_field(
            "Status",
            ttk.Combobox(
                self._card,
                textvariable=self._status,
                values=[i18n.t(v) for v in STATUS_LABELS.values()],
                state="readonly",
                width=28,
            ),
        )
        self.add_field(
            "Assigned ship",
            ttk.Combobox(
                self._card,
                textvariable=self._ship,
                values=list(self._ship_options),
                state="readonly",
                width=28,
            ),
        )
        self.add_buttons(self._save)
        self.center()

    def _build_ship_options(self, container: Optional[Container]) -> dict[str, Optional[str]]:
        options: dict[str, Optional[str]] = {i18n.t("Unassigned"): None}
        for ship in self._ships.list_ships():
            if not ship.is_active and (
                container is None or container.ship_id != ship.ship_id
            ):
                continue
            text = (
                f"{ship.ship_id} - {ship.name} "
                f"({ship.current_container_count}/{ship.max_container_capacity})"
            )
            options[text] = ship.ship_id
            if container and container.ship_id == ship.ship_id:
                self._ship.set(text)
        return options

    def _save(self) -> None:
        try:
            weight = float(self._weight.get().strip())
        except ValueError:
            self.set_error("Weight must be a number.")
            return

        selected_type = next(
            item for item, label in TYPE_LABELS.items() if i18n.t(label) == self._type.get()
        )
        selected_status = next(
            item
            for item, label in STATUS_LABELS.items()
            if i18n.t(label) == self._status.get()
        )
        selected_ship = self._ship_options.get(self._ship.get())

        try:
            if self._container is None:
                self._containers.add_container(
                    self._container_id.get().strip(),
                    selected_ship,
                    selected_type,
                    weight,
                    selected_status,
                )
            else:
                changes: dict = {}
                if selected_type != self._container.container_type:
                    changes["container_type"] = selected_type
                if weight != self._container.weight:
                    changes["weight"] = weight
                if selected_status != self._container.status:
                    changes["status"] = selected_status
                if selected_ship != self._container.ship_id:
                    changes["ship_id"] = selected_ship
                if changes:
                    self._containers.update_container(
                        self._container.container_id, **changes
                    )
        except (PortManagementError, ValueError) as error:
            self.set_error(str(error))
            return

        self.result = True
        self.destroy()
        self._on_saved()


class StatusDialog(BaseDialog):
    def __init__(
        self,
        parent: tk.Misc,
        container_service: ContainerService,
        container: Container,
        on_saved: Callable[[], None],
    ) -> None:
        super().__init__(parent, "Change Status", "Change container status")
        self._containers = container_service
        self._container = container
        self._on_saved = on_saved

        allowed = [
            status
            for status in ALLOWED_TRANSITIONS.get(container.status, set())
        ]
        self._options = {i18n.t(STATUS_LABELS[status]): status for status in allowed}
        self._status = tk.StringVar(
            value=next(iter(self._options), "")
        )

        tk.Label(
            self._card,
            text=f"Current status: {STATUS_LABELS[container.status]}",
            bg=SURFACE,
            fg=TEXT,
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))

        self._row = 2
        self.add_field(
            "New status",
            ttk.Combobox(
                self._card,
                textvariable=self._status,
                values=list(self._options),
                state="readonly",
                width=28,
            ),
        )
        self.add_buttons(self._save, "Apply")
        self.center()

    def _save(self) -> None:
        new_status = self._options.get(self._status.get())
        if new_status is None:
            self.set_error("Choose a new status.")
            return
        try:
            self._containers.update_container_status(
                self._container.container_id, new_status
            )
        except PortManagementError as error:
            self.set_error(str(error))
            return

        self.result = True
        self.destroy()
        self._on_saved()


class ShipsContainersView(ttk.Frame):
    def __init__(
        self,
        parent: tk.Misc,
        ship_service: ShipService,
        container_service: ContainerService,
        role: str = "admin",
    ) -> None:
        super().__init__(parent, style="App.TFrame")
        self.ship_service = ship_service
        self.container_service = container_service
        self.permissions = RolePermissions.from_role(role)

        self._status = tk.StringVar(value="Ready.")
        self._search = tk.StringVar()
        self._type_filter = tk.StringVar(value=i18n.t("All types"))
        self._status_filter = tk.StringVar(value=i18n.t("All statuses"))
        self._assign_container = tk.StringVar()
        self._assign_ship = tk.StringVar()
        self._container_options: dict[str, str] = {}
        self._ship_options: dict[str, str] = {}

        self._build()
        self.refresh_all()
        self._show_access_status()

    def _build(self) -> None:
        if self.permissions.is_read_only:
            self._build_read_only_banner()
        self._build_stats()
        self._build_status_bar()

        self._notebook = ttk.Notebook(self)
        self._notebook.pack(fill="both", expand=True)

        self._build_ships_tab()
        self._build_containers_tab()
        self._build_assignments_tab()

    def _build_read_only_banner(self) -> None:
        banner = tk.Frame(
            self,
            bg=NOTICE_BG,
            highlightbackground=NOTICE_BORDER,
            highlightthickness=1,
        )
        banner.pack(fill="x", pady=(0, 10))
        tk.Label(
            banner,
            text=(
                "Read-only mode. Your role can view, search, filter, and refresh, "
                "but only an admin can change data."
            ),
            bg=NOTICE_BG,
            fg=NOTICE_TEXT,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
            padx=12,
            pady=8,
        ).pack(fill="x")

    def _build_stats(self) -> None:
        row = ttk.Frame(self, style="App.TFrame")
        row.pack(fill="x")
        for index in range(4):
            row.columnconfigure(index, weight=1)

        specs = (
            ("ships", "Ships"),
            ("active", "Active ships"),
            ("containers", "Containers"),
            ("assigned", "Assigned containers"),
        )
        self._stat_values: dict[str, tk.StringVar] = {}
        for index, (key, label) in enumerate(specs):
            value = tk.StringVar(value="0")
            self._stat_values[key] = value
            card = tk.Frame(
                row,
                bg=SURFACE,
                highlightbackground=BORDER,
                highlightthickness=1,
                padx=16,
                pady=10,
            )
            card.grid(
                row=0,
                column=index,
                sticky="nsew",
                padx=(0 if index == 0 else 10, 0),
            )
            tk.Label(
                card,
                textvariable=value,
                bg=SURFACE,
                fg=NAVY,
                font=("Segoe UI", 18, "bold"),
            ).pack(anchor="w")
            tk.Label(
                card,
                text=label,
                bg=SURFACE,
                fg=MUTED,
                font=("Segoe UI", 9),
            ).pack(anchor="w")

    def _build_status_bar(self) -> None:
        bar = tk.Frame(
            self,
            bg="#e2e8f0",
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        bar.pack(side="bottom", fill="x", pady=(10, 0))
        self._status_bar = bar
        self.status_error = False
        self._status_label = tk.Label(
            bar,
            textvariable=self._status,
            bg="#e2e8f0",
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
            padx=12,
            pady=6,
        )
        self._status_label.pack(fill="x")

    def _build_ships_tab(self) -> None:
        tab = ttk.Frame(self._notebook, style="App.TFrame", padding=(0, 12, 0, 0))
        self._notebook.add(tab, text="Ships")

        toolbar = ttk.Frame(tab, style="Toolbar.TFrame")
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Button(
            toolbar,
            text="Add ship",
            style="Accent.TButton",
            command=self._add_ship,
            state=self._button_state(self.permissions.can_add_ship),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Edit",
            command=self._edit_ship,
            state=self._button_state(self.permissions.can_edit_ship),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Decommission",
            command=self._decommission_ship,
            state=self._button_state(self.permissions.can_decommission_ship),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Delete",
            style="Danger.TButton",
            command=self._delete_ship,
            state=self._button_state(self.permissions.can_delete_ship),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Reset demo data",
            style="Ghost.TButton",
            command=self._reset_demo_data,
            state=self._button_state(self.permissions.can_reset),
        ).pack(side="right")
        ttk.Button(
            toolbar,
            text="Refresh",
            style="Ghost.TButton",
            command=self._refresh_ships,
        ).pack(side="right", padx=(0, 8))

        table = tk.Frame(
            tab, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1
        )
        table.pack(fill="both", expand=True)
        columns = ("ship_id", "name", "captain", "capacity", "onboard", "status")
        self._ship_tree = ttk.Treeview(
            table, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "ship_id": "Ship ID / IMO",
            "name": "Ship name",
            "captain": "Captain or carrier",
            "capacity": "Capacity",
            "onboard": "On board",
            "status": "Status",
        }
        widths = {
            "ship_id": 150,
            "name": 230,
            "captain": 200,
            "capacity": 100,
            "onboard": 100,
            "status": 140,
        }
        for column in columns:
            self._ship_tree.heading(column, text=headings[column])
            self._ship_tree.column(
                column,
                width=widths[column],
                anchor="w" if column in ("name", "captain") else "center",
            )
        scrollbar = ttk.Scrollbar(
            table, orient="vertical", command=self._ship_tree.yview
        )
        self._ship_tree.configure(yscrollcommand=scrollbar.set)
        self._ship_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._ship_tree.tag_configure("odd", background=ROW_ALT)
        self._ship_tree.bind("<Double-1>", lambda _event: self._edit_ship())

    def _build_containers_tab(self) -> None:
        tab = ttk.Frame(self._notebook, style="App.TFrame", padding=(0, 12, 0, 0))
        self._notebook.add(tab, text="Containers")

        filters = tk.Frame(
            tab,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        filters.pack(fill="x", pady=(0, 10))
        tk.Label(
            filters, text="Search", bg=SURFACE, fg=MUTED, font=("Segoe UI", 9)
        ).grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Entry(filters, textvariable=self._search, width=18).grid(
            row=0, column=1, padx=(0, 16)
        )
        tk.Label(
            filters, text="Type", bg=SURFACE, fg=MUTED, font=("Segoe UI", 9)
        ).grid(row=0, column=2, sticky="w", padx=(0, 6))
        ttk.Combobox(
            filters,
            textvariable=self._type_filter,
            values=[i18n.t(v) for v in ["All types", *TYPE_LABELS.values()]],
            state="readonly",
            width=16,
        ).grid(row=0, column=3, padx=(0, 16))
        tk.Label(
            filters, text="Status", bg=SURFACE, fg=MUTED, font=("Segoe UI", 9)
        ).grid(row=0, column=4, sticky="w", padx=(0, 6))
        ttk.Combobox(
            filters,
            textvariable=self._status_filter,
            values=[i18n.t(v) for v in ["All statuses", *STATUS_LABELS.values()]],
            state="readonly",
            width=16,
        ).grid(row=0, column=5, padx=(0, 16))
        ttk.Button(
            filters,
            text="Apply",
            style="Accent.TButton",
            command=self._refresh_containers,
        ).grid(row=0, column=6, padx=(0, 6))
        ttk.Button(
            filters, text="Clear", style="Ghost.TButton", command=self._clear_filters
        ).grid(row=0, column=7)

        toolbar = ttk.Frame(tab, style="Toolbar.TFrame")
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Button(
            toolbar,
            text="Add container",
            style="Accent.TButton",
            command=self._add_container,
            state=self._button_state(self.permissions.can_add_container),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Edit",
            command=self._edit_container,
            state=self._button_state(self.permissions.can_edit_container),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Change status",
            command=self._change_status,
            state=self._button_state(self.permissions.can_change_status),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Delete",
            style="Danger.TButton",
            command=self._delete_container,
            state=self._button_state(self.permissions.can_delete_container),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Refresh",
            style="Ghost.TButton",
            command=self._refresh_containers,
        ).pack(side="right")

        table = tk.Frame(
            tab, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1
        )
        table.pack(fill="both", expand=True)
        columns = ("container_id", "type", "weight", "limit", "status", "ship")
        self._container_tree = ttk.Treeview(
            table, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "container_id": "Container ID",
            "type": "Type",
            "weight": "Weight (kg)",
            "limit": "Max weight (kg)",
            "status": "Status",
            "ship": "Assigned ship",
        }
        widths = {
            "container_id": 150,
            "type": 150,
            "weight": 120,
            "limit": 140,
            "status": 150,
            "ship": 160,
        }
        for column in columns:
            self._container_tree.heading(column, text=headings[column])
            self._container_tree.column(
                column,
                width=widths[column],
                anchor="w" if column == "ship" else "center",
            )
        scrollbar = ttk.Scrollbar(
            table, orient="vertical", command=self._container_tree.yview
        )
        self._container_tree.configure(yscrollcommand=scrollbar.set)
        self._container_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._container_tree.tag_configure("odd", background=ROW_ALT)
        self._container_tree.bind("<Double-1>", lambda _event: self._edit_container())

    def _build_assignments_tab(self) -> None:
        tab = ttk.Frame(self._notebook, style="App.TFrame", padding=(0, 12, 0, 0))
        self._notebook.add(tab, text="Assignment")

        form = tk.Frame(
            tab,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        form.pack(fill="x", pady=(0, 10))

        tk.Label(
            form,
            text="Unassigned container",
            bg=SURFACE,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Combobox(
            form,
            textvariable=self._assign_container,
            state="readonly" if self.permissions.can_assign else "disabled",
            width=30,
            postcommand=self._refresh_assignment_options,
        ).grid(row=0, column=1, padx=(0, 18))
        self._container_combo = form.grid_slaves(row=0, column=1)[0]

        tk.Label(
            form,
            text="Target ship",
            bg=SURFACE,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).grid(row=0, column=2, sticky="w", padx=(0, 6))
        self._ship_combo = ttk.Combobox(
            form,
            textvariable=self._assign_ship,
            state="readonly" if self.permissions.can_assign else "disabled",
            width=34,
        )
        self._ship_combo.grid(row=0, column=3, padx=(0, 18))

        ttk.Button(
            form,
            text="Assign",
            style="Accent.TButton",
            command=self._assign_selected,
            state=self._button_state(self.permissions.can_assign),
        ).grid(row=0, column=4)

        tk.Label(
            form,
            text=(
                "Select an assignment below to unassign or transfer it."
                if self.permissions.is_admin
                else "Read-only mode. Assignments are visible but cannot be changed."
            ),
            bg=SURFACE,
            fg=MUTED,
            font=("Segoe UI", 9),
        ).grid(row=1, column=0, columnspan=5, sticky="w", pady=(8, 0))

        toolbar = ttk.Frame(tab, style="Toolbar.TFrame")
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Button(
            toolbar,
            text="Unassign selected",
            command=self._unassign_selected,
            state=self._button_state(self.permissions.can_unassign),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Transfer selected",
            command=self._transfer_selected,
            state=self._button_state(self.permissions.can_transfer),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            toolbar,
            text="Refresh",
            style="Ghost.TButton",
            command=self._refresh_assignments,
        ).pack(side="right")

        table = tk.Frame(
            tab, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1
        )
        table.pack(fill="both", expand=True)
        columns = ("container_id", "type", "status", "ship_id", "ship_name")
        self._assignment_tree = ttk.Treeview(
            table, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "container_id": "Container ID",
            "type": "Type",
            "status": "Status",
            "ship_id": "Ship ID",
            "ship_name": "Ship name",
        }
        widths = {
            "container_id": 150,
            "type": 150,
            "status": 160,
            "ship_id": 150,
            "ship_name": 240,
        }
        for column in columns:
            self._assignment_tree.heading(column, text=headings[column])
            self._assignment_tree.column(
                column,
                width=widths[column],
                anchor="w" if column == "ship_name" else "center",
            )
        scrollbar = ttk.Scrollbar(
            table, orient="vertical", command=self._assignment_tree.yview
        )
        self._assignment_tree.configure(yscrollcommand=scrollbar.set)
        self._assignment_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self._assignment_tree.tag_configure("odd", background=ROW_ALT)

    def refresh_all(self) -> None:
        self._refresh_stats()
        self._refresh_ships()
        self._refresh_containers()
        self._refresh_assignments()

    def _refresh_stats(self) -> None:
        ships = self.ship_service.list_ships()
        containers = self.container_service.list_containers()
        active = sum(1 for ship in ships if ship.status == ShipStatus.ACTIVE)
        assigned = sum(1 for container in containers if container.ship_id is not None)
        self._stat_values["ships"].set(str(len(ships)))
        self._stat_values["active"].set(str(active))
        self._stat_values["containers"].set(str(len(containers)))
        self._stat_values["assigned"].set(str(assigned))

    def _refresh_ships(self) -> None:
        tree = self._ship_tree
        tree.delete(*tree.get_children())
        for index, ship in enumerate(self.ship_service.list_ships()):
            tree.insert(
                "",
                "end",
                values=(
                    ship.ship_id,
                    ship.name,
                    ship.captain,
                    ship.max_container_capacity,
                    ship.current_container_count,
                    SHIP_STATUS_LABELS[ship.status],
                ),
                tags=("odd",) if index % 2 else (),
            )

    def _refresh_containers(self) -> None:
        tree = self._container_tree
        tree.delete(*tree.get_children())
        search = self._search.get().strip().upper()
        type_filter = self._type_filter.get()
        status_filter = self._status_filter.get()

        for index, container in enumerate(self.container_service.list_containers()):
            type_text = TYPE_LABELS[container.container_type]
            status_text = STATUS_LABELS[container.status]
            if search and search not in container.container_id.upper():
                continue
            if type_filter != i18n.t("All types") and i18n.t(type_text) != type_filter:
                continue
            if status_filter != i18n.t("All statuses") and i18n.t(status_text) != status_filter:
                continue
            tree.insert(
                "",
                "end",
                values=(
                    container.container_id,
                    type_text,
                    f"{container.weight:,.0f}",
                    f"{container.max_weight:,.0f}",
                    status_text,
                    container.ship_id or "Unassigned",
                ),
                tags=("odd",) if index % 2 else (),
            )

    def _refresh_assignment_options(self) -> None:
        self._container_options = {}
        for container in self.container_service.list_containers():
            if container.ship_id is not None:
                continue
            text = (
                f"{container.container_id} - "
                f"{i18n.t(TYPE_LABELS[container.container_type])} - "
                f"{i18n.t(STATUS_LABELS[container.status])}"
            )
            self._container_options[text] = container.container_id
        containers = list(self._container_options)
        self._container_combo.configure(values=containers)
        if self._assign_container.get() not in containers:
            self._assign_container.set("")

        self._ship_options = {}
        for ship in self.ship_service.list_ships():
            if not ship.is_active or ship.is_full:
                continue
            text = (
                f"{ship.ship_id} - {ship.name} "
                f"({ship.current_container_count}/{ship.max_container_capacity})"
            )
            self._ship_options[text] = ship.ship_id
        ships = list(self._ship_options)
        self._ship_combo.configure(values=ships)
        if self._assign_ship.get() not in ships:
            self._assign_ship.set("")

    def _refresh_assignments(self) -> None:
        assets = self._assignment_tree
        assets.delete(*assets.get_children())
        ships = {ship.ship_id: ship for ship in self.ship_service.list_ships()}
        for index, container in enumerate(self.container_service.list_containers()):
            if container.ship_id is None:
                continue
            ship = ships.get(container.ship_id)
            assets.insert(
                "",
                "end",
                values=(
                    container.container_id,
                    TYPE_LABELS[container.container_type],
                    STATUS_LABELS[container.status],
                    container.ship_id,
                    ship.name if ship else "Missing ship",
                ),
                tags=("odd",) if index % 2 else (),
            )
        self._refresh_assignment_options()

    def _clear_filters(self) -> None:
        self._search.set("")
        self._type_filter.set(i18n.t("All types"))
        self._status_filter.set(i18n.t("All statuses"))
        self._refresh_containers()

    def _selected(self, tree: ttk.Treeview) -> Optional[str]:
        selection = tree.selection()
        if not selection:
            return None
        return str(tree.item(selection[0], "values")[0])

    def _button_state(self, allowed: bool) -> str:
        return "normal" if allowed else "disabled"

    def _show_access_status(self) -> None:
        if self.permissions.is_admin:
            self._set_status("Admin mode. All actions are available.")
        else:
            self._status.set("Read-only mode. You can view, filter, and refresh.")
            self._status_label.config(fg=MUTED)

    def _require_permission(self, allowed: bool, action: str) -> bool:
        if allowed:
            return True
        self._set_status(
            f"Read-only mode: only an admin can {action}.",
            error=True,
        )
        return False

    def use_external_status(self) -> tk.StringVar:
        self._status_bar.pack_forget()
        return self._status

    def _set_status(self, message: str, error: bool = False) -> None:
        self.status_error = error
        self._status.set(message)
        self._status_label.config(fg=DANGER if error else SUCCESS)

    def _show_error(self, error: Exception) -> None:
        messagebox.showerror("Operation failed", str(error))
        self._set_status(str(error), error=True)

    def _add_ship(self) -> None:
        if not self._require_permission(self.permissions.can_add_ship, "add ships"):
            return
        ShipFormDialog(self, self.ship_service, None, self._after_ship_saved)

    def _after_ship_saved(self) -> None:
        self.refresh_all()
        self._set_status("Ship saved.")

    def _edit_ship(self) -> None:
        if not self._require_permission(self.permissions.can_edit_ship, "edit ships"):
            return
        ship_id = self._selected(self._ship_tree)
        if ship_id is None:
            self._set_status("Select a ship first.", error=True)
            return
        ship = self.ship_service.get_ship(ship_id)
        if ship is None:
            self.refresh_all()
            return
        ShipFormDialog(self, self.ship_service, ship, self._after_ship_saved)

    def _decommission_ship(self) -> None:
        if not self._require_permission(
            self.permissions.can_decommission_ship, "decommission ships"
        ):
            return
        ship_id = self._selected(self._ship_tree)
        if ship_id is None:
            self._set_status("Select a ship first.", error=True)
            return
        if not messagebox.askyesno(
            "Decommission ship", f"Decommission ship '{ship_id}'?"
        ):
            return
        try:
            self.ship_service.decommission_ship(ship_id)
        except PortManagementError as error:
            self._show_error(error)
            return
        self.refresh_all()
        self._set_status(f"Ship '{ship_id}' decommissioned.")

    def _delete_ship(self) -> None:
        if not self._require_permission(self.permissions.can_delete_ship, "delete ships"):
            return
        ship_id = self._selected(self._ship_tree)
        if ship_id is None:
            self._set_status("Select a ship first.", error=True)
            return
        if not messagebox.askyesno(
            "Delete ship", f"Delete ship '{ship_id}' permanently?"
        ):
            return
        try:
            self.ship_service.remove_ship(ship_id)
        except PortManagementError as error:
            self._show_error(error)
            return
        self.refresh_all()
        self._set_status(f"Ship '{ship_id}' deleted.")

    def _add_container(self) -> None:
        if not self._require_permission(
            self.permissions.can_add_container, "add containers"
        ):
            return
        ContainerFormDialog(
            self,
            self.container_service,
            self.ship_service,
            None,
            self._after_container_saved,
        )

    def _after_container_saved(self) -> None:
        self.refresh_all()
        self._set_status("Container saved.")

    def _edit_container(self) -> None:
        if not self._require_permission(
            self.permissions.can_edit_container, "edit containers"
        ):
            return
        container_id = self._selected(self._container_tree)
        if container_id is None:
            self._set_status("Select a container first.", error=True)
            return
        container = self.container_service.get_container(container_id)
        if container is None:
            self.refresh_all()
            return
        ContainerFormDialog(
            self,
            self.container_service,
            self.ship_service,
            container,
            self._after_container_saved,
        )

    def _change_status(self) -> None:
        if not self._require_permission(
            self.permissions.can_change_status, "change container status"
        ):
            return
        container_id = self._selected(self._container_tree)
        if container_id is None:
            self._set_status("Select a container first.", error=True)
            return
        container = self.container_service.get_container(container_id)
        if container is None:
            self.refresh_all()
            return
        if not ALLOWED_TRANSITIONS.get(container.status, set()):
            self._set_status(
                f"{container_id} has no further status changes.", error=True
            )
            return
        StatusDialog(
            self,
            self.container_service,
            container,
            self._after_status_changed,
        )

    def _after_status_changed(self) -> None:
        self.refresh_all()
        self._set_status("Container status updated.")

    def _delete_container(self) -> None:
        if not self._require_permission(
            self.permissions.can_delete_container, "delete containers"
        ):
            return
        container_id = self._selected(self._container_tree)
        if container_id is None:
            self._set_status("Select a container first.", error=True)
            return
        if not messagebox.askyesno(
            "Delete container",
            f"Delete container '{container_id}' permanently?",
        ):
            return
        try:
            self.container_service.remove_container(container_id)
        except PortManagementError as error:
            self._show_error(error)
            return
        self.refresh_all()
        self._set_status(f"Container '{container_id}' deleted.")

    def _assign_selected(self) -> None:
        if not self._require_permission(
            self.permissions.can_assign, "assign containers"
        ):
            return
        container_id = self._container_options.get(self._assign_container.get())
        ship_id = self._ship_options.get(self._assign_ship.get())
        if container_id is None or ship_id is None:
            self._set_status(
                "Choose an unassigned container and an active ship.", error=True
            )
            return
        try:
            self.container_service.assign_container_to_ship(container_id, ship_id)
        except PortManagementError as error:
            self._show_error(error)
            return
        self.refresh_all()
        self._set_status(f"Container '{container_id}' assigned to '{ship_id}'.")

    def _unassign_selected(self) -> None:
        if not self._require_permission(
            self.permissions.can_unassign, "unassign containers"
        ):
            return
        container_id = self._selected(self._assignment_tree)
        if container_id is None:
            self._set_status("Select an assignment first.", error=True)
            return
        try:
            self.container_service.unassign_container(container_id)
        except PortManagementError as error:
            self._show_error(error)
            return
        self.refresh_all()
        self._set_status(f"Container '{container_id}' unassigned.")

    def _transfer_selected(self) -> None:
        if not self._require_permission(
            self.permissions.can_transfer, "transfer containers"
        ):
            return
        container_id = self._selected(self._assignment_tree)
        ship_id = self._ship_options.get(self._assign_ship.get())
        if container_id is None or ship_id is None:
            self._set_status(
                "Select an assignment and a target ship first.", error=True
            )
            return
        try:
            self.container_service.transfer_container_to_ship(container_id, ship_id)
        except PortManagementError as error:
            self._show_error(error)
            return
        self.refresh_all()
        self._set_status(f"Container '{container_id}' transferred to '{ship_id}'.")

    def _reset_demo_data(self) -> None:
        if not self._require_permission(self.permissions.can_reset, "reset demo data"):
            return
        if not messagebox.askyesno(
            "Reset demo data",
            "Clear all ships and containers and reload the sample data?",
        ):
            return
        self.container_service.reset()
        self.ship_service.reset()
        self.refresh_all()
        self._set_status("Demo data restored.")
