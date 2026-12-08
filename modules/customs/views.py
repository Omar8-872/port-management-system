from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from modules.customs.logic import Checks, CustomsError
from modules.customs.service import CustomsService, User as CustomsUser
from ui import i18n, rtl


STATUS_KEYS = ("all", "pending", "cleared", "hold", "rejected")


class InspectDialog(tk.Toplevel):
    """Ask the officer what was actually found; ``result`` stays None on cancel."""

    def __init__(self, master: tk.Misc, container_id: str, hazardous: bool) -> None:
        super().__init__(master)
        self.result: Checks | None = None
        self.title("Container inspection")
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())

        body = ttk.Frame(self, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Inspect container {container_id}",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 10))

        # Nothing is pre-confirmed: the officer ticks what was verified.
        self.docs = tk.BooleanVar(self, False)
        self.seal = tk.BooleanVar(self, False)
        self.label = tk.BooleanVar(self, False)
        self.prohibited = tk.BooleanVar(self, False)
        checks = [(self.docs, "Documents match"), (self.seal, "Seal is intact")]
        if hazardous:
            checks.append((self.label, "Hazard labels present"))
        checks.append((self.prohibited, "Prohibited goods found"))
        for variable, text in checks:
            ttk.Checkbutton(body, text=text, variable=variable).pack(anchor="w", pady=3)

        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(14, 0))
        ttk.Button(buttons, text="Confirm inspection", style="Accent.TButton",
                   command=self.confirm).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left")
        self.bind("<Escape>", lambda _event: self.destroy())
        rtl.apply(self)

    def confirm(self) -> None:
        self.result = Checks(docs=self.docs.get(), seal=self.seal.get(),
                             label=self.label.get(), prohibited=self.prohibited.get())
        self.destroy()


