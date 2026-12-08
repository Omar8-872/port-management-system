"""Collect the dashboard figures from the services (no UI code here)."""
from __future__ import annotations

from dataclasses import dataclass, field

NEARLY_FULL = 0.8


@dataclass
class DashboardData:
    cards: dict = field(default_factory=dict)
    statuses: list = field(default_factory=list)  # (label, count)
    storage: list = field(default_factory=list)  # (location id, used, capacity)
    alerts: list = field(default_factory=list)  # English sentences


def collect(overview_service, storage_service, customs_service) -> DashboardData:
    overview = overview_service.get_overview()
    locations = storage_service.list_locations()
    customs = customs_service.dashboard()

    data = DashboardData()
    data.statuses = [(name.replace("_", " ").title(), count)
                     for name, count in overview["status_counts"].items()]
    data.storage = [(s.location.location_id, s.occupied_slots, s.location.max_containers)
                    for s in locations]
    data.cards = {
        "ships": overview["total_ships"],
        "containers": overview["total_containers"],
        "stored": sum(used for _, used, _ in data.storage),
        "free": sum(s.available_slots for s in locations),
        "revenue": customs["revenue"],
        "overdue": len(customs["overdue"]),
    }
    for container_id in customs["overdue"]:
        data.alerts.append(f"Container {container_id} is overdue in customs.")
    for container_id, days_left in customs.get("near_limit", []):
        data.alerts.append(f"Container {container_id} is {days_left} day(s) from the storage limit.")
    held = customs["counts"].get("hold", 0)
    if held:
        data.alerts.append(f"{held} container(s) on customs hold.")
    for location_id, used, capacity in data.storage:
        if capacity and used / capacity >= NEARLY_FULL:
            data.alerts.append(f"Storage location {location_id} is nearly full.")
    return data
