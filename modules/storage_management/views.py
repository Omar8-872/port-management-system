from __future__ import annotations

import tkinter as tk
from datetime import timezone
from tkinter import messagebox, ttk
from typing import Callable

from ui import i18n, rtl
from core.exceptions import PortManagementError
from .models import InventoryRecord, LocationSummary, StorageActivity
from .service import StorageManagementService

BG = "#f3f6fa"
PANEL = "#ffffff"
NAVY = "#173a5e"
TEAL = "#087f8c"
INK = "#1d2939"
MUTED = "#667085"
BORDER = "#d7e0ea"
RED = "#b42318"


def configure_storage_styles(root: tk.Misc) -> None:
    root.configure(bg=BG)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure("TFrame", background=BG)
    style.configure("Panel.TFrame", background=PANEL)
    style.configure("TLabel", background=BG, foreground=INK, font=("Segoe UI", 10))
    style.configure(
        "Panel.TLabel", background=PANEL, foreground=INK, font=("Segoe UI", 10)
    )
    style.configure(
        "Title.TLabel",
        background=NAVY,
        foreground="#ffffff",
        font=("Segoe UI", 21, "bold"),
    )
    style.configure(
        "Subtitle.TLabel",
        background=NAVY,
        foreground="#dbe7f2",
        font=("Segoe UI", 10),
    )
    style.configure(
        "MetricTitle.TLabel",
        background=PANEL,
        foreground=MUTED,
        font=("Segoe UI", 9),
    )
    style.configure(
        "MetricValue.TLabel",
        background=PANEL,
        foreground=NAVY,
        font=("Segoe UI", 19, "bold"),
    )
    style.configure("TButton", padding=(11, 7), font=("Segoe UI", 9, "bold"))
    style.configure(
        "Accent.TButton",
        background=TEAL,
        foreground="#ffffff",
        borderwidth=0,
    )
    style.map(
        "Accent.TButton",
        background=[("active", "#066a75"), ("disabled", "#a8c8cc")],
        foreground=[("disabled", "#ffffff")],
    )
    style.configure(
        "TNotebook", background=BG, borderwidth=0, tabmargins=(0, 3, 0, 0)
    )
    style.configure(
        "TNotebook.Tab",
        padding=(16, 9),
        background="#e7edf4",
        foreground=NAVY,
        font=("Segoe UI", 9, "bold"),
    )
    style.map("TNotebook.Tab", background=[("selected", PANEL)])
    style.configure(
        "Treeview",
        rowheight=29,
        background=PANEL,
        fieldbackground=PANEL,
        foreground=INK,
        font=("Segoe UI", 9),
    )
    style.configure(
        "Treeview.Heading",
        background="#eaf0f6",
        foreground=NAVY,
        padding=(8, 7),
        font=("Segoe UI", 9, "bold"),
    )
    style.map("Treeview", background=[("selected", "#d8edf0")])
    style.configure("TCombobox", padding=5, arrowsize=13)
    style.configure("Status.TLabel", background=BG, foreground=MUTED)
    style.configure("ErrorStatus.TLabel", background=BG, foreground=RED)


