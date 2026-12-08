"""The extra demo ships: more vessels, containers that pass customs, and one that fails."""
from __future__ import annotations

import os
import tempfile
import unittest

from core import sqlite_store
from core.models import ContainerStatus as S, ShipStatus
from modules.customs.database import Database, seed_all_demo, seed_demo
from modules.customs.logic import Checks
from modules.customs.port_link import PortLink, link_demo_data
from modules.customs.service import CustomsService
from modules.ships_containers.demo_extra import EXTRA_LINKS, extra_containers, extra_ships
from modules.ships_containers.service import ContainerService
from modules.storage_management.service import StorageManagementService


def build(path=":memory:", extras=True):
    conn = sqlite_store.open_db(path)
    ships = sqlite_store.SqliteShipRepository(conn, extras=extras)
    boxes = sqlite_store.SqliteContainerRepository(conn, extras=extras)
    csv = ContainerService(boxes, ships)
    storage = StorageManagementService(sqlite_store.SqliteStorageRepository(conn), csv)
    return conn, ships, boxes, csv, storage


class ExtraDemoTests(unittest.TestCase):
    def test_data_is_consistent(self):
        ships = {s.ship_id: s for s in extra_ships()}
        boxes = extra_containers()
        self.assertGreaterEqual(len(ships), 6)
        for box in boxes:
            self.assertIn(box.container_id, ships[box.ship_id].container_ids)
            self.assertLessEqual(ships[box.ship_id].current_container_count, ships[box.ship_id].max_container_capacity)
        ids = {b.container_id for b in boxes}
        self.assertTrue(set(EXTRA_LINKS.values()) <= ids)
        self.assertEqual(ids - set(EXTRA_LINKS.values()), {"OOLU2003004"})  # still at sea: no customs record yet

    def test_basic_samples_unchanged_without_extras(self):
        _, ships, boxes, *_ = build(extras=False)
        self.assertEqual((len(ships.list_all()), len(boxes.list_all())), (3, 6))

    def test_extras_are_added_once_even_to_an_old_database(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "port.db")
            conn, ships, boxes, *_ = build(path, extras=False)   # an "old" database
            self.assertEqual(len(ships.list_all()), 3)
            conn.close()
            conn, ships, boxes, *_ = build(path, extras=True)    # after the upgrade
            self.assertEqual((len(ships.list_all()), len(boxes.list_all())), (9, 19))
            ships.delete("IMO9811004")                           # the user removes one: it stays removed
            conn.close()
            conn, ships, boxes, *_ = build(path, extras=True)
            self.assertEqual(len(ships.list_all()), 8)
            ships.reset()                                        # demo reset brings everything back
            self.assertEqual((len(ships.list_all()), len(boxes.list_all())), (9, 19))
            conn.close()

    def test_some_ships_have_everything_through_customs(self):
        _, ships, boxes, *_ = build()
        done = {S.CLEARED, S.DELIVERED}
        passed = [s.name for s in ships.list_all()
                  if s.container_ids and all(boxes.get(c).status in done for c in s.container_ids)]
        self.assertIn("MV Port Said Pearl", passed)
        self.assertIn("MV Red Sea Trader", passed)
        self.assertEqual(sum(1 for s in ships.list_all() if s.status == ShipStatus.ACTIVE) >= 5, True)

    def test_waiting_containers_really_pass_the_inspection(self):
        _, _, boxes, csv, storage = build()
        db = Database()
        seed_all_demo(db)
        svc = CustomsService(db)
        svc.port_link = PortLink(csv, storage)
        link_demo_data(db, svc.port_link)
        self.assertEqual(db.port_links()["CNT-110"], "HLXU2002002")
        officer = svc.login("officer", "officer123")
        for cid in ("CNT-110", "CNT-111", "CNT-112", "CNT-113"):
            status, why = svc.inspect(officer, cid, Checks(True, True, True, False))
            self.assertEqual((status, why), ("cleared", []), cid)
            self.assertEqual(boxes.get(EXTRA_LINKS[cid]).status, S.CLEARED)
        status, why = svc.inspect(officer, "CNT-114", Checks(True, True, True, False))
        self.assertEqual(status, "hold")
        self.assertEqual(boxes.get("OOLU2003003").status, S.IN_CUSTOMS)

    def test_customs_seed_is_idempotent_and_keeps_the_basic_data(self):
        db = Database()
        seed_demo(db)
        self.assertEqual(len(db.list_containers()), 5)           # basic seed is untouched
        seed_all_demo(db)
        seed_all_demo(db)
        rows = db.list_containers()
        self.assertEqual(len(rows), 17)
        counts = db.status_counts()
        self.assertEqual(counts["hold"], 1)
        self.assertGreaterEqual(counts["cleared"], 7)
        self.assertEqual(len(db.list_invoices()), 5)
        svc = CustomsService(db)
        year = max(int(i["created_at"][:4]) for i in db.list_invoices())
        self.assertGreater(sum(m["invoices"] for m in db.monthly_stats(year).values()), 0)

    def test_cleared_container_is_never_overdue(self):
        db = Database()
        seed_all_demo(db)
        svc = CustomsService(db)
        officer = svc.login("officer", "officer123")
        self.assertEqual(svc.dashboard()["overdue"], ["CNT-104"])
        svc.inspect(officer, "CNT-104", Checks(True, True, True, False))  # 16 days, but now cleared
        self.assertEqual(svc.dashboard()["overdue"], [])

    def test_links_wait_for_the_port_data(self):
        db = Database()
        seed_all_demo(db)
        *_, csv, storage = build(extras=False)                   # port side has no extra ships
        self.assertEqual(len(link_demo_data(db, PortLink(csv, storage))), 2)
        self.assertNotIn("CNT-106", db.port_links())
        *_, csv, storage = build(extras=True)                    # later the extras exist
        self.assertEqual(len(link_demo_data(db, PortLink(csv, storage))), 12)


if __name__ == "__main__":
    unittest.main()
