[![Vanity URLs][social.preview]][preview.config]

[![Mirror][mirror.icon]][mirror.page]

# 🤴 go.octolab.org

Vanity URLs for OctoLab's Go modules, and the catalog of what they are.

Every module served under `go.octolab.org` has an entry in [`modules/`](modules),
every public one a card in [`cards/`](cards) and a file per version in
[`history/`](history). All are records that
[octomation/vanity-action][vanity-action] writes when a project releases, or
publishes a released tag again: the entry, the card with the links to the
other hubs the project publishes to, and the file of the version. The site is
built from these files and nothing else: no card is written by hand, and the
build reads no other hub, no tag and no git history. Before a deploy, the
build only downloads public modules from GitHub with the go command, as anyone
can, to prove that `go get` works with the new pages (`make resolve`).

Between releases the hub does not follow the repositories: a new description,
site or topics reach it when the project publishes again (the `Hubs` workflow
of the project, run by hand, publishes the latest tag anew). The links to the
other hubs are what the publisher passed at that moment: they may differ from
the other hub for a while (a publication in one channel failed), and no link
means no block.

## 🌐 One address, two readers

Every address of go.octolab.org answers a person and the go command alike:

- `/` is the catalog: the public modules grouped by kind and theme, products
  first, with the command to get each one, the commands the other hubs offer
  for it (Homebrew, a script, skills) and links to its documentation,
  repository and site. What a module is comes from its card, the other hubs
  from the card's `neighbors`, versions and their days from `history/`.
- `/<path>/` is the page of a module, a package or a directory of one: its
  import path, version, packages below it and the same links. The page of a
  public module root is the project's page: its card, the other hubs, and a
  block of versions, each with its day, slogan, release note and the
  `go install`/`go get` command for that very version. No redirect.
- The go command asks for the same addresses with `?go-get=1` and reads the
  `go-import` and `go-source` tags, which come first in the head of every
  page, the catalog included.

The rules that keep both readers working are in [AGENTS.md](AGENTS.md).

## 🔁 What the hub does itself

- **On every change** [`cd.urls.yml`](.github/workflows/cd.urls.yml) gates,
  checks, builds and deploys: on a push to `main` (a publication pushes with
  the token of the Releaser App, which starts it) and by hand. There is no
  schedule and no event between hubs.
- **The check of the hub** is two commands of vanity-action, `cue vet` on the
  pinned [`schema/vanity.cue`](schema/vanity.cue) over the entries, cards,
  files of versions and marks of revocation, and `vanity-action vet` for the
  bytes and pictures; the gate of every delivery and every pull request runs
  both (`make validate`).
- **The initial filling** ran once, locally, when the hub moved to
  vanity-action v0.2.0: `describe` wrote a derived card for every public
  module and a file for every version the hub already had, with the links of
  the other hubs as they were then (`link --hub` of each action). It is not
  run again; a project's publication replaces its derived card.

## 📦 How a project publishes itself