class CustomsView(ttk.Frame):
    """Compact desktop view over the existing customs service."""

    def __init__(
        self,
        master: tk.Misc,
        service: CustomsService,
        username: str,
        role: str,  # project role: admin | user
    ) -> None:
        super().__init__(master, padding=0)
        self.service = service
        self.username = username
        self.role = role
        self.customs_user = CustomsUser(
            username=username,
            role="manager" if role == "admin" else "officer",
        )
        self._search_var = tk.StringVar()
        self._status_var = tk.StringVar(value=i18n.t("All"))
        self._selected_id: str | None = None

        self._build_metrics()
        self._build_toolbar()
        self._build_table()
        self.refresh()

    # ------------------------------------------------------------------ #
    def _build_metrics(self) -> None:
        metrics = ttk.Frame(self)
        metrics.pack(fill="x", pady=(0, 10))
        self.metric_vars = {
            "total": tk.StringVar(value="0"),
            "cleared": tk.StringVar(value="0"),
            "hold": tk.StringVar(value="0"),
            "rejected": tk.StringVar(value="0"),
            "revenue": tk.StringVar(value="0.00"),
        }
        captions = (
            ("total", "Containers"),
            ("cleared", "Cleared"),
            ("hold", "On hold"),
            ("rejected", "Rejected"),
            ("revenue", "Invoice revenue"),
        )
        for index, (key, caption) in enumerate(captions):
            metrics.columnconfigure(index, weight=1, uniform="metric")
            card = ttk.Frame(metrics, style="Card.TFrame", relief="solid", borderwidth=1, padding=(14, 10))
            card.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 8, 0))
            ttk.Label(card, text=caption, style="MetricTitle.TLabel").pack(anchor="w")
            ttk.Label(
                card,
                textvariable=self.metric_vars[key],
                style="MetricValue.TLabel",
            ).pack(anchor="w")

    # ------------------------------------------------------------------ #
    def _build_toolbar(self) -> None:
        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", pady=(0, 8))

        ttk.Label(toolbar, text="Search").pack(side="left")
        search = ttk.Entry(toolbar, textvariable=self._search_var, width=24)
        search.pack(side="left", padx=6)
        search.bind("<KeyRelease>", lambda _event: self.refresh())

        ttk.Label(toolbar, text="Status").pack(side="left", padx=(12, 4))
        status_combo = ttk.Combobox(
            toolbar,
            textvariable=self._status_var,
            values=[i18n.t(key.title()) for key in STATUS_KEYS],
            state="readonly",
            width=12,
        )
        status_combo.pack(side="left")
        status_combo.bind("<<ComboboxSelected>>", lambda _event: self.refresh())

        ttk.Button(toolbar, text="Refresh", command=self.refresh).pack(side="right")
        ttk.Button(toolbar, text="Inspect selected", style="Accent.TButton", command=self._inspect).pack(
            side="right", padx=(0, 6)
        )
        ttk.Button(toolbar, text="Issue invoice", command=self._invoice).pack(
            side="right", padx=(0, 6)
        )
        ttk.Button(toolbar, text="Invoice PDF", command=self._invoice_pdf).pack(
            side="right", padx=(0, 6)
        )
        if self.service.can(self.customs_user, "edit_container"):
            ttk.Button(toolbar, text="Unlink port container", command=self._unlink_port).pack(
                side="right", padx=(0, 6)
            )
            ttk.Button(toolbar, text="Link port container", command=self._link_port).pack(
                side="right", padx=(0, 6)
            )

    # ------------------------------------------------------------------ #
    def _build_table(self) -> None:
        table = ttk.Frame(self)
        table.pack(fill="both", expand=True)
        table.rowconfigure(0, weight=1)
        table.columnconfigure(0, weight=1)

        columns = ("id", "port", "ship", "type", "cat", "value", "days", "status")
        self.tree = ttk.Treeview(table, columns=columns, show="headings", height=14)
        for column, heading, width in zip(
            columns,
            ("ID", "Port container", "Vessel", "Type", "Category", "Value (EGP)", "Days", "Status"),
            (100, 120, 160, 100, 120, 120, 60, 110),
        ):
            self.tree.heading(column, text=heading)
            self.tree.column(column, width=width, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

    # ------------------------------------------------------------------ #
    def _on_select(self, _event: tk.Event) -> None:
        selection = self.tree.selection()
        if selection:
            self._selected_id = selection[0]

    # ------------------------------------------------------------------ #
    def refresh(self) -> None:
        dashboard = self.service.dashboard()
        counts = dashboard["counts"]
        self.metric_vars["total"].set(str(dashboard["total"]))
        self.metric_vars["cleared"].set(str(counts.get("cleared", 0)))
        self.metric_vars["hold"].set(str(counts.get("hold", 0)))
        self.metric_vars["rejected"].set(str(counts.get("rejected", 0)))
        self.metric_vars["revenue"].set(f"{dashboard['revenue']:,.2f}")

        for item in self.tree.get_children():
            self.tree.delete(item)
        shown = {i18n.t(key.title()): key for key in STATUS_KEYS}
        status_key = shown.get(self._status_var.get(), "all")
        rows = self.service.search(self._search_var.get(), status_key)
        links = self.service.port_links()
        for container, status in rows:
            self.tree.insert(
                "",
                "end",
                iid=container.id,
                values=(
                    container.id,
                    links.get(container.id, "—"),
                    container.ship,
                    container.type,
                    container.cat,
                    f"{container.value:,.2f}",
                    container.days,
                    status.title(),
                ),
            )

    # ------------------------------------------------------------------ #
    def _link_port(self) -> None:
        if not self._selected_id:
            messagebox.showinfo("Customs", "Select a container first.")
            return
        current = self.service.linked_port_id(self._selected_id) or ""
        port_id = simpledialog.askstring(
            "Customs",
            "Port container ID (e.g. CMAU0001234)",
            initialvalue=current,
            parent=self,
        )
        if not port_id:
            return
        try:
            self.service.link_port_container(self.customs_user, self._selected_id, port_id)
        except CustomsError as error:
            messagebox.showerror("Customs", str(error))
            return
        self.refresh()

    def _unlink_port(self) -> None:
        if not self._selected_id:
            messagebox.showinfo("Customs", "Select a container first.")
            return
        try:
            self.service.unlink_port_container(self.customs_user, self._selected_id)
        except CustomsError as error:
            messagebox.showerror("Customs", str(error))
            return
        self.refresh()

    # ------------------------------------------------------------------ #
    def _inspect(self) -> None:
        if not self._selected_id:
            messagebox.showinfo("Customs", "Select a container first.")
            return
        container_id = self._selected_id
        try:
            container, current = self.service.get(container_id)
            if current in ("cleared", "rejected"):
                raise CustomsError(f"Inspection is final ({current})")
            dialog = InspectDialog(self, container_id, container.type == "hazard")
            dialog.wait_visibility()
            dialog.grab_set()
            self.wait_window(dialog)
            if dialog.result is None:
                return
            status, reasons = self.service.inspect(
                self.customs_user, container_id, dialog.result
            )
        except CustomsError as error:
            messagebox.showerror("Customs", str(error))
            return
        self.refresh()
        message = f"Inspection result: {status}"
        if reasons:
            message += "\n" + "\n".join(reasons)
        messagebox.showinfo("Customs", message)

    # ------------------------------------------------------------------ #
    def _invoice_pdf(self) -> None:
        if not self._selected_id:
            messagebox.showinfo("Customs", "Select a container first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
            initialfile=f"{self._selected_id}_invoice.pdf", title="Save invoice as PDF")
        if not path:
            return
        try:
            self.service.export_invoice_pdf(self.customs_user, self._selected_id, path)
        except (CustomsError, OSError) as error:
            messagebox.showerror("Customs", str(error))
            return
        messagebox.showinfo("Customs", "Invoice PDF saved.")

    def _invoice(self) -> None:
        if not self._selected_id:
            messagebox.showinfo("Customs", "Select a container first.")
            return
        try:
            invoice = self.service.issue_invoice(self.customs_user, self._selected_id)
        except CustomsError as error:
            messagebox.showerror("Customs", str(error))
            return
        self.refresh()
        messagebox.showinfo(
            "Customs",
            f"Invoice {invoice['number']} issued\nTotal: {invoice['total']:,.2f} EGP",
        )
