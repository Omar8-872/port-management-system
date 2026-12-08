from __future__ import annotations

from dataclasses import dataclass

ADMIN_ROLE = "admin"
USER_ROLE = "user"
VALID_ROLES = (ADMIN_ROLE, USER_ROLE)


@dataclass(frozen=True)
class RolePermissions:
    role: str
    can_view: bool
    can_refresh: bool
    can_filter: bool
    can_add_ship: bool
    can_edit_ship: bool
    can_decommission_ship: bool
    can_delete_ship: bool
    can_add_container: bool
    can_edit_container: bool
    can_change_status: bool
    can_delete_container: bool
    can_assign: bool
    can_unassign: bool
    can_transfer: bool
    can_reset: bool

    @property
    def is_admin(self) -> bool:
        return self.role == ADMIN_ROLE

    @property
    def is_read_only(self) -> bool:
        return not self.is_admin

    @classmethod
    def from_role(cls, role: str = ADMIN_ROLE) -> "RolePermissions":
        if not isinstance(role, str):
            raise ValueError("Role must be 'admin' or 'user'.")
        normalized = role.strip().lower()
        if normalized == ADMIN_ROLE:
            return cls._build(ADMIN_ROLE, True)
        if normalized == USER_ROLE:
            return cls._build(USER_ROLE, False)
        raise ValueError("Role must be 'admin' or 'user'.")

    @classmethod
    def _build(cls, role: str, can_manage: bool) -> "RolePermissions":
        return cls(
            role=role,
            can_view=True,
            can_refresh=True,
            can_filter=True,
            can_add_ship=can_manage,
            can_edit_ship=can_manage,
            can_decommission_ship=can_manage,
            can_delete_ship=can_manage,
            can_add_container=can_manage,
            can_edit_container=can_manage,
            can_change_status=can_manage,
            can_delete_container=can_manage,
            can_assign=can_manage,
            can_unassign=can_manage,
            can_transfer=can_manage,
            can_reset=can_manage,
        )
