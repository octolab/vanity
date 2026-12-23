# Agent guide

This repository is go.octolab.org: the import paths of OctoLab's Go modules
and the catalog of what they are, a showcase of type `vanity` that
[Hugs](https://github.com/octolab/hugs) builds. Every address of the site has
two readers. A person who opens it gets a page: the index at `/`, a page per
module, package and directory of a module everywhere else. The go command
that asks for the same address with `?go-get=1` gets the same page and reads
two tags from its head. Keep both working; read this before changing
anything.

## What writes what

| Path | Written by | Notes |
| --- | --- | --- |
| `hugs.json` | the maintainer | The showcase for Hugs: the contract it accepts (`schema`), its type `vanity` and its site. The host of the site is the host of every module path; vanity-action reads it before it writes |
| `modules/<module path>.json` | the module's release, with [vanity-action](https://github.com/octomation/vanity-action) as the OctoLab Releaser App | The entry: repository, branch, visibility, packages, topics, version. Never edit by hand except as the maintainer, as the README describes |
| `catalog/<name>/index.json`, `thumb.png` | vanity-action: `publish` of the module's release or of a released tag again (profile `published`); the initial filling, `describe` run once locally (profile `derived`) | The card, `#VanityRecord` of the contract of Hugs: facts of the project and the module, and in `neighbors` the refs of the other channels the publisher passed. No address and no command. Never edit by hand. A maintainer moves a card only when a module is renamed |
| `history/<name>/vX.Y.Z.json` | vanity-action: `publish` (the file of the published tag, or of an older tag published again); the initial filling | One file per version, `#VanityVersion`: its day in the showcase, slogan, release, note, module and packages `main`. Never edit by hand |
| `revoked/<name>.json` | the `revoke` script of the action's skill, run by the maintainer | The mark of a revoked module: its entry stays for the import path, its card and history are gone, the site does not show it |
| `ownership.yml` | vanity-action: `publish` of a name's first release (and `describe`); the maintainer by hand | The names the showcase holds, one line per name: `<name>: {"<repository id>": "owner/repo"}`, the module name as in `catalog/<name>/`, sorted by name, nothing else in the file. The first publication claims its line in the commit of its records; the maintainer reserves a name by adding a line, and frees one only by removing it, each in a commit of its own. The id decides; `owner/repo` is for people, and the next publication rewrites a stale one |
| `bin/catalog.py` | by hand | The rule of this showcase for the paths of modules (`paths`) and the count of the seeds (`progress`), on the tree as it is |
| `bin/verify.py` | by hand | The independent check of every page of a build, against its manifest and the entries, local and live |
| `bin/pages.py`, `.github/settings.json` | by hand | GitHub Pages and the SHA pinning of actions: the declared settings, the smoke test of the live site against the manifest of the build, `doctor` |
| `bin/serve.py` | by hand | Serves a build as Pages does, and runs the go command against it |
| `_site/`, `_site.manifest.json` | the build of Hugs | Ignored by git |

Hugs makes every page, command and file of the site: the import pages of
the entries, a card on the page of each public module, the index at `/`
with the card of the root module, `modules.yml`, and its own files under
`_hub/`. It reads `hugs.json`, the records and the lock of its family, and no
other repository, tag or git history. This repository draws no page: change
how a page looks or reads in Hugs. A release of a module and a new module
need nothing here.

## Two readers, one address

These hold for every page; `bin/verify.py` fails the delivery otherwise:

- `go-import` and `go-source` appear exactly once, first in `<head>`, before
  any script, style or link. The go command reads the head with a lenient
  XML tokenizer and stops at the first thing it cannot read.
- No redirect: the page is the answer for both readers.
- A page of a published package of a public module links its documentation
  on pkg.go.dev; a page of a private module links nothing there.
- `/` is the index with the tags of the root module `go.octolab.org`.
- Every import path of every entry has its page, and no other page carries
  the tags; the build holds exactly the files of its manifest.
- The site's own files live under `_hub/`, which a module path never starts
  with; `modules.yml`, `404.html` and the files of a page (`index.html`,
  `index.md`, `index.json`) are Hugs's names, and its check refuses a module
  that takes one. This showcase keeps its own rule for the paths of modules
  (`bin/catalog.py paths`, before the build and again against the manifest
  of the build): no segment over 100 bytes, no path over 400, and no first segment
  that takes a name of the root (`RESERVED`, or one the build writes for
  itself), compared without regard to case.

A record that breaks the rules stops the delivery before the build:
`vanity-action vet`, the paths of the modules, then the check of Hugs, all
on the tree at the commit of the run's event, whoever pushed it.

## A new module

Nothing by hand. The first release that runs vanity-action writes its entry
and, for a public module, its card and its file of version. A public module
without a card has its import pages and no card until its project publishes.

What a project needs to be described well (topics `<axis>--<value>`, the
first lines of its README, `docs/public/thumb.png`) is the showcase's block of
the project's AGENTS.md, which the skill of vanity-action inserts. The
admission of a publisher is the publish of vanity-action: it admits the
repository by `PUB_VANITY`, the owner's organization variable
`{"<repository id>": "owner/repo"}`, and keeps the names of the records.
This showcase does not read the variable: like every showcase, it checks the
records of the tree after the fact, and that a name belongs to one
`repository_id` is the rule `vanity-action vet` holds on them against
`ownership.yml`. The first publication claims the name's line there; a
name another repository's line holds is refused. To keep a name for a
project before it publishes, the maintainer adds its line by hand, sorted,
in a commit of its own. A record whose name has no line, or whose
`repository_id` is not the line's, fails the check; the gate never reads
the file.

To look at a build: `make HUGS=<checkout of octolab/hugs>`, `make serve`,
then <http://127.0.0.1:8040/>.

## Change or remove

| Event | By hand |
| --- | --- |
| A new release of a module | nothing: the delivery rebuilds the site; the smoke test fails while the live index is not the one of the build |
| A new site, emoji, slogan or description of a project | nothing here: the project changes its repository and publishes again (its `Hubs` workflow by hand, the latest tag) |
| A module becomes private | nothing by hand: the push of its next `publish` must drop the card and `history/<name>/` together (the contract holds every file of version to a card, and `vanity-action vet` refuses a file of version without one) |
| A module is revoked | the maintainer runs the `revoke` script of the action's skill: one commit deleting the card and `history/<name>/` and writing `revoked/<name>.json`; the entry stays for the import path. `PUB_VANITY` stays: removing the key of the repository, the command `revoke` prints, is the owner's separate decision and stops every module of that repository; while the repository stays admitted, the mark keeps the module out all the same (`publish` refuses a revoked name, `vanity-action vet` a card next to a mark). The line of the name in `ownership.yml` stays: a revocation does not free a name |
| A module is retired from the catalog | the maintainer deletes its entry, its card and its history in one commit: a card without an entry fails the check of the catalog. Its line of `ownership.yml` stays as a reservation, unless the same commit removes it to free the name |
| A name is freed | the maintainer removes its line from `ownership.yml`, in a commit of its own, once nothing of the name is left (a mark counts) |
| A module is renamed in the catalog | the maintainer moves `catalog/<old>/` and `history/<old>/` to the new name with `project.name`, in one commit with the entry and the line of `ownership.yml`, renamed and sorted |
| A repository is renamed or moved | nothing: its id stays, and its next publication rewrites the `owner/repo` of its lines |
| A new version of vanity-action | the pin in `.github/actions/reader/action.yml` used by CI, delivery and `make validate` (a commit, `# vX.Y.Z` next to it), before any publisher moves to it; a version of a newer contract waits for `schema` of `hugs.json` and the version of Hugs that reads it |
| A new version of Hugs | its commit in every `uses: octolab/hugs@<sha>` of `cd.urls.yml` and `ci.yml`, one commit; Dependabot proposes it |
| A new site of the showcase | none: the host of `site` in `hugs.json` is the host of every module path, so the site of vanity does not move |
| A neighbour, the page's look or texts | in Hugs and the lock of its family, not here |
| An action of a workflow | by its commit with the version in a comment, `uses: owner/repo@<sha> # vX.Y.Z`; Dependabot proposes the updates |

## Pages and HTTPS

The site is served from the custom domain `go.octolab.org` by GitHub Pages,
built by GitHub Actions, with Enforce HTTPS on; `.github/settings.json`
declares all three. The delivery checks the settings on GitHub before it
builds (`bin/pages.py settings`) and, after the deploy, that every import
page of the manifest of the build serves `go get` (`bin/verify.py --url
--packages --manifest`), and that the index, `modules.yml` and every file the
index loads are byte for byte those of the manifest, a missing path answers
404 and `http://` redirects to `https://` (`bin/pages.py smoke --manifest`). `python3 bin/pages.py doctor` runs the same checks on
demand, lists workflows that are off and says whether `sha_pinning_required`
is on as `.github/settings.json` declares; after the deploy the delivery
compares it too (`bin/pages.py pinning`): a difference fails with the `gh`
command, and a token that may not read it (HTTP 403, as the workflow's)
only warns. The full check is local, as an admin of the repository: run
`python3 bin/pages.py pinning` with your own `gh` signed in (`gh auth status`).

## The guard of the deploy

Every run builds the commit of its event, the one `actions/deploy-pages`
records. The deploy job runs the guard of Hugs (`command: guard` of `uses:
octolab/hugs@<sha>`) as its last step before the deploy, so a re-run of an
old run's deploy job runs it again. It refuses a commit other than the one
of the event, one not on `main`, one behind the live site (the last
successful `github-pages` deployment) or diverged from it unless it is the
head of `main` (a rewound or rewritten `main` deploys with a warning), and
any build once a successful deployment was created after its run started. It
holds while the runs take turns in groups that cancel nothing and keep up to
100 runs waiting (`queue: max`; `.github/actionlint.yaml` lets actionlint
1.7.12, which does not know the key, pass it). A run made before the guard
can still be re-run with its own workflow file for 30 days. This repository
keeps no copy of it. Every queued run deploys its own commit, as in every
other showcase, and checks the live site before the next run deploys. It
also holds the build to every newer deployment that may have gone live, and
refuses an artifact of an earlier attempt (re-run all jobs); the full rules
and the way out are in octolab/hugs, `hub/README.md`.

## Ground rules

- The agent prepares a change in full and hands over its commit message; the
  maintainer reviews, commits and pushes.
- Facts on the page come from the records of this showcase (entries, cards
  with their `neighbors`, files of versions); a claim none of them supports
  does not go on the page.
- Nothing about a private module beyond what its entry already publishes.
- The check of the catalog is the action's (`vanity-action vet`): `make
  validate` runs it on the working copy; never weaken it here to let a record
  through. The pages are Hugs's: never draw one here.
