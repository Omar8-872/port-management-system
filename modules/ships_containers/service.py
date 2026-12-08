from __future__ import annotations

from dataclasses import replace
from typing import Optional

from core.exceptions import (
    CapacityError,
    EntityNotFoundError,
    InvalidAssignmentError,
    InvalidStateTransitionError,
    ValidationError,
)
from core.models import (
    Container,
    ContainerStatus,
    ContainerType,
    Ship,
    ShipContainerAssignment,
    ShipStatus,
    max_weight_for_type,
    validate_container_id,
)

from .repository import InMemoryContainerRepository, InMemoryShipRepository

ALLOWED_TRANSITIONS: dict[ContainerStatus, set[ContainerStatus]] = {
    ContainerStatus.AT_SEA: {ContainerStatus.DOCKED},
    ContainerStatus.DOCKED: {
        ContainerStatus.AT_SEA,
        ContainerStatus.IN_WAREHOUSE,
        ContainerStatus.IN_CUSTOMS,
    },
    ContainerStatus.IN_WAREHOUSE: {ContainerStatus.DOCKED, ContainerStatus.CLEARED},
    ContainerStatus.IN_CUSTOMS: {ContainerStatus.DOCKED, ContainerStatus.CLEARED},
    ContainerStatus.CLEARED: {ContainerStatus.DELIVERED},
    ContainerStatus.DELIVERED: set(),
}


def check_container_transition(
    current_status: ContainerStatus, new_status: ContainerStatus
) -> None:
    if new_status == current_status:
        return
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        allowed_names = ", ".join(sorted(status.name for status in allowed))
        raise InvalidStateTransitionError(
            f"Cannot move a container from {current_status.name} to "
            f"{new_status.name}. Allowed next statuses: {allowed_names or 'none'}."
        )


def _require_text(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} cannot be empty.")


