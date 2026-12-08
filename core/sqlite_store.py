"""Persistent SQLite storage for ships, containers and warehouse storage.

Drop-in replacements for the ``InMemory*Repository`` classes: same methods, same
exceptions, but the data survives a restart.  Everything shares one connection
(WAL mode, indexed lookups) so screens stay fast.

The database lives in ``data/port.db`` next to the program, or wherever the
``PORT_DB_FILE`` environment variable points.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from core.exceptions import (
    DuplicateEntityError,
    EntityNotFoundError,
    InvalidAssignmentError,
)
from core.models import Container, ContainerStatus, ContainerType, Ship, ShipStatus

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ships(
  ship_id TEXT PRIMARY KEY, name TEXT NOT NULL, captain TEXT NOT NULL,
  max_capacity INTEGER NOT NULL CHECK(max_capacity >= 0),
  status TEXT NOT NULL, container_ids TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS containers(
  container_id TEXT PRIMARY KEY, ship_id TEXT, container_type TEXT NOT NULL,
  weight REAL NOT NULL CHECK(weight >= 0), status TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_containers_ship ON containers(ship_id);
CREATE INDEX IF NOT EXISTS ix_containers_status ON containers(status);
CREATE TABLE IF NOT EXISTS storage_locations(
  location_id TEXT PRIMARY KEY, zone TEXT NOT NULL, max_containers INTEGER NOT NULL,
  max_weight_kg REAL NOT NULL, refrigerated INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS storage_allocations(
  container_id TEXT PRIMARY KEY, location_id TEXT NOT NULL, allocated_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_alloc_location ON storage_allocations(location_id);
CREATE TABLE IF NOT EXISTS storage_activities(
  activity_id TEXT PRIMARY KEY, occurred_at TEXT NOT NULL, action TEXT NOT NULL,
  container_id TEXT NOT NULL, actor TEXT NOT NULL, from_location_id TEXT, to_location_id TEXT);
CREATE INDEX IF NOT EXISTS ix_activity_time ON storage_activities(occurred_at DESC);
CREATE TABLE IF NOT EXISTS delivery_notes(
  container_id TEXT PRIMARY KEY, truck_id TEXT NOT NULL DEFAULT '',
  destination TEXT NOT NULL DEFAULT '', status TEXT NOT NULL,
  inspected_by TEXT, inspected_at TEXT, delivered_at TEXT, notes TEXT NOT NULL DEFAULT '');
"""


def default_path() -> str:
    override = os.environ.get("PORT_DB_FILE")
    if override:
        return override
    return str(Path(__file__).resolve().parent.parent / "data" / "port.db")


def open_db(path: str | None = None) -> sqlite3.Connection:
    """Open (and create if needed) the application database."""
    path = path or default_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode=WAL")  # readers never block the writer
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def _seeded(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute("SELECT 1 FROM meta WHERE key=?", (f"seeded_{name}",)).fetchone() is not None


def _mark_seeded(conn: sqlite3.Connection, name: str) -> None:
    conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?, '1')", (f"seeded_{name}",))


# --------------------------------------------------------------------------- #
# Ships
# --------------------------------------------------------------------------- #
def _ship(r: sqlite3.Row) -> Ship:
    return Ship(
        ship_id=r["ship_id"], name=r["name"], captain=r["captain"],
        max_container_capacity=r["max_capacity"], status=ShipStatus[r["status"]],
        container_ids=json.loads(r["container_ids"]),
    )


