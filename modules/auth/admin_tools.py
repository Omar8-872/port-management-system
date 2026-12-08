"""Admin helpers with no window code: backup, restore and audit export (easy to test)."""
from __future__ import annotations

import csv
import os
import sqlite3
from datetime import datetime
from pathlib import Path

from modules.customs.logic import CustomsError

OPS_SUFFIX = "_ops"
OPS_TABLES = {"meta", "ships", "containers", "storage_locations", "storage_allocations", "storage_activities"}


def ops_path_for(path: str) -> str:
    """The ships/containers/storage copy that sits next to a customs backup file."""
    return os.path.splitext(path)[0] + OPS_SUFFIX + ".db"


def _ops_source(ops_conn=None):
    """The live ops database: the app's own connection, else the file named in PORT_DB_FILE."""
    if ops_conn is not None:
        return ops_conn, False
    path = os.environ.get("PORT_DB_FILE")
    if path and os.path.exists(path):
        return sqlite3.connect(path), True
    return None, False


def backup_all(service, user, path: str, ops_conn=None) -> list[str]:
    """Customs data -> ``path``; ships, containers and storage -> ``path`` + ``_ops``."""
    service.backup(user, path)  # checks the 'backup' permission first
    written = [path]
    source, owned = _ops_source(ops_conn)
    if source is not None:
        target_path = ops_path_for(path)
        target = sqlite3.connect(target_path)
        try:
            source.backup(target)
        finally:
            target.close()
            if owned:
                source.close()
        written.append(target_path)
    return written


def quick_backup(service, user, folder: str | None = None, ops_conn=None, keep: int = 10) -> list[str]:
    """One-click backup into ``data/backups`` (or ``folder``); only the newest ``keep`` stay."""
    if folder is None:
        folder = str(Path(__file__).resolve().parents[2] / "data" / "backups")
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target, n = os.path.join(folder, f"port_backup_{stamp}.db"), 1
    while os.path.exists(target):  # two clicks in the same second must not overwrite each other
        n += 1
        target = os.path.join(folder, f"port_backup_{stamp}_{n}.db")
    written = backup_all(service, user, target, ops_conn)
    mains = sorted(f for f in os.listdir(folder)
                   if f.startswith("port_backup_") and f.endswith(".db") and not f.endswith(OPS_SUFFIX + ".db"))
    for old in mains[:-keep] if keep > 0 else []:
        for name in (old, os.path.basename(ops_path_for(old))):
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass
    return written


def check_ops_file(path: str) -> None:
    """Raise CustomsError unless ``path`` looks like a ships/containers/storage backup."""
    try:
        src = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            names = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            src.close()
    except sqlite3.Error:
        raise CustomsError("This is not a valid backup file") from None
    if not OPS_TABLES <= names:
        raise CustomsError("This is not a valid backup file")


def restore_all(service, user, path: str, ops_conn=None) -> bool:
    """Restore customs data from ``path`` and, when ``path`` + ``_ops`` exists, the port data too.

    Returns True when the port data was restored as well. Nothing is changed if either
    file is not a valid backup."""
    service._need(user, "restore")
    ops_file = ops_path_for(path)
    with_ops = ops_conn is not None and os.path.isfile(ops_file)
    try:
        service.db.check_backup_file(path)
    except ValueError as error:
        raise CustomsError(str(error)) from None
    if with_ops:
        check_ops_file(ops_file)  # check both before touching anything
    service.restore(user, path)
    if with_ops:
        src = sqlite3.connect(Path(ops_file).resolve().as_uri() + "?mode=ro", uri=True)
        try:
            ops_conn.commit()
            src.backup(ops_conn)
        finally:
            src.close()
        from core.sqlite_store import SCHEMA

        ops_conn.executescript(SCHEMA)
        ops_conn.commit()
    return with_ops


def export_audit_csv(rows: list[dict], path: str) -> int:
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time", "user", "action", "details"])
        for r in rows:
            writer.writerow([r["ts"], r["username"], r["action"], r["details"] or ""])
    return len(rows)
