# Port & Container Management System - Project documentation

Course: CS303 Software Engineering - final project.
Team: `[names]`  Supervisor: `[name]`  Date: `[date]`

## 1. Problem and goal
Port operations are often tracked on paper and in separate spreadsheets, so nobody sees the same container
status, storage place, customs decision, invoice and delivery. The system puts the whole flow in one
application: **ship -> container -> storage -> customs and billing -> delivery**, with reports and
access control.

## 2. Scope
In scope: ships, containers, warehouse storage, customs inspection and billing, delivery / truck exit,
dashboard and reports, users and permissions, backup and audit.
Out of scope: network / multi-computer use, real customs authority integration, live ship tracking.

## 3. Documents of this project
| Document | File |
|---|---|
| Requirements (functional and non-functional) | `01_REQUIREMENTS.md` |
| User stories with acceptance criteria | `02_USER_STORIES.md` |
| Agile process: sprints, milestones, deliverables, evidence | `03_AGILE_PLAN.md` |
| Test cases and results | `04_TEST_CASES.md`, `test_results_automated.md` |
| UML diagrams (use case, class, activity, sequence, state) | `05_UML_DIAGRAMS.md` |
| Final presentation outline and demo script | `07_FINAL_PRESENTATION.md` |
| Customs module details | `CUSTOMS.md` |
| Version control workflow | `../CONTRIBUTING.md` |

## 4. Technology
| Part | Choice |
|---|---|
| Language | Python 3 |
| User interface | Tkinter (own theme, icons, Arabic right-to-left support) |
| Database | SQLite (WAL mode) - `data/port.db` and `data/customs.db` |
| Libraries | Pillow (images), ReportLab (invoice PDF), arabic-reshaper + python-bidi (Arabic in PDF, optional) |
| Testing | `unittest` - 196 automated tests |
| Version control | Git |

## 5. Architecture
```
ui/        theme, shell, widgets, icons, Arabic strings   (presentation)
modules/   one package per feature: views + service (+ repository)
core/      models, exceptions, repository interfaces, SQLite store
```
- **Layers:** views (Tkinter) call services; services hold the business rules and know nothing about the UI; repositories store the data.
- **Repository pattern:** `ShipService` and `ContainerService` depend on a repository interface. `InMemory*` repositories are used in tests, `Sqlite*` repositories in the application - the services are identical.
- **Modules:** `ships_containers`, `storage_management`, `customs`, `delivery_testing`, `database_reports`, `dashboard`, `auth` (login + Admin panel).
- **Integration:** `main.py` builds all services once; `customs/port_link.py` is the only place that knows both the customs and the port data and keeps their statuses in step.
- **Session:** one `Session` object keeps the signed-in user and the permission set; services check permissions themselves.

## 6. Data
`data/port.db`: `ships`, `containers`, `storage_locations`, `storage_allocations`, `storage_activities`, `delivery_notes`, `meta`.
`data/customs.db`: `users`, `containers`, `inspections`, `invoices`, `audit_log`, `settings`, `user_permissions`.

## 7. Main business rules
- Container ID: 4 capital letters + 7 digits. Weight limits by type: 20 ft 30,000 kg; 40 ft 60,000 kg; reefer 40,000 kg; hazardous 30,000 kg; open top 25,000 kg.
- Status life cycle: At sea -> Docked -> (In warehouse / In customs) -> Cleared -> Delivered.
- Storage: slot limit, weight limit, reefer needs a refrigerated place, hazardous cargo is isolated.
- Customs: prohibited goods -> Rejected; missing documents, broken seal, hazard labels missing or weight difference over 2 % -> Hold; otherwise Cleared.
- Fees: duty (electronics 10 %, food 5 %, clothes 20 %, chemicals 15 %, machinery 8 %) + inspection fee (normal 200, reefer 350, hazard 600) + storage after 5 free days at 50 per day + 14 % VAT on inspection and storage. Values can be changed by a manager.

## 8. Roles and permissions
| Capability | Officer | Manager |
|---|---|---|
| View all pages, search, filter | Yes | Yes |
| Inspect containers, issue invoices, export | Yes | Yes |
| Add / edit / delete ships and containers, storage, delivery | No | Yes |
| Change fees, link containers, manage users and permissions, backup, restore, audit | No | Yes |
Permissions can be granted or removed per user in the Admin panel (customs and admin features).

## 9. Software engineering practices
- **Agile / Scrum:** sprints, backlog, definition of done - `03_AGILE_PLAN.md`.
- **Version control:** Git branches per user story and pull-request review - `../CONTRIBUTING.md`.
- **Collaborative development:** each member owns a module; integration in `main.py`.
- **Modular design:** layered packages with clear interfaces (section 5).
- **Testing:** unit and integration tests, manual test cases, traceability - `04_TEST_CASES.md`.
- **Security:** salted PBKDF2-SHA256 (310,000 rounds), permission checks in services, audit log, no built-in accounts.

## 10. How to run
```bash
pip install -r requirements.txt
python3 main.py                       # sign in: manager / manager123  or  officer / officer123
python3 -m unittest discover -v       # run the tests
python3 tools/make_test_report.py     # rebuild docs/test_results_automated.md
python3 tools/make_diagrams.py        # rebuild the UML pictures
```

## 11. Known limits and future work
- The two SQLite files are linked by `port_link`, not by one shared schema; merging them into one database would remove the risk of drift.
- Single-computer desktop application; a multi-user server version would need a network database and sessions.
- Per-user permissions cover customs and admin features only; ships, storage and delivery follow the Manager / Officer role.
- Possible additions: e-mail or SMS notices to truck drivers, barcode scanning for container IDs, charts of throughput per month in the dashboard.
