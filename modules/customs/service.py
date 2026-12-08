"""Service layer (CustomsService in the Sequence Diagram): permissions, rules, audit trail."""
import json
from dataclasses import dataclass
from modules.customs import logic as L
from modules.customs.logic import Container, CustomsError, evaluate, calc_fees, overdue
from modules.customs import reports


class PermissionDenied(CustomsError):
    pass


# Every permission with a short description (shown in the Admin panel).
PERM_INFO = {
    "view": "View containers, invoices and reports",
    "inspect": "Inspect containers (clear / hold / reject)",
    "invoice": "Issue invoices",
    "export": "Export CSV / PDF files",
    "edit_container": "Add, edit and link containers",
    "settings": "Change fees, taxes and limits",
    "users": "Manage users and reset passwords",
    "permissions": "Grant or revoke individual permissions",
    "backup": "Create backups",
    "restore": "Restore a backup",
    "audit": "Read the audit log",
}
ADMIN_PERMS = ("users", "permissions", "backup", "restore", "audit")

PERMS = {
    "officer": {"view", "inspect", "invoice", "export"},
    "manager": set(PERM_INFO),
}
ROLES = tuple(PERMS)

# Accounts that exist outside the users table (built-in fallbacks / PORT_ROLE).
_OUTSIDE_DB = ("admin", "user")


@dataclass
class User:
    username: str
    role: str