class SqliteShipRepository:
    def __init__(self, conn: sqlite3.Connection, seed: bool = True, extras: bool = False) -> None:
        self._c = conn
        self._extras = extras  # also load the extra demo ships (once, even into an old database)
        if seed and not _seeded(conn, "ships"):
            self._load_samples()
        if seed and extras and not _seeded(conn, "extra_ships_v2"):
            self._load_extras()

    def _load_extras(self) -> None:
        from modules.ships_containers.demo_extra import extra_ships

        for ship in extra_ships():
            if not self.exists(ship.ship_id):
                self.add(ship)
        with self._c:
            _mark_seeded(self._c, "extra_ships_v2")

    def _load_samples(self) -> None:
        from modules.ships_containers.repository import InMemoryShipRepository

        for ship in InMemoryShipRepository().list_all():  # reuse the existing demo data
            if not self.exists(ship.ship_id):
                self.add(ship)
        with self._c:
            _mark_seeded(self._c, "ships")

    def add(self, ship: Ship) -> None:
        try:
            with self._c:
                self._c.execute(
                    "INSERT INTO ships(ship_id,name,captain,max_capacity,status,container_ids) "
                    "VALUES(?,?,?,?,?,?)",
                    (ship.ship_id, ship.name, ship.captain, ship.max_container_capacity,
                     ship.status.name, json.dumps(list(ship.container_ids))))
        except sqlite3.IntegrityError:
            raise DuplicateEntityError(f"Ship with ID '{ship.ship_id}' already exists.") from None

    def get(self, ship_id: str) -> Optional[Ship]:
        r = self._c.execute("SELECT * FROM ships WHERE ship_id=?", (ship_id,)).fetchone()
        return _ship(r) if r else None

    def update(self, ship: Ship) -> None:
        with self._c:
            cur = self._c.execute(
                "UPDATE ships SET name=?,captain=?,max_capacity=?,status=?,container_ids=? "
                "WHERE ship_id=?",
                (ship.name, ship.captain, ship.max_container_capacity, ship.status.name,
                 json.dumps(list(ship.container_ids)), ship.ship_id))
        if cur.rowcount == 0:
            raise EntityNotFoundError(f"Ship with ID '{ship.ship_id}' not found.")

    def delete(self, ship_id: str) -> None:
        ship = self.get(ship_id)
        if ship is None:
            raise EntityNotFoundError(f"Ship with ID '{ship_id}' not found.")
        if ship.container_ids:
            raise InvalidAssignmentError(
                f"Cannot delete ship '{ship.name}' while it has "
                f"{len(ship.container_ids)} assigned container(s).")
        with self._c:
            self._c.execute("DELETE FROM ships WHERE ship_id=?", (ship_id,))

    def list_all(self) -> list[Ship]:
        return [_ship(r) for r in self._c.execute("SELECT * FROM ships ORDER BY rowid")]

    def exists(self, ship_id: str) -> bool:
        return self._c.execute("SELECT 1 FROM ships WHERE ship_id=?", (ship_id,)).fetchone() is not None

    def reset(self) -> None:
        with self._c:
            self._c.execute("DELETE FROM ships")
            self._c.execute("DELETE FROM meta WHERE key IN ('seeded_ships','seeded_extra_ships_v2')")
        self._load_samples()
        if self._extras:
            self._load_extras()


# --------------------------------------------------------------------------- #
# Containers
# --------------------------------------------------------------------------- #
def _container(r: sqlite3.Row) -> Container:
    return Container(
        container_id=r["container_id"], ship_id=r["ship_id"],
        container_type=ContainerType(r["container_type"]), weight=r["weight"],
        status=ContainerStatus[r["status"]],
    )


class SqliteContainerRepository:
    def __init__(self, conn: sqlite3.Connection, seed: bool = True, extras: bool = False) -> None:
        self._c = conn
        self._extras = extras
        if seed and not _seeded(conn, "containers"):
            self._load_samples()
        if seed and extras and not _seeded(conn, "extra_containers_v2"):
            self._load_extras()

    def _load_extras(self) -> None:
        from modules.ships_containers.demo_extra import extra_containers

        for container in extra_containers():
            if not self.exists(container.container_id):
                self.add(container)
        with self._c:
            _mark_seeded(self._c, "extra_containers_v2")

    def _load_samples(self) -> None:
        from modules.ships_containers.repository import InMemoryContainerRepository

        for container in InMemoryContainerRepository().list_all():
            if not self.exists(container.container_id):
                self.add(container)
        with self._c:
            _mark_seeded(self._c, "containers")

    def add(self, container: Container) -> None:
        try:
            with self._c:
                self._c.execute(
                    "INSERT INTO containers(container_id,ship_id,container_type,weight,status) "
                    "VALUES(?,?,?,?,?)",
                    (container.container_id, container.ship_id, container.container_type.value,
                     container.weight, container.status.name))
        except sqlite3.IntegrityError:
            raise DuplicateEntityError(
                f"Container with ID '{container.container_id}' already exists.") from None

    def get(self, container_id: str) -> Optional[Container]:
        r = self._c.execute("SELECT * FROM containers WHERE container_id=?", (container_id,)).fetchone()
        return _container(r) if r else None

    def update(self, container: Container) -> None:
        with self._c:
            cur = self._c.execute(
                "UPDATE containers SET ship_id=?,container_type=?,weight=?,status=? "
                "WHERE container_id=?",
                (container.ship_id, container.container_type.value, container.weight,
                 container.status.name, container.container_id))
        if cur.rowcount == 0:
            raise EntityNotFoundError(f"Container with ID '{container.container_id}' not found.")

    def delete(self, container_id: str) -> None:
        with self._c:
            cur = self._c.execute("DELETE FROM containers WHERE container_id=?", (container_id,))
        if cur.rowcount == 0:
            raise EntityNotFoundError(f"Container with ID '{container_id}' not found.")

    def list_all(self) -> list[Container]:
        return [_container(r) for r in self._c.execute("SELECT * FROM containers ORDER BY rowid")]

    def exists(self, container_id: str) -> bool:
        return self._c.execute(
            "SELECT 1 FROM containers WHERE container_id=?", (container_id,)).fetchone() is not None

    def list_by_ship(self, ship_id: str) -> list[Container]:
        return [_container(r) for r in self._c.execute(
            "SELECT * FROM containers WHERE ship_id=? ORDER BY rowid", (ship_id,))]

    def reset(self) -> None:
        with self._c:
            self._c.execute("DELETE FROM containers")
            self._c.execute("DELETE FROM delivery_notes")
            self._c.execute("DELETE FROM meta WHERE key IN ('seeded_containers','seeded_extra_containers_v2')")
        self._load_samples()
        if self._extras:
            self._load_extras()


