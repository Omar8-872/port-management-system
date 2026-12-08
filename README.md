# Port & Container Management System

A Python desktop application for managing port operations in one place: ships,
containers, warehouse storage, customs inspection and billing, operational
reports, and delivery/truck exit.

## Why it exists

Port operations are often tracked across paper forms and disconnected
spreadsheets. This system replaces that with a single workflow, so staff can see
the same container status, storage location, customs decision, invoice, and
delivery record — with access levels that match each user's responsibilities.

## Main features

- **Dashboard** — key figures, container status and storage charts, and alerts.
- **Tables** — click a heading to sort; export the table on screen to CSV.
- **Ships & containers** — register ships, add containers, assign or unassign
  them, and track status from arrival to delivery.
- **Storage management** — allocate containers to warehouses and monitor
  capacity, weight, refrigerated-cargo, and hazardous-cargo rules.
- **Customs & billing** — inspect containers, record holds or rejections,
  calculate fees, and issue invoices.
- **Reports & search** — browse ships and containers, filter records, and
  export summary reports.
- **Delivery & truck exit** — create delivery notes and complete the exit
  workflow.
- **Role-based access** — admin users manage data; read-only users can view
  records and run permitted actions.
- **Admin panel** — one **Admin** button in the header holds everything about accounts and
  safety: overview, users, individual permissions, backup & restore, audit log, password.

## Interface

- Light and dark themes, English and Arabic (right-to-left). The choice is saved.
- Shortcuts: `Ctrl+1`..`Ctrl+6` pages, `Ctrl+Tab` next page,
  `Ctrl+D` theme, `Ctrl+L` language, `Ctrl+E` export table, `F5` refresh.

## Requirements

- Python 3
- Tkinter
- Pillow, for icons and the sign-in picture: `pip install -r requirements.txt`

On Debian/Ubuntu, install Tkinter if it is not already available:

```bash
sudo apt install python3-tk
```

## Run

```bash
python3 main.py
```

## Demo accounts

| Username | Password | Access |
|---|---|---|
| `manager` | `manager123` | Admin |
| `officer` | `officer123` | Read-only |

There are no other built-in accounts. Passwords are stored with PBKDF2-SHA256 (310,000 rounds);
older hashes are upgraded automatically on the next successful sign-in.

## Project documents

Requirements, user stories, Agile plan, test cases, UML diagrams and the presentation outline are in
[`docs/`](docs/06_PROJECT_DOCUMENTATION.md). Git workflow: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Run tests

```bash
python3 -m unittest discover -v
```

Window tests need a display; they are skipped without one.

## Project layout

| Folder | Content |
|---|---|
| `core/` | Shared models, errors and table helpers |
| `modules/` | One package per feature (auth + Admin panel, dashboard, ships, storage, customs, reports, delivery) |
| `ui/` | Theme, Arabic translation, icons, window shell |
| `tests/` | Automated tests |

## Reports, invoices and accounts

- **Reports → Monthly report**: invoices, revenue, inspections (cleared / hold / rejected)
  and storage moves per month for a chosen year, with CSV export.
- **Customs → Invoice PDF**: saves an issued invoice as a PDF (needs `reportlab`; Arabic text
  also needs `arabic-reshaper` and `python-bidi`).
- **Customs ↔ port link**: a manager can link a customs container (`CNT-101`) to a port
  container (`CMAU0001234`) with **Link port container** (a *Port container* column shows
  the link). From then on the customs decision moves the port container: *cleared* →
  `CLEARED`; *hold* or *rejected* → `IN_CUSTOMS`. If the container is in a warehouse its
  slot is released first. A container still at sea cannot be inspected until it docks, and
  a cleared container is never moved back. Unlinked containers behave exactly as before. On first run the demo pairs
  `CNT-101 ↔ CMAU0001235` and `CNT-102 ↔ CMAU0001236` are linked for you.
- **Admin button** (header): opens the Admin panel. Tabs appear only for what you may do:
  - *Overview* — users, containers by customs status, invoices, revenue, log size.
  - *Users* — add, change role (officer / manager), enable or disable, reset a password, delete.
    The last active manager cannot be deleted, demoted or disabled, and nobody can change their own
    account here.
  - *Permissions* — pick a user and tick what they may do (view, inspect, invoice, export,
    edit containers, settings, users, permissions, backup, restore, audit). Changes to the role's
    defaults are marked **+ added** / **- removed**; **Reset to role default** undoes them. They apply
    to the next action, with no new sign-in.
  - *Backup & restore* — **Quick backup** (into `data/backups/`, newest 10 kept), **Save backup as…**,
    and **Restore from backup…** (asks first; replaces customs data and, when the matching
    `_ops.db` file is beside it, ships/containers/storage too; nothing changes if a file is invalid).
  - *Audit log* — search and export the customs audit trail to CSV.
  - *My password* — change your own password.

  People without any admin permission see an **Account** button instead, with only *My password*.
  Granted permissions cover the customs and admin features; ships, storage and delivery follow the
  Admin / Read-only role.
- **Ctrl+B** collapses or restores the side menu.

## Demo ships

Besides the three original ships there are six more, with containers at every stage, so you can try
the whole flow (ship → customs → delivery):

| Ship | State | Customs |
|---|---|---|
| MV Port Said Pearl | active | all 3 containers passed (`CNT-106..108`); one already delivered |
| MV Red Sea Trader | active | all 3 containers passed (`CNT-115..117`); one already delivered |
| MV Suez Voyager | active | 1 passed, 2 docked and waiting — they pass if you tick every check (`CNT-110`, `CNT-111`) |
| MV Alexandria Star | active | 2 waiting and will pass (`CNT-112`, `CNT-113`); hazardous `CNT-114` is on hold (weight over tolerance); one box still at sea |
| MV Damietta Breeze | pending | no cargo yet |
| MV Old Harbor | decommissioned | no cargo |

Existing databases get these once on the next start; delete a ship and it stays deleted.
**Reset demo data** brings them back.

## Data storage

Ships, containers, storage allocations, storage history and delivery notes are kept in SQLite
(`data/port.db`); customs users, inspections and invoices in `data/customs.db`.
Data now survives a restart. Delete the `data/` folder to start from the demo
data again. Set `PORT_DB_FILE` / `PORT_CUSTOMS_DB` to use other locations.

## Known limits

- The Admin panel's per-user permissions cover the customs and admin features only.
- Demo accounts are for training only; do not use them with real data.
