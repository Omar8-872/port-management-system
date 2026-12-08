from __future__ import annotations

import csv
import os
import tempfile
import unittest
from datetime import datetime

from core.models import ContainerStatus
from modules.customs.database import Database, seed_demo
from modules.customs.logic import Checks
from modules.customs.service import CustomsService
from modules.database_reports.overview import OverviewService
from modules.ships_containers.repository import InMemoryContainerRepository, InMemoryShipRepository
from modules.ships_containers.service import ContainerService
from modules.storage_management.models import StorageAction, StorageActivity
from modules.storage_management.repository import InMemoryStorageRepository
from modules.storage_management.service import StorageManagementService


class MonthlyReportTests(unittest.TestCase):
    def setUp(self):
        self.db = Database()
        seed_demo(self.db)
        self.customs = CustomsService(self.db)
        user = self.customs.login("officer", "officer123")
        self.customs.inspect(user, "CNT-101", Checks(True, True, True, False))   # cleared
        self.customs.inspect(user, "CNT-103", Checks(True, True, False, False))  # hold (hazard, no label)
        self.customs.issue_invoice(user, "CNT-101")
        # move the records into known months
        self.db.conn.execute("UPDATE invoices SET created_at='2025-03-10 10:00:00'")
        self.db.conn.execute("UPDATE inspections SET created_at='2025-03-09 09:00:00' WHERE container_id='CNT-101'")
        self.db.conn.execute("UPDATE inspections SET created_at='2025-05-02 09:00:00' WHERE container_id='CNT-103'")
        self.db.conn.commit()

        ships, containers = InMemoryShipRepository(), InMemoryContainerRepository()
        self.storage_repo = InMemoryStorageRepository()
        self.storage = StorageManagementService(self.storage_repo, ContainerService(containers, ships))
        for n, (month, action) in enumerate([(3, StorageAction.ALLOCATED), (3, StorageAction.ALLOCATED),
                                             (5, StorageAction.RELEASED), (2, StorageAction.ALLOCATED)]):
            year = 2025 if n < 3 else 2024  # the last one belongs to another year
            self.storage_repo.add_activity(StorageActivity(
                f"A{n}", datetime(year, month, 5), action, "CMAU0001235", "t"))
        self.overview = OverviewService(ships, containers, self.storage, self.customs)

    def test_rows_and_totals(self):
        rows = {r["month"]: r for r in self.overview.monthly_report(2025)}
        self.assertEqual(len(rows), 13)
        march = rows["2025-03"]
        self.assertEqual((march["invoices"], march["inspections"], march["cleared"]), (1, 1, 1))
        self.assertGreater(march["revenue"], 0)
        self.assertEqual(march["allocated"], 2)
        may = rows["2025-05"]
        self.assertEqual((may["hold"], may["released"]), (1, 1))
        self.assertEqual(rows["2025-04"]["invoices"], 0)
        total = rows["total"]
        self.assertEqual(total["invoices"], 1)
        self.assertEqual(total["allocated"], 2)          # the 2024 activity is excluded
        self.assertEqual(total["inspections"], 2)
        self.assertAlmostEqual(total["revenue"], march["revenue"])

    def test_other_year_is_empty(self):
        total = self.overview.monthly_report(2023)[-1]
        self.assertEqual((total["invoices"], total["inspections"], total["allocated"]), (0, 0, 0))

    def test_csv_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.csv")
            self.assertEqual(self.overview.export_monthly_csv(2025, path), 13)
            rows = list(csv.reader(open(path, encoding="utf-8-sig", newline="")))
            self.assertEqual(rows[0][:3], ["month", "invoices", "revenue"])
            self.assertEqual(rows[-1][0], "total")

    def test_works_without_customs_or_storage(self):
        bare = OverviewService(InMemoryShipRepository(), InMemoryContainerRepository())
        self.assertEqual(bare.monthly_report(2025)[-1]["invoices"], 0)


if __name__ == "__main__":
    unittest.main()
