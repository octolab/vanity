# Agent guide

This repository is go.octolab.org: the import paths of OctoLab's Go modules
and the catalog of what they are. Every address of the site has two readers.
A person who opens it gets a page: the catalog at `/`, a page per module,
package and directory of a module everywhere else. The go command that asks
for the same address with `?go-get=1` gets the same page and reads two tags
from its head. Keep both working; read this before changing anything.

## What writes what

| Path | Written by | Notes |
| --- | --- | --- |
| `modules/<module path>.json` | the module's release, with [vanity-action](https://github.com/octomation/vanity-action) as the OctoLab Releaser App | The entry: repository, branch, visibility, packages, topics, version. Never edit by hand except as the maintainer, as the README describes |
| `cards/<name>/index.json`, `thumb.png` | vanity-action: `publish` of the module's release or of a released tag again (profile `published`); the initial filling, `describe` run once locally (profile `derived`) | The card: what a person reads, and in `neighbors` the links to the other hubs the publisher passed. Never edit by hand. A maintainer moves a card only when a module is renamed |
| `history/<name>/vX.Y.Z.json` | vanity-action: `publish` (the file of the published tag, or of an older tag published again); the initial filling | One file per version: its day in the hub, slogan, release, note, module, packages `main` and the commands that install it. Never edit by hand |
| `revoked/<name>.json` | the `revoke` script of the action's skill, run by the maintainer | The mark of a revoked module: its entry stays for the import path, its card and history are gone, the site does not show it |
| `schema/vanity.cue` | copied by hand from the action, at the version the `vet` of `cd.urls.yml` and `Makefile` pins | The check of the hub. Update it in the same commit as the pin |
| `hub/icon.svg`, `hub/og.png` | by hand | The site's own pictures |
| `bin/hub.py`, `bin/hub.css` | by hand | The site: the import pages of `bin/catalog.py`, the catalog page, a page per public module with its other hubs and its versions. Its texts (section titles, labels of themes, kinds and families, their colours) are the only words of the page written here |
| `bin/catalog.py` | by hand | The entries and their rules, the import pages, the rules for what a publisher wrote (entries, cards and files of versions); the gate runs it as it is at the last deployed revision |
| `bin/verify.py` | by hand | The independent check of every page, local and live |
| `bin/pages.py`, `.github/settings.json` | by hand | GitHub Pages and the SHA pinning of actions: the declared settings, the smoke test of the live site, `doctor` |
| `bin/serve.py` | by hand | Serves a build as Pages does, and runs the go command against it |
| `dist/` | the build | Ignored by git |

The version, the packages and the repository come from the entries; the day
of a version, its slogan, its note and its commands from its file of
version; everything a person reads about a module, its packages, its
commands and its other hubs, from its card. The module pages and the
catalog page derive no command and no list of packages: a card of an older
action without them shows none; the import pages of `bin/catalog.py` keep
their `go get` of a package. The build
reads no other hub, no tag and no git history. A release of a module and a
new module need nothing here.

## Two readers, one address

These hold for every page, and `bin/verify.py` fails the build otherwise:

- `go-import` and `go-source` appear exactly once, first in `<head>`, before
  any script, style or link. The go command reads the head with a lenient
  XML tokenizer and stops at the first thing it cannot read.
- No redirect: the page is the answer for both readers.
- A page of a published package of a public module links its documentation
  on pkg.go.dev; a page of a private module links nothing there.
- `/` is the catalog page with the tags of the root module `go.octolab.org`.
- The site's own files live under `_hub/` and `_vanity/`, which a module path
  never starts with; `404.html`, `icon.svg`, `og.png` and `modules.yml` are
  reserved names, and so is `index.json` (`RESERVED` in `bin/catalog.py`).

The catalog shows the values of a card as they are: `bin/hub.py` never
derives or corrects one, and calls no API for one. On `null` it falls back to
what it has: the name for a missing title, 📦 for a missing emoji, a section
for no theme. Such a value goes into no record. An axis value outside the
dictionaries is shown as it is: a theme of its own, a badge of its kind or
status.

