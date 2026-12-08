# PortCargo - Module 4: Customs
Software Engineering project · Member 4 (Customs): inspection, fees and invoice screens + Sequence Diagram.

## 1. Purpose and scope
The Customs module lets a customs officer inspect each container arriving at the port, decides whether it is **cleared**, **on hold** or **rejected**, calculates duty and fees, and issues an invoice for cleared containers. A manager can add/edit containers and change the fee table. Every action is written to an audit log.

## 2. Functional requirements
| ID | Requirement |
|---|---|
| FR-1 | Users sign in with a username and password; roles are *officer* and *manager*. |
| FR-2 | The system lists containers with search (ID, vessel, category) and status filter. |
| FR-3 | A manager can add and edit containers that are not inspected yet. |
| FR-4 | An officer records an inspection: documents match, seal intact, hazard labels (hazard containers), prohibited goods. |
| FR-5 | The system compares declared and actual weight automatically (tolerance 2%). |
| FR-6 | The result is *rejected* (prohibited goods), *hold* (any other failed check) or *cleared*. Rejected and cleared are final; hold can be re-inspected. |
| FR-7 | The system calculates customs duty, inspection fee, storage fee and VAT. |
| FR-8 | An invoice can be issued once, only for a cleared container, with a unique number. |
| FR-9 | The invoice can be opened as a printable page (Print > Save as PDF). |
| FR-10 | Containers and invoices can be exported to CSV (opens in Excel). |
| FR-11 | The dashboard shows counts by status, revenue, charts and storage alerts. |
| FR-12 | Every login, inspection, invoice, export and denied action is saved in the audit log. |
| FR-13 | A manager can edit duty rates, inspection fees, free days, daily storage fee, VAT, tolerance and alert limit. |

**Non-functional:** data stored in SQLite (no server needed); passwords hashed with PBKDF2-SHA256 and a random salt; business rules separated from UI so they can be unit-tested; Python standard library only.

## 3. Business rules and fee table (defaults, editable in Settings)
| Item | Rule |
|---|---|
| Duty | electronics 10%, food 5%, clothes 20%, chemicals 15%, machinery 8% of goods value |
| Inspection fee | normal 200, reefer 350, hazard 600 EGP |
| Storage | first 5 days free, then 50 EGP per day |
| VAT | 14% on inspection + storage (not on duty) |
| Total | duty + inspection + storage + VAT, rounded to 2 decimals |
| Storage alert | container in port more than 14 days |

## 4. Roles and permissions
| Action | Officer | Manager |
|---|---|---|
| View, search, export | yes | yes |
| Inspect, issue invoice | yes | yes |
| Add / edit container | no | yes |
| Change settings | no | yes |

## 5. Screens
1. **Login** · 2. **Dashboard** (KPIs, two charts, storage alerts) · 3. **Containers** (table, search, filter, add/edit dialog, CSV export) · 4. **Inspection** (checklist, status, fee table, issue invoice, printable invoice) · 5. **Audit log** · 6. **Settings** (manager only).

**Languages:** the whole interface can be switched between English and Arabic (right-to-left layout: tabs, tables, forms and charts are mirrored). The button is on the login screen and in the header; the choice is remembered in `modules/customs/language.txt`. Arabic also applies to error messages, the printable invoice (RTL page) and CSV column titles. All texts live in `modules/customs/i18n.py`; `tests/test_customs_i18n.py` fails if a new error message is added without an Arabic translation.

## 6. Architecture
```
modules/customs/app.py      Tkinter screens (presentation)
modules/customs/service.py  CustomsService: permissions, workflow, audit  <- used in the Sequence Diagram
modules/customs/logic.py    pure rules: evaluate(), calc_fees(), weight_ok()
modules/customs/database.py  SQLite: users, containers, inspections, invoices, audit_log, settings
modules/customs/reports.py   CSV + HTML invoice
```

## 7. Sequence Diagram
Use Case: *Inspect container and issue invoice*. Paste into https://mermaid.live or https://www.plantuml.com to export an image.

