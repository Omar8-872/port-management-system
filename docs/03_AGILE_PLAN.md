# 3. Agile development (Scrum)

> **Read this first.** The structure, goals, tasks and deliverables below follow the real modules and user
> stories of this project. Anything in `[square brackets]` (team members, dates, actual points, meeting
> notes) must be filled in with what your team really did. Do not submit invented evidence: keep the
> screenshots of your own board, commits and meetings and attach them in section 3.7.

## 3.1 Method

- **Framework:** Scrum with four one-week sprints `[adjust to your real length]`.
- **Backlog:** `02_USER_STORIES.md` (23 stories, 105 points).
- **Board:** `[Trello / Jira / GitHub Projects]` with columns *Backlog - Sprint backlog - In progress - Review - Done*.
- **Ceremonies:** sprint planning, short daily stand-up `[time]`, sprint review (demo), sprint retrospective.
- **Definition of Ready:** story has acceptance criteria and an estimate.
- **Definition of Done:** code merged by pull request after review; unit tests for the business rules written and passing; no failing test in `python3 -m unittest discover`; UML / documentation updated when the design changed; demo shown in the sprint review.

## 3.2 Team and roles

| Member | Role | Assigned responsibility |
|---|---|---|
| Youssef Walid | Team leader | Login and permissions, Use Case diagram, requirements, sprint plan |
| Islam Hamdy | Ships & containers | Add ship and container screens, Class diagram |
| Mohannad | Storage | Container location screen and inventory, Activity diagram |
| Omar | Customs | Inspection, fees and invoice screens, Sequence diagram |
| Hossam | Database | Tables, search screen and reports, ERD |
| Ibrahim | Delivery and testing | Delivery note and truck exit screens, all test cases |

> Add a column "Actual contribution" and write what each member really did.

## 3.3 Sprint plan

| Sprint | Dates | Sprint goal | Stories | Points |
|---|---|---|---|---|
| 1 | `[start - end]` | A signed-in user can register ships and containers with valid data and life cycle. | US-01..07 | 22 |
| 2 | `[start - end]` | Containers can be stored safely in warehouses, and tables are searchable. | US-08..11 | 18 |
| 3 | `[start - end]` | Customs can inspect, bill and update the port container automatically. | US-12..16 | 29 |
| 4 | `[start - end]` | Delivery, reports, administration, Arabic / dark theme, final polish. | US-17..23 | 36 |

### Sprint 1 - foundation
- **Tasks:** domain models and validation (`core/models.py`); in-memory repositories; ship and container services; transition rules; login and session; tests for the rules.
- **Milestone M1:** ships and containers can be created, assigned and moved through the status life cycle.
- **Deliverables:** `core/`, `modules/ships_containers/`, `modules/auth/`, class diagram for ships and containers, `tests/test_core.py`, `tests/test_ships_containers.py`, `tests/test_auth.py`.

### Sprint 2 - storage
- **Tasks:** storage models and service; capacity, weight, reefer and hazardous rules; activity history; sortable / filterable tables; SQLite store for ships, containers and storage.
- **Milestone M2:** containers can be allocated, moved and released; data survives a restart.
- **Deliverables:** `modules/storage_management/`, `core/sqlite_store.py`, activity diagram for storage, `tests/test_storage_management.py`, `tests/test_sqlite_store.py`.

### Sprint 3 - customs and billing
- **Tasks:** customs rules (`logic.py`); customs database with salted password hashes; inspection and decision; fee calculation and invoice; PDF export; link to the port container; fee settings.
- **Milestone M3:** a container travels from "docked" to "cleared" with an invoice, and the port status follows.
- **Deliverables:** `modules/customs/`, sequence diagram for customs, `docs/CUSTOMS.md`, `tests/test_customs_*.py`, `tests/test_port_link.py`.

### Sprint 4 - delivery, reports, administration, polish
- **Tasks:** delivery workflow and persistence; dashboard; monthly report and CSV export; Admin panel (users, permissions, backup / restore, audit log); English / Arabic and themes; security fixes (no built-in accounts, stronger hashing); documentation, test report, final presentation.
- **Milestone M4 (release):** full flow ship -> storage -> customs -> delivery works in the demo.
- **Deliverables:** whole application, `docs/`, test results, final presentation.

## 3.4 Backlog status

All 23 stories are implemented in the delivered code. Open ideas for a later release are listed in
`06_PROJECT_DOCUMENTATION.md` (section "Future work").

## 3.5 Burndown record (fill in at each sprint end)

| Sprint | Planned points | Completed points | Carried over | Notes |
|---|---|---|---|---|
| 1 | 22 | `[ ]` | `[ ]` | `[ ]` |
| 2 | 18 | `[ ]` | `[ ]` | `[ ]` |
| 3 | 29 | `[ ]` | `[ ]` | `[ ]` |
| 4 | 36 | `[ ]` | `[ ]` | `[ ]` |

## 3.6 Retrospective template (one per sprint)

| What went well | What did not go well | Action for next sprint (owner) |
|---|---|---|
| `[ ]` | `[ ]` | `[ ]` |

## 3.7 Evidence to attach (checklist)

- [ ] Board screenshot at the start and end of each sprint
- [ ] Burndown chart or the table above, completed
- [ ] Git history: commit graph, branches, pull requests, contributors (see `CONTRIBUTING.md`)
- [ ] Meeting notes or photos for planning, reviews and retrospectives
- [ ] Sprint review demo screenshots
