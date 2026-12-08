"""Customs <-> port link: customs decisions move the ship/storage container."""
import os, sqlite3, tempfile, unittest

from core.models import ContainerStatus as S
from modules.customs import logic as L
from modules.customs.database import Database, seed_demo
from modules.customs.logic import Checks, CustomsError
from modules.customs.port_link import PortLink, PortLinkError, link_demo_data
from modules.customs.service import CustomsService, PermissionDenied
from modules.ships_containers.repository import InMemoryContainerRepository, InMemoryShipRepository
from modules.ships_containers.service import ContainerService
from modules.storage_management.repository import InMemoryStorageRepository
from modules.storage_management.service import StorageManagementService

GOOD = Checks(True, True, True, False)      # -> cleared
BAD_DOCS = Checks(False, True, True, False)  # -> hold
PROHIBITED = Checks(True, True, True, True)  # -> rejected
AT_SEA, DOCKED, IN_WH = "CMAU0001234", "CMAU0001235", "CMAU0001236"  # demo statuses


class PortLinkTests(unittest.TestCase):
    def setUp(self):
        self.containers = ContainerService(InMemoryContainerRepository(), InMemoryShipRepository())
        self.storage = StorageManagementService(InMemoryStorageRepository(), self.containers)
        self.storage.add_location("DRY-01", "Dry cargo", 4, 100_000)
        self.db = Database()
        seed_demo(self.db)
        self.svc = CustomsService(self.db, PortLink(self.containers, self.storage))
        self.off = self.svc.login("officer", "officer123")
        self.mgr = self.svc.login("manager", "manager123")

    def tearDown(self):
        L.reset_defaults()
        self.db.close()

    def port(self, pid):
        return self.containers.get_container(pid).status

    def actions(self):
        return [r["action"] for r in self.db.audit()]

    # ---- linking
    def test_link_and_read_back(self):
        self.assertEqual(self.svc.link_port_container(self.mgr, "CNT-101", DOCKED.lower()), DOCKED)
        self.assertEqual(self.svc.linked_port_id("CNT-101"), DOCKED)
        self.assertEqual(self.svc.port_links(), {"CNT-101": DOCKED})
        self.assertIn("LINK", self.actions())

    def test_officer_cannot_link(self):
        with self.assertRaises(PermissionDenied):
            self.svc.link_port_container(self.off, "CNT-101", DOCKED)

    def test_unknown_ids_rejected(self):
        with self.assertRaises(CustomsError):
            self.svc.link_port_container(self.mgr, "CNT-101", "ZZZZ9999999")
        with self.assertRaises(CustomsError):
            self.svc.link_port_container(self.mgr, "CNT-999", DOCKED)

    def test_port_container_cannot_be_linked_twice(self):
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        with self.assertRaises(CustomsError):
            self.svc.link_port_container(self.mgr, "CNT-102", DOCKED)

    def test_relink_same_pair_ok_and_unlink(self):
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.svc.unlink_port_container(self.mgr, "CNT-101")
        self.assertIsNone(self.svc.linked_port_id("CNT-101"))
        with self.assertRaises(CustomsError):
            self.svc.unlink_port_container(self.mgr, "CNT-101")

    def test_linking_needs_a_port_database(self):
        with self.assertRaises(CustomsError):
            CustomsService(self.db).link_port_container(self.mgr, "CNT-101", DOCKED)

    # ---- decisions move the port container
    def test_clear_docked_container(self):
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.assertEqual(self.svc.inspect(self.off, "CNT-101", GOOD)[0], "cleared")
        self.assertEqual(self.port(DOCKED), S.CLEARED)

    def test_clear_container_in_warehouse_frees_the_slot(self):
        self.storage.allocate_container(DOCKED, "DRY-01", actor="yard")
        self.assertEqual(self.port(DOCKED), S.IN_WAREHOUSE)
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.svc.inspect(self.off, "CNT-101", GOOD)
        self.assertEqual(self.port(DOCKED), S.CLEARED)
        self.assertEqual(self.storage.list_inventory(), [])

    def test_hold_keeps_container_in_customs_then_clear(self):
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.assertEqual(self.svc.inspect(self.off, "CNT-101", BAD_DOCS)[0], "hold")
        self.assertEqual(self.port(DOCKED), S.IN_CUSTOMS)
        self.svc.inspect(self.off, "CNT-101", GOOD)
        self.assertEqual(self.port(DOCKED), S.CLEARED)

    def test_rejected_stays_in_customs(self):
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.assertEqual(self.svc.inspect(self.off, "CNT-101", PROHIBITED)[0], "rejected")
        self.assertEqual(self.port(DOCKED), S.IN_CUSTOMS)

    def test_container_at_sea_blocks_inspection_and_changes_nothing(self):
        self.svc.link_port_container(self.mgr, "CNT-102", AT_SEA)
        with self.assertRaises(PortLinkError):
            self.svc.inspect(self.off, "CNT-102", GOOD)
        self.assertEqual(self.svc.get("CNT-102")[1], "pending")
        self.assertIsNone(self.db.last_inspection("CNT-102"))
        self.assertEqual(self.port(AT_SEA), S.AT_SEA)

    def test_linking_catches_up_with_a_decision_already_made(self):
        self.svc.inspect(self.off, "CNT-101", GOOD)  # not linked yet
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.assertEqual(self.port(DOCKED), S.CLEARED)

    def test_clear_container_already_in_warehouse_status_without_slot(self):
        self.svc.link_port_container(self.mgr, "CNT-101", IN_WH)  # sample is IN_WAREHOUSE, no allocation
        self.svc.inspect(self.off, "CNT-101", GOOD)
        self.assertEqual(self.port(IN_WH), S.CLEARED)

    def test_hold_on_container_marked_in_warehouse_without_a_slot(self):
        # exactly the demo data: CMAU0001236 is IN_WAREHOUSE but has no allocation
        self.svc.link_port_container(self.mgr, "CNT-102", IN_WH)
        self.assertEqual(self.svc.inspect(self.off, "CNT-102", BAD_DOCS)[0], "hold")
        self.assertEqual(self.port(IN_WH), S.IN_CUSTOMS)
        self.assertEqual(self.svc.inspect(self.off, "CNT-102", GOOD)[0], "cleared")
        self.assertEqual(self.port(IN_WH), S.CLEARED)

    def test_cleared_port_container_is_never_moved_back(self):
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.svc.inspect(self.off, "CNT-101", GOOD)
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)  # relink: no regression, no error
        self.assertEqual(self.port(DOCKED), S.CLEARED)

    def test_unlinked_customs_container_unaffected(self):
        self.svc.inspect(self.off, "CNT-101", GOOD)
        self.assertEqual(self.port(DOCKED), S.DOCKED)

    def test_service_without_port_link_behaves_as_before(self):
        svc = CustomsService(self.db)
        self.assertEqual(svc.inspect(self.off, "CNT-101", GOOD)[0], "cleared")

    def test_audit_mentions_port_container(self):
        self.svc.link_port_container(self.mgr, "CNT-101", DOCKED)
        self.svc.inspect(self.off, "CNT-101", GOOD)
        self.assertTrue(any(DOCKED in (r["details"] or "") for r in self.db.audit() if r["action"] == "INSPECT"))