# --------------------------------------------------------------------------- #
# Storage management
# --------------------------------------------------------------------------- #
def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value)


class SqliteStorageRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._c = conn

    @staticmethod
    def _location(r):
        from modules.storage_management.models import StorageLocation

        return StorageLocation(r["location_id"], r["zone"], r["max_containers"],
                               r["max_weight_kg"], bool(r["refrigerated"]))

    @staticmethod
    def _allocation(r):
        from modules.storage_management.models import StorageAllocation

        return StorageAllocation(r["container_id"], r["location_id"], _dt(r["allocated_at"]))

    def add_location(self, location) -> None:
        try:
            with self._c:
                self._c.execute(
                    "INSERT INTO storage_locations VALUES(?,?,?,?,?)",
                    (location.location_id, location.zone, location.max_containers,
                     location.max_weight_kg, int(location.refrigerated)))
        except sqlite3.IntegrityError:
            raise DuplicateEntityError(
                f"Storage location '{location.location_id}' already exists.") from None

    def get_location(self, location_id: str):
        r = self._c.execute("SELECT * FROM storage_locations WHERE location_id=?",
                            (location_id,)).fetchone()
        return self._location(r) if r else None

    def list_locations(self):
        return [self._location(r) for r in
                self._c.execute("SELECT * FROM storage_locations ORDER BY location_id")]

    def add_allocation(self, allocation) -> None:
        try:
            with self._c:
                self._c.execute("INSERT INTO storage_allocations VALUES(?,?,?)",
                                (allocation.container_id, allocation.location_id,
                                 allocation.allocated_at.isoformat()))
        except sqlite3.IntegrityError:
            raise DuplicateEntityError(
                f"Container '{allocation.container_id}' already has a storage location.") from None

    def move_allocation(self, container_id: str, location_id: str):
        with self._c:
            cur = self._c.execute(
                "UPDATE storage_allocations SET location_id=? WHERE container_id=?",
                (location_id, container_id))
        if cur.rowcount == 0:
            raise EntityNotFoundError(
                f"No storage allocation exists for container '{container_id}'.")
        return self.get_allocation(container_id)

    def get_allocation(self, container_id: str):
        r = self._c.execute("SELECT * FROM storage_allocations WHERE container_id=?",
                            (container_id,)).fetchone()
        return self._allocation(r) if r else None

    def list_allocations(self):
        return [self._allocation(r) for r in self._c.execute(
            "SELECT * FROM storage_allocations ORDER BY location_id, container_id")]

    def remove_allocation(self, container_id: str):
        current = self.get_allocation(container_id)
        if current is None:
            raise EntityNotFoundError(
                f"No storage allocation exists for container '{container_id}'.")
        with self._c:
            self._c.execute("DELETE FROM storage_allocations WHERE container_id=?", (container_id,))
        return current

    def add_activity(self, activity) -> None:
        with self._c:
            self._c.execute(
                "INSERT OR REPLACE INTO storage_activities VALUES(?,?,?,?,?,?,?)",
                (activity.activity_id, activity.occurred_at.isoformat(), activity.action.value,
                 activity.container_id, activity.actor, activity.from_location_id,
                 activity.to_location_id))

    def list_activities(self):
        from modules.storage_management.models import StorageAction, StorageActivity

        return [StorageActivity(r["activity_id"], _dt(r["occurred_at"]), StorageAction(r["action"]),
                                r["container_id"], r["actor"], r["from_location_id"],
                                r["to_location_id"])
                for r in self._c.execute(
                    "SELECT * FROM storage_activities ORDER BY occurred_at DESC")]
