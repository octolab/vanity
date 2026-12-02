---
code: null
id: I_kwDODBR9IM8AAAABkJT0Zw
databaseId: 6720648295
number: 511
url: https://github.com/octolab/vanity/issues/511
title: "catalog: build the site from the records publishers bring"
issueType: Task
labels:
  - "type: improvement"
  - "scope: code"
  - "scope: docs"
assignees:
  - kamilsk
milestone: null
parent: null
issueFields: {}
state: CLOSED
stateReason: COMPLETED
duplicateOf: null
createdAt: 2026-12-01T12:45:56Z
updatedAt: 2026-12-07T12:41:16Z
lastEditedAt: 2026-12-07T12:41:13Z
closedAt: 2026-12-07T12:41:16Z
---

# catalog: build the site from the records publishers bring

## Motivation

A module joined go.octolab.org with its release, but what a person read about it was a card the maintainer wrote by hand in `docs/catalog.json`: a new module waited under "Not described yet" until someone did, every description changed in two places, and one mistake in the file stopped the delivery of every module. The first design was a record `catalog/<name>/` from the project's `.github/card.json` and a variable `PUB_<NAME>` per publisher; it never shipped. The catalog now takes the records octomation/vanity-action v0.2.0 writes with each release, admitted by one variable, `PUB_VANITY`.

## Acceptance criteria

- [x] The site is built by `bin/hub.py` from the files of this repository only: the entries `modules/`, the cards `cards/<name>/index.json` (with `thumb.png`), the files of versions `history/<name>/<tag>.json` and the marks `revoked/<name>.json`; no network, no tags, no index of another hub.
- [x] `docs/catalog.json` and the Nextra site in `docs/` are gone; the cards of the initial filling are records the action wrote (`describe`), and a module's next publication replaces its card.
- [x] The catalog page lists each public module by kind and theme, with what is new and its version; a page per public module shows the card, the neighbours the record carries in `neighbors` and every version with its day and its command. An axis value outside the dictionaries is shown as it is; a neighbour's fact that breaks its rule is dropped with a warning, and the rest of the page stays.
- [x] The check of the hub (`make validate`, the gate of **Continuous delivery**) vets every entry, card, file of version and mark with `schema/vanity.cue` and `vanity-action vet`, pinned by the commit of the action's release.
- [x] A push not by the maintainer may change `modules/<module path>.json`, `cards/<name>/index.json`, `cards/<name>/thumb.png` and `history/<name>/<tag>.json`; the validator of the last deployment keeps the repository of a card and of a file of version to the one `PUB_VANITY` admits for the name, and lets a publisher delete history only when the module turns private in that commit; every existing rule of the gate holds.
- [x] **Continuous delivery** runs on `cards/**`, `history/**` and `revoked/**`; AGENTS.md and the README describe the records, the gate and the switch to vanity-action v0.2.0.

## Out of scope

- Writing records from a release: octomation/vanity-action v0.2.0.
- Provenance of every commit by the trailers of the publishers (`HUB_PROVENANCE`) and tiers with a hero on the catalog page: not needed with the gate of `PUB_VANITY`, dropped.

<!-- 2026-12-07T12:41Z https://github.com/octolab/vanity/issues/511#issuecomment-7482337268
Done in bc637f0: the catalog builds go.octolab.org from the cards and files of versions of octomation/vanity-action v0.2.0, admitted by `PUB_VANITY`. The first design with `catalog/<name>/` records and `PUB_<NAME>` variables never shipped; the criteria above are updated to what did.
-->
