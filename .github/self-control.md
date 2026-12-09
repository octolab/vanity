# Self-control

Open checks that outlive a working session: things to look at later, decisions
that are waiting, and follow-ups that still need an issue. Each item says when
to look, what proves it and what to do if it fails. An item is removed once it
is proven or moved into an issue.

## Kept on purpose

Decided during the promises pass of 2026-11-10, not open work; the promises
are the issues #503–#507. Revisit only with a new pass:
tablo is declared in two repositories; dotapps, telemost, go-markdown and
go-yaml keep template paths; 14 projects stay on `github.com/kamilsk/…`; the
history of `octolab/protocol` diverges from its tags; tags without the `v`
prefix; the archived breakit.

## Watch

- [ ] **Before a module publishes with octomation/vanity-action v0.3.0**
  (by hand or from Dependabot): the catalog takes what that version writes
  from a publisher, `catalog/<name>/index.json` with `thumb.png` and
  `history/<name>/<tag>.json` of contract 1 of Hugs, checks them with
  `vanity-action vet` at the commit it pins (`# v0.3.0`), and Hugs builds the
  pages from them. Proven when the first module publishes with v0.3.0 and the
  delivery of that commit is green; until then the modules stay on their
  earlier pin.

## Checks by occasion

Not open work: what to check each time the occasion comes.

### After a push to main or a release of a module

- [ ] **The delivery is green.** `gh run list -L 5`: Continuous delivery
  passed Checking, Building, Deploying and Verifying the live site.
- [ ] **The live site is whole.** `python3 bin/pages.py doctor` prints only
  `ok` (with `--manifest` of a build of main, the bytes too). If the live
  index is not the one of main, the smoke test names it; nothing to edit by
  hand, rerun the delivery. A new module needs nothing by
  hand: its card arrives with its publication.
- [ ] **Actions are pinned by SHA.** The step "Check the SHA pinning of
  actions" of the live check is green without a warning, or
  `python3 bin/pages.py pinning` prints `… as declared`; a difference prints the
  `gh api -X PUT …/actions/permissions` command to run.
