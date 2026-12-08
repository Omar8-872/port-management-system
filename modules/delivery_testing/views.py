from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from core.models import ContainerStatus
from ui import i18n
from .delivery import DeliveryError, DeliveryService


class DeliveryView(ttk.Frame):
    """Delivery-note / truck-exit workflow tab."""

    def __init__(
        self,
        master: tk.Misc,
        service: DeliveryService,
        role: str = "admin",
    ) -> None:
        super().__init__(master, padding=0)
        self.service = service
        self.is_admin = role == "admin"
        self._container_var = tk.StringVar()
        self._truck_var = tk.StringVar()
        self._destination_var = tk.StringVar()

        self._build_form()
        self._build_table()
        self.refresh()
        if not self.is_admin:
            for button in (self._create_button, self._complete_button):
                button.configure(state="disabled")

    # ------------------------------------------------------------------ #
    def _build_form(self) -> None:
        form = ttk.LabelFrame(self, text="Create delivery note", padding=12)
        form.pack(fill="x", pady=(0, 10))
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        ttk.Label(form, text="Container").grid(row=0, column=0, sticky="w")
        self.container_combo = ttk.Combobox(
            form, textvariable=self._container_var, state="readonly"
        )
        self.container_combo.grid(row=0, column=1, sticky="ew", padx=(6, 12))

        ttk.Label(form, text="Truck ID").grid(row=0, column=2, sticky="w")
        ttk.Entry(form, textvariable=self._truck_var, width=18).grid(
            row=0, column=3, sticky="ew", padx=(6, 0)
        )

        ttk.Label(form, text="Destination").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(form, textvariable=self._destination_var).grid(
            row=1, column=1, columnspan=3, sticky="ew", padx=(6, 0), pady=(8, 0)
        )

        buttons = ttk.Frame(form)
        buttons.grid(row=2, column=0, columnspan=4, sticky="e", pady=(10, 0))
        self._create_button = ttk.Button(
            buttons,
            text="Create note",
            style="Accent.TButton",
            command=self._create_note,
        )
        self._create_button.pack(side="left", padx=(0, 8))
        self._complete_button = ttk.Button(
            buttons,
            text="Complete delivery",
            command=self._complete_delivery,
        )
        self._complete_button.pack(side="left")

    # ------------------------------------------------------------------ #
    def _build_table(self) -> None:
        table = ttk.LabelFrame(self, text="Delivery notes", padding=8)
        table.pack(fill="both", expand=True)
        table.rowconfigure(0, weight=1)
        table.columnconfigure(0, weight=1)

        columns = (
            "container_id",
            "truck_id",
            "destination",
            "status",
            "delivered_at",
        )
        self.tree = ttk.Treeview(
            table, columns=columns, show="headings", height=12
        )
        for column, heading, width in zip(
            columns,
            ("Container", "Truck", "Destination", "Status", "Delivered at"),
            (140, 110, 200, 110, 190),
        ):
            self.tree.heading(column, text=heading)
            self.tree.column(column, width=width, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")

    # ------------------------------------------------------------------ #
    def _refresh_containers(self) -> None:
        overview = self.service.container_repository
        options = [
            f"{container.container_id} ({i18n.t(container.status.name.replace('_', ' ').title())})"
            for container in overview.list_all()
        ]
        self.container_combo.configure(values=options)
        if not self._container_var.get() and options:
            self._container_var.set(options[0])

    @staticmethod
    def _container_id_from_label(label: str) -> str:
        return label.split(" ", 1)[0].strip()

    # ------------------------------------------------------------------ #
    def _create_note(self) -> None:
        label = self._container_var.get().strip()
        if not label:
            messagebox.showwarning("Delivery", "Select a container first.")
            return
        container_id = self._container_id_from_label(label)
        try:
            self.service.create_note(
                container_id,
                truck_id=self._truck_var.get(),
                destination=self._destination_var.get(),
            )
        except DeliveryError as error:
            messagebox.showerror("Delivery", str(error))
            return
        self.refresh()
        messagebox.showinfo("Delivery", f"Delivery note created for {container_id}.")

    # ------------------------------------------------------------------ #
    def _complete_delivery(self) -> None:
        label = self._container_var.get().strip()
        if not label:
            messagebox.showwarning("Delivery", "Select a container first.")
            return
        container_id = self._container_id_from_label(label)
        try:
            self.service.complete_delivery(
                container_id,
                truck_id=self._truck_var.get(),
                destination=self._destination_var.get(),
            )
        except DeliveryError as error:
            messagebox.showerror("Delivery", str(error))
            return
        self.refresh()
        messagebox.showinfo(
            "Delivery", f"Container {container_id} marked as delivered."
        )

    # ------------------------------------------------------------------ #
    def refresh(self) -> None:
        self._refresh_containers()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for note in self.service.list_notes():
            self.tree.insert(
                "",
                "end",
                values=(
                    note.container_id,
                    note.truck_id or "—",
                    note.destination or "—",
                    note.status.title(),
                    note.delivered_at or "—",
                ),
            )
