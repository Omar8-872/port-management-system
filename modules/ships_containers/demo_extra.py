"""Extra demo ships and containers: a fuller port, with ships whose cargo has passed customs.

Kept apart from the basic samples so the original sample data (and its tests) stay as they were.
The matching customs records (CNT-106 ...) are in ``modules/customs/database.py``.
"""
from __future__ import annotations

from core.models import Container, ContainerStatus as S, ContainerType as T, Ship, ShipStatus

# (ship_id, name, captain, capacity, status)
_SHIPS = (
    ("IMO9811000", "MV Port Said Pearl", "Captain Hassan", 150, ShipStatus.ACTIVE),
    ("IMO9811001", "MV Suez Voyager", "Captain Fouad", 180, ShipStatus.ACTIVE),
    ("IMO9811002", "MV Alexandria Star", "Captain Mansour", 220, ShipStatus.ACTIVE),
    ("IMO9811003", "MV Red Sea Trader", "Captain Ibrahim", 160, ShipStatus.ACTIVE),
    ("IMO9811004", "MV Damietta Breeze", "Captain Nasser", 90, ShipStatus.PENDING),
    ("IMO9811005", "MV Old Harbor", "Captain Weber", 60, ShipStatus.DECOMMISSIONED),
)

# (container_id, ship_id, type, weight kg, status)
#   CLEARED / DELIVERED  -> passed customs (Port Said Pearl and Red Sea Trader: everything passed)
#   DOCKED               -> waiting for inspection, will pass (matching customs weights are within 2%)
#   OOLU2003003          -> hazardous box that fails the weight check (customs hold)
_CONTAINERS = (
    ("MSCU2001001", "IMO9811000", T.STANDARD_20FT, 14_000.0, S.CLEARED),
    ("MSCU2001002", "IMO9811000", T.STANDARD_40FT, 26_000.0, S.CLEARED),
    ("MSCU2001003", "IMO9811000", T.REEFER, 18_000.0, S.DELIVERED),
    ("HLXU2002001", "IMO9811001", T.STANDARD_20FT, 11_500.0, S.CLEARED),
    ("HLXU2002002", "IMO9811001", T.STANDARD_40FT, 31_000.0, S.DOCKED),
    ("HLXU2002003", "IMO9811001", T.REEFER, 16_500.0, S.DOCKED),
    ("OOLU2003001", "IMO9811002", T.STANDARD_40FT, 28_000.0, S.DOCKED),
    ("OOLU2003002", "IMO9811002", T.STANDARD_20FT, 9_800.0, S.DOCKED),
    ("OOLU2003003", "IMO9811002", T.HAZARDOUS, 12_000.0, S.IN_CUSTOMS),
    ("OOLU2003004", "IMO9811002", T.OPEN_TOP, 15_000.0, S.AT_SEA),
    ("EVGU2004001", "IMO9811003", T.STANDARD_40FT, 33_000.0, S.CLEARED),
    ("EVGU2004002", "IMO9811003", T.STANDARD_20FT, 12_800.0, S.CLEARED),
    ("EVGU2004003", "IMO9811003", T.STANDARD_20FT, 10_400.0, S.DELIVERED),
)

# customs id -> port container id (used when the demo links are created)
EXTRA_LINKS = {
    "CNT-106": "MSCU2001001", "CNT-107": "MSCU2001002", "CNT-108": "MSCU2001003",
    "CNT-109": "HLXU2002001", "CNT-110": "HLXU2002002", "CNT-111": "HLXU2002003",
    "CNT-112": "OOLU2003001", "CNT-113": "OOLU2003002", "CNT-114": "OOLU2003003",
    "CNT-115": "EVGU2004001", "CNT-116": "EVGU2004002", "CNT-117": "EVGU2004003",
}


def extra_ships() -> list[Ship]:
    return [Ship(ship_id=i, name=n, captain=c, max_container_capacity=cap, status=st,
                 container_ids=[c_id for c_id, sid, *_ in _CONTAINERS if sid == i])
            for i, n, c, cap, st in _SHIPS]


def extra_containers() -> list[Container]:
    return [Container(container_id=cid, ship_id=sid, container_type=ct, weight=w, status=st)
            for cid, sid, ct, w, st in _CONTAINERS]