A project connects with the skill of the action,
[`skills/vanity-action`](https://github.com/octomation/vanity-action/tree/main/skills/vanity-action):
it adds the job `hub` to the project's release workflow `cd.yml`, which calls
`.github/workflows/cd.hub.yml` with the released tag; there the step `link` of
every hub the project uses gathers the links, and the job `vanity` publishes.
`check` runs in the project's CI on every pull request and push to `main`. The
skill also adds the block of this hub to the project's AGENTS.md and names
what is left to people. How a project describes itself (topics
`<axis>--<value>`, the README's first lines, `docs/public/thumb.png`) is in
that block, not here.

A release writes `modules/<module path>.json`, `cards/<name>/index.json`
(with `thumb.png`) and `history/<name>/vX.Y.Z.json` to octolab/vanity as the
OctoLab Releaser App, in one signed commit on `main`, and tags it
`<name>--vX.Y.Z`, e.g. `indexit--v0.4.1`. The push starts the delivery, which
checks the change and deploys the site. A private module gets its entry and
no card.

### Release tags

- A release is a signed, annotated tag `vX.Y.Z` on the released commit. A
  lightweight or unsigned tag is an error; a prerelease (`v1.0.0-rc1`) is
  skipped. A tag without a GitHub release publishes a card without the
  fields of a release; publishing the tag again fills them once the release
  exists.
- The tag follows Go's major-version rule: `v0`/`v1` for a module path without
  a suffix, `vN` (N ≥ 2) only for a module path ending in `/vN`.
- The module is the one at the repository root (`go.mod` at the top).
- The current tag published again rewrites the card and its file of version
  where the data changed, and nothing else. A tag older than the published
  version writes or fixes only its own file of version.

### The contract (#507)

A project that publishes here promises:

- its module path is exactly its URL under go.octolab.org, and no other
  project or template declares that path;
- releases are signed, annotated `vX.Y.Z` tags, and a published tag is never
  deleted or moved (protect `refs/tags/v*` with a ruleset where the plan
  allows it): Go's checksum database remembers every published version;
- it publishes only its own module: the catalog refuses an entry that moves an
  existing module to another repository or renames it, and a card that
  points at another repository.

### What a human sets up

- The OctoLab Releaser App installed on octolab/vanity with Contents: write
  and Variables: read (no Workflows, no Administration): `publish` reads
  `PUB_VANITY` with its token and refuses without it.
- `OCTOLAB_RELEASER_CLIENT_ID` and `OCTOLAB_RELEASER_KEY` visible to the
  project: an organization secret, or repository secrets for a private
  repository of an organization on the Free plan.
- The project's name and repository id in the organization variable
  `PUB_VANITY` (`{name: repository_id}`): the admission of a publisher.
- A tag ruleset protecting `v*` in the project, where the plan allows it.

## 🗂 Records

`modules/<module path>.json`, e.g. `modules/go.octolab.org/toolset/indexit.json`
(the root module: `modules/go.octolab.org.json`): the entry, what the import
pages are built from. Exactly these keys in this order, two-space JSON, ASCII,
a trailing newline:

| Key | Rule |
|:--|:--|
| `schema` | `1` |
| `name` | short unique name for catalog tags: kebab-case segments joined by `/`, at most 64 characters |
| `module` | the module path; equals the file path between `modules/` and `.json`; a `/vN` suffix only for N ≥ 2, and `version` follows it |
| `repository` | `https://github.com/<owner>/<name>` |
| `branch` | the default branch (go-source links) |
| `visibility` | `public`, `private` or `internal` |
| `scope` | `all` or `root` (`root` ⇒ `packages` is `[""]`) |
| `packages` | package directories relative to the module, `""` first, sorted |
| `topics` | repository topics, sorted |
| `version` | the published `vX.Y.Z`, `null` for an entry seeded from the submodules |
| `commit` | the commit the packages were listed from |

`cards/<name>/index.json` (and `thumb.png` next to it when the card says so):
the card, what a person reads. Profile `published` when the project's own
release wrote it, `derived` when the initial filling did; its fields and where
each one comes from are the action's contract, checked by
[`schema/vanity.cue`](schema/vanity.cue), a pinned copy of the action's
schema. `neighbors` holds the links to the other hubs that this catalog
shows, with the fields it takes from each: `brew` (`url`, `install`,
`service`), `install` (`url`, `install`, `since`), `skills` (`url`, `skills`)
and `changelog` (`url`, `slogan`, the release note). The site shows a card's
values as they are, an axis value outside the dictionaries included; on
`null` it falls back to what it has (the name for a missing title, 📦 for a
missing emoji, a section for no theme), and such a value goes into no record.
Of `neighbors` it drops an unknown field silently, a bad fact alone and a
link without a valid `url` whole, each with a warning in the build.

`history/<name>/vX.Y.Z.json`: the file of one version: its commit, the day
it came to this hub (`listed_at`), its slogan and release, the release note,
the module and its packages `main` at that tag. The file of the card's tag
equals the card; a publisher on an old pin of the action writes none, and the
page shows that version without its day.

`revoked/<name>.json`: the mark of a module the owner revoked. Its entry
stays, so that its import path still resolves for those who depend on it;
its card and its history are gone, and the site does not show it.

The catalog also holds: the root module `go.octolab.org` has an entry; no
package path is published by two entries, and no entry renders a parent page
over another entry's package; names are unique; a card belongs to a public
module with an entry of the same name, a file of version to a card.

The 35 entries of the migration (issue 500) were seeded once from the
submodules of `0f56e6a` with `./Taskfile seed --action <vanity-action checkout>
--rev 0f56e6a` (`bin/seed.py`). Their `version` stays `null` until the next
release of each project: a release displaces its seed. `python3 bin/catalog.py
progress` counts them, and **Continuous delivery** writes the same to its log
and job summary.

### Private modules

vanity cannot read private repositories: what a private module publishes is
what its own release workflow writes. With `packages: auto` that is the module
root only, enough for `go get` in module mode by someone with access. A
private module has no card and no row in the index; the catalog page lists it
by its path only (#499).

## 🔐 Security model

Two identities write to `main`: the maintainer (`kamilsk`, signed commits),
who also commits the initial filling and every revocation, and the Releaser
App, whose tokens any project with the key can mint. Every publisher is
trusted not to be hostile; the delivery still refuses what a publisher has no
business changing:

1. The gate in `.github/workflows/cd.urls.yml` (the trust anchor: the App has
   no Workflows permission) first checks the push itself: if its
   GitHub-authenticated sender is not the maintainer, `before..after` may
   change `modules/<module path>.json`, `cards/<name>/{index.json,thumb.png}`
   and `history/<name>/vX.Y.Z.json` only.
2. It then takes the last successful github-pages deployment B, requires
   `B..HEAD` to be linear, and attributes every commit to the push that
   brought it, by the pusher recorded in the repository activity, never by
   commit metadata. A commit no push accounts for counts as a publisher's.
3. A path whose last writer is not the maintainer must be an entry, a card or
   a file of version. Anything else fails the run.
4. Those paths, and every such commit that touched them, are judged by
   `bin/catalog.py` as it was at B, not by the candidate's own copy: an entry
   stays valid, is not deleted and keeps its `repository` and `name`; a card
   stays in its place and keeps its `repository_id`; when `PUB_VANITY` holds
   its name, its `repository_id` must be the admitted one, which is also the
   one way to a new id (a repository made again under the same name, once the
   owner moved the registry to it); a card whose name the registry does not
   hold (a derived card needs no admission) may be rewritten with the id it
   had, but a publisher writes no new card for such a name. Without a
   registry a card keeps the id of its last version in history, a deployed
   deletion included. A file of version names its own tag and the
   repository of the record (the admitted id, or the card's), and a
   publisher never deletes one.
5. Then the check of the hub (schema and bytes) and the whole catalog are
   checked and built; the deploy refuses a commit older than the live site
   (a re-run of an old run) and does not deploy when `main` has moved on
   with commits that change what the site is built from (their own run
   deploys them), and the live site must serve this build's
   `modules.yml`, a page for every published package and a row per
   described module at the version of the deployed commit.

The maintainer's own pushes pass with any path: the rules above judge what a
publisher wrote. So the maintainer moves a card to a new name with its entry,
deletes a card and its picture by hand, and revokes a module with the
`revoke` script of the action's skill (it takes the name out of `PUB_VANITY`,
then in one commit deletes the card and the history and writes the mark in
`revoked/`). For a repository made again under the same name the owner moves
`PUB_VANITY[name]` to the new id and the next `publish` writes it; without a
registry the maintainer writes the card with the new id first.

A failure deploys nothing and notifies Slack; a later maintainer commit to the
path clears it. When the gate cannot attribute a push (no deployment yet, lost
activity), the maintainer dispatches **Continuous delivery** with `vouch`.
Left to a key holder: claiming an unused module path, editing branch,
packages or topics of an entry, rewriting the texts of a card.

## 🔗 Dependencies

- Python 3.9+ and Git: everything in `bin/` uses the standard library only,
  and the workflows run the `python3` of the runner image.
- cue v0.18.0 and Node.js 22+ for the check of the hub (`make validate`):
  `vanity-action vet` runs with `npx` at the pinned commit.
- Every `uses:` of the workflows is pinned to a commit with its version in a
  comment, and `.github/settings.json` declares `sha_pinning_required`;
  Dependabot updates the pins weekly. The action's own `npx` (the gate,
  `Makefile`) is pinned the same way, to the commit of vanity-action v0.2.0;
  a new release of the action is pinned by hand.
- Bash 4+ and Go for the local tasks of `./Taskfile`: `make check`, the smoke
  test of the live site, and `make resolve`, the go command against a build.
- Only for the one-off seed: Go and the GitHub CLI with read access to the
  private repositories.

## Build and verify

```sh
make validate  # the entries by bin/catalog.py, then the check of the hub: cue and vet
make list      # print the manifest built from the entries
make           # build the site into dist/ from the files of this checkout, without the network:
               # import pages, catalog page, module pages; verified before it replaces the previous build
make pages     # the import pages and modules.yml only
make verify    # check all module roots and package pages of dist/ again
make test      # tests of the catalog tools
make serve     # serve dist/ at http://127.0.0.1:8040/ as GitHub Pages would
make resolve   # run the go command against dist/ instead of the live site
```

`./Taskfile demo` does `make` and `make serve` in one go, for a local
demonstration: open <http://127.0.0.1:8040/> and any import path under it,
or ask as the go command does:
`curl -sL 'http://127.0.0.1:8040/toolset/indexit?go-get=1' | grep go-import`.

`bin/verify.py` checks every page against the entries: `go-import` and
`go-source` (repository and branch) exactly once and first in the head, no
redirect, a link to pkg.go.dev for a package of a public module and none for
a private one, and that pages and published packages match. With
`--url https://go.octolab.org` it checks the live site (`--packages` for every
package), including a 404 for an unknown path.

`make resolve` (`./Taskfile resolve`) runs the real go command against the
build in `dist/`: `bin/serve.py --go` serves it as go.octolab.org to a go
command with an empty module cache, `GOPROXY=direct` and the checksum
database on, which downloads the root module, the toolkits and a package path
from GitHub. The delivery blocks on it before every deploy. `./Taskfile
resolve --all` does the same for every released public module, without the
checksum database for go.octolab.org (a first release is not on the live site
yet); the delivery only warns about it, because what a publisher writes must
never stop the deploy.

## GitHub Pages and HTTPS

The public endpoint is `https://go.octolab.org`. DNS must point the subdomain's
`CNAME` to `octolab.github.io` (without `/vanity`). In this repository's
[Pages settings](https://github.com/octolab/vanity/settings/pages), configure:

- Source: **GitHub Actions**.
- Custom domain: **go.octolab.org**.
- **Enforce HTTPS**, once GitHub has issued the domain certificate.

For an Actions deployment, a checked-in `CNAME` file does not configure the
domain; GitHub [ignores it](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/troubleshooting-custom-domains-and-github-pages).
DNS alone is insufficient: without the Pages custom-domain setting, GitHub
serves its default certificate, which does not cover `go.octolab.org`.
Verify the domain under [the organization's Pages settings](https://github.com/organizations/octolab/settings/pages)
and keep the TXT record. See [GitHub's domain verification instructions](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages).

[`.github/settings.json`](.github/settings.json) declares the three settings,
and `actions.sha_pinning_required`. Before it builds, the delivery compares the
Pages settings with the configuration on GitHub (`python3 bin/pages.py
settings`, with the workflow token) and stops on a difference; after the
deploy it checks from outside that `http://go.octolab.org/` answers a
permanent redirect to `https://`, the catalog page with its stylesheet and
its own 404, and a row per described module at the version of the deployed
commit (`python3 bin/pages.py smoke`). `python3 bin/pages.py doctor` runs the
same checks on demand, with the state of every workflow and of the SHA
pinning.

**Continuous delivery** needs no secret but `SLACK_WEBHOOK`; its gate reads
the organization variable `PUB_VANITY` into the environment of one step (no
action gets it as an input). Dependabot proposes updates of the actions
weekly.

After a deploy:

```sh
make check
```

This checks the root, CLI, and config modules over verified HTTPS, then downloads
the root module at `v0.12.0` and `v0.12.2`, CLI at `v0.6.4`, and config at
`v0.0.5` into an empty temporary module cache with `GOPROXY=direct` and checksum
verification enabled. These targets follow the dependency upgrade in indexit
after the investigation in [indexit#102](https://github.com/octopot/indexit/issues/102)
found that the historical config `v0.0.4` tag is missing from GitHub.
To check the entire published catalog, run
`python3 bin/verify.py --url https://go.octolab.org --packages`.

Two maintainer scripts need `gh` signed in with read access (and admin of the
organizations for the second one):

```sh
bin/verify-live.sh --packages      # green CD on main, the live site, every catalog tag
bin/releaser-secrets.sh --pem key  # prove a Releaser key, then set or rotate its secrets (--apply)
```

`bin/verify-live.sh` runs this checkout's `bin/verify.py` against the entries
of `main` read as data, and checks that every catalog tag is a verified commit
of the Releaser App on `main` whose entry holds that version.

## Switching to vanity-action v0.2.0

For the owner, once, in this order:

1. **Release the action.** Every check runs its `vet` with `npx` at the
   commit of `octomation/vanity-action@v0.2.0` (the gate, `Makefile`):
   without that commit the check of the hub fails everywhere, and the
   delivery with it. Done: the pins name the commit of the released tag.
2. **Create `PUB_VANITY`**, an organization variable visible to
   octolab/vanity and to the publishers, from the action's
   `gate.example.json` (`{name: repository_id}`): the admission of
   publishers. `publish` reads it with the App's token through the API and
   prints nothing of it; the gate of the delivery reads it into the
   environment of one step.
3. **Give the Releaser App Variables: read** on octolab/vanity, next to
   Contents: write, and accept its request of permissions: `publish` v0.2.0
   reads `PUB_VANITY` with its token and refuses every release without it.
4. **Commit this change** in one commit: the cards, `history/`, `schema/`,
   the workflows, `bin/`, `hub/`, the removed `docs/`. The cards and the
   files of versions in this change are those of the initial filling
   (`describe` and `link --hub` of the action, run once locally with the
   links of the other hubs); if a project published after it, run it again
   before the commit. Wait for **Continuous
   delivery** to deploy it: from then on the gate judges cards and files of
   versions with the new `bin/catalog.py`.
5. **Turn on `sha_pinning_required`** for octolab/vanity once the pinned
   workflows are on `main`: `python3 bin/pages.py doctor` prints the command.
6. **Only then** let a project publish with v0.2.0. A card pushed before the
   deploy of step 4 is judged by the old validator, which knows no cards: the
   delivery stops until the maintainer vouches.
7. **For revocation**, give the `gh` of the owner the right to write the
   variables of the organization: the `revoke` script of the action's skill
   takes the name out of `PUB_VANITY`.

`python3 bin/pages.py doctor` afterwards prints only `ok`.

## What changed with vanity-action v0.2.0

- **Gone:** the hand-written cards of `docs/catalog.json` and the catalog page
  of `docs/` (Nextra on Next.js, its npm dependencies, its overrides and their
  Dependabot updates); `bin/catalog.py cards` and `site`, and `build --site`;
  the monthly run of the delivery; the manual step "Add a module" of
  AGENTS.md. Never shipped and dropped before release (decisions of the owner
  of 2026-12-06): a daily `describe`, `/index.json` for the other hubs, the
  reading of their indexes and of the chronology, the event
  `hub-index-updated` and `HUB_DISPATCH_TOKEN`.
- **New:** `cards/`, `history/`, `revoked/` and `schema/` from the action; the
  check of the hub in the gate and in pull requests; `bin/hub.py`, which
  builds the site with the project page and its versions; the pinning of
  every action to a commit.
- **Kept:** the entries and the import pages, the gate and its trust anchor,
  `vouch`, the go command against every build, the smoke test of the live
  site.

<p align="right">made with ❤️ for everyone by <a href="https://www.octolab.org/">OctoLab</a></p>

[indexit.cd]:       https://github.com/octopot/indexit/blob/main/.github/workflows/cd.yml
[vanity-action]:    https://github.com/octomation/vanity-action

[social.preview]:   https://cdn.octolab.org/repo/vanity.png
[preview.config]:   https://socialify.git.ci/octolab/vanity?description=1&font=Raleway&language=1&name=1&owner=1&pattern=Circuit%20Board&theme=Light
[preview.fallback]: https://socialify.git.ci/octolab/vanity/image?description=1&font=Raleway&language=1&name=1&owner=1&pattern=Circuit%20Board&theme=Light

[mirror.page]:      https://bitbucket.org/kamilsk/vanity
[mirror.icon]:      https://img.shields.io/badge/mirror-bitbucket-blue