class StorageManagementView(ttk.Frame):
    def __init__(
        self,
        master: tk.Misc,
        storage_service: StorageManagementService,
        role: str = "admin",
        show_header: bool = True,
    ) -> None:
        super().__init__(master, padding=0)
        self._show_header = show_header
        self.status_error = False
        self.storage_service = storage_service
        self.role = role
        self.is_admin = role == "admin"
        self._location_options: dict[str, str] = {}
        self._container_options: dict[str, str] = {}
        self._status_var = tk.StringVar(value="Ready")
        self._inventory_filter = tk.StringVar()

        if show_header:
            self._build_header()
        self._build_metrics()
        self._build_notebook()
        self._status_label = ttk.Label(
            self, textvariable=self._status_var, style="Status.TLabel"
        )
        self._status_label.pack(
            fill="x", padx=3, pady=(7, 1), anchor="w"
        )
        self.refresh_all()

    def _build_header(self) -> None:
        header = tk.Frame(self, bg=NAVY)
        header.pack(fill="x")
        inner = tk.Frame(header, bg=NAVY)
        inner.pack(fill="x", padx=22, pady=17)
        ttk.Label(
            inner,
            text="Storage management",
            style="Title.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            inner,
            text=f"Role #3  |  Warehouse allocation and inventory  |  {self.role.title()} access",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(3, 0))

    def _build_metrics(self) -> None:
        cards = ttk.Frame(self)
        side = 18 if self._show_header else 0
        cards.pack(fill="x", padx=side, pady=(15 if self._show_header else 0, 11))
        self._metric_vars = {
            "containers": tk.StringVar(value="0"),
            "locations": tk.StringVar(value="0"),
            "free_slots": tk.StringVar(value="0"),
            "weight": tk.StringVar(value="0 kg"),
        }
        descriptions = (
            ("containers", "Containers in storage"),
            ("locations", "Active storage locations"),
            ("free_slots", "Available slots"),
            ("weight", "Current stored weight"),
        )
        for index, (key, caption) in enumerate(descriptions):
            cards.columnconfigure(index, weight=1, uniform="metric")
            card = ttk.Frame(cards, style="Panel.TFrame", padding=(13, 10))
            card.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 8, 0))
            ttk.Label(card, text=caption, style="MetricTitle.TLabel").pack(anchor="w")
            ttk.Label(card, textvariable=self._metric_vars[key], style="MetricValue.TLabel").pack(
                anchor="w", pady=(3, 0)
            )

    def _build_notebook(self) -> None:
        self._notebook = ttk.Notebook(self)
        self._notebook.pack(fill="both", expand=True,
                            padx=18 if self._show_header else 0, pady=(0, 7))

        self._allocation_tab = ttk.Frame(self._notebook, padding=14)
        self._inventory_tab = ttk.Frame(self._notebook, padding=14)
        self._activity_tab = ttk.Frame(self._notebook, padding=14)
        self._notebook.add(self._allocation_tab, text="Locations and allocation")
        self._notebook.add(self._inventory_tab, text="Inventory")
        self._notebook.add(self._activity_tab, text="Activity history")

        self._build_allocation_tab()
        self._build_inventory_tab()
        self._build_activity_tab()

    def _build_allocation_tab(self) -> None:
        self._allocation_tab.columnconfigure(0, weight=3)
        self._allocation_tab.columnconfigure(1, weight=2)
        self._allocation_tab.rowconfigure(1, weight=1)

        heading = ttk.Frame(self._allocation_tab)
        heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 9))
        ttk.Label(
            heading,
            text="Storage capacity",
            font=("Segoe UI", 13, "bold"),
        ).pack(side="left")
        self._add_location_button = ttk.Button(
            heading,
            text="Add location",
            command=self._add_location,
        )
        self._add_location_button.pack(side="right")
        ttk.Button(heading, text="Refresh", command=self.refresh_all).pack(
            side="right", padx=(0, 8)
        )

        table_panel = ttk.Frame(self._allocation_tab, style="Panel.TFrame", padding=8)
        table_panel.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        self._location_tree = self._tree(
            table_panel,
            columns=("location", "zone", "occupancy", "weight", "mode"),
            headings=("Location", "Zone", "Slots", "Weight", "Storage"),
            widths=(125, 125, 105, 125, 130),
        )

        allocation_panel = ttk.Frame(self._allocation_tab, style="Panel.TFrame", padding=15)
        allocation_panel.grid(row=1, column=1, sticky="nsew")
        ttk.Label(
            allocation_panel,
            text="Allocate a container",
            style="Panel.TLabel",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            allocation_panel,
            text="Only docked or already warehoused containers without a ship assignment are listed.",
            style="Panel.TLabel",
            foreground=MUTED,
            wraplength=300,
        ).pack(anchor="w", pady=(5, 12))

        ttk.Label(allocation_panel, text="Container", style="Panel.TLabel").pack(anchor="w")
        self._container_var = tk.StringVar()
        self._container_combo = ttk.Combobox(
            allocation_panel,
            textvariable=self._container_var,
            state="readonly",
        )
        self._container_combo.pack(fill="x", pady=(4, 11))

        ttk.Label(allocation_panel, text="Storage location", style="Panel.TLabel").pack(
            anchor="w"
        )
        self._location_var = tk.StringVar()
        self._location_combo = ttk.Combobox(
            allocation_panel,
            textvariable=self._location_var,
            state="readonly",
        )
        self._location_combo.pack(fill="x", pady=(4, 13))
        self._allocate_button = ttk.Button(
            allocation_panel,
            text="Allocate container",
            style="Accent.TButton",
            command=self._allocate,
        )
        self._allocate_button.pack(fill="x")
        ttk.Label(
            allocation_panel,
            text="Capacity, weight, refrigerated cargo, and hazardous cargo rules are checked before saving.",
            style="Panel.TLabel",
            foreground=MUTED,
            wraplength=300,
        ).pack(anchor="w", pady=(14, 0))
        self._apply_role_controls()

    def _build_inventory_tab(self) -> None:
        self._inventory_tab.columnconfigure(0, weight=1)
        self._inventory_tab.rowconfigure(1, weight=1)
        toolbar = ttk.Frame(self._inventory_tab)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 9))
        ttk.Label(toolbar, text="Warehouse inventory", font=("Segoe UI", 13, "bold")).pack(
            side="left"
        )
        ttk.Label(toolbar, text="Search", foreground=MUTED).pack(side="left", padx=(20, 6))
        search = ttk.Entry(toolbar, textvariable=self._inventory_filter, width=30)
        search.pack(side="left")
        search.bind("<KeyRelease>", lambda _event: self._refresh_inventory())
        ttk.Button(toolbar, text="Clear", command=self._clear_inventory_filter).pack(
            side="left", padx=(5, 0)
        )

        table_panel = ttk.Frame(self._inventory_tab, style="Panel.TFrame", padding=8)
        table_panel.grid(row=1, column=0, sticky="nsew")
        self._inventory_tree = self._tree(
            table_panel,
            columns=("container", "type", "weight", "location", "zone", "allocated"),
            headings=("Container", "Type", "Weight", "Location", "Zone", "Allocated"),
            widths=(140, 140, 105, 125, 125, 165),
        )

        actions = ttk.Frame(self._inventory_tab)
        actions.grid(row=2, column=0, sticky="ew", pady=(9, 0))
        ttk.Label(actions, text="Move selected container to", foreground=MUTED).pack(
            side="left"
        )
        self._move_location_var = tk.StringVar()
        self._move_location_combo = ttk.Combobox(
            actions,
            textvariable=self._move_location_var,
            state="readonly",
            width=30,
        )
        self._move_location_combo.pack(side="left", padx=(8, 8))
        self._move_button = ttk.Button(
            actions, text="Move", command=self._move_selected
        )
        self._move_button.pack(side="left")
        self._release_button = ttk.Button(
            actions, text="Release from storage", command=self._release_selected
        )
        self._release_button.pack(side="right")
        self._inventory_tree.bind("<<TreeviewSelect>>", self._on_inventory_select)
        self._apply_role_controls()

    def _build_activity_tab(self) -> None:
        self._activity_tab.columnconfigure(0, weight=1)
        self._activity_tab.rowconfigure(1, weight=1)
        toolbar = ttk.Frame(self._activity_tab)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 9))
        ttk.Label(toolbar, text="Recent warehouse movements", font=("Segoe UI", 13, "bold")).pack(
            side="left"
        )
        ttk.Button(toolbar, text="Refresh", command=self.refresh_all).pack(side="right")
        panel = ttk.Frame(self._activity_tab, style="Panel.TFrame", padding=8)
        panel.grid(row=1, column=0, sticky="nsew")
        self._activity_tree = self._tree(
            panel,
            columns=("time", "action", "container", "from", "to", "actor"),
            headings=("Time", "Action", "Container", "From", "To", "Operator"),
            widths=(160, 105, 135, 115, 115, 120),
        )

    @staticmethod
    def _tree(
        parent: ttk.Frame,
        columns: tuple[str, ...],
        headings: tuple[str, ...],
        widths: tuple[int, ...],
    ) -> ttk.Treeview:
        tree = ttk.Treeview(parent, columns=columns, show="headings", selectmode="browse")
        for column, heading, width in zip(columns, headings, widths):
            tree.heading(column, text=heading)
            tree.column(column, width=width, minwidth=70, anchor="w", stretch=True)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        return tree

    def _apply_role_controls(self) -> None:
        state = "normal" if self.is_admin else "disabled"
        for button_name in (
            "_add_location_button",
            "_allocate_button",
            "_move_button",
            "_release_button",
        ):
            button = getattr(self, button_name, None)
            if button is not None:
                button.configure(state=state)
        for combo_name in ("_container_combo", "_location_combo", "_move_location_combo"):
            combo = getattr(self, combo_name, None)
            if combo is not None:
                combo.configure(state="readonly" if self.is_admin else "disabled")

    def refresh_all(self) -> None:
        try:
            locations = self.storage_service.list_locations()
            inventory = self.storage_service.list_inventory()
            activities = self.storage_service.list_activities()
        except PortManagementError as error:
            self._set_status(str(error), error=True)
            return

        self._refresh_metrics(locations, inventory)
        self._refresh_locations(locations)
        self._refresh_inventory(inventory)
        self._refresh_activities(activities)
        self._refresh_combos(locations)
        self._set_status("Inventory refreshed")

    def _refresh_metrics(
        self, locations: list[LocationSummary], inventory: list[InventoryRecord]
    ) -> None:
        total_slots = sum(item.location.max_containers for item in locations)
        occupied = sum(item.occupied_slots for item in locations)
        total_weight = sum(item.container.weight for item in inventory)
        self._metric_vars["containers"].set(str(len(inventory)))
        self._metric_vars["locations"].set(str(len(locations)))
        self._metric_vars["free_slots"].set(str(max(0, total_slots - occupied)))
        self._metric_vars["weight"].set(f"{total_weight:,.0f} kg")

    def _refresh_locations(self, locations: list[LocationSummary]) -> None:
        self._clear_tree(self._location_tree)
        for summary in locations:
            location = summary.location
            refrigeration = "Refrigerated" if location.refrigerated else "Standard"
            self._location_tree.insert(
                "",
                "end",
                iid=location.location_id,
                values=(
                    location.location_id,
                    location.zone,
                    f"{summary.occupied_slots}/{location.max_containers}",
                    f"{summary.total_weight_kg:,.0f}/{location.max_weight_kg:,.0f} kg",
                    refrigeration,
                ),
            )

    def _refresh_inventory(self, records: list[InventoryRecord] | None = None) -> None:
        if not hasattr(self, "_inventory_tree"):
            return
        if records is None:
            try:
                records = self.storage_service.list_inventory()
            except PortManagementError as error:
                self._set_status(str(error), error=True)
                return
        self._clear_tree(self._inventory_tree)
        query = self._inventory_filter.get().strip().casefold()
        for record in records:
            container = record.container
            values = (
                container.container_id,
                container.container_type.value.replace("_", " "),
                f"{container.weight:,.0f} kg",
                record.location.location_id,
                record.location.zone,
                self._format_time(record.allocated_at),
            )
            if query and not any(
                query in str(text).casefold()
                for value in values for text in (value, i18n.t_data(value))
            ):
                continue
            self._inventory_tree.insert(
                "", "end", iid=container.container_id, values=values
            )

    def _refresh_activities(self, activities: list[StorageActivity]) -> None:
        self._clear_tree(self._activity_tree)
        for activity in activities:
            self._activity_tree.insert(
                "",
                "end",
                iid=activity.activity_id,
                values=(
                    self._format_time(activity.occurred_at),
                    activity.action.value,
                    activity.container_id,
                    activity.from_location_id or "—",
                    activity.to_location_id or "—",
                    activity.actor,
                ),
            )

    def _refresh_combos(self, locations: list[LocationSummary]) -> None:
        self._location_options = {
            i18n.t(f"{item.location.location_id} · {item.location.zone} · "
                   f"{item.available_slots} free slots"): item.location.location_id
            for item in locations
            if item.available_slots > 0
        }
        location_values = list(self._location_options)
        self._location_combo.configure(values=location_values)
        self._move_location_combo.configure(values=location_values)
        if self._location_var.get() not in self._location_options:
            self._location_var.set(location_values[0] if location_values else "")
        if self._move_location_var.get() not in self._location_options:
            self._move_location_var.set(location_values[0] if location_values else "")

        available = self.storage_service.list_available_containers()
        self._container_options = {
            f"{item.container_id} · {i18n.t(item.container_type.value.replace('_', ' '))} · "
            f"{item.weight:,.0f} kg": item.container_id
            for item in available
        }
        container_values = list(self._container_options)
        self._container_combo.configure(values=container_values)
        if self._container_var.get() not in self._container_options:
            self._container_var.set(container_values[0] if container_values else "")

    def _allocate(self) -> None:
        container_id = self._container_options.get(self._container_var.get())
        location_id = self._location_options.get(self._location_var.get())
        if container_id is None or location_id is None:
            self._set_status("Choose an available container and a storage location.", error=True)
            return
        try:
            self.storage_service.allocate_container(container_id, location_id, self.role)
        except PortManagementError as error:
            messagebox.showerror("Allocation failed", str(error), parent=self)
            self._set_status(str(error), error=True)
            return
        self.refresh_all()
        self._notebook.select(self._inventory_tab)
        self._set_status(f"Container {container_id} allocated to {location_id}.")

    def _move_selected(self) -> None:
        container_id = self._selected_inventory_container()
        location_id = self._location_options.get(self._move_location_var.get())
        if container_id is None or location_id is None:
            self._set_status("Select an inventory container and destination.", error=True)
            return
        try:
            self.storage_service.move_container(container_id, location_id, self.role)
        except PortManagementError as error:
            messagebox.showerror("Move failed", str(error), parent=self)
            self._set_status(str(error), error=True)
            return
        self.refresh_all()
        self._set_status(f"Container {container_id} moved to {location_id}.")

    def _release_selected(self) -> None:
        container_id = self._selected_inventory_container()
        if container_id is None:
            self._set_status("Select an inventory container first.", error=True)
            return
        if not messagebox.askyesno(
            "Release from storage",
            f"Release container {container_id} back to the dock?",
            parent=self,
        ):
            return
        try:
            self.storage_service.release_container(container_id, self.role)
        except PortManagementError as error:
            messagebox.showerror("Release failed", str(error), parent=self)
            self._set_status(str(error), error=True)
            return
        self.refresh_all()
        self._set_status(f"Container {container_id} released from storage.")

    def _add_location(self) -> None:
        if not self.is_admin:
            return
        StorageLocationDialog(self, self.storage_service, self.refresh_all)

    def _selected_inventory_container(self) -> str | None:
        selected = self._inventory_tree.selection()
        return selected[0] if selected else None

    def _on_inventory_select(self, _event: tk.Event) -> None:
        selected = self._selected_inventory_container()
        if selected is not None:
            self._set_status(f"Selected container {selected}")

    def _clear_inventory_filter(self) -> None:
        self._inventory_filter.set("")
        self._refresh_inventory()

    @staticmethod
    def _clear_tree(tree: ttk.Treeview) -> None:
        for item in tree.get_children():
            tree.delete(item)

    @staticmethod
    def _format_time(value) -> str:
        local = value.astimezone(timezone.utc).astimezone()
        return local.strftime("%Y-%m-%d %H:%M")

    def use_external_status(self) -> tk.StringVar:
        self._status_label.pack_forget()
        return self._status_var

    def _set_status(self, message: str, error: bool = False) -> None:
        self.status_error = error
        self._status_var.set(message)
        self._status_label.configure(style="ErrorStatus.TLabel" if error else "Status.TLabel")


