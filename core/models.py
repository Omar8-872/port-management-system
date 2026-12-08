from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional

from core.exceptions import ValidationError


class ShipStatus(Enum):
    ACTIVE = auto()
    DECOMMISSIONED = auto()
    PENDING = auto()


class ContainerStatus(Enum):
    AT_SEA = auto()
    DOCKED = auto()
    IN_WAREHOUSE = auto()
    IN_CUSTOMS = auto()
    CLEARED = auto()
    DELIVERED = auto()


class ContainerType(Enum):
    STANDARD_20FT = "STANDARD_20FT"
    STANDARD_40FT = "STANDARD_40FT"
    REEFER = "REEFER"
    HAZARDOUS = "HAZARDOUS"
    OPEN_TOP = "OPEN_TOP"


MAX_WEIGHT_BY_TYPE: dict[ContainerType, float] = {
    ContainerType.STANDARD_20FT: 30_000.0,
    ContainerType.STANDARD_40FT: 60_000.0,
    ContainerType.REEFER: 40_000.0,
    ContainerType.HAZARDOUS: 30_000.0,
    ContainerType.OPEN_TOP: 25_000.0,
}

CONTAINER_ID_PATTERN = re.compile(r"^[A-Z]{4}[0-9]{7}$")


def max_weight_for_type(container_type: ContainerType) -> float:
    return MAX_WEIGHT_BY_TYPE[container_type]


def is_valid_container_id(container_id: str) -> bool:
    if not isinstance(container_id, str):
        return False
    return CONTAINER_ID_PATTERN.fullmatch(container_id) is not None


def validate_container_id(container_id: str) -> None:
    if not is_valid_container_id(container_id):
        raise ValidationError(
            f"Invalid container ID '{container_id}'. Use 4 uppercase letters "
            "followed by 7 digits, for example CMAU0001234."
        )


@dataclass(frozen=True)
class Ship:
    ship_id: str
    name: str
    captain: str
    max_container_capacity: int
    status: ShipStatus = ShipStatus.ACTIVE
    container_ids: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not isinstance(self.ship_id, str) or not self.ship_id.strip():
            raise ValueError("Ship ID cannot be empty")
        if (
            not isinstance(self.max_container_capacity, int)
            or isinstance(self.max_container_capacity, bool)
            or self.max_container_capacity < 0
        ):
            raise ValueError("Max container capacity must be a non-negative integer")

    @property
    def current_container_count(self) -> int:
        return len(self.container_ids)

    @property
    def is_full(self) -> bool:
        return self.current_container_count >= self.max_container_capacity

    @property
    def is_active(self) -> bool:
        return self.status == ShipStatus.ACTIVE


@dataclass(frozen=True)
class Container:
    container_id: str
    ship_id: Optional[str] = None
    container_type: ContainerType = ContainerType.STANDARD_20FT
    weight: float = 0.0
    status: ContainerStatus = ContainerStatus.AT_SEA

    def __post_init__(self) -> None:
        if not isinstance(self.container_id, str) or not self.container_id.strip():
            raise ValueError("Container ID cannot be empty")
        if not isinstance(self.container_type, ContainerType):
            raise ValueError("container_type must be a ContainerType")
        if not isinstance(self.status, ContainerStatus):
            raise ValueError("status must be a ContainerStatus")
        if not isinstance(self.weight, (int, float)) or isinstance(self.weight, bool):
            raise ValueError("Weight must be a number")
        if self.weight < 0:
            raise ValueError("Weight must be non-negative")
        if self.weight > max_weight_for_type(self.container_type):
            raise ValueError(
                f"Weight {self.weight} kg exceeds the limit of "
                f"{max_weight_for_type(self.container_type)} kg for "
                f"{self.container_type.value}."
            )

    @property
    def max_weight(self) -> float:
        return max_weight_for_type(self.container_type)


@dataclass(frozen=True)
class ShipContainerAssignment:
    container_id: str
    ship_id: str
