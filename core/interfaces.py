from __future__ import annotations

from typing import Optional, Protocol

from core.models import (
    Container,
    ContainerStatus,
    Ship,
    ShipContainerAssignment,
)


class ShipRepository(Protocol):
    def add(self, ship: Ship) -> None:
        ...

    def get(self, ship_id: str) -> Optional[Ship]:
        ...

    def update(self, ship: Ship) -> None:
        ...

    def delete(self, ship_id: str) -> None:
        ...

    def list_all(self) -> list[Ship]:
        ...

    def exists(self, ship_id: str) -> bool:
        ...


class ContainerRepository(Protocol):
    def add(self, container: Container) -> None:
        ...

    def get(self, container_id: str) -> Optional[Container]:
        ...

    def update(self, container: Container) -> None:
        ...

    def delete(self, container_id: str) -> None:
        ...

    def list_all(self) -> list[Container]:
        ...

    def exists(self, container_id: str) -> bool:
        ...

    def list_by_ship(self, ship_id: str) -> list[Container]:
        ...


class ShipService(Protocol):
    def add_ship(
        self, ship_id: str, name: str, captain: str, max_container_capacity: int
    ) -> Ship:
        ...

    def update_ship(self, ship_id: str, **fields) -> Ship:
        ...

    def remove_ship(self, ship_id: str) -> None:
        ...

    def list_ships(self) -> list[Ship]:
        ...

    def decommission_ship(self, ship_id: str) -> Ship:
        ...


class ContainerService(Protocol):
    def add_container(
        self,
        container_id: str,
        ship_id: Optional[str],
        container_type,
        weight: float,
        status: ContainerStatus = ContainerStatus.AT_SEA,
    ) -> Container:
        ...

    def update_container(self, container_id: str, **fields) -> Container:
        ...

    def remove_container(self, container_id: str) -> None:
        ...

    def list_containers(self) -> list[Container]:
        ...

    def assign_container_to_ship(
        self, container_id: str, ship_id: str
    ) -> ShipContainerAssignment:
        ...

    def unassign_container(self, container_id: str) -> Container:
        ...

    def update_container_status(
        self, container_id: str, new_status: ContainerStatus
    ) -> Container:
        ...
