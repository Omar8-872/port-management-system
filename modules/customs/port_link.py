"""Link between customs containers (CNT-101) and port containers (CMAU0001234).

Customs keeps its own table (customs.db); ships, containers and storage live in
port.db.  This module is the only place that knows about both: it moves the port
container to the status that matches the customs decision and frees its
warehouse slot when customs takes over.

    customs status      port container ends up as
    ------------------  --------------------------------------------
    pending             unchanged
    hold / rejected     IN_CUSTOMS (warehouse slot released first)
    cleared             CLEARED    (warehouse slot released first)
"""
from __future__ import annotations

from core.exceptions import EntityNotFoundError, InvalidAssignmentError
from core.models import ContainerStatus
from modules.customs.logic import CustomsError

S = ContainerStatus


class PortLinkError(CustomsError):
    """The port container cannot follow the customs decision."""


class PortLink:
    def __init__(self, container_service, storage_service=None) -> None:
        self.containers = container_service
        self.storage = storage_service

    # ---- queries
    def get(self, port_id: str):
        container = self.containers.get_container(port_id)
        if container is None:
            raise PortLinkError(f"Port container {port_id} was not found")
        return container

    @staticmethod
    def target_for(customs_status: str):
        return {"hold": S.IN_CUSTOMS, "rejected": S.IN_CUSTOMS, "cleared": S.CLEARED}.get(customs_status)

    # ---- checks and changes
    def preflight(self, port_id: str, customs_status: str) -> None:
        """Raise before anything is saved if the port container cannot follow."""
        target = self.target_for(customs_status)
        if target is None:
            return
        current = self.get(port_id).status
        if current == S.AT_SEA:
            raise PortLinkError(
                f"Port container {port_id} is still at sea; it must dock before customs can decide")
        if target == S.IN_CUSTOMS and current in (S.CLEARED, S.DELIVERED):
            return  # never move a cleared container backwards

    def apply(self, port_id: str, customs_status: str, actor: str) -> str:
        """Bring the port container in line; returns its resulting status name."""
        target = self.target_for(customs_status)
        container = self.get(port_id)
        if target is None:
            return container.status.name
        if container.status == S.AT_SEA:
            raise PortLinkError(f"Port container {port_id} is still at sea")
        if container.status in (S.CLEARED, S.DELIVERED) or container.status == target:
            return container.status.name

        if container.status == S.IN_WAREHOUSE:
            self._leave_warehouse(port_id, actor)
            container = self.get(port_id)
        if container.status == S.DOCKED:
            container = self.containers.update_container_status(port_id, S.IN_CUSTOMS)
        if container.status != target:
            container = self.containers.update_container_status(port_id, target)
        return container.status.name

    def _leave_warehouse(self, port_id: str, actor: str) -> None:
        """Free the warehouse slot; a container marked IN_WAREHOUSE with no slot
        (stale status) is simply put back on the dock."""
        if self.storage is not None:
            try:
                self.storage.release_container(port_id, actor or "customs")
                return
            except EntityNotFoundError:
                pass  # no slot on record: fall through to the dock
            except InvalidAssignmentError:
                raise PortLinkError(
                    f"Port container {port_id} is still in storage and cannot be released") from None
        self.containers.update_container_status(port_id, S.DOCKED)


# Demo pairs (customs id -> port id), type-matched and both able to be inspected today.
DEMO_LINKS = {"CNT-101": "CMAU0001235", "CNT-102": "CMAU0001236"}


def _link_pairs(customs_db, port_link: PortLink, pairs: dict, marker: str) -> list:
    if customs_db.get_setting(marker):
        return []
    done = []
    for cid, port_id in pairs.items():
        if not customs_db.get_container(cid) or customs_db.get_port_link(cid):
            continue
        if customs_db.customs_id_for_port(port_id) or port_link.containers.get_container(port_id) is None:
            continue
        customs_db.set_port_link(cid, port_id)
        customs_db.log("system", "LINK", f"{cid} <-> {port_id} (demo)")
        done.append((cid, port_id))
    customs_db.set_setting(marker, "1")
    return done


def link_demo_data(customs_db, port_link: PortLink) -> list:
    """Link the demo containers once. Skips anything missing or already linked,
    and never runs again after the first time, so a later Unlink stays unlinked.
    The extra ships' containers (CNT-106 ...) are linked the same way, once."""
    from modules.ships_containers.demo_extra import EXTRA_LINKS

    done = _link_pairs(customs_db, port_link, DEMO_LINKS, "demo_links_done")
    # The extra pairs wait until the extra port containers exist (they are added to the
    # port database before customs starts); then they are linked once.
    if all(port_link.containers.get_container(p) is not None for p in EXTRA_LINKS.values()) \
            and all(customs_db.get_container(c) for c in EXTRA_LINKS):
        done += _link_pairs(customs_db, port_link, EXTRA_LINKS, "demo_links_v2_done")
    return done
