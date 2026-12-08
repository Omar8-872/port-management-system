from __future__ import annotations

import unittest

from core.exceptions import (
    CapacityError,
    DuplicateEntityError,
    EntityNotFoundError,
    InvalidAssignmentError,
    InvalidStateTransitionError,
    PortManagementError,
    ValidationError,
)
from core.models import (
    CONTAINER_ID_PATTERN,
    Container,
    ContainerStatus,
    ContainerType,
    MAX_WEIGHT_BY_TYPE,
    Ship,
    ShipStatus,
    is_valid_container_id,
    max_weight_for_type,
    validate_container_id,
)


class ContainerIdTests(unittest.TestCase):
    def test_valid_ids(self) -> None:
        for value in ("CMAU0001234", "MSKU0005678", "TCLU0000001"):
            self.assertTrue(is_valid_container_id(value), value)
            # must not raise
            validate_container_id(value)

    def test_invalid_ids(self) -> None:
        for value in (
            "",
            "CMAU000123",
            "CMAU00012345",
            "cmau0001234",
            "CMAU000123A",
            "CMAU-0001234",
            None,
            1234,
        ):
            self.assertFalse(is_valid_container_id(value), value)
            with self.assertRaises(ValidationError):
                validate_container_id(value)

    def test_pattern_matches_documented_shape(self) -> None:
        self.assertIsNotNone(CONTAINER_ID_PATTERN.fullmatch("CMAU0001234"))


class MaxWeightTests(unittest.TestCase):
    def test_limits_are_positive_and_type_specific(self) -> None:
        for container_type, limit in MAX_WEIGHT_BY_TYPE.items():
            self.assertGreater(limit, 0)
            self.assertEqual(max_weight_for_type(container_type), limit)

    def test_all_container_types_are_covered(self) -> None:
        self.assertEqual(set(MAX_WEIGHT_BY_TYPE), set(ContainerType))


class ContainerModelTests(unittest.TestCase):
    def test_defaults(self) -> None:
        container = Container("CMAU0001234")
        self.assertIsNone(container.ship_id)
        self.assertEqual(container.container_type, ContainerType.STANDARD_20FT)
        self.assertEqual(container.status, ContainerStatus.AT_SEA)
        self.assertEqual(container.weight, 0.0)
        self.assertEqual(container.max_weight, max_weight_for_type(ContainerType.STANDARD_20FT))

    def test_rejects_invalid_values(self) -> None:
        with self.assertRaises(ValueError):
            Container("")
        with self.assertRaises(ValueError):
            Container("CMAU0001234", container_type="not-a-type")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            Container("CMAU0001234", status="not-a-status")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            Container("CMAU0001234", weight=-1)
        with self.assertRaises(ValueError):
            Container("CMAU0001234", weight=True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            Container(
                "CMAU0001234",
                container_type=ContainerType.OPEN_TOP,
                weight=25_000.1,
            )

    def test_accepts_limit_boundary(self) -> None:
        container = Container(
            "CMAU0001234",
            container_type=ContainerType.OPEN_TOP,
            weight=max_weight_for_type(ContainerType.OPEN_TOP),
        )
        self.assertEqual(container.weight, 25_000.0)


class ShipModelTests(unittest.TestCase):
    def test_defaults_and_flags(self) -> None:
        ship = Ship("IMO1234567", "MV Test", "Captain", 2)
        self.assertEqual(ship.status, ShipStatus.ACTIVE)
        self.assertEqual(ship.current_container_count, 0)
        self.assertFalse(ship.is_full)
        self.assertTrue(ship.is_active)

        ship.container_ids.extend(["A", "B"])
        self.assertEqual(ship.current_container_count, 2)
        self.assertTrue(ship.is_full)

    def test_rejects_bad_values(self) -> None:
        with self.assertRaises(ValueError):
            Ship("", "Name", "Captain", 1)
        with self.assertRaises(ValueError):
            Ship("IMO1", "Name", "Captain", -1)
        with self.assertRaises(ValueError):
            Ship("IMO1", "Name", "Captain", True)  # type: ignore[arg-type]


class ExceptionHierarchyTests(unittest.TestCase):
    def test_all_domain_errors_share_base(self) -> None:
        for error in (
            ValidationError,
            DuplicateEntityError,
            EntityNotFoundError,
            CapacityError,
            InvalidStateTransitionError,
            InvalidAssignmentError,
        ):
            self.assertTrue(issubclass(error, PortManagementError))


if __name__ == "__main__":
    unittest.main()
