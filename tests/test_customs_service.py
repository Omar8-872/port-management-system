"""Integration tests: service layer + SQLite (in-memory or temp file)."""
import csv, os, tempfile, unittest
from modules.customs import logic as L
from modules.customs.logic import Checks, CustomsError
from modules.customs.service import CustomsService, PermissionDenied
from modules.customs.database import Database, seed_demo

GOOD = dict(id="CNT-900", ship="MV Test", type="normal", cat="electronics", value=1000, declared=1000, actual=1000, days=0)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.db = Database()
        seed_demo(self.db)
        self.svc = CustomsService(self.db)
        self.off = self.svc.login("officer", "officer123")
        self.mgr = self.svc.login("manager", "manager123")

    def tearDown(self):
        L.reset_defaults()
        self.db.close()

    def actions(self):
        return [r["action"] for r in self.db.audit()]

    # ---- security
    def test_login_wrong_password(self):
        with self.assertRaises(CustomsError):
            self.svc.login("officer", "bad")
        self.assertIn("LOGIN_FAILED", self.actions())

    def test_password_not_stored_in_plain_text(self):
        row = self.db.conn.execute("SELECT password_hash FROM users WHERE username='officer'").fetchone()
        self.assertNotIn("officer123", row[0])

    def test_roles(self):
        self.assertEqual((self.off.role, self.mgr.role), ("officer", "manager"))

    def test_officer_cannot_add_container(self):
        with self.assertRaises(PermissionDenied):
            self.svc.add_container(self.off, GOOD)
        self.assertIn("DENIED", self.actions())

    def test_officer_cannot_change_settings(self):
        with self.assertRaises(PermissionDenied):
            self.svc.update_settings(self.off, {"duty": {}, "inspection_fee": {}, "cfg": {}})

    # ---- containers
    def test_manager_adds_container(self):
        self.svc.add_container(self.mgr, GOOD)
        self.assertEqual(self.svc.get("CNT-900")[1], "pending")

    def test_duplicate_container_rejected(self):
        self.svc.add_container(self.mgr, GOOD)
        with self.assertRaises(CustomsError):
            self.svc.add_container(self.mgr, GOOD)

    def test_invalid_container_data(self):
        for bad in (dict(GOOD, value="abc"), dict(GOOD, declared=0), dict(GOOD, type="x"), dict(GOOD, id=" "), dict(GOOD, days=-1)):
            with self.assertRaises(CustomsError):
                self.svc.add_container(self.mgr, bad)

    def test_edit_only_before_inspection(self):
        self.svc.add_container(self.mgr, GOOD)
        self.svc.update_container(self.mgr, dict(GOOD, ship="MV New"))
        self.assertEqual(self.svc.get("CNT-900")[0].ship, "MV New")
        self.svc.inspect(self.off, "CNT-900", Checks())
        with self.assertRaises(CustomsError):
            self.svc.update_container(self.mgr, dict(GOOD, ship="X"))

    def test_search_and_filter(self):
        self.assertEqual([c.id for c, _ in self.svc.search("Delta")], ["CNT-103", "CNT-104"])
        self.svc.inspect(self.off, "CNT-101", Checks())
        self.assertEqual([c.id for c, _ in self.svc.search("", "cleared")], ["CNT-101"])

    # ---- inspection & invoice
    def test_clean_inspection_clears(self):
        self.assertEqual(self.svc.inspect(self.off, "CNT-101", Checks())[0], "cleared")

    def test_prohibited_rejects_and_is_final(self):
        self.assertEqual(self.svc.inspect(self.off, "CNT-101", Checks(prohibited=True))[0], "rejected")
        with self.assertRaises(CustomsError):
            self.svc.inspect(self.off, "CNT-101", Checks())

    def test_hold_can_be_reinspected(self):
        self.assertEqual(self.svc.inspect(self.off, "CNT-101", Checks(docs=False))[0], "hold")
        self.assertEqual(self.svc.inspect(self.off, "CNT-101", Checks())[0], "cleared")

    def test_last_inspection_is_saved(self):
        self.svc.inspect(self.off, "CNT-101", Checks(seal=False))
        last = self.db.last_inspection("CNT-101")
        self.assertFalse(last["checks"].seal)
        self.assertEqual(last["officer"], "officer")

    def test_invoice_requires_cleared(self):
        with self.assertRaises(CustomsError):
            self.svc.issue_invoice(self.off, "CNT-101")
        self.svc.inspect(self.off, "CNT-101", Checks(docs=False))
        with self.assertRaises(CustomsError):
            self.svc.issue_invoice(self.off, "CNT-101")

    def test_invoice_issued_once_with_number(self):
        self.svc.inspect(self.off, "CNT-101", Checks())
        inv = self.svc.issue_invoice(self.off, "CNT-101")
        self.assertTrue(inv["number"].startswith("INV-"))
        self.assertEqual(inv["total"], L.calc_fees(self.svc.get("CNT-101")[0])["total"])
        with self.assertRaises(CustomsError):
            self.svc.issue_invoice(self.off, "CNT-101")

    def test_invoice_numbers_are_unique(self):
        for cid in ("CNT-101", "CNT-105"):
            self.svc.inspect(self.off, cid, Checks())
        a, b = (self.svc.issue_invoice(self.off, c) for c in ("CNT-101", "CNT-105"))
        self.assertNotEqual(a["number"], b["number"])

    def test_invoice_html_contains_number(self):
        self.svc.inspect(self.off, "CNT-101", Checks())
        inv = self.svc.issue_invoice(self.off, "CNT-101")
        self.assertIn(inv["number"], self.svc.invoice_html("CNT-101"))

    # ---- audit, dashboard, alerts
    def test_audit_records_actions(self):
        self.svc.inspect(self.off, "CNT-101", Checks())
        self.assertIn("INSPECT", self.actions())
        self.assertIn("LOGIN", self.actions())

    def test_dashboard_numbers(self):
        self.svc.inspect(self.off, "CNT-101", Checks())
        self.svc.issue_invoice(self.off, "CNT-101")
        d = self.svc.dashboard()
        self.assertEqual((d["total"], d["counts"]["cleared"]), (5, 1))
        self.assertGreater(d["revenue"], 0)

    def test_storage_alert(self):
        self.assertEqual(self.svc.dashboard()["overdue"], ["CNT-104"])      # 16 days > 14-day limit

    # ---- settings
    def test_settings_change_fees_and_persist(self):
        s = self.svc.get_settings()
        s["duty"]["electronics"] = 0.5
        self.svc.update_settings(self.mgr, s)
        self.assertEqual(L.calc_fees(self.svc.get("CNT-101")[0])["duty"], 40000)
        CustomsService(self.db)                                            # new service reloads from DB
        self.assertEqual(L.DUTY["electronics"], 0.5)

    def test_invalid_settings_rejected(self):
        s = self.svc.get_settings()
        s["cfg"]["vat"] = 5
        with self.assertRaises(CustomsError):
            self.svc.update_settings(self.mgr, s)
        s["cfg"]["vat"] = .14
        s["inspection_fee"]["normal"] = -1
        with self.assertRaises(CustomsError):
            self.svc.update_settings(self.mgr, s)

    # ---- exports
    def test_csv_exports(self):
        self.svc.inspect(self.off, "CNT-101", Checks())
        self.svc.issue_invoice(self.off, "CNT-101")
        with tempfile.TemporaryDirectory() as d:
            p1, p2 = os.path.join(d, "c.csv"), os.path.join(d, "i.csv")
            self.assertEqual(self.svc.export_containers(self.off, p1), 5)
            self.assertEqual(self.svc.export_invoices(self.off, p2), 1)
            with open(p1, encoding="utf-8-sig") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["status"], "cleared")