class DemoLinkTests(PortLinkTests):
    def test_demo_pairs_linked_once(self):
        link = self.svc.port_link
        self.assertEqual(link_demo_data(self.db, link), [("CNT-101", "CMAU0001235"), ("CNT-102", "CMAU0001236")])
        self.assertEqual(self.svc.port_links(), {"CNT-101": "CMAU0001235", "CNT-102": "CMAU0001236"})
        self.svc.unlink_port_container(self.mgr, "CNT-101")
        self.assertEqual(link_demo_data(self.db, link), [])        # does not relink after Unlink
        self.assertIsNone(self.svc.linked_port_id("CNT-101"))

    def test_demo_link_skips_missing_port_container(self):
        empty = PortLink(ContainerService(InMemoryContainerRepository(), InMemoryShipRepository()))
        for c in list(empty.containers.list_containers()):
            empty.containers.remove_container(c.container_id)
        self.assertEqual(link_demo_data(self.db, empty), [])

    def test_demo_linked_container_follows_inspection(self):
        link_demo_data(self.db, self.svc.port_link)
        self.svc.inspect(self.off, "CNT-101", GOOD)
        self.assertEqual(self.port("CMAU0001235"), S.CLEARED)


class MigrationTests(unittest.TestCase):
    def test_old_database_keeps_its_data_and_gains_the_link_column(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "old.db")
            old = sqlite3.connect(path)
            old.executescript("""
            CREATE TABLE containers(id TEXT PRIMARY KEY, ship TEXT NOT NULL, type TEXT NOT NULL, cat TEXT NOT NULL,
              value REAL NOT NULL, declared REAL NOT NULL, actual REAL NOT NULL, days INTEGER NOT NULL,
              status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','cleared','hold','rejected')));
            INSERT INTO containers VALUES('CNT-OLD','MV Old','normal','clothes',1,1,1,0,'hold');""")
            old.commit(); old.close()
            db = Database(path)
            try:
                c, status = db.get_container("CNT-OLD")
                self.assertEqual((c.ship, status), ("MV Old", "hold"))
                self.assertIsNone(db.get_port_link("CNT-OLD"))
                db.set_port_link("CNT-OLD", "CMAU0001235")
            finally:
                db.close()
            db = Database(path)  # reopening must not fail (migration is idempotent)
            try:
                self.assertEqual(db.get_port_link("CNT-OLD"), "CMAU0001235")
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
