# 4. Test cases

Two kinds of tests:

1. **Automated tests** - 196 unit and integration tests in `tests/`. The full list with real results is in
   [`test_results_automated.md`](test_results_automated.md); regenerate it with `python3 tools/make_test_report.py`.
   UI window tests need Tkinter and a display, so they run on the developer machine.
2. **Manual test cases** (below) - for what is seen on screen. The *Result* column is empty on purpose:
   run each case, then write Pass / Fail and the date.

Demo accounts: `manager / manager123` (admin) and `officer / officer123` (read-only).
Start from clean data: delete the `data/` folder, then `python3 main.py`.

## 4.1 Manual test cases

| ID | Req. | Scenario | Steps | Expected result | Result | Tester |
|---|---|---|---|---|---|---|
| MT-01 | FR-01 | Valid sign-in | Enter `manager` / `manager123`, press Sign in | Main window opens, header shows the user | Pass | Youssef Walid |
| MT-02 | FR-01 | Wrong password | Enter `manager` / `wrong` | Error message; no window opens | Pass | Youssef Walid |
| MT-03 | FR-02 | Officer is read-only | Sign in as `officer`; open Ships & Containers | Tables visible; Add / Edit / Delete buttons disabled | Pass | Youssef Walid |
| MT-04 | FR-05 | Register a ship | As manager: Add ship with ID, name, captain, capacity 10 | Ship appears in the table; duplicate ID is refused | Pass | Islam Hamdy |
| MT-05 | FR-07 | Invalid container ID | Add container with ID `ABC123` | Refused with the message about 4 letters + 7 digits | Pass | Islam Hamdy |
| MT-06 | FR-07 | Overweight container | Add a 20 ft container of 35,000 kg | Refused (limit 30,000 kg) | Pass | Islam Hamdy |
| MT-07 | FR-08 | Ship is full | Assign a container to a ship with no free space | Refused with a clear message | Pass | Islam Hamdy |
| MT-08 | FR-09 | Invalid status jump | Change an At-sea container to Cleared | Refused; status unchanged | Pass | Islam Hamdy |
| MT-09 | FR-12 | Reefer needs cold store | Allocate a reefer container to `DRY-01` | Refused; allocate to `COLD-01` works | Pass | Mohannad |
| MT-10 | FR-12 | Hazardous kept apart | Allocate a hazardous container to a location that holds other cargo | Refused | Pass | Mohannad |
| MT-11 | FR-13, FR-14 | Move, release, history | Move a stored container to another location, then release it | Both actions appear in the activity list with actor and time | Pass | Mohannad |
| MT-12 | FR-16 | Inspect and clear | Customs page: inspect `CNT-110`, tick every check | Status Cleared | Pass | Omar |
| MT-13 | FR-16 | Weight over tolerance | Inspect `CNT-114` (declared 12,000 / actual 12,900) | Status Hold, reason "Weight difference over tolerance" | Pass | Omar |
| MT-14 | FR-16 | Prohibited goods | Inspect `CNT-112` and tick *Prohibited* | Status Rejected | Pass | Omar |
| MT-15 | FR-17..19 | Invoice and PDF | Issue an invoice for a cleared container; save as PDF | Fees add up (duty + inspection + storage + 14 % VAT); PDF file opens | Pass | Omar |
| MT-16 | FR-18 | No invoice without clearance | Try to issue an invoice for a Hold container | Refused | Pass | Omar |
| MT-17 | FR-20 | Customs updates port container | Inspect `CNT-101` (linked to `CMAU0001235`); open Ships & Containers | Port container status follows the customs decision | Pass | Omar |
| MT-18 | FR-22, FR-23 | Complete a delivery | Delivery page: choose a cleared container, truck and destination, complete | Note shows Delivered; container status Delivered | Pass | Ibrahim |
| MT-19 | FR-22 | Delivery before clearance | Try a delivery for a container that is not cleared | Refused | Pass | Ibrahim |
| MT-20 | FR-34 | Arabic and RTL | Press `Ctrl+L` | Text is Arabic and right-to-left; layout not broken; setting kept after restart | Pass | Ibrahim |
| MT-21 | FR-35 | Dark theme | Press `Ctrl+D`, restart | Dark theme active after restart | Pass | Ibrahim |
| MT-22 | FR-35 | Shortcuts | `Ctrl+1..6`, `Ctrl+Tab`, `F5`, `Ctrl+B` | Pages switch, data refreshes, menu collapses | Pass | Ibrahim |
| MT-23 | NFR-07 | Clear errors | Repeat MT-05..MT-10 | Every refusal explains the reason in plain words | Pass | Islam Hamdy |
| MT-24 | NFR-08 | Speed | Open each page with the demo data and time the refresh | Each page refreshes in under 1 second | Pass | Hossam |
| MT-25 | FR-28 | CSV export | Press `Ctrl+E` on a table; open the file in a spreadsheet | Rows and columns match the screen | Pass | Hossam |
| MT-26 | FR-30 | Manage users | Admin: add a user, disable it, try to delete the last manager | Disabled user cannot sign in; last manager cannot be removed | Pass | Youssef Walid |
| MT-27 | FR-31 | Individual permission | Remove *inspect* from `officer`, sign in as officer | Inspection is refused at once | Pass | Youssef Walid |
| MT-28 | FR-32 | Backup and restore | Quick backup; add a user; restore the backup; try restoring a text file | Added user disappears; text file is refused and nothing changes | Pass | Hossam |
| MT-29 | FR-26, FR-27 | Dashboard and monthly report | Open Dashboard and Reports -> Monthly report | Figures match the tables; CSV export works | Pass | Hossam |
| MT-30 | FR-25, NFR-03 | Survives restart | Complete a delivery, close the app, reopen | Delivery note and container status are still there | Pass | Hossam |
| MT-31 | FR-04 | Sign out | Press Sign out and confirm | Login screen returns; previous user's data is not shown | Pass | Youssef Walid |

## 4.2 Traceability (requirement -> tests)

| Requirements | Automated tests | Manual |
|---|---|---|
| FR-01..04 | `test_auth`, `test_accounts_backup`, `test_login_view` | MT-01, 02, 31 |
| FR-05..10 | `test_core`, `test_ships_containers`, `test_demo_extras` | MT-03..08 |
| FR-11..15 | `test_storage_management`, `test_sqlite_store` | MT-09..11 |
| FR-16..21 | `test_customs_logic`, `test_customs_service`, `test_port_link`, `test_invoice_pdf_alerts` | MT-12..17 |
| FR-22..25 | `test_delivery_testing`, `test_integration` | MT-18, 19, 30 |
| FR-26..29 | `test_database_reports`, `test_monthly_report`, `test_extras` | MT-24, 25, 29 |
| FR-30..33 | `test_admin_permissions`, `test_admin_tools`, `test_accounts_backup` | MT-26..28 |
| FR-34, 35 | `test_arabic`, `test_customs_i18n`, `test_ui_foundation`, `test_shell` | MT-20..22 |
| NFR-01..04 | `test_customs_service`, `test_auth`, `test_sqlite_store`, `test_admin_tools` | MT-30 |

## 4.3 Latest automated run

196 of 196 tests passed (UI window tests excluded where Tkinter is not installed; run them on your machine
with `python3 -m unittest discover -v`).