Nothing a publisher writes can fail the build of the site: a public module
without a card is listed under "Not described yet"; of a card's `neighbors`
an unknown channel or field is dropped silently, a bad fact alone and a link
without a valid `url` whole, with a warning; a version without its file is
shown without its day.
What a publisher wrote wrong stops the gate, not the build. Keep it this way
when you change `bin/hub.py`.

## A new module

Nothing by hand. The first release that runs vanity-action writes its entry
and, for a public module, its card and its file of version. A module
published by an older action has its entry and no new card: the page shows
the version of the entry with the texts of the older card, until the project
publishes with the new action.

What a project needs to be described well (topics `<axis>--<value>`, the
first lines of its README, `docs/public/thumb.png`) is the hub's block of the
project's AGENTS.md, which the skill of vanity-action inserts. The admission
of a publisher is its name and repository id in `PUB_VANITY`, the owner's
organization variable.

To look at a build: `make`, `make serve`, then <http://127.0.0.1:8040/>, in
light and dark, on a wide and a narrow screen.

## Change or remove

| Event | By hand |
| --- | --- |
| A new release of a module | nothing: the delivery rebuilds the site; the smoke test fails while a row does not show the version of the deployed commit |
| A new site, emoji, slogan or description of a project | nothing here: the project changes its repository and publishes again (its `Hubs` workflow by hand, the latest tag) |
| A module becomes private | nothing by hand: the push of its next `publish` must drop the card and `history/<name>/` together (the schema holds every file of version to a card); the gate lets a publisher delete files of version only then, and only of that repository |
| A module is revoked | the maintainer runs the `revoke` script of the action's skill: out of `PUB_VANITY`, then one commit deleting the card and `history/<name>/` and writing `revoked/<name>.json`; the entry stays for the import path |
| A module is retired from the catalog | the maintainer deletes its entry, its card and its history in one commit: a card without an entry fails the check of the hub |
| A module is renamed in the catalog | the maintainer moves `cards/<old>/` and `history/<old>/` to the new name with `project.name`, in one commit with the entry |
| A new version of vanity-action | the pin in the `vet` of `cd.urls.yml` and `Makefile` (a commit, `# vX.Y.Z` next to it), and `schema/vanity.cue`, in one commit, before any publisher moves to it; when the version changes the form of the card, the same commit holds the cards and the files of version that `vanity-action rewrite --hub .` of that version wrote |
| A new other hub to show | first in the contract of this catalog (`neighbors` of the schema, declared by the owner), then `bin/hub.py` (`DECLARED`) |
| The page's texts | `bin/hub.py` (`THEMES`, `FAMILIES`, `SECTIONS`, the copy of the page) and `bin/hub.css`; they name no module by hand, keep them so |
| An action of a workflow | by its commit with the version in a comment, `uses: owner/repo@<sha> # vX.Y.Z`; Dependabot proposes the updates |

## Pages and HTTPS

The site is served from the custom domain `go.octolab.org` by GitHub Pages,
built by GitHub Actions, with Enforce HTTPS on; `.github/settings.json`
declares all three. The delivery checks the settings on GitHub before it
builds (`bin/pages.py settings`) and, after the deploy, that every page
serves `go get` (`bin/verify.py --url`), and that the catalog page, its
stylesheet, its 404, a row per described module at the version of the
deployed commit and the redirect of `http://` to `https://` are there
(`bin/pages.py smoke`). `python3 bin/pages.py doctor` runs the same checks on
demand, lists workflows that are off and says whether `sha_pinning_required`
is on as `.github/settings.json` declares; after the deploy the delivery
compares it too (`bin/pages.py pinning`): a difference fails with the `gh`
command, and a token that may not read it (HTTP 403, as the workflow's)
only warns. The full check is local, as an admin of the repository: run
`python3 bin/pages.py pinning` with your own `gh` signed in (`gh auth status`).

## Ground rules

- The agent prepares a change in full and hands over its commit message; the
  maintainer reviews, commits and pushes.
- Facts on the page come from the records of this hub (entries, cards with
  their `neighbors`, files of versions); a claim none of them supports does
  not go on the page.
- Nothing about a private module beyond what its entry already publishes.
- The check of the hub is the action's (CONTRACT §7): `make validate` runs it
  on the working copy; never weaken it here to let a record through.