class StorageLocationDialog(tk.Toplevel):
    def __init__(
        self,
        parent: StorageManagementView,
        storage_service: StorageManagementService,
        on_saved: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.storage_service = storage_service
        self.on_saved = on_saved
        self.title("Add storage location")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        body = ttk.Frame(self, padding=19)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="New storage location", font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 13)
        )
        self._location_id = tk.StringVar()
        self._zone = tk.StringVar()
        self._slots = tk.StringVar(value="4")
        self._max_weight = tk.StringVar(value="100000")
        self._refrigerated = tk.BooleanVar(value=False)
        fields = (
            ("Location ID", self._location_id),
            ("Zone name", self._zone),
            ("Container slots", self._slots),
            ("Maximum weight (kg)", self._max_weight),
        )
        for row, (label, variable) in enumerate(fields, start=1):
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", pady=5)
            ttk.Entry(body, textvariable=variable, width=31).grid(
                row=row, column=1, sticky="ew", pady=5
            )
        ttk.Checkbutton(
            body, text="Refrigerated location (for reefer containers)", variable=self._refrigerated
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 12))
        buttons = ttk.Frame(body)
        buttons.grid(row=6, column=0, columnspan=2, sticky="e")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(
            buttons,
            text="Create location",
            style="Accent.TButton",
            command=self._save,
        ).pack(side="right", padx=(0, 7))
        body.columnconfigure(1, weight=1)
        self.bind("<Return>", lambda _event: self._save())
        self.bind("<Escape>", lambda _event: self.destroy())
        self.update_idletasks()
        self.geometry(f"+{parent.winfo_rootx() + 160}+{parent.winfo_rooty() + 120}")
        rtl.apply(self)

    def _save(self) -> None:
        try:
            slots = int(self._slots.get())
            max_weight = float(self._max_weight.get())
        except ValueError:
            messagebox.showerror(
                "Invalid capacity",
                "Container slots and maximum weight must be numbers.",
                parent=self,
            )
            return
        try:
            self.storage_service.add_location(
                self._location_id.get(),
                self._zone.get(),
                slots,
                max_weight,
                self._refrigerated.get(),
            )
        except PortManagementError as error:
            messagebox.showerror("Could not create location", str(error), parent=self)
            return
        self.on_saved()
        self.destroy()
