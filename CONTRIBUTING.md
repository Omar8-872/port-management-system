# Working with Git (version control)

## Branches
- `main` always runs and passes the tests.
- `develop` collects finished work for the current sprint (optional for small teams).
- One short-lived branch per user story: `feature/US-12-customs-inspection`, `fix/delivery-persistence`.

## Daily flow
```bash
git switch develop && git pull
git switch -c feature/US-12-customs-inspection
# work, then
python3 -m unittest discover      # must pass
git add -A && git commit -m "US-12: record inspection decision"
git push -u origin feature/US-12-customs-inspection
```
Open a pull request, ask one teammate to review, merge, then delete the branch.

## Commit messages
`<story id>: <what changed>` in the present tense, for example `US-17: save delivery notes in SQLite`.

## Pull request checklist
- [ ] Linked to a user story
- [ ] Tests added or updated, all passing
- [ ] Documentation / diagram updated if the design changed
- [ ] Reviewed by a teammate

## Evidence for the course
Keep the repository history. Screenshots of the commit graph, the contributors page and merged pull
requests show collaborative development. Do not rewrite history before submission.

## Do not commit
`data/` (databases and backups), `__pycache__/`, personal settings.
