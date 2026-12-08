"""Admin features: per-user permissions, accounts, restore, summary."""
from __future__ import annotations

import os
import tempfile
import unittest

from modules.customs.database import Database, seed_demo
from modules.customs.logic import Checks, CustomsError
from modules.customs.service import ADMIN_PERMS, PERM_INFO, CustomsService, PermissionDenied


class AdminPermissionTests(unittest.TestCase):
    def setUp(self):
        self.db = Database()
        seed_demo(self.db)
        self.svc = CustomsService(self.db)
        self.manager = self.svc.login("manager", "manager123")
        self.officer = self.svc.login("officer", "officer123")

    def test_role_defaults(self):
        self.assertEqual(self.svc.permissions_of(self.manager), set(PERM_INFO))
        self.assertEqual(self.svc.permissions_of(self.officer), {"view", "inspect", "invoice", "export"})
        self.assertTrue(self.svc.is_admin_user(self.manager))
        self.assertFalse(self.svc.is_admin_user(self.officer))

    def test_grant_and_revoke_take_effect_at_once(self):
        with self.assertRaises(PermissionDenied):
            self.svc.list_users(self.officer)
        self.svc.set_user_permission(self.manager, "officer", "users", True)
        self.assertEqual(len(self.svc.list_users(self.officer)), 2)  # no new sign-in needed
        self.assertTrue(self.svc.is_admin_user(self.officer))
        self.svc.set_user_permission(self.manager, "officer", "inspect", False)
        with self.assertRaises(PermissionDenied):
            self.svc.inspect(self.officer, "CNT-105", Checks(True, True, True, False))
        info = self.svc.user_permissions(self.manager, "officer")
        self.assertEqual(info["granted"], {"users"})
        self.assertEqual(info["revoked"], {"inspect"})
        self.svc.reset_user_permissions(self.manager, "officer")
        self.assertEqual(self.svc.permissions_of(self.officer), {"view", "inspect", "invoice", "export"})

    def test_setting_the_role_default_stores_nothing(self):
        self.svc.set_user_permission(self.manager, "officer", "inspect", True)  # already allowed
        self.assertEqual(self.db.get_overrides("officer"), {})

    def test_only_with_the_permission(self):
        with self.assertRaises(PermissionDenied):
            self.svc.set_user_permission(self.officer, "manager", "view", False)
        with self.assertRaises(PermissionDenied):
            self.svc.audit_log(self.officer)
        with self.assertRaises(PermissionDenied):
            self.svc.admin_summary(self.officer)
        with self.assertRaises(CustomsError):
            self.svc.set_user_permission(self.manager, "officer", "fly", True)

    def test_cannot_lock_yourself_out(self):
        for call in (lambda: self.svc.set_user_permission(self.manager, "manager", "users", False),
                     lambda: self.svc.set_user_role(self.manager, "manager", "officer"),
                     lambda: self.svc.set_user_active(self.manager, "manager", False)):
            with self.assertRaises(CustomsError):
                call()

    def test_last_manager_is_protected(self):
        self.svc.add_user(self.manager, "sara", "secret12", "manager")
        sara = self.svc.login("sara", "secret12")
        self.svc.set_user_role(sara, "manager", "officer")   # fine: sara stays a manager
        with self.assertRaises(CustomsError):
            self.svc.set_user_role(sara, "sara", "officer")
        with self.assertRaises(CustomsError):                # now sara is the only manager
            self.svc.remove_user(self.svc.login("sara", "secret12"), "sara")
        self.assertEqual(self.db.active_manager_count(), 1)

    def test_disabled_account_cannot_sign_in_or_act(self):
        self.svc.set_user_active(self.manager, "officer", False)
        with self.assertRaises(CustomsError):
            self.svc.login("officer", "officer123")
        self.assertEqual(self.svc.permissions_of(self.officer), set())  # already signed in: locked out
        self.svc.set_user_active(self.manager, "officer", True)
        self.assertEqual(self.svc.login("officer", "officer123").username, "officer")

    def test_deleted_user_loses_everything(self):
        self.svc.add_user(self.manager, "tmp", "secret12", "officer")
        tmp = self.svc.login("tmp", "secret12")
        self.svc.remove_user(self.manager, "tmp")
        self.assertEqual(self.svc.permissions_of(tmp), set())

    def test_reset_password_by_admin(self):
        self.svc.reset_user_password(self.manager, "officer", "fresh123")
        self.assertEqual(self.svc.login("officer", "fresh123").username, "officer")
        with self.assertRaises(CustomsError):
            self.svc.reset_user_password(self.manager, "officer", "123")
        with self.assertRaises(PermissionDenied):
            self.svc.reset_user_password(self.officer, "manager", "fresh123")

    def test_change_role_and_audit_trail(self):
        self.svc.set_user_role(self.manager, "officer", "manager")
        self.assertTrue(self.svc.can(self.officer, "settings") or self.svc.permissions_of(self.officer) == set(PERM_INFO))
        log = " ".join(f"{r['action']} {r['details']}" for r in self.svc.audit_log(self.manager))
        self.assertIn("SET_ROLE", log)
        self.assertTrue(self.svc.audit_log(self.manager, text="SET_ROLE"))
        self.assertEqual(self.svc.audit_log(self.manager, text="no-such-text-anywhere"), [])

    def test_builtin_fallback_account_keeps_role_permissions(self):
        from modules.customs.service import User
        self.assertEqual(self.svc.permissions_of(User("admin", "manager")), set(PERM_INFO))
        self.assertEqual(self.svc.permissions_of(User("env-user", "officer")), {"view", "inspect", "invoice", "export"})
        self.assertEqual(self.svc.permissions_of(User("stranger", "manager")), set())

    def test_restore_needs_permission_and_valid_file(self):
        with tempfile.TemporaryDirectory() as folder:
            good = os.path.join(folder, "b.db")
            self.svc.backup(self.manager, good)
            self.svc.add_user(self.manager, "late", "secret12", "officer")
            with self.assertRaises(PermissionDenied):
                self.svc.restore(self.officer, good)
            junk = os.path.join(folder, "junk.db")
            with open(junk, "w") as handle:
                handle.write("not a database")
            with self.assertRaises(CustomsError):
                self.svc.restore(self.manager, junk)
            with self.assertRaises(CustomsError):
                self.svc.restore(self.manager, os.path.join(folder, "missing.db"))
            self.assertIn("late", [u["username"] for u in self.svc.list_users(self.manager)])  # untouched
            self.svc.restore(self.manager, good)
            self.assertNotIn("late", [u["username"] for u in self.svc.list_users(self.manager)])
            self.assertEqual(self.svc.login("manager", "manager123").username, "manager")

    def test_summary(self):
        data = self.svc.admin_summary(self.manager)
        self.assertEqual((data["users"], data["managers"], data["containers"]), (2, 1, 5))
        self.assertEqual(set(ADMIN_PERMS) <= set(PERM_INFO), True)

    def test_old_database_gets_the_new_columns(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "old.db")
            conn = sqlite3.connect(path)
            conn.executescript("""CREATE TABLE users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
              password_hash TEXT NOT NULL, salt TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('officer','manager')));""")
            conn.commit()
            conn.close()
            old = Database(path)
            old.create_user("boss", "secret12", "manager")
            self.assertEqual(old.verify_user("boss", "secret12")["role"], "manager")
            self.assertEqual(old.list_users()[0]["active"], 1)
            old.close()


if __name__ == "__main__":
    unittest.main()
