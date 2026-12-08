from __future__ import annotations

import os
import tkinter as tk

from modules.ships_containers.permissions import RolePermissions
from modules.ships_containers.repository import (
    InMemoryContainerRepository,
    InMemoryShipRepository,
)
from modules.ships_containers.service import ContainerService

from .repository import InMemoryStorageRepository
from .service import StorageManagementService
from .views import StorageManagementView, configure_storage_styles


def build_demo_service() -> StorageManagementService:
    """Create demo data using the existing ships and containers module."""
    ship_repository = InMemoryShipRepository()
    container_repository = InMemoryContainerRepository()
    container_service = ContainerService(container_repository, ship_repository)
    storage_service = StorageManagementService(
        InMemoryStorageRepository(), container_service
    )

    storage_service.add_location("DRY-A01", "Dry cargo", 12, 240_000)
    storage_service.add_location(
        "REEFER-B01", "Refrigerated cargo", 6, 120_000, refrigerated=True
    )
    storage_service.add_location("HAZ-C01", "Hazardous cargo", 3, 90_000)

    # Demonstrate inventory that was already marked as warehoused by the
    # shared container module when this storage screen is opened.
    storage_service.allocate_container("CMAU0001236", "REEFER-B01", actor="Demo setup")
    return storage_service


class StorageManagementApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.access = RolePermissions.from_role(os.environ.get("PORT_ROLE", "admin"))
        self.title("Port Management System - Storage Management")
        self.geometry("1180x760")
        self.minsize(960, 640)
        configure_storage_styles(self)

        self.storage_service = build_demo_service()
        view = StorageManagementView(
            self,
            self.storage_service,
            role=self.access.role,
        )
        view.pack(fill="both", expand=True, padx=18, pady=15)


def main() -> None:
    app = StorageManagementApp()
    app.mainloop()
