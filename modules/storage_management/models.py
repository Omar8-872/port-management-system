from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import math

from core.models import Container, ContainerType


@dataclass(frozen=True)
class StorageLocation:
    """A physical storage zone with a slot and weight limit."""

    location_id: str
    zone: str
    max_containers: int
    max_weight_kg: float
    refrigerated: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.location_id, str) or not self.location_id.strip():
            raise ValueError("Storage location ID cannot be empty.")
        if not isinstance(self.zone, str) or not self.zone.strip():
            raise ValueError("Storage zone cannot be empty.")
        if (
            not isinstance(self.max_containers, int)
            or isinstance(self.max_containers, bool)
            or self.max_containers < 1
        ):
            raise ValueError("Storage capacity must be a positive whole number.")
        if (
            not isinstance(self.max_weight_kg, (int, float))
            or isinstance(self.max_weight_kg, bool)
            or not math.isfinite(self.max_weight_kg)
            or self.max_weight_kg <= 0
        ):
            raise ValueError("Maximum weight must be a positive number.")
        if not isinstance(self.refrigerated, bool):
            raise ValueError("Refrigerated must be true or false.")


@dataclass(frozen=True)
class StorageAllocation:
    container_id: str
    location_id: str
    allocated_at: datetime


class StorageAction(str, Enum):
    ALLOCATED = "Allocated"
    MOVED = "Moved"
    RELEASED = "Released"


@dataclass(frozen=True)
class StorageActivity:
    activity_id: str
    occurred_at: datetime
    action: StorageAction
    container_id: str
    actor: str
    from_location_id: str | None = None
    to_location_id: str | None = None


@dataclass(frozen=True)
class InventoryRecord:
    container: Container
    location: StorageLocation
    allocated_at: datetime

    @property
    def container_type(self) -> ContainerType:
        return self.container.container_type


@dataclass(frozen=True)
class LocationSummary:
    location: StorageLocation
    occupied_slots: int
    total_weight_kg: float

    @property
    def available_slots(self) -> int:
        return max(0, self.location.max_containers - self.occupied_slots)

    @property
    def available_weight_kg(self) -> float:
        return max(0.0, self.location.max_weight_kg - self.total_weight_kg)
