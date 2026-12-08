# 1. Requirements

Scope: a desktop application that manages ships, containers, warehouse storage, customs inspection and
billing, reports, and truck exit for a port. IDs (FR-xx / NFR-xx) are used by the user stories, the test
cases and the traceability table.

## 1.1 Functional requirements

| ID | Area | Requirement | Priority |
|---|---|---|---|
| FR-01 | Authentication | A user signs in with username and password; wrong credentials are rejected. | Must |
| FR-02 | Authentication | Two access levels: **Manager** (admin, can change data) and **Officer** (read-only in port modules). | Must |
| FR-03 | Authentication | A signed-in user can change their own password (old password required). | Must |
| FR-04 | Authentication | A user can sign out and return to the login screen. | Should |
| FR-05 | Ships | Register a ship with ID, name, captain and container capacity. | Must |
| FR-06 | Ships | Edit a ship, decommission it, or delete it (a ship that still holds containers cannot be deleted). | Must |
| FR-07 | Containers | Add a container with a valid ID (4 capital letters + 7 digits, e.g. `CMAU0001234`), a type and a weight that respects the limit of its type. | Must |
| FR-08 | Containers | Assign, unassign and transfer containers between ships; only active ships with free space accept containers. | Must |
| FR-09 | Containers | Container status follows a fixed life cycle (At sea, Docked, In warehouse, In customs, Cleared, Delivered); invalid jumps are refused. | Must |
| FR-10 | Containers | Sort tables by column, filter and search records. | Should |
| FR-11 | Storage | Define storage locations with zone, slot limit, weight limit and a refrigerated flag. | Must |
| FR-12 | Storage | Allocate a container to a location only if slots and weight allow; refrigerated containers need a refrigerated location; hazardous containers are kept apart from other cargo. | Must |
| FR-13 | Storage | Move a container between locations and release it from storage. | Must |
| FR-14 | Storage | Keep a history of every allocate / move / release with time and actor. | Should |
| FR-15 | Storage | Show capacity, weight and inventory per location. | Should |
| FR-16 | Customs | Inspect a container (documents, seal, labels, prohibited goods, weight tolerance 2 %) and record the result **Cleared**, **Hold** or **Rejected**. | Must |
| FR-17 | Customs | Calculate fees: duty by goods category, inspection fee by container type, storage fee after the free days, and VAT (14 %) on inspection + storage. | Must |
| FR-18 | Customs | Issue an invoice only for a cleared container. | Must |
| FR-19 | Customs | Save an issued invoice as a PDF (Arabic text supported when the optional packages are installed). | Could |
| FR-20 | Customs | Link a customs container to a port container; the customs decision then moves the port container (Cleared, or In customs) and frees its warehouse slot. A container still at sea cannot be inspected. | Must |
| FR-21 | Customs | A manager can change fee tables, VAT, free days and storage limit. | Should |
| FR-22 | Delivery | Create a delivery note only for a container cleared by customs. | Must |
| FR-23 | Delivery | Complete a delivery with truck and destination; the container becomes Delivered. | Must |
| FR-24 | Delivery | Reject a delivery note with a reason; a rejected note cannot be completed. | Should |
| FR-25 | Delivery | Delivery notes are stored in the database and survive a restart. | Must |
| FR-26 | Reports | Dashboard with key figures, charts and alerts (e.g. containers over the storage limit). | Should |
| FR-27 | Reports | Monthly report (invoices, revenue, inspections, storage moves) for a chosen year. | Should |
| FR-28 | Reports | Export the table on screen and summary reports to CSV. | Should |
| FR-29 | Reports | Search containers by text and status. | Should |
| FR-30 | Administration | Manage users: add, change role, enable / disable, reset password, delete. The last active manager cannot be deleted, demoted or disabled. | Must |
| FR-31 | Administration | Grant or revoke individual permissions per user; changes apply to the next action. | Should |
| FR-32 | Administration | Back up and restore the data; an invalid backup file changes nothing. | Must |
| FR-33 | Administration | Keep an audit log of important actions; search and export it. | Should |
| FR-34 | Interface | English and Arabic (right-to-left); the choice is remembered. | Should |
| FR-35 | Interface | Light and dark themes and keyboard shortcuts. | Could |

## 1.2 Non-functional requirements

| ID | Category | Requirement | How it is verified |
|---|---|---|---|
| NFR-01 | Security | Passwords are stored only as salted PBKDF2-SHA256 hashes (310,000 rounds); no plain text and no built-in accounts in the code. | Automated test + code inspection |
| NFR-02 | Security | Permissions are checked in the service layer, not only by hiding buttons. | Automated tests (`test_admin_permissions`, `test_customs_service`) |
| NFR-03 | Persistence | Data is kept in SQLite (WAL mode) and survives a restart. | Automated tests (`test_sqlite_store`, delivery persistence test) |
| NFR-04 | Reliability | Multi-step changes use transactions; a failed backup restore leaves the data unchanged. | Automated tests (`test_admin_tools`) |
| NFR-05 | Maintainability | Modular design: one package per feature; services depend on a repository interface, so in-memory and SQLite storage are interchangeable. | Design review (see UML) |
| NFR-06 | Testability | Business rules are separated from the UI and covered by automated tests. | 196 automated tests |
| NFR-07 | Usability | Bilingual interface, themes, shortcuts, clear error messages. | Manual test cases MT-20..MT-23 |
| NFR-08 | Performance | Table screens refresh in under one second with the demo data set (target). | Manual measurement (MT-24) |
| NFR-09 | Portability | Runs with Python 3, Tkinter and Pillow on Windows, Linux and macOS (target). | Manual run on each system |
| NFR-10 | Auditability | Sign-ins, denials and data changes in customs are written to the audit log. | Automated tests (`test_customs_service`) |

## 1.3 Constraints and assumptions

- Desktop application (Tkinter); no network server. Data stays on the local machine.
- Two SQLite files: `data/port.db` (ships, containers, storage, delivery) and `data/customs.db` (customs, users, audit).
- Demo accounts (`manager`, `officer`) are for training only.