def _require_capacity(value: int, field_name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValidationError(f"{field_name} must be a non-negative whole number.")
    return value


class ShipService:
    def __init__(self, ship_repository: InMemoryShipRepository) -> None:
        self._ships = ship_repository

    def add_ship(
        self, ship_id: str, name: str, captain: str, max_container_capacity: int
    ) -> Ship:
        _require_text(ship_id, "Ship ID")
        _require_text(name, "Ship name")
        _require_text(captain, "Captain or carrier")
        _require_capacity(max_container_capacity, "Max container capacity")
        ship = Ship(
            ship_id=ship_id,
            name=name,
            captain=captain,
            max_container_capacity=max_container_capacity,
        )
        self._ships.add(ship)
        return ship

    def update_ship(self, ship_id: str, **fields) -> Ship:
        ship = self._ships.get(ship_id)
        if ship is None:
            raise EntityNotFoundError(f"Ship with ID '{ship_id}' not found.")

        allowed_fields = {"name", "captain", "max_container_capacity", "status"}
        for key in fields:
            if key not in allowed_fields:
                raise ValidationError(f"Unknown ship field '{key}'.")

        changes: dict = {}
        if "name" in fields:
            _require_text(fields["name"], "Ship name")
            changes["name"] = fields["name"]
        if "captain" in fields:
            _require_text(fields["captain"], "Captain or carrier")
            changes["captain"] = fields["captain"]
        if "max_container_capacity" in fields:
            changes["max_container_capacity"] = _require_capacity(
                fields["max_container_capacity"], "Max container capacity"
            )
        if "status" in fields:
            if not isinstance(fields["status"], ShipStatus):
                raise ValidationError("Status must be a ShipStatus value.")
            changes["status"] = fields["status"]

        new_status = changes.get("status")
        if new_status is not None and new_status != ShipStatus.ACTIVE:
            if ship.current_container_count > 0:
                raise InvalidAssignmentError(
                    f"Cannot change '{ship.name}' to {new_status.name} while it "
                    f"has {ship.current_container_count} assigned container(s)."
                )

        new_capacity = changes.get("max_container_capacity")
        if new_capacity is not None and new_capacity < ship.current_container_count:
            raise CapacityError(
                f"Capacity cannot be lower than the current number of "
                f"containers ({ship.current_container_count})."
            )

        updated = replace(ship, **changes)
        self._ships.update(updated)
        return updated

    def list_ships(self) -> list[Ship]:
        return list(self._ships.list_all())

    def get_ship(self, ship_id: str) -> Optional[Ship]:
        return self._ships.get(ship_id)

    def exists(self, ship_id: str) -> bool:
        return self._ships.exists(ship_id)

    def remove_ship(self, ship_id: str) -> None:
        self._ships.delete(ship_id)

    def decommission_ship(self, ship_id: str) -> Ship:
        ship = self._ships.get(ship_id)
        if ship is None:
            raise EntityNotFoundError(f"Ship with ID '{ship_id}' not found.")
        if ship.status != ShipStatus.ACTIVE:
            raise ValidationError(f"Ship '{ship.name}' is not active.")
        if ship.current_container_count > 0:
            raise InvalidAssignmentError(
                f"Ship '{ship.name}' still has {ship.current_container_count} "
                "assigned container(s). Unassign them first."
            )
        updated = replace(ship, status=ShipStatus.DECOMMISSIONED)
        self._ships.update(updated)
        return updated

    def reset(self) -> None:
        self._ships.reset()


class ContainerService:
    def __init__(
        self,
        container_repository: InMemoryContainerRepository,
        ship_repository: InMemoryShipRepository,
    ) -> None:
        self._containers = container_repository
        self._ships = ship_repository

    def _get_container(self, container_id: str) -> Container:
        container = self._containers.get(container_id)
        if container is None:
            raise EntityNotFoundError(
                f"Container with ID '{container_id}' not found."
            )
        return container

    def _get_active_ship_with_space(self, ship_id: str) -> Ship:
        ship = self._ships.get(ship_id)
        if ship is None:
            raise EntityNotFoundError(f"Ship with ID '{ship_id}' not found.")
        if not ship.is_active:
            raise InvalidAssignmentError(
                f"Ship '{ship.name}' is not active, so it cannot receive containers."
            )
        if ship.is_full:
            raise CapacityError(
                f"Ship '{ship.name}' is full "
                f"({ship.current_container_count}/{ship.max_container_capacity})."
            )
        return ship

    def add_container(
        self,
        container_id: str,
        ship_id: Optional[str],
        container_type: ContainerType,
        weight: float,
        status: ContainerStatus = ContainerStatus.AT_SEA,
    ) -> Container:
        validate_container_id(container_id)
        if not isinstance(container_type, ContainerType):
            raise ValidationError("Container type is not valid.")
        if not isinstance(status, ContainerStatus):
            raise ValidationError("Container status is not valid.")

        try:
            container = Container(
                container_id=container_id,
                ship_id=None,
                container_type=container_type,
                weight=weight,
                status=status,
            )
        except ValueError as error:
            raise ValidationError(str(error)) from error

        if ship_id is not None:
            self._get_active_ship_with_space(ship_id)

        self._containers.add(container)

        if ship_id is not None:
            try:
                self.assign_container_to_ship(container_id, ship_id)
            except Exception:
                self._containers.delete(container_id)
                raise
            return self._get_container(container_id)
        return container

    def update_container(self, container_id: str, **fields) -> Container:
        container = self._get_container(container_id)

        allowed_fields = {"ship_id", "container_type", "weight", "status"}
        for key in fields:
            if key not in allowed_fields:
                raise ValidationError(f"Unknown container field '{key}'.")

        changes: dict = {}
        if "container_type" in fields:
            if not isinstance(fields["container_type"], ContainerType):
                raise ValidationError("Container type is not valid.")
            changes["container_type"] = fields["container_type"]
        if "weight" in fields:
            weight = fields["weight"]
            if not isinstance(weight, (int, float)) or isinstance(weight, bool):
                raise ValidationError("Weight must be a number.")
            if weight < 0:
                raise ValidationError("Weight cannot be negative.")
            changes["weight"] = weight
        if "status" in fields:
            if not isinstance(fields["status"], ContainerStatus):
                raise ValidationError("Container status is not valid.")
            check_container_transition(container.status, fields["status"])
            changes["status"] = fields["status"]

        effective_type = changes.get("container_type", container.container_type)
        effective_weight = changes.get("weight", container.weight)
        limit = max_weight_for_type(effective_type)
        if effective_weight > limit:
            raise ValidationError(
                f"Weight {effective_weight} kg exceeds the limit of {limit} kg "
                f"for {effective_type.value}."
            )

        new_ship_id = fields.get("ship_id", container.ship_id)
        if new_ship_id != container.ship_id:
            if container.ship_id is not None:
                self.unassign_container(container_id)
            if new_ship_id is not None:
                self.assign_container_to_ship(container_id, new_ship_id)

        latest = self._get_container(container_id)
        try:
            updated = replace(latest, **changes)
        except ValueError as error:
            raise ValidationError(str(error)) from error
        self._containers.update(updated)
        return updated

    def list_containers(self) -> list[Container]:
        return list(self._containers.list_all())

    def get_container(self, container_id: str) -> Optional[Container]:
        return self._containers.get(container_id)

    def list_containers_by_ship(self, ship_id: str) -> list[Container]:
        return self._containers.list_by_ship(ship_id)

    def exists(self, container_id: str) -> bool:
        return self._containers.exists(container_id)

    def assign_container_to_ship(
        self, container_id: str, ship_id: str
    ) -> ShipContainerAssignment:
        container = self._get_container(container_id)
        ship = self._get_active_ship_with_space(ship_id)

        if container.ship_id is not None:
            if container.ship_id == ship_id:
                return ShipContainerAssignment(container_id, ship_id)
            raise InvalidAssignmentError(
                f"Container '{container_id}' is already on ship "
                f"'{container.ship_id}'. Unassign it before assigning it again."
            )

        updated_container = replace(container, ship_id=ship_id)
        updated_ship = replace(
            ship,
            container_ids=[
                existing
                for existing in ship.container_ids
                if existing != container_id
            ]
            + [container_id],
        )
        self._containers.update(updated_container)
        self._ships.update(updated_ship)
        return ShipContainerAssignment(container_id, ship_id)

    def unassign_container(self, container_id: str) -> Container:
        container = self._get_container(container_id)
        if container.ship_id is None:
            raise InvalidAssignmentError(
                f"Container '{container_id}' is not assigned to a ship."
            )

        old_ship = self._ships.get(container.ship_id)
        updated_container = replace(container, ship_id=None)
        self._containers.update(updated_container)

        if old_ship is not None:
            updated_ship = replace(
                old_ship,
                container_ids=[
                    existing
                    for existing in old_ship.container_ids
                    if existing != container_id
                ],
            )
            self._ships.update(updated_ship)

        return updated_container

    def transfer_container_to_ship(
        self, container_id: str, new_ship_id: str
    ) -> ShipContainerAssignment:
        container = self._get_container(container_id)
        if container.ship_id is None:
            raise InvalidAssignmentError(
                f"Container '{container_id}' is not assigned to a ship."
            )
        self.unassign_container(container_id)
        return self.assign_container_to_ship(container_id, new_ship_id)

    def update_container_status(
        self, container_id: str, new_status: ContainerStatus
    ) -> Container:
        container = self._get_container(container_id)
        check_container_transition(container.status, new_status)
        updated = replace(container, status=new_status)
        self._containers.update(updated)
        return updated

    def remove_container(self, container_id: str) -> None:
        container = self._get_container(container_id)
        if container.ship_id is not None:
            self.unassign_container(container_id)
        self._containers.delete(container_id)

    def reset(self) -> None:
        self._containers.reset()
