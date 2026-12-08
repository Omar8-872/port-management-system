"""The Admin panel: one window behind the header's Admin button.

Tabs (each one only appears if the signed-in user has the matching permission):
    Overview · Users · Permissions · Backup & restore · Audit log · My password

Everyone else gets the same window with just "My password" (button name: Account).
All the real work is done by ``CustomsService`` / ``admin_tools``; this file only draws it.
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from modules.auth import admin_tools
from modules.auth.account_dialogs import _form, customs_user
from modules.customs import i18n as customs_i18n
from modules.customs.logic import CustomsError
from modules.customs.service import PERM_INFO, ROLES
from ui import i18n, rtl

_ATTR = "_admin_panel"


def open_panel(parent, service, session_user, ops_conn=None, on_restored=None) -> None:
    """Open (or bring forward) the panel for ``session_user``."""
    existing = getattr(parent, _ATTR, None)
    if existing is not None:
        try:
            if existing.winfo_exists():
                existing.lift()
                existing.focus_set()
                return
        except tk.TclError:
            pass
    panel = AdminPanel(parent, service, session_user, ops_conn, on_restored)
    setattr(parent, _ATTR, panel)


def button_label(service, session_user) -> str:
    """'Admin' for people who manage the system, 'Account' for everyone else."""
    return "Admin" if service.is_admin_user(customs_user(session_user)) else "Account"


class AdminPanel(tk.Toplevel):
    def __init__(self, parent, service, session_user, ops_conn=None, on_restored=None) -> None:
        super().__init__(parent)
        self.service = service
        self.actor = customs_user(session_user)
        self.ops_conn = ops_conn
        self.on_restored = on_restored
        self._parent = parent
        self.is_admin = service.is_admin_user(self.actor)
        self.perm_box = None  # built only when the Permissions tab exists
        self.title(i18n.t("Admin panel" if self.is_admin else "My account"))
        self.transient(parent)
        self.minsize(720, 460)
        self.geometry("820x540")

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=10)
        can = lambda perm: service.can(self.actor, perm)  # noqa: E731

        if self.is_admin:
            self._add_tab("Overview", self._build_overview)
        if can("users"):
            self._add_tab("Users", self._build_users)
        if can("permissions"):
            self._add_tab("Permissions", self._build_permissions)
        if can("backup") or can("restore"):
            self._add_tab("Backup & restore", self._build_backup)
        if can("audit"):
            self._add_tab("Audit log", self._build_audit)
        self._add_tab("My password", self._build_password)

        ttk.Button(self, text="Close", command=self.destroy).pack(side="right", padx=12, pady=(0, 10))
        self.bind("<Escape>", lambda _e: self.destroy())
        rtl.apply(self)

    # ------------------------------------------------------------------ #
    # helpers
    # ------------------------------------------------------------------ #
    def _add_tab(self, title, builder) -> None:
        frame = ttk.Frame(self.tabs, padding=14)
        self.tabs.add(frame, text=i18n.t(title))
        builder(frame)

    def _guard(self, title, fn, *args):
        """Run a service call; show its error message instead of crashing. True if it worked."""
        try:
            fn(*args)
            return True
        except (CustomsError, OSError) as error:
            messagebox.showerror(i18n.t(title), i18n.t(str(error)), parent=self)
            return False

    def _info(self, title, text) -> None:
        messagebox.showinfo(i18n.t(title), i18n.t(text), parent=self)

    def _ask_choice(self, title, label, values, initial=None):
        """Small modal list; returns the chosen value or None."""
        win = tk.Toplevel(self)
        win.title(i18n.t(title))
        win.transient(self)
        win.resizable(False, False)
        body = ttk.Frame(win, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=label).grid(row=0, column=0, sticky="w", padx=(0, 10), pady=4)
        var = tk.StringVar(value=initial or values[0])
        box = ttk.Combobox(body, textvariable=var, values=list(values), state="readonly", width=24)
        box.grid(row=0, column=1, pady=4)
        result = {}

        def ok(_e=None):
            result["value"] = var.get()
            win.destroy()

        row = ttk.Frame(body)
        row.grid(row=1, column=0, columnspan=2, pady=(12, 0))
        ttk.Button(row, text="Save", style="Accent.TButton", command=ok).pack(side="left", padx=4)
        ttk.Button(row, text="Cancel", command=win.destroy).pack(side="left", padx=4)
        win.bind("<Return>", ok)
        win.bind("<Escape>", lambda _e: win.destroy())
        rtl.apply(win)
        win.grab_set()
        self.wait_window(win)
        return result.get("value")

    # ------------------------------------------------------------------ #
    # Overview
    # ------------------------------------------------------------------ #
    def _build_overview(self, tab) -> None:
        self._overview_vars = {}
        rows = (
            ("Users", "users"), ("Disabled accounts", "disabled"), ("Active managers", "managers"),
            ("Containers (customs)", "containers"), ("Waiting for inspection", "pending"),
            ("Cleared", "cleared"), ("On hold", "hold"), ("Rejected", "rejected"),
            ("Invoices issued", "invoices"), ("Revenue (EGP)", "revenue"),
            ("Audit log entries", "log_entries"),
        )
        for i, (label, key) in enumerate(rows):
            ttk.Label(tab, text=label).grid(row=i // 2, column=(i % 2) * 2, sticky="w", padx=(0, 10), pady=5)
            var = tk.StringVar(value="-")
            ttk.Label(tab, textvariable=var, font=("Segoe UI", 11, "bold")).grid(
                row=i // 2, column=(i % 2) * 2 + 1, sticky="w", padx=(0, 40), pady=5)
            self._overview_vars[key] = var
        ttk.Button(tab, text="Refresh", command=self._refresh_overview).grid(
            row=7, column=0, sticky="w", pady=(16, 0))
        self._refresh_overview()

    def _refresh_overview(self) -> None:
        try:
            data = self.service.admin_summary(self.actor)
        except CustomsError:
            return
        for key, var in self._overview_vars.items():
            value = data[key]
            var.set(f"{value:,.2f}" if key == "revenue" else str(value))

    # ------------------------------------------------------------------ #
    # Users
    # ------------------------------------------------------------------ #
    def _build_users(self, tab) -> None:
        self.users_tree = ttk.Treeview(tab, columns=("username", "role", "status"),
                                       show="headings", height=10, selectmode="browse")
        for key, title, width in (("username", "User name", 220), ("role", "Role", 140),
                                  ("status", "Status", 120)):
            self.users_tree.heading(key, text=i18n.t(title))
            self.users_tree.column(key, width=width, anchor="w")
        self.users_tree.pack(fill="both", expand=True)

        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=(10, 0))
        ttk.Button(bar, text="Add user", style="Accent.TButton", command=self._add_user).pack(side="left")
        ttk.Button(bar, text="Change role", command=self._change_role).pack(side="left", padx=6)
        ttk.Button(bar, text="Enable / disable", command=self._toggle_user).pack(side="left")
        ttk.Button(bar, text="Reset password", command=self._reset_password).pack(side="left", padx=6)
        ttk.Button(bar, text="Delete", command=self._delete_user).pack(side="left")
        self._reload_users()

    def _selected_user(self):
        picked = self.users_tree.selection()
        if not picked:
            messagebox.showinfo(i18n.t("Users"), i18n.t("Select a user first."), parent=self)
            return None
        return picked[0]

    def _reload_users(self) -> None:
        self.users_tree.delete(*self.users_tree.get_children())
        for u in self.service.list_users(self.actor):
            self.users_tree.insert(
                "", "end", iid=u["username"],
                values=(u["username"], i18n.t(u["role"]),
                        i18n.t("Active" if u["active"] else "Disabled")))
        self._refresh_permission_users()

    def _add_user(self) -> None:
        data = _form(self, "Add user", [("name", "User name", False), ("password", "Password", True),
                                        ("again", "Repeat new password", True)])
        if not data:
            return
        if data["password"] != data["again"]:
            messagebox.showerror(i18n.t("Users"), i18n.t("The two new passwords do not match."), parent=self)
            return
        role = self._ask_choice("Add user", "Role", ROLES, initial="officer")
        if role is None:
            return
        self._guard("Users", self.service.add_user, self.actor, data["name"], data["password"], role)
        self._reload_users()

    def _change_role(self) -> None:
        name = self._selected_user()
        if name is None:
            return
        current = self.service.db.get_user(name)["role"]
        role = self._ask_choice("Change role", "Role", ROLES, initial=current)
        if role is not None:
            self._guard("Users", self.service.set_user_role, self.actor, name, role)
            self._reload_users()

    def _toggle_user(self) -> None:
        name = self._selected_user()
        if name is None:
            return
        active = bool(self.service.db.get_user(name)["active"])
        self._guard("Users", self.service.set_user_active, self.actor, name, not active)
        self._reload_users()

    def _reset_password(self) -> None:
        name = self._selected_user()
        if name is None:
            return
        data = _form(self, "Reset password", [("new", "New password", True),
                                              ("again", "Repeat new password", True)])
        if not data:
            return
        if data["new"] != data["again"]:
            messagebox.showerror(i18n.t("Users"), i18n.t("The two new passwords do not match."), parent=self)
            return
        if self._guard("Users", self.service.reset_user_password, self.actor, name, data["new"]):
            self._info("Users", "Password changed.")

    def _delete_user(self) -> None:
        name = self._selected_user()
        if name is None:
            return
        if not messagebox.askyesno(i18n.t("Users"), i18n.t("Delete user {name}?", name=name), parent=self):
            return
        self._guard("Users", self.service.remove_user, self.actor, name)
        self._reload_users()

    # ------------------------------------------------------------------ #
    # Permissions
    # ------------------------------------------------------------------ #
    def _build_permissions(self, tab) -> None:
        top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Label(top, text="User").pack(side="left", padx=(0, 8))
        self.perm_user = tk.StringVar()
        self.perm_box = ttk.Combobox(top, textvariable=self.perm_user, state="readonly", width=24)
        self.perm_box.pack(side="left")
        self.perm_box.bind("<<ComboboxSelected>>", lambda _e: self._load_permissions())
        self.perm_role = tk.StringVar()
        ttk.Label(top, textvariable=self.perm_role).pack(side="left", padx=12)

        ttk.Label(tab, text="Tick what this person may do. Changes to the role's defaults are marked.",
                  wraplength=700).pack(anchor="w", pady=(10, 6))
        grid = ttk.Frame(tab)
        grid.pack(fill="x")
        self.perm_vars, self.perm_marks = {}, {}
        for row, perm in enumerate(PERM_INFO):
            var = tk.BooleanVar(value=False)
            ttk.Checkbutton(grid, text=PERM_INFO[perm], variable=var).grid(row=row, column=0, sticky="w", pady=2)
            mark = tk.StringVar()
            ttk.Label(grid, textvariable=mark).grid(row=row, column=1, sticky="w", padx=16)
            self.perm_vars[perm], self.perm_marks[perm] = var, mark

        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=(12, 0))
        ttk.Button(bar, text="Apply", style="Accent.TButton", command=self._apply_permissions).pack(side="left")
        ttk.Button(bar, text="Reset to role default", command=self._reset_permissions).pack(side="left", padx=6)
        self._refresh_permission_users()

    def _refresh_permission_users(self) -> None:
        if self.perm_box is None:
            return
        names = [u["username"] for u in self.service.list_users(self.actor)
                 if u["username"] != self.actor.username]
        self.perm_box.configure(values=names)
        if self.perm_user.get() not in names:
            self.perm_user.set(names[0] if names else "")
        self._load_permissions()

    def _load_permissions(self) -> None:
        name = self.perm_user.get()
        for perm in PERM_INFO:
            self.perm_vars[perm].set(False)
            self.perm_marks[perm].set("")
        if not name:
            self.perm_role.set("")
            return
        data = self.service.user_permissions(self.actor, name)
        self.perm_role.set(i18n.t("Role: {role}", role=i18n.t(data["role"])))
        for perm in PERM_INFO:
            self.perm_vars[perm].set(perm in data["effective"])
            mark = ""
            if perm in data["granted"]:
                mark = i18n.t("+ added")
            elif perm in data["revoked"]:
                mark = i18n.t("- removed")
            self.perm_marks[perm].set(mark)

    def _apply_permissions(self) -> None:
        name = self.perm_user.get()
        if not name:
            return
        current = self.service.user_permissions(self.actor, name)["effective"]
        for perm, var in self.perm_vars.items():
            wanted = bool(var.get())
            if wanted != (perm in current):
                if not self._guard("Permissions", self.service.set_user_permission,
                                   self.actor, name, perm, wanted):
                    break
        self._load_permissions()
        self._info("Permissions", "Permissions saved.")

    def _reset_permissions(self) -> None:
        name = self.perm_user.get()
        if name and self._guard("Permissions", self.service.reset_user_permissions, self.actor, name):
            self._load_permissions()

    # ------------------------------------------------------------------ #
    # Backup & restore
    # ------------------------------------------------------------------ #
    def _build_backup(self, tab) -> None:
        can_backup = self.service.can(self.actor, "backup")
        can_restore = self.service.can(self.actor, "restore")

        box = ttk.LabelFrame(tab, text="Backup", padding=12)
        box.pack(fill="x")
        ttk.Label(box, wraplength=680, justify="left",
                  text="A backup holds customs data, users and invoices, plus ships, containers "
                       "and storage (saved next to it as a second file ending in _ops).").pack(anchor="w")
        row = ttk.Frame(box)
        row.pack(fill="x", pady=(10, 0))
        quick = ttk.Button(row, text="Quick backup", style="Accent.TButton", command=self._quick_backup)
        quick.pack(side="left")
        save = ttk.Button(row, text="Save backup as…", command=self._save_backup)
        save.pack(side="left", padx=6)
        if not can_backup:
            quick.state(["disabled"])
            save.state(["disabled"])

        box = ttk.LabelFrame(tab, text="Restore", padding=12)
        box.pack(fill="x", pady=(14, 0))
        ttk.Label(box, wraplength=680, justify="left",
                  text="Restoring replaces the current data with the backup. "
                       "Make a backup first if you may need today's data.").pack(anchor="w")
        restore = ttk.Button(box, text="Restore from backup…", style="Danger.TButton",
                             command=self._restore_backup)
        restore.pack(anchor="w", pady=(10, 0))
        if not can_restore:
            restore.state(["disabled"])

        self.backup_status = tk.StringVar()
        ttk.Label(tab, textvariable=self.backup_status, wraplength=700).pack(anchor="w", pady=(14, 0))

    def _quick_backup(self) -> None:
        result = []
        ok = self._guard("Backup", lambda: result.extend(
            admin_tools.quick_backup(self.service, self.actor, ops_conn=self.ops_conn)))
        if ok:
            folder = os.path.dirname(result[0])
            self.backup_status.set(i18n.t("Backup saved to {folder}", folder=folder))
            self._info("Backup", "Backup saved.")

    def _save_backup(self) -> None:
        from datetime import datetime

        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".db", filetypes=[("Database", "*.db")],
            initialfile=f"port_backup_{stamp}.db")
        if not path:
            return
        if self._guard("Backup", admin_tools.backup_all, self.service, self.actor, path, self.ops_conn):
            self.backup_status.set(i18n.t("Backup saved to {folder}", folder=os.path.dirname(path)))
            self._info("Backup", "Backup saved.")

    def _restore_backup(self) -> None:
        path = filedialog.askopenfilename(parent=self, filetypes=[("Database", "*.db")])
        if not path:
            return
        if not messagebox.askyesno(
                i18n.t("Restore"),
                i18n.t("Replace ALL current data with this backup? This cannot be undone."),
                icon="warning", parent=self):
            return
        result = []
        ok = self._guard("Restore", lambda: result.append(
            admin_tools.restore_all(self.service, self.actor, path, self.ops_conn)))
        if not ok:
            return
        self._info("Restore", "Backup restored. The screens will reload now."
                   if result and result[0] else "Customs data restored. The screens will reload now.")
        if self.on_restored:
            self.destroy()
            self.on_restored()

    # ------------------------------------------------------------------ #
    # Audit log
    # ------------------------------------------------------------------ #
    def _build_audit(self, tab) -> None:
        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Label(bar, text="Search").pack(side="left", padx=(0, 8))
        self.audit_text = tk.StringVar()
        entry = ttk.Entry(bar, textvariable=self.audit_text, width=28)
        entry.pack(side="left")
        entry.bind("<Return>", lambda _e: self._reload_audit())
        ttk.Button(bar, text="Apply", command=self._reload_audit).pack(side="left", padx=6)
        ttk.Button(bar, text="Refresh", command=self._reload_audit).pack(side="left")
        ttk.Button(bar, text="Export audit CSV", command=self._export_audit).pack(side="right")

        self.audit_tree = ttk.Treeview(tab, columns=("ts", "username", "action", "details"),
                                       show="headings", height=12)
        for key, title, width in (("ts", "Time", 140), ("username", "User", 90),
                                  ("action", "Action", 120), ("details", "Details", 380)):
            self.audit_tree.heading(key, text=i18n.t(title))
            self.audit_tree.column(key, width=width, anchor="w")
        scroll = ttk.Scrollbar(tab, orient="vertical", command=self.audit_tree.yview)
        self.audit_tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.audit_tree.pack(fill="both", expand=True)
        self._reload_audit()

    def _audit_rows(self):
        return self.service.audit_log(self.actor, 500, self.audit_text.get())

    def _reload_audit(self) -> None:
        customs_i18n.set_lang(i18n.lang())  # audit details use the customs phrase list
        self.audit_tree.delete(*self.audit_tree.get_children())
        try:
            rows = self._audit_rows()
        except CustomsError:
            return
        for r in rows:
            self.audit_tree.insert("", "end", values=(
                r["ts"], r["username"] or "", r["action"], customs_i18n.tr_detail(r["details"] or "")))

    def _export_audit(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")], initialfile="audit_log.csv")
        if not path:
            return
        try:
            count = admin_tools.export_audit_csv(self._audit_rows(), path)
        except (CustomsError, OSError) as error:
            messagebox.showerror(i18n.t("Audit log"), i18n.t(str(error)), parent=self)
            return
        self._info("Audit log", i18n.t("{n} rows exported.", n=count))

    # ------------------------------------------------------------------ #
    # My password
    # ------------------------------------------------------------------ #
    def _build_password(self, tab) -> None:
        self._pw = {}
        for row, (key, label) in enumerate((("old", "Current password"), ("new", "New password"),
                                            ("again", "Repeat new password"))):
            ttk.Label(tab, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=6)
            entry = ttk.Entry(tab, show="*", width=28)
            entry.grid(row=row, column=1, sticky="w", pady=6)
            self._pw[key] = entry
        ttk.Button(tab, text="Change password", style="Accent.TButton",
                   command=self._change_password).grid(row=3, column=1, sticky="w", pady=(12, 0))

    def _change_password(self) -> None:
        old, new, again = (self._pw[k].get() for k in ("old", "new", "again"))
        if new != again:
            messagebox.showerror(i18n.t("Change password"),
                                 i18n.t("The two new passwords do not match."), parent=self)
            return
        if self._guard("Change password", self.service.change_password, self.actor, old, new):
            for entry in self._pw.values():
                entry.delete(0, "end")
            self._info("Change password", "Password changed.")
