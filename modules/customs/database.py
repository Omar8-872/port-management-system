"""SQLite persistence layer (tables: users, containers, inspections, invoices, audit_log, settings)."""
import hashlib, hmac, os, sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from modules.customs.logic import Container, Checks

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL, salt TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('officer','manager')));
CREATE TABLE IF NOT EXISTS containers(
  id TEXT PRIMARY KEY, ship TEXT NOT NULL, type TEXT NOT NULL, cat TEXT NOT NULL,
  value REAL NOT NULL, declared REAL NOT NULL, actual REAL NOT NULL, days INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','cleared','hold','rejected')));
CREATE TABLE IF NOT EXISTS inspections(
  id INTEGER PRIMARY KEY AUTOINCREMENT, container_id TEXT NOT NULL REFERENCES containers(id),
  officer TEXT NOT NULL, docs INTEGER, seal INTEGER, label INTEGER, prohibited INTEGER,
  status TEXT NOT NULL, reasons TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invoices(
  id INTEGER PRIMARY KEY AUTOINCREMENT, number TEXT UNIQUE,
  container_id TEXT UNIQUE NOT NULL REFERENCES containers(id),
  duty REAL, insp REAL, store REAL, vat REAL, total REAL, issued_by TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, username TEXT, action TEXT NOT NULL, details TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS user_permissions(
  username TEXT NOT NULL, perm TEXT NOT NULL, allowed INTEGER NOT NULL,
  PRIMARY KEY(username, perm));
CREATE INDEX IF NOT EXISTS ix_inspections_container ON inspections(container_id, id DESC);
CREATE INDEX IF NOT EXISTS ix_containers_status ON containers(status);
CREATE INDEX IF NOT EXISTS ix_audit_id ON audit_log(id DESC);
"""

DEMO_CONTAINERS = [
    Container("CNT-101", "MV Nile Star", "normal", "electronics", 80000, 12000, 12100, 3),
    Container("CNT-102", "MV Nile Star", "reefer", "food", 30000, 9000, 9050, 8),
    Container("CNT-103", "MV Delta", "hazard", "chemicals", 55000, 15000, 15800, 2),
    Container("CNT-104", "MV Delta", "normal", "clothes", 42000, 7000, 7010, 16),
    Container("CNT-105", "MV Alex", "normal", "machinery", 120000, 20000, 20000, 1),
]


# More ships' cargo. (container, days ago it was inspected or None, officer decision, invoice?)
# "cleared" rows pass inspection; the one "hold" row shows a failed weight check.
EXTRA_DEMO = [
    (Container("CNT-106", "MV Port Said Pearl", "normal", "electronics", 95000, 14000, 14050, 2), 52, "cleared", True),
    (Container("CNT-107", "MV Port Said Pearl", "normal", "machinery", 150000, 26000, 26100, 3), 50, "cleared", True),
    (Container("CNT-108", "MV Port Said Pearl", "reefer", "food", 48000, 18000, 18020, 4), 47, "cleared", False),
    (Container("CNT-109", "MV Suez Voyager", "normal", "clothes", 36000, 11500, 11520, 1), 21, "cleared", True),
    (Container("CNT-110", "MV Suez Voyager", "normal", "electronics", 110000, 31000, 31200, 2), None, "pending", False),
    (Container("CNT-111", "MV Suez Voyager", "reefer", "food", 52000, 16500, 16500, 3), None, "pending", False),
    (Container("CNT-112", "MV Alexandria Star", "normal", "machinery", 88000, 28000, 28100, 2), None, "pending", False),
    (Container("CNT-113", "MV Alexandria Star", "normal", "clothes", 27000, 9800, 9790, 1), None, "pending", False),
    (Container("CNT-114", "MV Alexandria Star", "hazard", "chemicals", 64000, 12000, 12900, 2), 3, "hold", False),
    (Container("CNT-115", "MV Red Sea Trader", "normal", "machinery", 175000, 33000, 33000, 2), 9, "cleared", True),
    (Container("CNT-116", "MV Red Sea Trader", "normal", "electronics", 69000, 12800, 12850, 3), 8, "cleared", False),
    (Container("CNT-117", "MV Red Sea Trader", "normal", "food", 21000, 10400, 10400, 1), 6, "cleared", True),
]


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


PBKDF2_ITERATIONS = 310_000   # used for every new or changed password
LEGACY_ITERATIONS = 100_000   # hashes written by older versions (plain hex, no prefix)
_PREFIX = "pbkdf2_sha256"


def hash_pw(password, salt_hex, iterations=PBKDF2_ITERATIONS):
    """Return ``pbkdf2_sha256$<iterations>$<hex>`` so the cost can be raised later."""
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), iterations).hex()
    return f"{_PREFIX}${iterations}${digest}"


def check_pw(stored, password, salt_hex):
    """Return ``(matches, needs_upgrade)``; old plain-hex hashes still verify (100k rounds)."""
    if stored.startswith(_PREFIX + "$"):
        try:
            iterations = int(stored.split("$")[1])
        except (IndexError, ValueError):
            return False, False
    else:
        iterations = LEGACY_ITERATIONS
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), iterations).hex()
        ok = hmac.compare_digest(stored, digest)
        return ok, ok
    candidate = hash_pw(password, salt_hex, iterations)
    return hmac.compare_digest(stored, candidate), iterations < PBKDF2_ITERATIONS


def _to_container(r):
    return Container(r["id"], r["ship"], r["type"], r["cat"], r["value"], r["declared"], r["actual"], r["days"])


class Database:
    def __init__(self, path=":memory:"):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        if path != ":memory:":
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.conn.commit()

    def _migrate(self):
        """Add the port link to databases created before it existed (data is kept)."""
        cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(containers)")]
        if "port_container_id" not in cols:
            self.conn.execute("ALTER TABLE containers ADD COLUMN port_container_id TEXT")
        ucols = [r["name"] for r in self.conn.execute("PRAGMA table_info(users)")]
        if "active" not in ucols:
            self.conn.execute("ALTER TABLE users ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        self.conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_containers_port "
                          "ON containers(port_container_id) WHERE port_container_id IS NOT NULL")

    def close(self):
        self.conn.close()

    # ---- users
    def create_user(self, username, password, role):
        salt = os.urandom(16).hex()
        with self.conn:
            self.conn.execute("INSERT INTO users(username,password_hash,salt,role) VALUES(?,?,?,?)",
                              (username, hash_pw(password, salt), salt, role))

    def verify_user(self, username, password):
        r = self.conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if not r or not r["active"]:
            return None
        ok, upgrade = check_pw(r["password_hash"], password, r["salt"])
        if not ok:
            return None
        if upgrade:  # silently move old hashes to the current cost
            with self.conn:
                self.conn.execute("UPDATE users SET password_hash=? WHERE username=?",
                                  (hash_pw(password, r["salt"]), r["username"]))
        return {"username": r["username"], "role": r["role"]}

    def get_user(self, username):
        r = self.conn.execute("SELECT id, username, role, active FROM users WHERE username=?", (username,)).fetchone()
        return dict(r) if r else None

    def set_password(self, username, password):
        salt = os.urandom(16).hex()
        with self.conn:
            cur = self.conn.execute("UPDATE users SET password_hash=?, salt=? WHERE username=?",
                                    (hash_pw(password, salt), salt, username))
        return cur.rowcount == 1

    def list_users(self):
        return [dict(r) for r in self.conn.execute("SELECT id, username, role, active FROM users ORDER BY id")]

    def delete_user(self, username):
        with self.conn:
            self.conn.execute("DELETE FROM user_permissions WHERE username=?", (username,))
            return self.conn.execute("DELETE FROM users WHERE username=?", (username,)).rowcount == 1

    def set_role(self, username, role):
        with self.conn:
            return self.conn.execute("UPDATE users SET role=? WHERE username=?", (role, username)).rowcount == 1

    def set_active(self, username, active):
        with self.conn:
            return self.conn.execute("UPDATE users SET active=? WHERE username=?",
                                     (1 if active else 0, username)).rowcount == 1

    def active_manager_count(self):
        return self.conn.execute("SELECT COUNT(*) FROM users WHERE role='manager' AND active=1").fetchone()[0]

    # ---- per-user permission overrides (on top of the role)
    def get_overrides(self, username):
        return {r["perm"]: bool(r["allowed"]) for r in self.conn.execute(
            "SELECT perm, allowed FROM user_permissions WHERE username=?", (username,))}

    def set_override(self, username, perm, allowed):
        """allowed True = granted, False = revoked, None = back to the role default."""
        with self.conn:
            if allowed is None:
                self.conn.execute("DELETE FROM user_permissions WHERE username=? AND perm=?", (username, perm))
            else:
                self.conn.execute(
                    "INSERT INTO user_permissions(username,perm,allowed) VALUES(?,?,?) "
                    "ON CONFLICT(username,perm) DO UPDATE SET allowed=excluded.allowed",
                    (username, perm, 1 if allowed else 0))

    def clear_overrides(self, username):
        with self.conn:
            self.conn.execute("DELETE FROM user_permissions WHERE username=?", (username,))

    def backup(self, path):
        """Consistent copy of the whole database (safe while the app is running)."""
        target = sqlite3.connect(path)
        try:
            self.conn.backup(target)
        finally:
            target.close()

    REQUIRED_TABLES = {"users", "containers", "inspections", "invoices", "audit_log", "settings"}

    @classmethod
    def check_backup_file(cls, path):
        """Raise ValueError unless ``path`` is a customs database made by this program."""
        if not os.path.isfile(path):
            raise ValueError("Backup file not found")
        try:
            src = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
        except sqlite3.Error:
            raise ValueError("This is not a valid backup file") from None
        try:
            names = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.Error:
            raise ValueError("This is not a valid backup file") from None
        finally:
            src.close()
        if not cls.REQUIRED_TABLES <= names:
            raise ValueError("This is not a customs backup file")

    def restore(self, path):
        """Replace everything in this database with the contents of a backup file."""
        self.check_backup_file(path)
        src = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            self.conn.commit()
            src.backup(self.conn)
        finally:
            src.close()
        self.conn.executescript(SCHEMA)
        self._migrate()
        self.conn.commit()

    def user_count(self):
        return self.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    # ---- containers
    def add_container(self, c):
        with self.conn:
            self.conn.execute("INSERT INTO containers(id,ship,type,cat,value,declared,actual,days) VALUES(?,?,?,?,?,?,?,?)",
                              (c.id, c.ship, c.type, c.cat, c.value, c.declared, c.actual, c.days))

    def update_container(self, c):
        with self.conn:
            self.conn.execute("UPDATE containers SET ship=?,type=?,cat=?,value=?,declared=?,actual=?,days=? WHERE id=?",
                              (c.ship, c.type, c.cat, c.value, c.declared, c.actual, c.days, c.id))

    def get_container(self, cid):
        r = self.conn.execute("SELECT * FROM containers WHERE id=?", (cid,)).fetchone()
        return (_to_container(r), r["status"]) if r else None

    def list_containers(self, search="", status=""):
        q, args = "SELECT * FROM containers WHERE 1=1", []
        if search:
            q += " AND (id LIKE ? OR ship LIKE ? OR cat LIKE ?)"
            args += [f"%{search}%"] * 3
        if status:
            q += " AND status=?"
            args.append(status)
        return [(_to_container(r), r["status"]) for r in self.conn.execute(q + " ORDER BY id", args)]

    def set_status(self, cid, status):
        with self.conn:
            self.conn.execute("UPDATE containers SET status=? WHERE id=?", (status, cid))

    # ---- link to the port database (ships / storage)
    def set_port_link(self, cid, port_id):
        with self.conn:
            self.conn.execute("UPDATE containers SET port_container_id=? WHERE id=?", (port_id, cid))

    def get_port_link(self, cid):
        r = self.conn.execute("SELECT port_container_id FROM containers WHERE id=?", (cid,)).fetchone()
        return r[0] if r else None

    def customs_id_for_port(self, port_id):
        r = self.conn.execute("SELECT id FROM containers WHERE port_container_id=?", (port_id,)).fetchone()
        return r[0] if r else None

    def port_links(self):
        return {r["id"]: r["port_container_id"] for r in
                self.conn.execute("SELECT id, port_container_id FROM containers WHERE port_container_id IS NOT NULL")}

    def status_counts(self):
        out = {"pending": 0, "cleared": 0, "hold": 0, "rejected": 0}
        for r in self.conn.execute("SELECT status, COUNT(*) n FROM containers GROUP BY status"):
            out[r["status"]] = r["n"]
        return out

    # ---- inspections
    def save_inspection(self, cid, officer, k, status, reasons, created_at=None):
        with self.conn:
            self.conn.execute("INSERT INTO inspections(container_id,officer,docs,seal,label,prohibited,status,reasons,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                              (cid, officer, k.docs, k.seal, k.label, k.prohibited, status, "; ".join(reasons), created_at or now()))

    def last_inspection(self, cid):
        r = self.conn.execute("SELECT * FROM inspections WHERE container_id=? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        if not r:
            return None
        return {"checks": Checks(bool(r["docs"]), bool(r["seal"]), bool(r["label"]), bool(r["prohibited"])),
                "status": r["status"], "reasons": r["reasons"], "officer": r["officer"], "at": r["created_at"]}

    # ---- invoices
    def add_invoice(self, cid, fees, user, created_at=None):
        with self.conn:
            cur = self.conn.execute("INSERT INTO invoices(container_id,duty,insp,store,vat,total,issued_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
                                    (cid, fees["duty"], fees["insp"], fees["store"], fees["vat"], fees["total"], user, created_at or now()))
            number = f"INV-{cur.lastrowid + 1000:05d}"
            self.conn.execute("UPDATE invoices SET number=? WHERE id=?", (number, cur.lastrowid))
        return self.get_invoice(cid)

    def get_invoice(self, cid):
        r = self.conn.execute("SELECT * FROM invoices WHERE container_id=?", (cid,)).fetchone()
        return dict(r) if r else None

    def list_invoices(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM invoices ORDER BY id")]

    def monthly_stats(self, year):
        """{month 1-12: {'invoices', 'revenue', 'inspections', 'cleared', 'hold', 'rejected'}}"""
        out = {m: {"invoices": 0, "revenue": 0.0, "inspections": 0, "cleared": 0, "hold": 0, "rejected": 0}
               for m in range(1, 13)}
        prefix = f"{int(year):04d}-"
        for r in self.conn.execute(
                "SELECT CAST(substr(created_at,6,2) AS INTEGER) m, COUNT(*) n, COALESCE(SUM(total),0) t "
                "FROM invoices WHERE created_at LIKE ? GROUP BY m", (prefix + "%",)):
            out[r["m"]]["invoices"], out[r["m"]]["revenue"] = r["n"], r["t"]
        for r in self.conn.execute(
                "SELECT CAST(substr(created_at,6,2) AS INTEGER) m, status, COUNT(*) n "
                "FROM inspections WHERE created_at LIKE ? GROUP BY m, status", (prefix + "%",)):
            out[r["m"]]["inspections"] += r["n"]
            if r["status"] in ("cleared", "hold", "rejected"):
                out[r["m"]][r["status"]] = r["n"]
        return out

    def revenue(self):
        return self.conn.execute("SELECT COALESCE(SUM(total),0) FROM invoices").fetchone()[0]

    # ---- audit & settings
    def log(self, username, action, details=""):
        with self.conn:
            self.conn.execute("INSERT INTO audit_log(ts,username,action,details) VALUES(?,?,?,?)", (now(), username, action, details))

    def audit(self, limit=300, text=""):
        q, args = "SELECT * FROM audit_log", []
        if text:
            q += " WHERE username LIKE ? OR action LIKE ? OR details LIKE ?"
            args += [f"%{text}%"] * 3
        return [dict(r) for r in self.conn.execute(q + " ORDER BY id DESC LIMIT ?", args + [limit])]

    def get_setting(self, key, default=None):
        r = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def set_setting(self, key, value):
        with self.conn:
            self.conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def _days_ago(n):
    return (datetime.now() - timedelta(days=n)).strftime("%Y-%m-%d %H:%M:%S")


def seed_extra_demo(db):
    """Add the extra ships' containers once (also to databases made by older versions)."""
    from modules.customs.logic import calc_fees, evaluate, Checks
    if db.get_setting("demo_extra_v2"):
        return
    for c, ago, status, invoice in EXTRA_DEMO:
        if db.get_container(c.id):
            continue
        db.add_container(c)
        if ago is None:
            continue
        when = _days_ago(ago)
        checks = Checks()
        if status == "hold":
            checks = Checks(docs=True, seal=True, label=True)  # the weight alone puts it on hold
        result, why = evaluate(c, checks)
        db.save_inspection(c.id, "officer", checks, result, why, created_at=when)
        db.set_status(c.id, result)
        db.log("officer", "INSPECT", f"{c.id} -> {result}" + (f" ({'; '.join(why)})" if why else ""))
        if invoice and result == "cleared":
            db.add_invoice(c.id, calc_fees(c), "officer", created_at=when)
    db.set_setting("demo_extra_v2", "1")


def seed_demo(db):
    """Demo users (officer/officer123, manager/manager123) and sample containers on first run."""
    if db.user_count() == 0:
        db.create_user("officer", "officer123", "officer")
        db.create_user("manager", "manager123", "manager")
    if not db.list_containers():
        for c in DEMO_CONTAINERS:
            db.add_container(c)


def seed_all_demo(db):
    """What the application uses: the basic demo data plus the extra ships' cargo."""
    seed_demo(db)
    seed_extra_demo(db)