```mermaid
sequenceDiagram
autonumber
actor O as Customs Officer
participant UI as InspectionScreen
participant CS as CustomsService
participant L as CustomsLogic
participant DB as Database
O->>UI: select container
UI->>CS: get(containerId)
CS->>DB: get_container(id)
DB-->>UI: container + status
O->>UI: fill checklist, press "Record inspection"
UI->>CS: inspect(user, id, checks)
CS->>CS: check permission "inspect"
CS->>L: evaluate(container, checks)
L-->>CS: status + reasons
CS->>DB: save_inspection() / set_status()
CS->>DB: log("INSPECT")
CS-->>UI: status + reasons
alt cleared
  O->>UI: press "Issue invoice"
  UI->>CS: issue_invoice(user, id)
  CS->>L: calc_fees(container)
  L-->>CS: duty, inspection, storage, VAT, total
  CS->>DB: add_invoice() / log("INVOICE")
  CS-->>UI: invoice number
  UI-->>O: show invoice
else hold or rejected
  CS-->>UI: reasons (no invoice)
  UI-->>O: show reasons
end
```

```plantuml
@startuml
actor "Customs Officer" as O
participant InspectionScreen as UI
participant CustomsService as CS
participant CustomsLogic as L
database Database as DB
O -> UI : select container
UI -> CS : get(containerId)
CS -> DB : get_container(id)
O -> UI : record inspection
UI -> CS : inspect(user, id, checks)
CS -> L : evaluate(container, checks)
CS -> DB : save_inspection(), set_status(), log()
alt cleared
  O -> UI : issue invoice
  UI -> CS : issue_invoice(user, id)
  CS -> L : calc_fees(container)
  CS -> DB : add_invoice(), log()
  CS --> UI : invoice number
else hold / rejected
  CS --> UI : reasons
end
@enduml
```

## 8. Database tables (for the Database member / ERD)
| Table | Columns |
|---|---|
| users | id PK, username UNIQUE, password_hash, salt, role (officer/manager), active |
| user_permissions | username + perm PK, allowed (per-user grant / revoke on top of the role) |
| containers | id PK, ship, type, cat, value, declared, actual, days, status (pending/cleared/hold/rejected), port_container_id (optional, UNIQUE, links to `containers.container_id` in port.db) |
| inspections | id PK, container_id FK, officer, docs, seal, label, prohibited, status, reasons, created_at |
| invoices | id PK, number UNIQUE, container_id FK UNIQUE, duty, insp, store, vat, total, issued_by, created_at |
| audit_log | id PK, ts, username, action, details |
| settings | key PK, value (JSON fee table) |

Relations: containers 1 - N inspections; containers 1 - 0..1 invoices; customs container 0..1 - 0..1 port container
(by `port_container_id`; the two live in different database files, so it is a logical link kept in step by
`modules/customs/port_link.py`: cleared -> CLEARED, hold/rejected -> IN_CUSTOMS, warehouse slot released first).
Older databases get the new column automatically on start-up; existing rows are kept.

## 9. Test cases
Run: `python -m unittest discover -s tests -t . -v` (58 cases + stress test + 8 language tests).

