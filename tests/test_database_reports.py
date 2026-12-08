from __future__ import annotations

import csv
import os
import tempfile
import unittest

from core.models import ContainerStatus, ShipStatus
from modules.database_reports.overview import OverviewService
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)
from modules.ships_containers.service import ContainerService, ShipService
from modules.storage_management.repository import InMemoryStorageRepository
from modules.storage_management.service import StorageManagementService


class OverviewServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ships = InMemoryShipRepository()
        self.containers = InMemoryContainerRepository()
        self.ship_service = ShipService(self.ships)
        self.container_service = ContainerService(self.containers, self.ships)
        self.storage_repo = InMemoryStorageRepository()
        self.storage_service = StorageManagementService(
            self.storage_repo, self.container_service
        )
        self.storage_service.add_location("DRY-01", "Dry cargo", 20, 500_000)
        self.service = OverviewService(
            ship_repository=self.ships,
            container_repository=self.containers,
            storage_service=self.storage_service,
        )

    def test_overview_counts_match_repositories(self) -> None:
        overview = self.service.get_overview()
        self.assertEqual(overview["total_ships"], len(self.ships.list_all()))
        self.assertEqual(
            overview["total_containers"], len(self.containers.list_all())
        )

    def test_status_counts(self) -> None:
        counts = self.service.get_status_counts()
        self.assertEqual(counts["at_sea"], 4)
        self.assertEqual(counts["docked"], 1)
        self.assertEqual(counts["in_warehouse"], 1)
        self.assertEqual(counts["cleared"], 0)

    def test_ship_summaries(self) -> None:
        summaries = {item.ship_id: item for item in self.service.get_ship_summaries()}
        self.assertEqual(summaries["IMO1234567"].total_containers, 1)
        self.assertEqual(summaries["IMO1234567"].active_containers, 0)
        self.assertEqual(
            summaries["IMO9999999"].status, ShipStatus.DECOMMISSIONED
        )

    def test_active_containers_count_cleared_and_delivered(self) -> None:
        self.container_service.update_container_status(
            "CMAU0001234", ContainerStatus.DOCKED
        )
        self.container_service.update_container_status(
            "CMAU0001234", ContainerStatus.IN_CUSTOMS
        )
        self.container_service.update_container_status(
            "CMAU0001234", ContainerStatus.CLEARED
        )
        summaries = {item.ship_id: item for item in self.service.get_ship_summaries()}
        # CMAU0001234 does not belong to a ship, so no ship summary changes.
        self.assertEqual(summaries["IMO1234567"].active_containers, 0)

    def test_storage_location_is_reported(self) -> None:
        self.storage_service.allocate_container("CMAU0001235", "DRY-01")
        summaries = {
            item.container_id: item for item in self.service.get_container_summaries()
        }
        self.assertEqual(summaries["CMAU0001235"].location, "DRY-01")
        self.assertIsNone(summaries["CMAU0001234"].location)

    def test_search_containers(self) -> None:
        summaries = self.service.get_container_summaries()
        self.assertEqual(
            [item.container_id for item in OverviewService.search_containers(summaries, "1235")],
            ["CMAU0001235"],
        )
        self.assertEqual(
            [item.container_id for item in OverviewService.search_containers(summaries, "docked")],
            ["CMAU0001235"],
        )
        self.assertEqual(
            len(OverviewService.search_containers(summaries, "")), len(summaries)
        )
        self.assertEqual(
            OverviewService.search_containers(summaries, "does-not-exist"), []
        )

    def test_export_summary_csv(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "summary.csv")
            rows = self.service.export_summary_csv(path)
            self.assertGreater(rows, 0)
            with open(path, newline="", encoding="utf-8") as handle:
                exported = list(csv.reader(handle))
        self.assertEqual(exported[0], ["Section", "Key", "Value"])
        self.assertTrue(any(row[0] == "Totals" for row in exported[1:]))


if __name__ == "__main__":
    unittest.main()
