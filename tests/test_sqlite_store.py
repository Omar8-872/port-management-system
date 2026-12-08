from __future__ import annotations

import os
import tempfile
import unittest

from core import sqlite_store
from core.exceptions import DuplicateEntityError, EntityNotFoundError, InvalidAssignmentError
from core.models import Container, ContainerStatus, ContainerType, Ship
from modules.ships_containers.service import ContainerService, ShipService
from modules.storage_management.models import StorageAction
from modules.storage_management.service import StorageManagementService


def build(conn):
    ships = sqlite_store.SqliteShipRepository(conn)
    containers = sqlite_store.SqliteContainerRepository(conn)
    storage = sqlite_store.SqliteStorageRepository(conn)
    container_service = ContainerService(containers, ships)
    return ships, containers, storage, container_service


class SqliteRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = sqlite_store.open_db(":memory:")
        self.ships, self.containers, self.storage, self.cs = build(self.conn)

    def test_sample_data_is_seeded_once(self) -> None:
        self.assertEqual(len(self.ships.list_all()), 3)
        self.assertEqual(len(self.containers.list_all()), 6)
        build(self.conn)  # a second start must not duplicate the samples
        self.assertEqual(len(self.ships.list_all()), 3)

    def test_deleted_samples_do_not_come_back(self) -> None:
        self.containers.delete("MSKU0005678")
        build(self.conn)
        self.assertFalse(self.containers.exists("MSKU0005678"))

    def test_duplicate_and_missing(self) -> None:
        with self.assertRaises(DuplicateEntityError):
            self.ships.add(Ship("IMO1234567", "X", "Y", 5))
        with self.assertRaises(EntityNotFoundError):
            self.containers.update(Container("ZZZZ0000000"))
        with self.assertRaises(EntityNotFoundError):
            self.containers.delete("ZZZZ0000000")

    def test_cannot_delete_ship_with_containers(self) -> None:
        with self.assertRaises(InvalidAssignmentError):
            self.ships.delete("IMO1234567")

    def test_assign_and_unassign_through_services(self) -> None:
        self.cs.assign_container_to_ship("CMAU0001235", "IMO1234567")
        ship = self.ships.get("IMO1234567")
        self.assertIn("CMAU0001235", ship.container_ids)
        self.assertEqual(self.containers.get("CMAU0001235").ship_id, "IMO1234567")
        self.cs.unassign_container("CMAU0001235")
        self.assertNotIn("CMAU0001235", self.ships.get("IMO1234567").container_ids)

    def test_reset_restores_samples(self) -> None:
        self.containers.delete("CMAU0001234")
        self.cs.reset()
        self.assertTrue(self.containers.exists("CMAU0001234"))

    def test_enums_round_trip(self) -> None:
        c = Container("ABCD1234567", None, ContainerType.REEFER, 1000.0, ContainerStatus.DOCKED)
        self.containers.add(c)
        self.assertEqual(self.containers.get("ABCD1234567"), c)


class SqliteStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = sqlite_store.open_db(":memory:")
        _, _, self.repo, cs = build(self.conn)
        self.cs = cs
        self.service = StorageManagementService(self.repo, cs)
        self.service.add_location("DRY-01", "Dry cargo", 4, 100_000)
        self.service.add_location("COLD-01", "Refrigerated", 4, 100_000, refrigerated=True)

    def test_allocate_move_release_and_history(self) -> None:
        self.service.allocate_container("CMAU0001235", "DRY-01", actor="op")
        self.assertEqual(self.cs.get_container("CMAU0001235").status, ContainerStatus.IN_WAREHOUSE)
        self.service.release_container("CMAU0001235", actor="op")
        actions = [a.action for a in self.service.list_activities()]
        self.assertIn(StorageAction.ALLOCATED, actions)
        self.assertIn(StorageAction.RELEASED, actions)
        self.assertEqual(self.repo.list_allocations(), [])

    def test_duplicate_location(self) -> None:
        with self.assertRaises(Exception):
            self.service.add_location("DRY-01", "Dry cargo", 4, 100_000)


class PersistenceTests(unittest.TestCase):
    def test_data_survives_reopening_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "port.db")
            conn = sqlite_store.open_db(path)
            ships, containers, storage, cs = build(conn)
            service = StorageManagementService(storage, cs)
            service.add_location("DRY-01", "Dry cargo", 4, 100_000)
            service.allocate_container("CMAU0001235", "DRY-01", actor="op")
            containers.delete("MSKU0005678")
            conn.close()

            conn = sqlite_store.open_db(path)
            ships, containers, storage, cs = build(conn)
            self.assertFalse(containers.exists("MSKU0005678"))
            self.assertEqual(containers.get("CMAU0001235").status, ContainerStatus.IN_WAREHOUSE)
            self.assertEqual(len(storage.list_allocations()), 1)
            self.assertEqual(len(storage.list_locations()), 1)
            conn.close()


if __name__ == "__main__":
    unittest.main()
