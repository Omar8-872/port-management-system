from __future__ import annotations

from typing import Optional, Protocol

from core.exceptions import DuplicateEntityError, EntityNotFoundError

from .models import StorageActivity, StorageAllocation, StorageLocation


class StorageRepository(Protocol):
    def add_location(self, location: StorageLocation) -> None:
        ...

    def get_location(self, location_id: str) -> Optional[StorageLocation]:
        ...

    def list_locations(self) -> list[StorageLocation]:
        ...

    def add_allocation(self, allocation: StorageAllocation) -> None:
        ...

    def move_allocation(self, container_id: str, location_id: str) -> StorageAllocation:
        ...

    def get_allocation(self, container_id: str) -> Optional[StorageAllocation]:
        ...

    def list_allocations(self) -> list[StorageAllocation]:
        ...

    def remove_allocation(self, container_id: str) -> StorageAllocation:
        ...

    def add_activity(self, activity: StorageActivity) -> None:
        ...

    def list_activities(self) -> list[StorageActivity]:
        ...


class InMemoryStorageRepository:
    """Simple in-memory store, matching the other project repositories."""

    def __init__(self) -> None:
        self._locations: dict[str, StorageLocation] = {}
        self._allocations: dict[str, StorageAllocation] = {}
        self._activities: list[StorageActivity] = []

    def add_location(self, location: StorageLocation) -> None:
        if location.location_id in self._locations:
            raise DuplicateEntityError(
                f"Storage location '{location.location_id}' already exists."
            )
        self._locations[location.location_id] = location

    def get_location(self, location_id: str) -> Optional[StorageLocation]:
        return self._locations.get(location_id)

    def list_locations(self) -> list[StorageLocation]:
        return sorted(self._locations.values(), key=lambda item: item.location_id)

    def add_allocation(self, allocation: StorageAllocation) -> None:
        if allocation.container_id in self._allocations:
            raise DuplicateEntityError(
                f"Container '{allocation.container_id}' already has a storage location."
            )
        self._allocations[allocation.container_id] = allocation

    def move_allocation(self, container_id: str, location_id: str) -> StorageAllocation:
        current = self._allocations.get(container_id)
        if current is None:
            raise EntityNotFoundError(
                f"No storage allocation exists for container '{container_id}'."
            )
        moved = StorageAllocation(
            container_id=container_id,
            location_id=location_id,
            allocated_at=current.allocated_at,
        )
        self._allocations[container_id] = moved
        return moved

    def get_allocation(self, container_id: str) -> Optional[StorageAllocation]:
        return self._allocations.get(container_id)

    def list_allocations(self) -> list[StorageAllocation]:
        return sorted(
            self._allocations.values(),
            key=lambda item: (item.location_id, item.container_id),
        )

    def remove_allocation(self, container_id: str) -> StorageAllocation:
        try:
            return self._allocations.pop(container_id)
        except KeyError as error:
            raise EntityNotFoundError(
                f"No storage allocation exists for container '{container_id}'."
            ) from error

    def add_activity(self, activity: StorageActivity) -> None:
        self._activities.append(activity)

    def list_activities(self) -> list[StorageActivity]:
        return sorted(
            self._activities,
            key=lambda item: item.occurred_at,
            reverse=True,
        )
