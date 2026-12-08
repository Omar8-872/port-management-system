from __future__ import annotations

import os
import tempfile
import unittest

from modules.customs.database import Database, seed_demo
from modules.customs.logic import CustomsError
from modules.customs.service import CustomsService, PermissionDenied


class AccountsAndBackupTests(unittest.TestCase):
    def setUp(self):
        self.db = Database()
        seed_demo(self.db)
        self.svc = CustomsService(self.db)
        self.manager = self.svc.login("manager", "manager123")
        self.officer = self.svc.login("officer", "officer123")

    def test_change_password(self):
        self.svc.change_password(self.officer, "officer123", "newpass1")
        self.assertEqual(self.svc.login("officer", "newpass1").username, "officer")
        with self.assertRaises(CustomsError):
            self.svc.login("officer", "officer123")

    def test_change_password_checks(self):
        with self.assertRaises(CustomsError):
            self.svc.change_password(self.officer, "wrong", "newpass1")
        with self.assertRaises(CustomsError):
            self.svc.change_password(self.officer, "officer123", "123")

    def test_manager_manages_users_officer_cannot(self):
        self.svc.add_user(self.manager, "sara", "secret12", "officer")
        self.assertIn("sara", [u["username"] for u in self.svc.list_users(self.manager)])
        with self.assertRaises(CustomsError):
            self.svc.add_user(self.manager, "sara", "secret12", "officer")
        with self.assertRaises(CustomsError):
            self.svc.remove_user(self.manager, "manager")
        self.svc.remove_user(self.manager, "sara")
        with self.assertRaises(PermissionDenied):
            self.svc.list_users(self.officer)

    def test_backup_is_a_working_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "b.db")
            self.svc.backup(self.manager, path)
            copy = Database(path)
            self.assertEqual(copy.user_count(), 2)
            self.assertEqual(len(copy.list_containers()), 5)
            copy.close()
        with self.assertRaises(PermissionDenied):
            self.svc.backup(self.officer, "x.db")


if __name__ == "__main__":
    unittest.main()
