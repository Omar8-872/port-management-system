from __future__ import annotations

import unittest

from core.models import ContainerStatus, ContainerType
from modules.customs.database import Database as CustomsDatabase
from modules.customs.database import seed_demo
from modules.customs.logic import Checks
from modules.customs.service import CustomsService
from modules.database_reports.overview import OverviewService
from modules.delivery_testing.delivery import DeliveryService
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)
from modules.ships_containers.service import ContainerService, ShipService
from modules.storage_management.repository import InMemoryStorageRepository
from modules.storage_management.service import StorageManagementService


class EndToEndWorkflowTests(unittest.TestCase):
    """Ship -> container -> assignment -> warehouse -> customs -> delivery."""

    def test_full_workflow(self) -> None:
        # 1. Ships & Containers ----------------------------------------- #
        ships = InMemoryShipRepository()
        containers = InMemoryContainerRepository()
        ship_service = ShipService(ships)
        container_service = ContainerService(containers, ships)

        ship = ship_service.add_ship(
            "IMO7777777", "MV Integration", "Captain Flow", 5
        )
        container = container_service.add_container(
            "INTE0000001",
            ship.ship_id,
            ContainerType.STANDARD_20FT,
            10_000,
        )
        self.assertEqual(container.ship_id, ship.ship_id)
        self.assertIn("INTE0000001", ships.get(ship.ship_id).container_ids)

        # 2. Unload and prepare for the warehouse ----------------------- #
        container_service.unassign_container("INTE0000001")
        container_service.update_container_status(
            "INTE0000001", ContainerStatus.DOCKED
        )

        # 3. Storage management ----------------------------------------- #
        storage_repo = InMemoryStorageRepository()
        storage_service = StorageManagementService(storage_repo, container_service)
        storage_service.add_location(
            "INT-WH", "Integration warehouse", 10, 250_000
        )
        allocation = storage_service.allocate_container("INTE0000001", "INT-WH")
        self.assertEqual(allocation.location_id, "INT-WH")
        self.assertEqual(
            container_service.get_container("INTE0000001").status,
            ContainerStatus.IN_WAREHOUSE,
        )
        self.assertEqual(len(storage_service.list_inventory()), 1)

        # 4. Release back to the quay ----------------------------------- #
        released = storage_service.release_container("INTE0000001")
        self.assertEqual(released.status, ContainerStatus.DOCKED)
        self.assertEqual(storage_service.list_inventory(), [])

        # 5. Customs inspection and invoice ----------------------------- #
        db = CustomsDatabase()
        self.addCleanup(db.close)
        seed_demo(db)
        customs = CustomsService(db)
        manager = customs.login("manager", "manager123")
        customs.add_container(
            manager,
            {
                "id": "INTE0000001",
                "ship": "MV Integration",
                "type": "normal",
                "cat": "electronics",
                "value": 10_000,
                "declared": 10_000,
                "actual": 10_000,
                "days": 0,
            },
        )
        status, reasons = customs.inspect(manager, "INTE0000001", Checks())
        self.assertEqual(status, "cleared")
        self.assertEqual(reasons, [])
        invoice = customs.issue_invoice(manager, "INTE0000001")
        self.assertGreater(invoice["total"], 0)

        # 6. Mirror the customs decision on the shared container -------- #
        container_service.update_container_status(
            "INTE0000001", ContainerStatus.IN_CUSTOMS
        )
        container_service.update_container_status(
            "INTE0000001", ContainerStatus.CLEARED
        )

        # 7. Delivery / truck exit -------------------------------------- #
        delivery = DeliveryService(containers)
        note = delivery.create_note("INTE0000001", "TRK-9", "Cairo")
        self.assertEqual(note.status, "cleared")
        note = delivery.complete_delivery("INTE0000001")
        self.assertEqual(note.status, "delivered")
        self.assertEqual(
            container_service.get_container("INTE0000001").status,
            ContainerStatus.DELIVERED,
        )

        # 8. Reporting over the shared state ---------------------------- #
        overview = OverviewService(
            ship_repository=ships,
            container_repository=containers,
            storage_service=storage_service,
            customs_service=customs,
        )
        data = overview.get_overview()
        self.assertGreaterEqual(data["total_ships"], 4)
        self.assertGreaterEqual(data["total_containers"], 7)
        self.assertGreater(data["revenue"], 0)
        self.assertIn("INTE0000001", [c.container_id for c in data["containers"]])

    def test_customs_officer_cannot_edit_containers(self) -> None:
        db = CustomsDatabase()
        self.addCleanup(db.close)
        seed_demo(db)
        customs = CustomsService(db)
        officer = customs.login("officer", "officer123")
        from modules.customs.service import PermissionDenied

        with self.assertRaises(PermissionDenied):
            customs.add_container(
                officer,
                {
                    "id": "INTE0000002",
                    "ship": "MV Integration",
                    "type": "normal",
                    "cat": "food",
                    "value": 1000,
                    "declared": 1000,
                    "actual": 1000,
                    "days": 0,
                },
            )


if __name__ == "__main__":
    unittest.main()
