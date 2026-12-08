from __future__ import annotations

import unittest

from core.exceptions import (
    CapacityError,
    DuplicateEntityError,
    EntityNotFoundError,
    InvalidAssignmentError,
    InvalidStateTransitionError,
    ValidationError,
)
from core.models import ContainerStatus, ContainerType, ShipStatus
from modules.ships_containers.permissions import (
    ADMIN_ROLE,
    USER_ROLE,
    RolePermissions,
)
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)
from modules.ships_containers.service import (
    ContainerService,
    ShipService,
    check_container_transition,
)


class ShipServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = InMemoryShipRepository()
        self.service = ShipService(self.repo)

    def test_add_and_get_ship(self) -> None:
        ship = self.service.add_ship("IMO0000001", "MV Test", "Captain Test", 10)
        self.assertEqual(ship.ship_id, "IMO0000001")
        self.assertEqual(self.service.get_ship("IMO0000001").name, "MV Test")

    def test_duplicate_ship_rejected(self) -> None:
        with self.assertRaises(DuplicateEntityError):
            self.service.add_ship("IMO1234567", "Duplicate", "Captain", 10)

    def test_validation(self) -> None:
        for args in (
            ("", "Name", "Captain", 1),
            ("IMO2", "", "Captain", 1),
            ("IMO2", "Name", "", 1),
            ("IMO2", "Name", "Captain", -1),
        ):
            with self.assertRaises(ValidationError):
                self.service.add_ship(*args)

    def test_update_ship(self) -> None:
        updated = self.service.update_ship(
            "IMO1234567", name="Renamed", captain="New Captain"
        )
        self.assertEqual(updated.name, "Renamed")
        self.assertEqual(updated.captain, "New Captain")
        with self.assertRaises(ValidationError):
            self.service.update_ship("IMO1234567", unknown=1)

    def test_decommission_requires_no_containers(self) -> None:
        with self.assertRaises(InvalidAssignmentError):
            self.service.decommission_ship("IMO1234567")

        self.service.add_ship("IMO0000002", "Empty", "Captain", 5)
        ship = self.service.decommission_ship("IMO0000002")
        self.assertEqual(ship.status, ShipStatus.DECOMMISSIONED)
        with self.assertRaises(ValidationError):
            self.service.decommission_ship("IMO0000002")

    def test_remove_ship(self) -> None:
        self.service.add_ship("IMO0000003", "Temp", "Captain", 5)
        self.service.remove_ship("IMO0000003")
        self.assertIsNone(self.service.get_ship("IMO0000003"))
        with self.assertRaises(EntityNotFoundError):
            self.service.remove_ship("missing")

    def test_capacity_cannot_drop_below_usage(self) -> None:
        with self.assertRaises(CapacityError):
            self.service.update_ship("IMO1234567", max_container_capacity=0)


class ContainerServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ships = InMemoryShipRepository()
        self.containers = InMemoryContainerRepository()
        self.ship_service = ShipService(self.ships)
        self.service = ContainerService(self.containers, self.ships)

    def test_add_container(self) -> None:
        container = self.service.add_container(
            "TEST0000001", None, ContainerType.STANDARD_20FT, 10_000
        )
        self.assertEqual(container.container_id, "TEST0000001")
        self.assertTrue(self.service.exists("TEST0000001"))

    def test_add_container_with_ship_assigns_both_sides(self) -> None:
        container = self.service.add_container(
            "TEST0000002", "IMO1234567", ContainerType.STANDARD_20FT, 10_000
        )
        self.assertEqual(container.ship_id, "IMO1234567")
        ship = self.ships.get("IMO1234567")
        self.assertIn("TEST0000002", ship.container_ids)

    def test_duplicate_and_invalid_container(self) -> None:
        self.service.add_container(
            "TEST0000003", None, ContainerType.STANDARD_20FT, 10_000
        )
        with self.assertRaises(DuplicateEntityError):
            self.service.add_container(
                "TEST0000003", None, ContainerType.STANDARD_20FT, 10_000
            )
        with self.assertRaises(ValidationError):
            self.service.add_container(
                "bad-id", None, ContainerType.STANDARD_20FT, 10_000
            )
        with self.assertRaises(ValidationError):
            self.service.add_container(
                "TEST0000004", None, "reefer", 10_000  # type: ignore[arg-type]
            )

    def test_assign_and_unassign(self) -> None:
        assignment = self.service.assign_container_to_ship(
            "CMAU0001234", "IMO1234567"
        )
        self.assertEqual(assignment.container_id, "CMAU0001234")
        self.assertEqual(
            self.service.get_container("CMAU0001234").ship_id, "IMO1234567"
        )
        unassigned = self.service.unassign_container("CMAU0001234")
        self.assertIsNone(unassigned.ship_id)
        with self.assertRaises(InvalidAssignmentError):
            self.service.unassign_container("CMAU0001234")

    def test_transfer_between_ships(self) -> None:
        self.service.assign_container_to_ship("CMAU0001234", "IMO1234567")
        self.service.transfer_container_to_ship("CMAU0001234", "IMO7654321")
        self.assertEqual(
            self.service.get_container("CMAU0001234").ship_id, "IMO7654321"
        )
        self.assertNotIn("CMAU0001234", self.ships.get("IMO1234567").container_ids)
        self.assertIn("CMAU0001234", self.ships.get("IMO7654321").container_ids)

    def test_ship_capacity_enforced(self) -> None:
        self.ship_service.add_ship("IMO0000004", "Small", "Captain", 0)
        with self.assertRaises(CapacityError):
            self.service.assign_container_to_ship("CMAU0001234", "IMO0000004")

    def test_ship_must_be_active(self) -> None:
        with self.assertRaises(InvalidAssignmentError):
            self.service.assign_container_to_ship("CMAU0001234", "IMO9999999")

    def test_status_transitions(self) -> None:
        self.service.update_container_status(
            "CMAU0001234", ContainerStatus.DOCKED
        )
        self.service.update_container_status(
            "CMAU0001234", ContainerStatus.IN_CUSTOMS
        )
        self.service.update_container_status(
            "CMAU0001234", ContainerStatus.CLEARED
        )
        self.service.update_container_status(
            "CMAU0001234", ContainerStatus.DELIVERED
        )
        self.assertEqual(
            self.service.get_container("CMAU0001234").status,
            ContainerStatus.DELIVERED,
        )

    def test_invalid_transition_rejected(self) -> None:
        with self.assertRaises(InvalidStateTransitionError):
            self.service.update_container_status(
                "CMAU0001234", ContainerStatus.CLEARED
            )
        with self.assertRaises(InvalidStateTransitionError):
            check_container_transition(
                ContainerStatus.DELIVERED, ContainerStatus.DOCKED
            )

    def test_remove_container_unassigns_first(self) -> None:
        self.service.remove_container("TCLU0000001")
        self.assertIsNone(self.service.get_container("TCLU0000001"))
        self.assertNotIn("TCLU0000001", self.ships.get("IMO1234567").container_ids)

    def test_update_weight_respects_type_limit(self) -> None:
        with self.assertRaises(ValidationError):
            self.service.update_container(
                "CMAU0001234",
                container_type=ContainerType.OPEN_TOP,
                weight=30_000,
            )


class PermissionTests(unittest.TestCase):
    def test_admin_has_full_access(self) -> None:
        access = RolePermissions.from_role(ADMIN_ROLE)
        self.assertTrue(access.is_admin)
        self.assertFalse(access.is_read_only)
        for attribute in (
            "can_add_ship",
            "can_edit_ship",
            "can_decommission_ship",
            "can_delete_ship",
            "can_add_container",
            "can_edit_container",
            "can_change_status",
            "can_delete_container",
            "can_assign",
            "can_unassign",
            "can_transfer",
            "can_reset",
        ):
            self.assertTrue(getattr(access, attribute), attribute)

    def test_user_is_read_only(self) -> None:
        access = RolePermissions.from_role(USER_ROLE)
        self.assertFalse(access.is_admin)
        self.assertTrue(access.is_read_only)
        self.assertTrue(access.can_view)
        self.assertTrue(access.can_refresh)
        self.assertTrue(access.can_filter)
        for attribute in (
            "can_add_ship",
            "can_edit_ship",
            "can_decommission_ship",
            "can_delete_ship",
            "can_add_container",
            "can_edit_container",
            "can_change_status",
            "can_delete_container",
            "can_assign",
            "can_unassign",
            "can_transfer",
            "can_reset",
        ):
            self.assertFalse(getattr(access, attribute), attribute)

    def test_invalid_role_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RolePermissions.from_role("superuser")
        with self.assertRaises(ValueError):
            RolePermissions.from_role(None)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
