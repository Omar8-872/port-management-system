from __future__ import annotations

from typing import Optional

from core.exceptions import (
    DuplicateEntityError,
    EntityNotFoundError,
    InvalidAssignmentError,
)
from core.interfaces import ContainerRepository, ShipRepository
from core.models import (
    Container,
    ContainerStatus,
    ContainerType,
    Ship,
    ShipStatus,
)


class InMemoryShipRepository(ShipRepository):
    def __init__(self) -> None:
        self._ships: dict[str, Ship] = {}
        self._load_samples()

    def _load_samples(self) -> None:
        first = Ship(
            ship_id="IMO1234567",
            name="MV Seabourn Spirit",
            captain="Captain Alvarez",
            max_container_capacity=120,
        )
        second = Ship(
            ship_id="IMO7654321",
            name="CMA CGM Bavaria",
            captain="Captain Moreau",
            max_container_capacity=200,
        )
        third = Ship(
            ship_id="IMO9999999",
            name="USS Freedom",
            captain="Captain Johnson",
            max_container_capacity=80,
            status=ShipStatus.DECOMMISSIONED,
        )
        first.container_ids.append("TCLU0000001")
        second.container_ids.append("CMAU0001237")
        for ship in (first, second, third):
            self.add(ship)

    def add(self, ship: Ship) -> None:
        if ship.ship_id in self._ships:
            raise DuplicateEntityError(
                f"Ship with ID '{ship.ship_id}' already exists."
            )
        self._ships[ship.ship_id] = ship

    def get(self, ship_id: str) -> Optional[Ship]:
        return self._ships.get(ship_id)

    def update(self, ship: Ship) -> None:
        if ship.ship_id not in self._ships:
            raise EntityNotFoundError(f"Ship with ID '{ship.ship_id}' not found.")
        self._ships[ship.ship_id] = ship

    def delete(self, ship_id: str) -> None:
        if ship_id not in self._ships:
            raise EntityNotFoundError(f"Ship with ID '{ship_id}' not found.")
        ship = self._ships[ship_id]
        if ship.container_ids:
            raise InvalidAssignmentError(
                f"Cannot delete ship '{ship.name}' while it has "
                f"{len(ship.container_ids)} assigned container(s)."
            )
        del self._ships[ship_id]

    def list_all(self) -> list[Ship]:
        return list(self._ships.values())

    def exists(self, ship_id: str) -> bool:
        return ship_id in self._ships

    def reset(self) -> None:
        self._ships.clear()
        self._load_samples()


class InMemoryContainerRepository(ContainerRepository):
    def __init__(self) -> None:
        self._containers: dict[str, Container] = {}
        self._load_samples()

    def _load_samples(self) -> None:
        samples = (
            Container(
                container_id="CMAU0001234",
                container_type=ContainerType.STANDARD_40FT,
                weight=25_000.0,
                status=ContainerStatus.AT_SEA,
            ),
            Container(
                container_id="CMAU0001235",
                container_type=ContainerType.STANDARD_20FT,
                weight=12_000.0,
                status=ContainerStatus.DOCKED,
            ),
            Container(
                container_id="CMAU0001236",
                container_type=ContainerType.REEFER,
                weight=20_000.0,
                status=ContainerStatus.IN_WAREHOUSE,
            ),
            Container(
                container_id="MSKU0005678",
                container_type=ContainerType.HAZARDOUS,
                weight=5_000.0,
                status=ContainerStatus.AT_SEA,
            ),
            Container(
                container_id="TCLU0000001",
                container_type=ContainerType.STANDARD_20FT,
                weight=9_000.0,
                status=ContainerStatus.AT_SEA,
                ship_id="IMO1234567",
            ),
            Container(
                container_id="CMAU0001237",
                container_type=ContainerType.STANDARD_40FT,
                weight=30_000.0,
                status=ContainerStatus.AT_SEA,
                ship_id="IMO7654321",
            ),
        )
        for container in samples:
            self.add(container)

    def add(self, container: Container) -> None:
        if container.container_id in self._containers:
            raise DuplicateEntityError(
                f"Container with ID '{container.container_id}' already exists."
            )
        self._containers[container.container_id] = container

    def get(self, container_id: str) -> Optional[Container]:
        return self._containers.get(container_id)

    def update(self, container: Container) -> None:
        if container.container_id not in self._containers:
            raise EntityNotFoundError(
                f"Container with ID '{container.container_id}' not found."
            )
        self._containers[container.container_id] = container

    def delete(self, container_id: str) -> None:
        if container_id not in self._containers:
            raise EntityNotFoundError(
                f"Container with ID '{container_id}' not found."
            )
        del self._containers[container_id]

    def list_all(self) -> list[Container]:
        return list(self._containers.values())

    def exists(self, container_id: str) -> bool:
        return container_id in self._containers

    def list_by_ship(self, ship_id: str) -> list[Container]:
        return [
            container
            for container in self._containers.values()
            if container.ship_id == ship_id
        ]

    def reset(self) -> None:
        self._containers.clear()
        self._load_samples()
