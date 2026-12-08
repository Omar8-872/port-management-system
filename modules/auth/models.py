from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from modules.ships_containers.permissions import (
    ADMIN_ROLE,
    USER_ROLE,
    RolePermissions,
)


@dataclass(frozen=True)
class User:
    """Authenticated user with a *project* role (admin or user)."""

    username: str
    role: str  # 'admin' or 'user'

    @property
    def is_admin(self) -> bool:
        return self.role == ADMIN_ROLE

    @property
    def is_user(self) -> bool:
        return self.role == USER_ROLE

    def permissions(self) -> RolePermissions:
        return RolePermissions.from_role(self.role)


class Session:
    """Process-wide authentication session (singleton)."""

    _instance: Optional["Session"] = None

    def __init__(self) -> None:
        if Session._instance is not None:
            raise RuntimeError("Session is a singleton; use Session.get()")
        self.user: Optional[User] = None
        self.access: Optional[RolePermissions] = None
        self.customs_db = None
        self.customs_service = None

    @classmethod
    def get(cls) -> "Session":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # -- login --------------------------------------------------------- #
    def login(self, username: str, password: str) -> bool:
        """Authenticate against the customs user store (one connection, seeded once)."""
        if not isinstance(username, str) or not isinstance(password, str):
            return False
        username = username.strip()
        if not username or not password:
            return False

        service = self._ensure_customs()
        if service is None:
            return False
        try:
            account = service.login(username, password)
        except Exception:
            return False
        if account is None:
            return False

        role = "admin" if account.role == "manager" else "user"
        self.user = User(account.username, role)
        self.access = self.user.permissions()
        return True

    def _ensure_customs(self):
        """Open the customs database once and reuse it for every attempt and the whole session."""
        if self.customs_service is not None:
            return self.customs_service
        db = None
        try:
            from modules.customs.database import Database, seed_all_demo
            from modules.customs.service import CustomsService

            db = Database(os.environ.get("PORT_CUSTOMS_DB") or ":memory:")
            seed_all_demo(db)
            self.customs_db = db
            self.customs_service = CustomsService(db)
        except Exception:
            if db is not None:
                db.close()
            self.customs_db = self.customs_service = None
        return self.customs_service

    # -- session control ----------------------------------------------- #
    def logout(self) -> None:
        if self.customs_db is not None:
            try:
                self.customs_db.close()
            except Exception:
                pass
        self.user = None
        self.access = None
        self.customs_db = None
        self.customs_service = None

    @classmethod
    def reset(cls) -> None:
        if cls._instance is not None:
            try:
                cls._instance.logout()
            except Exception:
                pass
        cls._instance = None
