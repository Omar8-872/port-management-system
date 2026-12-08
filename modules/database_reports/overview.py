from __future__ import annotations

import csv
from dataclasses import dataclass
from typing import Optional

from core.models import Container, ContainerStatus, Ship, ShipStatus
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)


@dataclass(frozen=True)
class ShipSummary:
    ship_id: str
    name: str
    captain: str
    total_containers: int
    active_containers: int
    status: ShipStatus


@dataclass(frozen=True)
class ContainerSummary:
    container_id: str
    ship_id: Optional[str]
    container_type: str
    status: ContainerStatus
    location: Optional[str]


class OverviewService:
    """Aggregates shared data into simple, UI-friendly summaries."""

    def __init__(
        self,
        ship_repository: Optional[InMemoryShipRepository] = None,
        container_repository: Optional[InMemoryContainerRepository] = None,
        storage_service=None,
        customs_service=None,
    ) -> None:
        self.ship_repository = ship_repository or InMemoryShipRepository()
        self.container_repository = (
            container_repository or InMemoryContainerRepository()
        )
        self.storage_service = storage_service
        self.customs_service = customs_service

    # ------------------------------------------------------------------ #
    def get_ship_summaries(self) -> list[ShipSummary]:
        summaries: list[ShipSummary] = []
        for ship in self.ship_repository.list_all():
            total = len(ship.container_ids)
            active = 0
            for container_id in ship.container_ids:
                container = self.container_repository.get(container_id)
                if container is not None and container.status in (
                    ContainerStatus.CLEARED,
                    ContainerStatus.DELIVERED,
                ):
                    active += 1
            summaries.append(
                ShipSummary(
                    ship_id=ship.ship_id,
                    name=ship.name,
                    captain=ship.captain,
                    total_containers=total,
                    active_containers=active,
                    status=ship.status,
                )
            )
        return summaries

    # ------------------------------------------------------------------ #
    def _location_map(self) -> dict[str, str]:
        """Return container_id -> location_id for warehoused containers."""
        if self.storage_service is None:
            return {}
        try:
            inventory = self.storage_service.list_inventory()
        except Exception:
            return {}
        return {
            record.container.container_id: record.location.location_id
            for record in inventory
        }

    def get_container_summaries(self) -> list[ContainerSummary]:
        locations = self._location_map()
        return [
            ContainerSummary(
                container_id=container.container_id,
                ship_id=container.ship_id,
                container_type=container.container_type.value.replace("_", " "),
                status=container.status,
                location=locations.get(container.container_id),
            )
            for container in self.container_repository.list_all()
        ]

    # ------------------------------------------------------------------ #
    def get_status_counts(self) -> dict[str, int]:
        counts = {status.name.lower(): 0 for status in ContainerStatus}
        for container in self.container_repository.list_all():
            counts[container.status.name.lower()] += 1
        return counts

    # ------------------------------------------------------------------ #
    def get_overview(self) -> dict:
        ships = self.get_ship_summaries()
        containers = self.get_container_summaries()
        status_counts = self.get_status_counts()

        overview = {
            "total_ships": len(ships),
            "total_containers": len(containers),
            "total_ships_active": sum(1 for s in ships if s.status == ShipStatus.ACTIVE),
            "ships": ships,
            "containers": containers,
            "status_counts": status_counts,
            "revenue": 0.0,
            "overdue": [],
        }

        if self.customs_service is not None:
            try:
                dashboard = self.customs_service.dashboard()
                overview["revenue"] = dashboard.get("revenue", 0.0)
                overview["overdue"] = dashboard.get("overdue", [])
                overview["customs_counts"] = dashboard.get("counts", {})
            except Exception:
                pass

        return overview

    # ------------------------------------------------------------------ #
    MONTH_COLUMNS = ("month", "invoices", "revenue", "inspections", "cleared", "hold",
                     "rejected", "allocated", "released")

    def monthly_report(self, year: int) -> list[dict]:
        """One row per month plus a final 'total' row (customs + storage activity)."""
        empty = {"invoices": 0, "revenue": 0.0, "inspections": 0, "cleared": 0, "hold": 0, "rejected": 0}
        customs = {}
        if self.customs_service is not None:
            try:
                customs = self.customs_service.monthly_stats(year)
            except Exception:
                customs = {}
        moves = {m: {"allocated": 0, "released": 0} for m in range(1, 13)}
        if self.storage_service is not None:
            try:
                for item in self.storage_service.list_activities(limit=None):
                    if item.occurred_at.year != year:
                        continue
                    name = getattr(item.action, "value", str(item.action))
                    if name == "Allocated":
                        moves[item.occurred_at.month]["allocated"] += 1
                    elif name == "Released":
                        moves[item.occurred_at.month]["released"] += 1
            except Exception:
                pass
        rows = []
        for month in range(1, 13):
            row = {"month": f"{year:04d}-{month:02d}", **dict(empty, **customs.get(month, {})), **moves[month]}
            rows.append(row)
        total = {"month": "total"}
        for key in self.MONTH_COLUMNS[1:]:
            total[key] = sum(r[key] for r in rows)
        rows.append(total)
        return rows

    def export_monthly_csv(self, year: int, path: str) -> int:
        from core.tables import write_csv

        rows = self.monthly_report(year)
        write_csv(path, list(self.MONTH_COLUMNS),
                  [[r[c] if c != "revenue" else f"{r[c]:.2f}" for c in self.MONTH_COLUMNS] for r in rows])
        return len(rows)

    def export_summary_csv(self, path: str) -> int:
        """Write a small operational summary CSV and return the row count."""
        overview = self.get_overview()
        rows: list[tuple[str, str, object]] = []

        rows.append(("Totals", "Ships", overview["total_ships"]))
        rows.append(("Totals", "Containers", overview["total_containers"]))
        rows.append(("Totals", "Invoiced (EGP)", f"{overview['revenue']:.2f}"))
        rows.append(("Totals", "Overdue containers", len(overview["overdue"])))

        for status, count in overview["status_counts"].items():
            rows.append(("Container status", status.replace("_", " ").title(), count))

        for ship in overview["ships"]:
            rows.append(
                (
                    "Ship",
                    ship.ship_id,
                    f"{ship.name} ({ship.status.name.title()})",
                )
            )
        for container in overview["containers"]:
            rows.append(
                (
                    "Container",
                    container.container_id,
                    f"{container.status.name.title()} / {container.location or '—'}",
                )
            )

        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Section", "Key", "Value"])
            writer.writerows(rows)
        return len(rows)

    # ------------------------------------------------------------------ #
    @staticmethod
    def search_containers(
        summaries: list[ContainerSummary], query: str
    ) -> list[ContainerSummary]:
        query = (query or "").strip().casefold()
        if not query:
            return list(summaries)
        return [
            item
            for item in summaries
            if any(
                query in str(value).casefold()
                for value in (
                    item.container_id,
                    item.ship_id or "",
                    item.container_type,
                    item.status.name,
                    item.location or "",
                )
            )
        ]
