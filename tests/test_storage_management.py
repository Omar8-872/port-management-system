from __future__ import annotations

import unittest

from core.exceptions import CapacityError, InvalidAssignmentError, ValidationError
from core.models import ContainerStatus
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)
from modules.ships_containers.service import ContainerService
from modules.storage_management.models import StorageAction
from modules.storage_management.repository import InMemoryStorageRepository
from modules.storage_management.service import StorageManagementService


class StorageManagementServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        containers = InMemoryContainerRepository()
        ships = InMemoryShipRepository()
        self.container_service = ContainerService(containers, ships)
        self.storage_repository = InMemoryStorageRepository()
        self.service = StorageManagementService(
            self.storage_repository, self.container_service
        )
        self.service.add_location("DRY-01", "Dry cargo", 4, 100_000)
        self.service.add_location(
            "COLD-01", "Refrigerated", 4, 100_000, refrigerated=True
        )
        self.service.add_location("HAZ-01", "Hazardous cargo", 3, 90_000)

    def test_allocate_docked_container_updates_status_inventory_and_activity(self) -> None:
        allocation = self.service.allocate_container(
            "CMAU0001235", "DRY-01", actor="yard operator"
        )

        self.assertEqual(allocation.location_id, "DRY-01")
        self.assertEqual(
            self.container_service.get_container("CMAU0001235").status,
            ContainerStatus.IN_WAREHOUSE,
        )
        self.assertEqual(len(self.service.list_inventory()), 1)
        activity = self.service.list_activities()[0]
        self.assertEqual(activity.action, StorageAction.ALLOCATED)
        self.assertEqual(activity.to_location_id, "DRY-01")
        self.assertEqual(activity.actor, "yard operator")

    def test_container_at_sea_cannot_be_allocated(self) -> None:
        with self.assertRaises(InvalidAssignmentError):
            self.service.allocate_container("CMAU0001234", "DRY-01")

    def test_reefer_requires_refrigerated_location(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.allocate_container("CMAU0001236", "DRY-01")

        self.service.allocate_container("CMAU0001236", "COLD-01")
        self.assertEqual(
            self.service.list_inventory()[0].location.location_id, "COLD-01"
        )

    def test_location_slot_limit_is_enforced(self) -> None:
        self.service.add_location("ONE-SLOT", "Limited", 1, 100_000)
        self.service.allocate_container("CMAU0001235", "ONE-SLOT")

        self.container_service.update_container_status(
            "MSKU0005678", ContainerStatus.DOCKED
        )
        with self.assertRaises(CapacityError):
            self.service.allocate_container("MSKU0005678", "ONE-SLOT")

    def test_hazardous_cargo_must_be_stored_alone(self) -> None:
        self.service.allocate_container("CMAU0001235", "HAZ-01")
        self.container_service.update_container_status(
            "MSKU0005678", ContainerStatus.DOCKED
        )

        with self.assertRaises(ValidationError):
            self.service.allocate_container("MSKU0005678", "HAZ-01")

    def test_move_keeps_warehouse_status_and_records_both_locations(self) -> None:
        self.service.allocate_container("CMAU0001235", "DRY-01")

        moved = self.service.move_container("CMAU0001235", "COLD-01", actor="operator 2")

        self.assertEqual(moved.location_id, "COLD-01")
        self.assertEqual(
            self.container_service.get_container("CMAU0001235").status,
            ContainerStatus.IN_WAREHOUSE,
        )
        activity = self.service.list_activities()[0]
        self.assertEqual(activity.action, StorageAction.MOVED)
        self.assertEqual(activity.from_location_id, "DRY-01")
        self.assertEqual(activity.to_location_id, "COLD-01")

    def test_release_returns_container_to_dock_and_removes_active_inventory(self) -> None:
        self.service.allocate_container("CMAU0001235", "DRY-01")

        released = self.service.release_container("CMAU0001235", actor="operator 3")

        self.assertEqual(released.status, ContainerStatus.DOCKED)
        self.assertEqual(self.service.list_inventory(), [])
        self.assertEqual(self.service.list_activities()[0].action, StorageAction.RELEASED)

    def test_allocation_checks_weight_limit(self) -> None:
        self.service.add_location("LIGHT-01", "Light duty", 4, 10_000)
        with self.assertRaises(CapacityError):
            self.service.allocate_container("CMAU0001235", "LIGHT-01")


if __name__ == "__main__":
    unittest.main()
