"""Backup / restore helpers behind the Admin panel."""
from __future__ import annotations

import os
import tempfile
import unittest

from core import sqlite_store
from modules.auth import admin_tools
from modules.customs.database import Database, seed_all_demo
from modules.customs.logic import CustomsError
from modules.customs.service import CustomsService, PermissionDenied


class AdminToolsTests(unittest.TestCase):
    def setUp(self):
        self.db = Database()
        seed_all_demo(self.db)
        self.svc = CustomsService(self.db)
        self.manager = self.svc.login("manager", "manager123")
        self.officer = self.svc.login("officer", "officer123")
        self.conn = sqlite_store.open_db(":memory:")
        sqlite_store.SqliteShipRepository(self.conn, extras=True)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def ships(self):
        return self.conn.execute("SELECT COUNT(*) FROM ships").fetchone()[0]

    def test_backup_writes_both_files(self):
        path = os.path.join(self.folder.name, "b.db")
        written = admin_tools.backup_all(self.svc, self.manager, path, self.conn)
        self.assertEqual(written, [path, admin_tools.ops_path_for(path)])
        self.assertTrue(all(os.path.getsize(p) > 0 for p in written))
        with self.assertRaises(PermissionDenied):
            admin_tools.backup_all(self.svc, self.officer, os.path.join(self.folder.name, "x.db"), self.conn)

    def test_restore_brings_back_both_databases(self):
        path = os.path.join(self.folder.name, "b.db")
        admin_tools.backup_all(self.svc, self.manager, path, self.conn)
        self.svc.add_user(self.manager, "late", "secret12", "officer")
        self.conn.execute("DELETE FROM ships")
        self.conn.commit()
        self.assertTrue(admin_tools.restore_all(self.svc, self.manager, path, self.conn))
        self.assertEqual(self.ships(), 9)
        self.assertNotIn("late", [u["username"] for u in self.svc.list_users(self.manager)])

    def test_bad_ops_file_changes_nothing(self):
        path = os.path.join(self.folder.name, "b.db")
        admin_tools.backup_all(self.svc, self.manager, path, self.conn)
        with open(admin_tools.ops_path_for(path), "w") as handle:
            handle.write("broken")
        self.svc.add_user(self.manager, "late", "secret12", "officer")
        with self.assertRaises(CustomsError):
            admin_tools.restore_all(self.svc, self.manager, path, self.conn)
        self.assertIn("late", [u["username"] for u in self.svc.list_users(self.manager)])

    def test_restore_denied_without_permission(self):
        path = os.path.join(self.folder.name, "b.db")
        admin_tools.backup_all(self.svc, self.manager, path, self.conn)
        with self.assertRaises(PermissionDenied):
            admin_tools.restore_all(self.svc, self.officer, path, self.conn)

    def test_quick_backup_keeps_only_the_newest(self):
        for _ in range(4):
            admin_tools.quick_backup(self.svc, self.manager, self.folder.name, self.conn, keep=2)
        names = sorted(os.listdir(self.folder.name))
        self.assertEqual(len([n for n in names if not n.endswith("_ops.db")]), 2)
        self.assertEqual(len([n for n in names if n.endswith("_ops.db")]), 2)

    def test_audit_csv(self):
        path = os.path.join(self.folder.name, "audit.csv")
        rows = self.svc.audit_log(self.manager)
        self.assertEqual(admin_tools.export_audit_csv(rows, path), len(rows))
        with open(path, encoding="utf-8-sig") as handle:
            self.assertEqual(handle.readline().strip(), "time,user,action,details")


if __name__ == "__main__":
    unittest.main()
