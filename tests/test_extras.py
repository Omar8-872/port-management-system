"""Table sorting, CSV export and dashboard figures (no window needed)."""
from __future__ import annotations

import csv
import os
import tempfile
import unittest

from core.tables import sort_rows, write_csv
from modules.customs.database import Database, seed_demo
from modules.customs.service import CustomsService
from modules.dashboard.stats import collect
from modules.database_reports.overview import OverviewService
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)
from modules.ships_containers.service import ContainerService
from modules.storage_management.repository import InMemoryStorageRepository
from modules.storage_management.service import StorageManagementService


def values(rows):
    return [value for value, _ in rows]


class SortTests(unittest.TestCase):
    def test_numbers_sort_by_value_not_text(self):
        rows = [("10", 1), ("9", 2), ("1,200 kg", 3)]
        self.assertEqual(values(sort_rows(rows)), ["9", "10", "1,200 kg"])

    def test_empty_values_stay_last_both_ways(self):
        rows = [("—", 1), ("B", 2), ("a", 3)]
        self.assertEqual(values(sort_rows(rows)), ["a", "B", "—"])
        self.assertEqual(values(sort_rows(rows, reverse=True)), ["B", "a", "—"])

    def test_dates_sort_as_text(self):
        rows = [("2026-12-08 10:00", 1), ("2026-01-30 09:00", 2)]
        self.assertEqual(values(sort_rows(rows))[0], "2026-01-30 09:00")


class CsvTests(unittest.TestCase):
    def test_arabic_and_formulas(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "t.csv")
            self.assertEqual(write_csv(path, ["الحالة"], [["=1+1"], ["-5"], ["007"]]), 3)
            with open(path, encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(list(csv.reader(handle)),
                                 [["الحالة"], ["'=1+1"], ["-5"], ["007"]])


class DashboardTests(unittest.TestCase):
    def setUp(self):
        ships, boxes = InMemoryShipRepository(), InMemoryContainerRepository()
        self.storage = StorageManagementService(
            InMemoryStorageRepository(), ContainerService(boxes, ships))
        self.storage.add_location("DRY-01", "Dry cargo", 50, 1_000_000)
        db = Database()
        self.addCleanup(db.close)
        seed_demo(db)
        self.customs = CustomsService(db)
        self.overview = OverviewService(ship_repository=ships, container_repository=boxes,
                                        storage_service=self.storage,
                                        customs_service=self.customs)

    def test_cards_match_the_services(self):
        data = collect(self.overview, self.storage, self.customs)
        self.assertEqual(data.cards["free"], 50)
        self.assertEqual(data.cards["stored"], 0)
        self.assertEqual(data.cards["containers"], sum(n for _, n in data.statuses))
        self.assertEqual(data.cards["overdue"], len(self.customs.dashboard()["overdue"]))
        self.assertEqual(sum("overdue" in a for a in data.alerts), data.cards["overdue"])


if __name__ == "__main__":
    unittest.main()
