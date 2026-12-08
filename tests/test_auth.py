from __future__ import annotations

import unittest

from modules.auth.login import login
from modules.auth.models import Session, User


class AuthTests(unittest.TestCase):
    def setUp(self) -> None:
        Session.reset()

    def tearDown(self) -> None:
        Session.reset()

    def test_manager_maps_to_admin(self) -> None:
        user = login("manager", "manager123")
        self.assertIsNotNone(user)
        self.assertEqual(user.username, "manager")
        self.assertEqual(user.role, "admin")
        self.assertTrue(user.is_admin)
        self.assertFalse(user.is_user)

    def test_officer_maps_to_user(self) -> None:
        user = login("officer", "officer123")
        self.assertIsNotNone(user)
        self.assertEqual(user.role, "user")
        self.assertTrue(user.is_user)
        self.assertFalse(user.is_admin)

    def test_wrong_credentials(self) -> None:
        self.assertIsNone(login("officer", "wrong"))
        self.assertIsNone(login("does-not-exist", "manager123"))
        self.assertIsNone(login("", "manager123"))
        self.assertIsNone(login("manager", ""))
        self.assertIsNone(login(None, None))  # type: ignore[arg-type]

    def test_no_hardcoded_fallback_accounts(self) -> None:
        self.assertIsNone(login("admin", "admin123"))
        self.assertIsNone(login("user", "user123"))

    def test_failed_attempts_reuse_one_database(self) -> None:
        session = Session.get()
        login("officer", "wrong")
        first = session.customs_db
        login("officer", "wrong2")
        self.assertIs(session.customs_db, first)
        self.assertIsNotNone(login("officer", "officer123"))
        self.assertIs(session.customs_db, first)

    def test_session_tracks_user_and_permissions(self) -> None:
        login("manager", "manager123")
        session = Session.get()
        self.assertIsNotNone(session.user)
        self.assertIsNotNone(session.access)
        self.assertTrue(session.access.is_admin)
        self.assertFalse(session.access.is_read_only)

    def test_logout_clears_session(self) -> None:
        login("officer", "officer123")
        session = Session.get()
        session.logout()
        self.assertIsNone(session.user)
        self.assertIsNone(session.access)

    def test_permissions_helper(self) -> None:
        admin = User("x", "admin")
        std = User("y", "user")
        self.assertTrue(admin.permissions().is_admin)
        self.assertTrue(std.permissions().is_read_only)

    def test_session_is_singleton(self) -> None:
        self.assertIs(Session.get(), Session.get())


if __name__ == "__main__":
    unittest.main()