class CustomsService:
    def __init__(self, db, port_link=None):
        self.db = db
        self.port_link = port_link  # set by the main app; None = customs works on its own
        self._load_settings()

    # ---- security
    def login(self, username, password):
        u = self.db.verify_user(username.strip(), password)
        if not u:
            self.db.log(username or "?", "LOGIN_FAILED")
            raise CustomsError("Wrong username or password")
        self.db.log(u["username"], "LOGIN", u["role"])
        return User(u["username"], u["role"])

    # ---- accounts & backup
    MIN_PASSWORD = 6
    NEAR_LIMIT_DAYS = 3  # warn this many days before the storage limit

    def change_password(self, user, old, new):
        if not self.db.verify_user(user.username, old):
            self.db.log(user.username, "PASSWORD_FAILED")
            raise CustomsError("Current password is wrong")
        self._check_password(new)
        if not self.db.set_password(user.username, new):
            raise CustomsError("This account cannot change its password")
        self.db.log(user.username, "PASSWORD_CHANGED")
        return True

    def _check_password(self, password):
        if len(password or "") < self.MIN_PASSWORD:
            raise CustomsError(f"Password must be at least {self.MIN_PASSWORD} characters")

    def list_users(self, user):
        self._need(user, "users")
        return self.db.list_users()

    def add_user(self, user, username, password, role):
        self._need(user, "users")
        username = (username or "").strip()
        if not username or role not in PERMS:
            raise CustomsError("Enter a user name and a valid role")
        self._check_password(password)
        try:
            self.db.create_user(username, password, role)
        except Exception:
            raise CustomsError(f"User {username} already exists")
        self.db.log(user.username, "ADD_USER", f"{username} ({role})")

    def remove_user(self, user, username):
        self._need(user, "users")
        if username == user.username:
            raise CustomsError("You cannot delete your own account")
        row = self.db.get_user(username)
        if row is None:
            raise CustomsError("User not found")
        self._guard_last_manager(row, losing=True)
        self.db.delete_user(username)
        self.db.log(user.username, "REMOVE_USER", username)

    def backup(self, user, path):
        self._need(user, "backup")
        self.db.backup(path)
        self.db.log(user.username, "BACKUP", path)

    # ---- permissions
    def permissions_of(self, user):
        """What this user may do *now*: role defaults, then the admin's per-user changes.

        The database is asked every time, so changing a role, disabling an account or
        granting a permission takes effect immediately, without a new sign-in."""
        row = self.db.get_user(user.username)
        if row is None:
            if user.username in _OUTSIDE_DB or user.username.startswith("env-"):
                return set(PERMS.get(user.role, set()))
            return set()  # the account was deleted while signed in
        if not row["active"]:
            return set()
        allowed = set(PERMS.get(row["role"], set()))
        for perm, on in self.db.get_overrides(user.username).items():
            if perm in PERM_INFO:
                (allowed.add if on else allowed.discard)(perm)
        return allowed

    def _need(self, user, perm):
        if perm not in self.permissions_of(user):
            self.db.log(user.username, "DENIED", perm)
            raise PermissionDenied(f"Your role ({user.role}) cannot do this action")

    def can(self, user, perm):
        return perm in self.permissions_of(user)

    def is_admin_user(self, user):
        """True when the user may open the Admin panel (any admin permission)."""
        return bool(set(ADMIN_PERMS) & self.permissions_of(user))

    # ---- admin: accounts
    def _target(self, actor, username, action):
        if username == actor.username and action != "password":
            raise CustomsError("You cannot change your own account here")
        row = self.db.get_user(username)
        if row is None:
            raise CustomsError("User not found")
        return row

    def _guard_last_manager(self, row, losing):
        if row["role"] == "manager" and row["active"] and losing and self.db.active_manager_count() <= 1:
            raise CustomsError("At least one active manager must remain")

    def set_user_role(self, user, username, role):
        self._need(user, "users")
        if role not in ROLES:
            raise CustomsError("Enter a user name and a valid role")
        row = self._target(user, username, "role")
        if row["role"] == role:
            return
        self._guard_last_manager(row, losing=role != "manager")
        self.db.set_role(username, role)
        self.db.log(user.username, "SET_ROLE", f"{username}: {row['role']} -> {role}")

    def set_user_active(self, user, username, active):
        self._need(user, "users")
        row = self._target(user, username, "active")
        self._guard_last_manager(row, losing=not active)
        self.db.set_active(username, active)
        self.db.log(user.username, "ENABLE_USER" if active else "DISABLE_USER", username)

    def reset_user_password(self, user, username, new_password):
        """An admin sets a new password for someone who forgot theirs."""
        self._need(user, "users")
        self._target(user, username, "password")
        self._check_password(new_password)
        self.db.set_password(username, new_password)
        self.db.log(user.username, "RESET_PASSWORD", username)

    # ---- admin: per-user permissions
    def user_permissions(self, user, username):
        """{'role', 'base', 'granted', 'revoked', 'effective'} for the permission editor."""
        self._need(user, "permissions")
        row = self.db.get_user(username)
        if row is None:
            raise CustomsError("User not found")
        base = set(PERMS.get(row["role"], set()))
        over = {p: on for p, on in self.db.get_overrides(username).items() if p in PERM_INFO}
        granted = {p for p, on in over.items() if on and p not in base}
        revoked = {p for p, on in over.items() if not on and p in base}
        effective = (base | granted) - revoked
        return {"role": row["role"], "active": bool(row["active"]), "base": base,
                "granted": granted, "revoked": revoked, "effective": effective}

    def set_user_permission(self, user, username, perm, allowed):
        """allowed: True = grant, False = revoke, None = back to the role default."""
        self._need(user, "permissions")
        if perm not in PERM_INFO:
            raise CustomsError("Unknown permission")
        row = self._target(user, username, "permission")
        base = perm in PERMS.get(row["role"], set())
        if allowed is not None and allowed == base:
            allowed = None  # same as the role default: nothing to store
        self.db.set_override(username, perm, allowed)
        label = {True: "granted", False: "revoked", None: "reset"}[allowed]
        self.db.log(user.username, "SET_PERMISSION", f"{username}: {perm} {label}")

    def reset_user_permissions(self, user, username):
        self._need(user, "permissions")
        self._target(user, username, "permission")
        self.db.clear_overrides(username)
        self.db.log(user.username, "RESET_PERMISSIONS", username)

    # ---- admin: audit log, restore, summary
    def audit_log(self, user, limit=500, text=""):
        self._need(user, "audit")
        return self.db.audit(limit, (text or "").strip())

    def restore(self, user, path):
        """Replace all customs data with a backup file (needs the 'restore' permission)."""
        self._need(user, "restore")
        try:
            self.db.restore(path)
        except ValueError as error:
            raise CustomsError(str(error)) from None
        except OSError as error:
            raise CustomsError(str(error)) from None
        self._load_settings()
        # The log lives inside the restored data, so the action is recorded after it.
        self.db.log(user.username, "RESTORE", path)

    def admin_summary(self, user):
        if not self.is_admin_user(user):
            self.db.log(user.username, "DENIED", "admin")
            raise PermissionDenied(f"Your role ({user.role}) cannot do this action")
        users = self.db.list_users()
        counts = self.db.status_counts()
        return {"users": len(users), "disabled": sum(1 for u in users if not u["active"]),
                "managers": sum(1 for u in users if u["role"] == "manager" and u["active"]),
                "containers": sum(counts.values()), "pending": counts["pending"],
                "cleared": counts["cleared"], "hold": counts["hold"], "rejected": counts["rejected"],
                "invoices": len(self.db.list_invoices()), "revenue": self.db.revenue(),
                "log_entries": len(self.db.audit(100000))}

    # ---- containers
    @staticmethod
    def _parse(f):
        try:
            c = Container(str(f["id"]).strip(), str(f["ship"]).strip(), f["type"], f["cat"],
                          float(f["value"]), float(f["declared"]), float(f["actual"]), int(float(f["days"])))
        except (KeyError, ValueError):
            raise CustomsError("Please fill every field with valid numbers")
        if not c.id or not c.ship:
            raise CustomsError("Container ID and vessel are required")
        if c.type not in L.INSPECTION_FEE or c.cat not in L.DUTY:
            raise CustomsError("Unknown container type or category")
        if c.value < 0 or c.declared <= 0 or c.actual < 0 or c.days < 0:
            raise CustomsError("Value, weights and days must be positive")
        return c

    def add_container(self, user, fields):
        self._need(user, "edit_container")
        c = self._parse(fields)
        if self.db.get_container(c.id):
            raise CustomsError(f"Container {c.id} already exists")
        self.db.add_container(c)
        self.db.log(user.username, "ADD_CONTAINER", c.id)
        return c

    def update_container(self, user, fields):
        self._need(user, "edit_container")
        c = self._parse(fields)
        cur = self.db.get_container(c.id)
        if not cur:
            raise CustomsError("Container not found")
        if cur[1] != "pending":
            raise CustomsError("Only containers that are not inspected yet can be edited")
        self.db.update_container(c)
        self.db.log(user.username, "EDIT_CONTAINER", c.id)
        return c

    def get(self, cid):
        r = self.db.get_container(cid)
        if not r:
            raise CustomsError("Container not found")
        return r

    def search(self, text="", status=""):
        return self.db.list_containers(text.strip(), "" if status in ("", "all") else status)

    # ---- inspection & invoice
    def inspect(self, user, cid, checks):
        self._need(user, "inspect")
        c, status = self.get(cid)
        if status in ("cleared", "rejected"):
            raise CustomsError(f"Inspection is final ({status})")
        new, why = evaluate(c, checks)
        port_id = self.db.get_port_link(cid) if self.port_link else None
        if port_id:
            self.port_link.preflight(port_id, new)  # fails before anything is saved
            self.port_link.apply(port_id, new, user.username)
        self.db.save_inspection(cid, user.username, checks, new, why)
        self.db.set_status(cid, new)
        self.db.log(user.username, "INSPECT", f"{cid} -> {new}" + (f" ({'; '.join(why)})" if why else "")
                    + (f" [port {port_id}]" if port_id else ""))
        return new, why

    # ---- link to port containers
    def linked_port_id(self, cid):
        return self.db.get_port_link(cid)

    def port_links(self):
        return self.db.port_links()

    def link_port_container(self, user, cid, port_id):
        """Tie a customs container to a ship/storage container (manager only)."""
        self._need(user, "edit_container")
        if not self.port_link:
            raise CustomsError("The port database is not connected")
        port_id = (port_id or "").strip().upper()
        _, status = self.get(cid)
        self.port_link.get(port_id)  # must exist
        other = self.db.customs_id_for_port(port_id)
        if other and other != cid:
            raise CustomsError(f"Port container {port_id} is already linked to {other}")
        self.port_link.preflight(port_id, status)
        self.port_link.apply(port_id, status, user.username)  # catch up with a decision already made
        self.db.set_port_link(cid, port_id)
        self.db.log(user.username, "LINK", f"{cid} <-> {port_id}")
        return port_id

    def unlink_port_container(self, user, cid):
        self._need(user, "edit_container")
        self.get(cid)
        old = self.db.get_port_link(cid)
        if not old:
            raise CustomsError("This container is not linked")
        self.db.set_port_link(cid, None)
        self.db.log(user.username, "UNLINK", f"{cid} <-> {old}")

    def issue_invoice(self, user, cid):
        self._need(user, "invoice")
        c, status = self.get(cid)
        if status != "cleared":
            raise CustomsError("No invoice for a shipment that is not cleared")
        if self.db.get_invoice(cid):
            raise CustomsError("Invoice already issued for this container")
        inv = self.db.add_invoice(cid, calc_fees(c), user.username)
        self.db.log(user.username, "INVOICE", f"{inv['number']} {cid} total={inv['total']}")
        return inv

    # ---- dashboard & reports
    def dashboard(self):
        rows = self.db.list_containers()
        return {"counts": self.db.status_counts(), "total": len(rows), "revenue": self.db.revenue(),
                # only boxes still waiting for a decision can be late; a cleared one is done
                "overdue": [c.id for c, s in rows if s in ("pending", "hold") and overdue(c)],
                "near_limit": [(c.id, L.CFG["storage_limit"] - c.days) for c, s in rows
                               if s in ("pending", "hold") and not overdue(c)
                               and L.CFG["storage_limit"] - c.days <= self.NEAR_LIMIT_DAYS],
                "invoices": [(i["container_id"], i["total"]) for i in self.db.list_invoices()]}

    def monthly_stats(self, year):
        return self.db.monthly_stats(year)

    def export_containers(self, user, path):
        self._need(user, "export")
        rows = [dict(vars(c), status=s) for c, s in self.db.list_containers()]
        self.db.log(user.username, "EXPORT", f"containers -> {path}")
        return reports.write_csv(path, rows, reports.COLS_C)

    def export_invoices(self, user, path):
        self._need(user, "export")
        self.db.log(user.username, "EXPORT", f"invoices -> {path}")
        return reports.write_csv(path, self.db.list_invoices(), reports.COLS_I)

    def export_invoice_pdf(self, user, cid, path):
        self._need(user, "export")
        inv = self.db.get_invoice(cid)
        if not inv:
            raise CustomsError("No invoice issued yet")
        try:
            reports.invoice_pdf(inv, self.get(cid)[0], path)
        except ImportError:
            raise CustomsError("PDF export needs the reportlab package (pip install reportlab)")
        self.db.log(user.username, "EXPORT", f"invoice {inv['number']} -> {path}")
        return path

    def invoice_html(self, cid):
        inv = self.db.get_invoice(cid)
        if not inv:
            raise CustomsError("No invoice issued yet")
        return reports.invoice_html(inv, self.get(cid)[0])

    # ---- settings (manager only)
    def get_settings(self):
        return {"duty": dict(L.DUTY), "inspection_fee": dict(L.INSPECTION_FEE), "cfg": dict(L.CFG)}

    def update_settings(self, user, new):
        self._need(user, "settings")
        try:
            duty = {k: float(v) for k, v in new["duty"].items()}
            fee = {k: float(v) for k, v in new["inspection_fee"].items()}
            cfg = {k: float(v) for k, v in new["cfg"].items()}
        except (KeyError, ValueError, AttributeError):
            raise CustomsError("Settings must be numbers")
        if any(not 0 <= v <= 1 for v in duty.values()) or any(not 0 <= cfg[k] <= 1 for k in ("vat", "tolerance")):
            raise CustomsError("Rates must be between 0 and 1")
        if any(v < 0 for v in fee.values()) or any(cfg[k] < 0 for k in ("free_days", "day_fee", "storage_limit")):
            raise CustomsError("Fees and days cannot be negative")
        cfg["free_days"], cfg["storage_limit"] = int(cfg["free_days"]), int(cfg["storage_limit"])
        self._apply({"duty": duty, "inspection_fee": fee, "cfg": cfg})
        self.db.set_setting("config", json.dumps(self.get_settings()))
        self.db.log(user.username, "SETTINGS", "fee table updated")
        return True

    def _apply(self, s):
        L.DUTY.update(s["duty"])
        L.INSPECTION_FEE.update(s["inspection_fee"])
        L.CFG.update(s["cfg"])

    def _load_settings(self):
        L.reset_defaults()
        raw = self.db.get_setting("config")
        if raw:
            self._apply(json.loads(raw))
