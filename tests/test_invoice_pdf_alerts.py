from __future__ import annotations

import os
import tempfile
import unittest

from modules.customs.database import Database, seed_demo
from modules.customs.logic import Checks, CustomsError
from modules.customs.service import CustomsService, PermissionDenied
from modules.customs import i18n


class InvoicePdfTests(unittest.TestCase):
    def setUp(self):
        i18n.set_lang("en")
        self.db = Database()
        seed_demo(self.db)
        self.svc = CustomsService(self.db)
        self.manager = self.svc.login("manager", "manager123")
        self.officer = self.svc.login("officer", "officer123")
        self.svc.inspect(self.officer, "CNT-101", Checks(True, True, True, False))
        self.svc.issue_invoice(self.officer, "CNT-101")

    def tearDown(self):
        i18n.set_lang("en")

    def test_pdf_is_written(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "i.pdf")
            self.svc.export_invoice_pdf(self.officer, "CNT-101", path)
            data = open(path, "rb").read()
            self.assertTrue(data.startswith(b"%PDF"))
            self.assertGreater(len(data), 800)

    def test_pdf_in_arabic_mode_does_not_crash(self):
        i18n.set_lang("ar")
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "i.pdf")
            self.svc.export_invoice_pdf(self.officer, "CNT-101", path)
            self.assertTrue(open(path, "rb").read().startswith(b"%PDF"))

    def test_no_invoice_no_pdf(self):
        with self.assertRaises(CustomsError):
            self.svc.export_invoice_pdf(self.officer, "CNT-102", "x.pdf")


class NearLimitTests(unittest.TestCase):
    def test_dashboard_reports_containers_close_to_the_limit(self):
        db = Database()
        seed_demo(db)
        svc = CustomsService(db)  # storage_limit is 14 days by default
        # demo: CNT-104 (16 days) is already overdue; add one at 13 days (1 day left)
        from modules.customs.logic import Container
        db.add_container(Container("CNT-200", "MV Test", "normal", "food", 1000, 100, 100, 13))
        data = svc.dashboard()
        self.assertIn(("CNT-200", 1), data["near_limit"])
        self.assertNotIn("CNT-104", [c for c, _ in data["near_limit"]])
        self.assertIn("CNT-104", data["overdue"])


if __name__ == "__main__":
    unittest.main()
