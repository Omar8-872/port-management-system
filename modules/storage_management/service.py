from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol
from uuid import uuid4

from core.exceptions import (
    CapacityError,
    DuplicateEntityError,
    EntityNotFoundError,
    InvalidAssignmentError,
    ValidationError,
)
from core.models import Container, ContainerStatus, ContainerType

from .models import (
    InventoryRecord,
    LocationSummary,
    StorageAction,
    StorageActivity,
    StorageAllocation,
    StorageLocation,
)
from .repository import StorageRepository


class ContainerCatalog(Protocol):
    def get_container(self, container_id: str) -> Container | None:
        ...

    def list_containers(self) -> list[Container]:
        ...

    def update_container_status(
        self, container_id: str, new_status: ContainerStatus
    ) -> Container:
        ...


@dataclass(frozen=True)
class _LocationLoad:
    allocations: list[tuple[StorageAllocation, Container]]
    total_weight_kg: float


class StorageManagementService:
    """Coordinates warehouse placement with the shared container lifecycle."""

    _STORABLE_STATUSES = {ContainerStatus.DOCKED, ContainerStatus.IN_WAREHOUSE}

    def __init__(
        self,
        storage_repository: StorageRepository,
        container_service: ContainerCatalog,
    ) -> None:
        self._storage = storage_repository
        self._containers = container_service

    def add_location(
        self,
        location_id: str,
        zone: str,
        max_containers: int,
        max_weight_kg: float,
        refrigerated: bool = False,
    ) -> StorageLocation:
        if not isinstance(location_id, str) or not location_id.strip():
            raise ValidationError("Storage location ID cannot be empty.")
        if not isinstance(zone, str) or not zone.strip():
            raise ValidationError("Storage zone cannot be empty.")
        if (
            not isinstance(max_containers, int)
            or isinstance(max_containers, bool)
            or max_containers < 1
        ):
            raise ValidationError("Capacity must be a positive whole number.")
        if (
            not isinstance(max_weight_kg, (int, float))
            or isinstance(max_weight_kg, bool)
            or not math.isfinite(max_weight_kg)
            or max_weight_kg <= 0
        ):
            raise ValidationError("Maximum weight must be a positive finite number.")
        if not isinstance(refrigerated, bool):
            raise ValidationError("Refrigerated must be true or false.")

        location = StorageLocation(
            location_id=location_id.strip().upper(),
            zone=zone.strip(),
            max_containers=max_containers,
            max_weight_kg=float(max_weight_kg),
            refrigerated=refrigerated,
        )
        self._storage.add_location(location)
        return location

    def list_locations(self) -> list[LocationSummary]:
        loads = {
            location.location_id: self._location_load(location.location_id)
            for location in self._storage.list_locations()
        }
        return [
            LocationSummary(
                location=location,
                occupied_slots=len(loads[location.location_id].allocations),
                total_weight_kg=loads[location.location_id].total_weight_kg,
            )
            for location in self._storage.list_locations()
        ]

    def list_inventory(self) -> list[InventoryRecord]:
        records: list[InventoryRecord] = []
        for allocation in self._storage.list_allocations():
            container = self._require_container(allocation.container_id)
            location = self._require_location(allocation.location_id)
            records.append(
                InventoryRecord(
                    container=container,
                    location=location,
                    allocated_at=allocation.allocated_at,
                )
            )
        return records

    def list_available_containers(self) -> list[Container]:
        allocated = {
            allocation.container_id for allocation in self._storage.list_allocations()
        }
        return sorted(
            (
                container
                for container in self._containers.list_containers()
                if container.container_id not in allocated
                and container.ship_id is None
                and container.status in self._STORABLE_STATUSES
            ),
            key=lambda item: item.container_id,
        )

    def allocate_container(
        self, container_id: str, location_id: str, actor: str = "operator"
    ) -> StorageAllocation:
        self._validate_actor(actor)
        container = self._require_container(container_id)
        location = self._require_location(location_id)
        if self._storage.get_allocation(container_id) is not None:
            raise InvalidAssignmentError(
                f"Container '{container_id}' is already allocated to storage."
            )
        if container.ship_id is not None:
            raise InvalidAssignmentError(
                f"Container '{container_id}' is assigned to ship '{container.ship_id}'."
            )
        if container.status not in self._STORABLE_STATUSES:
            raise InvalidAssignmentError(
                f"Container '{container_id}' must be docked before warehouse allocation."
            )
        self._validate_location_capacity(location, container)

        allocation = StorageAllocation(
            container_id=container_id,
            location_id=location.location_id,
            allocated_at=self._now(),
        )
        status_changed = False
        allocation_added = False
        try:
            if container.status != ContainerStatus.IN_WAREHOUSE:
                self._containers.update_container_status(
                    container_id, ContainerStatus.IN_WAREHOUSE
                )
                status_changed = True
            self._storage.add_allocation(allocation)
            allocation_added = True
            self._record(
                StorageAction.ALLOCATED,
                container_id,
                actor,
                to_location_id=location.location_id,
            )
        except Exception:
            if allocation_added:
                self._storage.remove_allocation(container_id)
            if status_changed:
                self._containers.update_container_status(
                    container_id, ContainerStatus.DOCKED
                )
            raise
        return allocation

    def move_container(
        self, container_id: str, new_location_id: str, actor: str = "operator"
    ) -> StorageAllocation:
        self._validate_actor(actor)
        current = self._storage.get_allocation(container_id)
        if current is None:
            raise EntityNotFoundError(
                f"No storage allocation exists for container '{container_id}'."
            )
        container = self._require_container(container_id)
        new_location = self._require_location(new_location_id)
        if new_location.location_id == current.location_id:
            return current
        if container.status != ContainerStatus.IN_WAREHOUSE:
            raise InvalidAssignmentError(
                f"Container '{container_id}' is no longer marked as in the warehouse."
            )
        if container.ship_id is not None:
            raise InvalidAssignmentError(
                f"Container '{container_id}' is assigned to ship '{container.ship_id}'."
            )
        self._validate_location_capacity(
            new_location, container, excluding_container_id=container_id
        )

        moved = self._storage.move_allocation(container_id, new_location.location_id)
        try:
            self._record(
                StorageAction.MOVED,
                container_id,
                actor,
                from_location_id=current.location_id,
                to_location_id=new_location.location_id,
            )
        except Exception:
            self._storage.move_allocation(container_id, current.location_id)
            raise
        return moved

    def release_container(self, container_id: str, actor: str = "operator") -> Container:
        self._validate_actor(actor)
        allocation = self._storage.get_allocation(container_id)
        if allocation is None:
            raise EntityNotFoundError(
                f"No storage allocation exists for container '{container_id}'."
            )
        container = self._require_container(container_id)
        if container.status != ContainerStatus.IN_WAREHOUSE:
            raise InvalidAssignmentError(
                f"Container '{container_id}' is no longer marked as in the warehouse."
            )
        if container.ship_id is not None:
            raise InvalidAssignmentError(
                f"Container '{container_id}' is assigned to ship '{container.ship_id}'."
            )

        status_changed = False
        allocation_removed = False
        try:
            released = self._containers.update_container_status(
                container_id, ContainerStatus.DOCKED
            )
            status_changed = True
            self._storage.remove_allocation(container_id)
            allocation_removed = True
            self._record(
                StorageAction.RELEASED,
                container_id,
                actor,
                from_location_id=allocation.location_id,
            )
        except Exception:
            if allocation_removed:
                self._storage.add_allocation(allocation)
            if status_changed:
                self._containers.update_container_status(
                    container_id, ContainerStatus.IN_WAREHOUSE
                )
            raise
        return released

    def list_activities(self, limit: int | None = 200) -> list[StorageActivity]:
        activities = self._storage.list_activities()
        if limit is None:
            return activities
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            raise ValidationError("Activity limit must be a non-negative integer or None.")
        return activities[:limit]

    def _validate_location_capacity(
        self,
        location: StorageLocation,
        container: Container,
        excluding_container_id: str | None = None,
    ) -> None:
        if not math.isfinite(container.weight) or container.weight < 0:
            raise ValidationError(
                f"Container '{container.container_id}' has an invalid recorded weight."
            )
        load = self._location_load(location.location_id, excluding_container_id)
        if len(load.allocations) >= location.max_containers:
            raise CapacityError(
                f"Storage location '{location.location_id}' has no free container slots."
            )
        if load.total_weight_kg + container.weight > location.max_weight_kg:
            raise CapacityError(
                f"Allocating '{container.container_id}' would exceed the "
                f"{location.max_weight_kg:,.0f} kg limit for '{location.location_id}'."
            )
        if container.container_type == ContainerType.REEFER and not location.refrigerated:
            raise ValidationError(
                f"Reefer container '{container.container_id}' needs a refrigerated location."
            )

        occupied = [item for _, item in load.allocations]
        has_hazardous = any(
            item.container_type == ContainerType.HAZARDOUS for item in occupied
        )
        if container.container_type == ContainerType.HAZARDOUS:
            if occupied:
                raise ValidationError(
                    f"Hazardous container '{container.container_id}' must be stored alone."
                )
        elif has_hazardous:
            raise ValidationError(
                f"Location '{location.location_id}' is reserved for hazardous cargo."
            )

    def _location_load(
        self, location_id: str, excluding_container_id: str | None = None
    ) -> _LocationLoad:
        allocations: list[tuple[StorageAllocation, Container]] = []
        total_weight = 0.0
        for allocation in self._storage.list_allocations():
            if allocation.location_id != location_id:
                continue
            if allocation.container_id == excluding_container_id:
                continue
            container = self._require_container(allocation.container_id)
            allocations.append((allocation, container))
            total_weight += container.weight
        return _LocationLoad(allocations=allocations, total_weight_kg=total_weight)

    def _require_container(self, container_id: str) -> Container:
        container = self._containers.get_container(container_id)
        if container is None:
            raise EntityNotFoundError(f"Container with ID '{container_id}' not found.")
        return container

    def _require_location(self, location_id: str) -> StorageLocation:
        location = self._storage.get_location(location_id.strip().upper())
        if location is None:
            raise EntityNotFoundError(f"Storage location '{location_id}' not found.")
        return location

    @staticmethod
    def _validate_actor(actor: str) -> None:
        if not isinstance(actor, str) or not actor.strip():
            raise ValidationError("Activity actor cannot be empty.")

    def _record(
        self,
        action: StorageAction,
        container_id: str,
        actor: str,
        from_location_id: str | None = None,
        to_location_id: str | None = None,
    ) -> None:
        self._storage.add_activity(
            StorageActivity(
                activity_id=str(uuid4()),
                occurred_at=self._now(),
                action=action,
                container_id=container_id,
                actor=actor.strip(),
                from_location_id=from_location_id,
                to_location_id=to_location_id,
            )
        )

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)
