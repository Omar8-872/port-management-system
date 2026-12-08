from __future__ import annotations

import unittest

from core.models import ContainerStatus
from modules.delivery_testing.delivery import DeliveryError, DeliveryService
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)
from modules.ships_containers.service import ContainerService


class DeliveryServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ships = InMemoryShipRepository()
        self.containers = InMemoryContainerRepository()
        self.container_service = ContainerService(self.containers, self.ships)
        self.service = DeliveryService(self.containers)

    def _clear(self, container_id: str) -> None:
        self.container_service.update_container_status(
            container_id, ContainerStatus.DOCKED
        )
        self.container_service.update_container_status(
            container_id, ContainerStatus.IN_CUSTOMS
        )
        self.container_service.update_container_status(
            container_id, ContainerStatus.CLEARED
        )

    def test_create_note_requires_cleared_container(self) -> None:
        # CMAU0001235 starts as DOCKED.
        with self.assertRaises(DeliveryError):
            self.service.create_note("CMAU0001235")

    def test_create_note_for_unknown_container(self) -> None:
        with self.assertRaises(DeliveryError):
            self.service.create_note("NOPE0000000")

    def test_create_note_after_clearance(self) -> None:
        self._clear("CMAU0001235")
        note = self.service.create_note("CMAU0001235", "TRK-1", "Cairo")
        self.assertEqual(note.container_id, "CMAU0001235")
        self.assertEqual(note.truck_id, "TRK-1")
        self.assertEqual(note.destination, "Cairo")
        self.assertEqual(note.status, "cleared")
        self.assertIn(note, self.service.list_notes())

    def test_create_note_is_idempotent(self) -> None:
        self._clear("CMAU0001235")
        first = self.service.create_note("CMAU0001235")
        second = self.service.create_note("CMAU0001235", "TRK-2", "Alexandria")
        self.assertIs(first, second)
        self.assertEqual(second.truck_id, "")

    def test_complete_delivery_updates_container_status(self) -> None:
        self._clear("CMAU0001235")
        note = self.service.complete_delivery("CMAU0001235", "TRK-1", "Cairo")
        self.assertEqual(note.status, "delivered")
        self.assertIsNotNone(note.delivered_at)
        self.assertEqual(
            self.containers.get("CMAU0001235").status,
            ContainerStatus.DELIVERED,
        )

    def test_complete_delivery_twice_is_safe(self) -> None:
        self._clear("CMAU0001235")
        first = self.service.complete_delivery("CMAU0001235")
        second = self.service.complete_delivery("CMAU0001235")
        self.assertIs(first, second)
        self.assertEqual(second.status, "delivered")

    def test_rejected_note_cannot_be_delivered(self) -> None:
        self._clear("CMAU0001235")
        self.service.create_note("CMAU0001235")
        self.service.reject("CMAU0001235", "broken seal")
        with self.assertRaises(DeliveryError):
            self.service.complete_delivery("CMAU0001235")


if __name__ == "__main__":
    unittest.main()


class DeliveryPersistenceTests(unittest.TestCase):
    def test_notes_survive_restart(self) -> None:
        from core import sqlite_store

        conn = sqlite_store.open_db(":memory:")
        containers = sqlite_store.SqliteContainerRepository(conn, extras=True)
        cid = next(c.container_id for c in containers.list_all()
                   if c.status == ContainerStatus.CLEARED)
        DeliveryService(containers, conn).complete_delivery(cid, "TRK-9", "Cairo")
        again = DeliveryService(containers, conn)  # new service = new run
        note = again.get_note(cid)
        self.assertIsNotNone(note)
        self.assertEqual((note.status, note.truck_id, note.destination),
                         ("delivered", "TRK-9", "Cairo"))