| ID | Type | Test | Expected |
|---|---|---|---|
| TC-01 | Unit | All checks pass = cleared | cleared |
| TC-02 | Unit | Prohibited goods = rejected | rejected |
| TC-03 | Unit | Prohibited overrides other failures | rejected |
| TC-04 | Unit | Document mismatch = hold | hold |
| TC-05 | Unit | Broken seal = hold | hold |
| TC-06 | Unit | Exactly 2% weight diff accepted | True |
| TC-07 | Unit | Over 2% weight diff rejected | False |
| TC-08 | Unit | 2% under accepted | True |
| TC-09 | Unit | Declared zero invalid | False |
| TC-10 | Unit | Weight diff causes hold | hold |
| TC-11 | Unit | Hazard without label = hold | hold |
| TC-12 | Unit | Standard needs no label | cleared |
| TC-13 | Unit | Two hold reasons | 2 |
| TC-14 | Unit | Electronics duty 10% | 100 |
| TC-15 | Unit | Clothes duty 20% | 200 |
| TC-16 | Unit | Food duty 5% | 50 |
| TC-17 | Unit | Standard inspection 200 | 200 |
| TC-18 | Unit | Reefer inspection 350 | 350 |
| TC-19 | Unit | Hazard inspection 600 | 600 |
| TC-20 | Unit | 5 free storage days | 0 |
| TC-21 | Unit | Day 6 starts storage fee | 50 |
| TC-22 | Unit | 12 days = 350 | 350 |
| TC-23 | Unit | Vat on inspection + storage only | 35 |
| TC-24 | Unit | Total = 100+200+50+35 | 385 |
| TC-25 | Unit | Zero value works | 0 |
| TC-26 | Unit | Negative value raises | True |
| TC-27 | Unit | Negative days raises | True |
| TC-28 | Unit | Unknown category raises | True |
| TC-29 | Unit | Unknown type raises | True |
| TC-30 | Unit | No invoice for hold | True |
| TC-31 | Unit | No invoice for rejected | True |
| TC-32 | Unit | Invoice for cleared | 328.0 |
| TC-33 | Unit | Invoice numbers unique | True |
| TC-34 | Unit | Rounding to 2 decimals | 33.33 |
| TC-35 | Integration | Audit records actions | as asserted in tests/test_customs_service.py |
| TC-36 | Integration | Clean inspection clears | as asserted in tests/test_customs_service.py |
| TC-37 | Integration | Csv exports | as asserted in tests/test_customs_service.py |
| TC-38 | Integration | Dashboard numbers | as asserted in tests/test_customs_service.py |
| TC-39 | Integration | Duplicate container rejected | as asserted in tests/test_customs_service.py |
| TC-40 | Integration | Edit only before inspection | as asserted in tests/test_customs_service.py |
| TC-41 | Integration | Hold can be reinspected | as asserted in tests/test_customs_service.py |
| TC-42 | Integration | Invalid container data | as asserted in tests/test_customs_service.py |
| TC-43 | Integration | Invalid settings rejected | as asserted in tests/test_customs_service.py |
| TC-44 | Integration | Invoice html contains number | as asserted in tests/test_customs_service.py |
| TC-45 | Integration | Invoice issued once with number | as asserted in tests/test_customs_service.py |
| TC-46 | Integration | Invoice numbers are unique | as asserted in tests/test_customs_service.py |
| TC-47 | Integration | Invoice requires cleared | as asserted in tests/test_customs_service.py |
| TC-48 | Integration | Last inspection is saved | as asserted in tests/test_customs_service.py |
| TC-49 | Integration | Login wrong password | as asserted in tests/test_customs_service.py |
| TC-50 | Integration | Manager adds container | as asserted in tests/test_customs_service.py |
| TC-51 | Integration | Officer cannot add container | as asserted in tests/test_customs_service.py |
| TC-52 | Integration | Officer cannot change settings | as asserted in tests/test_customs_service.py |
| TC-53 | Integration | Password not stored in plain text | as asserted in tests/test_customs_service.py |
| TC-54 | Integration | Prohibited rejects and is final | as asserted in tests/test_customs_service.py |
| TC-55 | Integration | Roles | as asserted in tests/test_customs_service.py |
| TC-56 | Integration | Search and filter | as asserted in tests/test_customs_service.py |
| TC-57 | Integration | Settings change fees and persist | as asserted in tests/test_customs_service.py |
| TC-58 | Integration | Storage alert | as asserted in tests/test_customs_service.py |
| TC-59 | Stress | 1000 random shipments keep totals, status and invoice rules consistent | no violations |
| TC-60 | Language | English text is unchanged by the translation layer | as asserted in tests/test_customs_i18n.py |
| TC-61 | Language | Every error message has an Arabic translation | as asserted in tests/test_customs_i18n.py |
| TC-62 | Language | Messages with values keep the value (container id, role) | as asserted in tests/test_customs_i18n.py |
| TC-63 | Language | Types, categories, statuses, roles, inspection reasons translated | as asserted in tests/test_customs_i18n.py |
| TC-64 | Language | Invoice page is RTL and Arabic in Arabic mode only | as asserted in tests/test_customs_i18n.py |
| TC-65 | Language | CSV header is Arabic, data values unchanged | as asserted in tests/test_customs_i18n.py |
| TC-66 | Language | Chosen language is saved and restored | as asserted in tests/test_customs_i18n.py |
| TC-67 | Language | Audit-log details are translated | as asserted in tests/test_customs_i18n.py |

## 10. Git workflow for this part
```
git checkout -b feature/customs
git add modules/customs tests run_customs.py diagrams/customs_sequence.* docs/CUSTOMS.md
git commit -m "Customs: inspection rules and fee calculation"
git commit -m "Customs: SQLite, audit log, roles"
git commit -m "Customs: GUI, reports and tests"
git push origin feature/customs        # then open a pull request
```
Make several small commits (one per feature) so your contribution is visible in the history.

## 11. Presentation outline (about 5 minutes)
1. What the customs module does (30 s) · 2. Live demo: inspect a container -> hold -> fix -> cleared -> invoice (2 min) · 3. Business rules and fees (45 s) · 4. Sequence Diagram walk-through (60 s) · 5. Tests: run `python -m unittest discover -s tests -t .` live (45 s) · 6. What you learned / limitations.
