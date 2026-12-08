# 2. User stories

Format: *As a (role), I want (goal), so that (benefit).* Priority uses MoSCoW. Points are planning estimates
(modified Fibonacci); replace them with the team's own estimates from planning poker.
"Status" shows whether the feature exists in the delivered application.

| ID | Story | Acceptance criteria | Req. | Priority | Pts | Sprint | Status |
|---|---|---|---|---|---|---|---|
| US-01 | As a **user**, I want to sign in with my username and password, so that only authorised staff use the system. | Given valid credentials, the main window opens. Given wrong credentials, an error shows and nothing opens. | FR-01, FR-02 | Must | 3 | 1 | Done |
| US-02 | As a **user**, I want to change my password, so that I can keep my account safe. | Old password is required; a weak or empty new password is refused. | FR-03 | Must | 2 | 1 | Done |
| US-03 | As a **manager**, I want to register a ship, so that its containers can be tracked. | ID, name, captain and capacity are required; a duplicate ID is refused. | FR-05 | Must | 3 | 1 | Done |
| US-04 | As a **manager**, I want to edit, decommission or delete a ship, so that the fleet list stays correct. | A ship holding containers cannot be deleted; a decommissioned ship accepts no containers. | FR-06 | Must | 3 | 1 | Done |
| US-05 | As a **manager**, I want to add a container with its type and weight, so that cargo is recorded correctly. | ID must be 4 letters + 7 digits; weight over the type's limit is refused. | FR-07 | Must | 3 | 1 | Done |
| US-06 | As a **manager**, I want to assign, unassign and transfer containers between ships, so that loading changes are recorded. | A full or inactive ship is refused; status stays consistent. | FR-08 | Must | 5 | 1 | Done |
| US-07 | As a **manager**, I want container status to follow a fixed life cycle, so that nobody skips a step. | Example: At sea -> Cleared is refused; Delivered is final. | FR-09 | Must | 3 | 1 | Done |
| US-08 | As a **user**, I want to sort, filter and search tables, so that I find records quickly. | Clicking a heading sorts; the filter box narrows the rows. | FR-10, FR-29 | Should | 3 | 2 | Done |
| US-09 | As a **manager**, I want to define storage locations, so that cargo has a place to go. | Zone, slots, weight limit and refrigerated flag are saved. | FR-11 | Must | 2 | 2 | Done |
| US-10 | As a **manager**, I want to allocate containers to a warehouse with safety rules, so that capacity and hazards are respected. | Over capacity, over weight, reefer in a non-refrigerated place, or hazardous mixed with other cargo is refused. | FR-12 | Must | 8 | 2 | Done |
| US-11 | As a **manager**, I want to move and release containers and see the history, so that I know where cargo has been. | Every action appears in the activity list with time and actor. | FR-13, FR-14, FR-15 | Should | 5 | 2 | Done |
| US-12 | As a **customs officer**, I want to inspect a container and record the decision, so that only compliant cargo leaves. | Prohibited goods -> Rejected; failed check or weight over 2 % -> Hold; otherwise Cleared. | FR-16 | Must | 8 | 3 | Done |
| US-13 | As a **customs officer**, I want fees calculated automatically, so that invoices are accurate. | Duty + inspection + storage + 14 % VAT match the fee tables. | FR-17 | Must | 5 | 3 | Done |
| US-14 | As a **customs officer**, I want to issue an invoice only for cleared containers and save it as PDF, so that billing is correct and printable. | Invoice for a non-cleared container is refused; PDF file is created. | FR-18, FR-19 | Must | 5 | 3 | Done |
| US-15 | As a **manager**, I want customs decisions to update the port container automatically, so that both systems agree. | Cleared -> port status Cleared; Hold / Rejected -> In customs; warehouse slot released; cleared never moves backwards. | FR-20 | Must | 8 | 3 | Done |
| US-16 | As a **manager**, I want to adjust fees, VAT and limits, so that the system follows current tariffs. | New values apply to the next calculation. | FR-21 | Should | 3 | 3 | Done |
| US-17 | As a **manager**, I want to create a delivery note and complete the truck exit, so that cargo leaves the port with a record. | Only cleared containers; container becomes Delivered; note is stored. | FR-22, FR-23, FR-24, FR-25 | Must | 5 | 4 | Done |
| US-18 | As a **user**, I want a dashboard with key figures and alerts, so that I see the port state at a glance. | Counts, charts and overdue-storage alerts show current data. | FR-26 | Should | 5 | 4 | Done |
| US-19 | As a **user**, I want a monthly report and CSV export, so that I can share results. | Report for the chosen year; CSV opens in a spreadsheet. | FR-27, FR-28 | Should | 5 | 4 | Done |
| US-20 | As a **manager**, I want to manage users and permissions, so that each person has only the access they need. | Add / disable / delete users; last manager protected; permission change applies at once. | FR-30, FR-31 | Must | 8 | 4 | Done |
| US-21 | As a **manager**, I want backup and restore, so that data can be recovered. | Quick backup keeps the newest 10; an invalid file changes nothing. | FR-32 | Must | 5 | 4 | Done |
| US-22 | As a **manager**, I want an audit log, so that I can see who did what. | Search and CSV export work. | FR-33 | Should | 3 | 4 | Done |
| US-23 | As a **user**, I want Arabic (right-to-left) and a dark theme, so that I can work comfortably. | Language and theme are remembered after restart. | FR-34, FR-35 | Should | 5 | 4 | Done |

Total estimate: 105 points across 4 sprints (sprint 1: 22, sprint 2: 18, sprint 3: 29, sprint 4: 36).
