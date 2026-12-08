# Storage Management (Role #3)

This module manages warehouse locations, container allocation, inventory, and
the activity history for warehouse movements. It follows the project's Python,
Tkinter, service, and in-memory repository patterns. It uses the shared
Ships & Containers service to read containers and update their docked/warehouse
status; no files in that module are changed.

## Run

From the project root:

```bash
python -m modules.storage_management
```

The demo opens with dry, refrigerated, and hazardous storage areas and one
sample reefer container in inventory. Set `PORT_ROLE=user` to open the same
screen in read-only mode, consistent with the existing application.

## Storage rules

- Only unassigned containers in `DOCKED` or `IN_WAREHOUSE` status can be
  allocated.
- Each container can have one active storage location.
- Slot count and total container weight must stay within the location limits.
- Reefer containers need a refrigerated location.
- Hazardous containers must occupy a location by themselves.
- Allocation sets the shared container status to `IN_WAREHOUSE`; release sets
  it back to `DOCKED`.
- Allocation, movement, and release are recorded with a UTC timestamp and
  operator name.

## Verify

Run the storage service tests from the project root:

```bash
python -m unittest discover -s tests -p "test_storage_management.py" -v
```

The activity diagram is in `diagrams/activity_diagram_storage_management.puml`.
