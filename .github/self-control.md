# Self-control

Open checks that outlive a working session: things to look at later, decisions
that are waiting, and follow-ups that still need an issue. Each item says when
to look, what proves it and what to do if it fails. An item is removed once it
is proven or moved into an issue.

## Close the promises pass of 2026-11-10

The pass is delivered: the commit series is in `main`, `cd.urls.yml` publishes
the pages, and `bin/verify-live.sh --packages` checks discovery against the
live site.

- [ ] **Record the promises of vanity** next to the pass report, so the next
  pass starts from them. Proven when the promise notes are saved and nothing
  of the pass is left unsaved.
- [ ] **Close the open thread of the pass** about module path conflicts. Its
  questions are answered; the decisions are in the pass report.

## Kept on purpose

Decided during the pass, not open work. Revisit only with a new pass:
tablo is declared in two repositories; dotapps, telemost, go-markdown and
go-yaml keep template paths; 14 projects stay on `github.com/kamilsk/…`; the
history of `octolab/protocol` diverges from its tags; tags without the `v`
prefix; the archived breakit.

## Watch

- [ ] **Before a module publishes with octomation/vanity-action v0.2.0**
  (by hand or from Dependabot): the catalog takes what that version writes
  from a publisher, `cards/<name>/index.json` with `thumb.png` and
  `history/<name>/<tag>.json`, checks them with `schema/vanity.cue` and
  `vanity-action vet` at the commit it pins (`# v0.2.0`), and builds its
  pages from them. On 2026-12-07 `cards/` and `history/` hold the initial
  filling only. Proven when the first module publishes with v0.2.0 and the
  delivery of that commit is green; until then the modules stay on v0.1.0.

## Checks by occasion

Not open work: what to check each time the occasion comes.

### After a push to main or a release of a module

- [ ] **The delivery is green.** `gh run list -L 5`: Continuous delivery
  passed Gating, Building, Deploying and Verifying the live site.
- [ ] **The live site is whole.** `python3 bin/pages.py doctor` prints only
  `ok`. If a row does not show the version of main, the smoke test names it;
  nothing to edit by hand, rerun the delivery. A new module needs nothing by
  hand: its card arrives with its publication.
- [ ] **Actions are pinned by SHA.** The step "Check the SHA pinning of
  actions" of the live check is green without a warning, or
  `python3 bin/pages.py pinning` prints `… as declared`; a difference prints the
  `gh api -X PUT …/actions/permissions` command to run.