if __name__ == "__main__":
    unittest.main(verbosity=2)


class PasswordHashTests(unittest.TestCase):
    def test_new_hash_is_versioned_and_old_hash_is_upgraded(self):
        import hashlib, os
        from modules.customs.database import Database, PBKDF2_ITERATIONS

        db = Database(":memory:")
        db.create_user("neo", "secret1", "officer")
        stored = db.conn.execute("SELECT password_hash FROM users WHERE username='neo'").fetchone()[0]
        self.assertTrue(stored.startswith(f"pbkdf2_sha256${PBKDF2_ITERATIONS}$"))

        salt = os.urandom(16).hex()
        legacy = hashlib.pbkdf2_hmac("sha256", b"old-pw", bytes.fromhex(salt), 100_000).hex()
        db.conn.execute("INSERT INTO users(username,password_hash,salt,role) VALUES('old',?,?,'officer')",
                        (legacy, salt))
        self.assertIsNotNone(db.verify_user("old", "old-pw"))
        self.assertIsNone(db.verify_user("old", "bad"))
        upgraded = db.conn.execute("SELECT password_hash FROM users WHERE username='old'").fetchone()[0]
        self.assertTrue(upgraded.startswith("pbkdf2_sha256$"))
        self.assertIsNotNone(db.verify_user("old", "old-pw"))
