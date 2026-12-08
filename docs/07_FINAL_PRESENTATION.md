# 7. Final presentation (about 10 minutes)

| # | Slide | Minutes | Content |
|---|---|---|---|
| 1 | Title | 0.5 | Project name, course, team, supervisor |
| 2 | Problem and goal | 1 | Paper / spreadsheet tracking; one workflow from ship to delivery |
| 3 | Requirements and user stories | 1 | Main FR / NFR, 23 stories, MoSCoW |
| 4 | Agile process | 1.5 | Scrum, 4 sprints, milestones M1..M4, board and burndown screenshots |
| 5 | Design (UML) | 1.5 | Use case, class diagram, one activity and one sequence diagram |
| 6 | Architecture and tools | 1 | Layers, repository pattern, SQLite, Git workflow |
| 7 | **Live demo** | 3 | See script below |
| 8 | Testing | 1 | 196 automated tests, 31 manual cases, traceability |
| 9 | Lessons and future work | 0.5 | Challenges, what we would add |

## Demo script (3 minutes)
1. Sign in as `officer`: show that buttons for changing data are disabled.
2. Sign out, sign in as `manager`.
3. **Ships & Containers:** add a container with a wrong ID (error), then a valid one; assign it to a ship.
4. **Storage:** allocate a reefer to `DRY-01` (refused), then to `COLD-01`.
5. **Customs:** inspect `CNT-110` with every check ticked -> Cleared; issue the invoice, save the PDF.
6. Back in **Ships & Containers** show the linked port container is now Cleared.
7. **Delivery:** complete the truck exit; the status becomes Delivered.
8. **Dashboard / Reports:** monthly report and CSV export; switch to Arabic with `Ctrl+L`.
9. Close and reopen the app: the delivery note is still there.

## Who says what
Share the slides between all team members; every member explains the module they built.
