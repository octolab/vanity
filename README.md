[![Vanity URLs][social.preview]][preview.config]

[![Mirror][mirror.icon]][mirror.page]

# 🤴 go.octolab.org

Vanity URLs for OctoLab's Go modules, and the catalog of what they are.

This repository is a showcase of [Hugs][hugs]: [`hugs.json`](hugs.json) names
its type, `vanity`, the contract it accepts and its site,
`https://go.octolab.org`. Every module served under that host has an entry in
[`modules/`](modules), every public one a card in [`catalog/`](catalog) and a
file per version in [`history/`](history). All are records that
[octomation/vanity-action][vanity-action] writes when a project releases, or
publishes a released tag again: the entry, the card with the refs of the
other channels the project publishes to, and the file of the version. Hugs
builds the site from these files and the lock of its family, and nothing
else: no card is written by hand, and the build reads no other repository,
no tag and no git history. Before a deploy, the delivery only downloads
public modules from GitHub with the go command, as anyone can, to prove that
`go get` works with the new pages (`make resolve`).

Between releases the showcase does not follow the repositories: a new
description, site or topics reach it when the project publishes again (the
`Hubs` workflow of the project, run by hand, publishes the latest tag anew).
The refs of the other channels are what the publisher passed at that moment;
Hugs draws a neighbour only when the lock of the family knows its showcase.

## 🌐 One address, two readers

Every address of go.octolab.org answers a person and the go command alike:

- `/` is the index of the showcase, with the card of the root module
  `go.octolab.org`.
- `/<path>/` is the page of a module, a package or a directory of one: its
  import path, version, packages below it and links to its source and, for a
  package of a public module, its documentation. The page of a public module
  with a card is the card: what the module is, the commands that install it,
  its neighbours and its versions. Hugs composes the commands from the facts
  of the card (`module`, `main_packages`, `tag`) and the addresses of the
  neighbours from the lock of the family. No redirect.
- The go command asks for the same addresses with `?go-get=1` and reads the
  `go-import` and `go-source` tags, which come first in the head of every
  page, the index included.
- `/modules.yml` lists the entries; the files of Hugs itself lie under
  `/_hub/`, which a module path never starts with.

The rules that keep both readers working are in [AGENTS.md](AGENTS.md).

## 🔁 What the showcase does itself

- **On every change** [`cd.urls.yml`](.github/workflows/cd.urls.yml)
  checks, builds and deploys: on a push to `main` (a publication pushes with
  the token of the Releaser App, which starts it) and by hand. There is no
  schedule and no event between showcases.
- **The check of the catalog** is `vanity-action vet` at the pinned commit:
  `hugs.json`, every record against the contract of Hugs, canonical bytes and
  pictures, the invariants of the entries and the agreement of the records,
  among them the rule of this showcase that a module name belongs to one
  `repository_id`: the one its line of `ownership.yml` names. Every delivery and every pull request runs it, and
  `make validate` on the working copy.
- **Its own checks** are the rules of the paths of modules and the count of
  the seeds (`bin/catalog.py`), the check of every page of the build
  (`bin/verify.py`), the go command against the build (`make resolve`) and
  the checks of GitHub Pages (`bin/pages.py`).
- **Hugs** checks the showcase again by the contract (`check`) and builds the
  site with a manifest of every file it wrote (`build`); the checks of the
  build and of the live site hold the site to that manifest.
- **A derived card** stands for a public module whose project has not
  published with vanity-action yet: `describe` of the action wrote it
  locally. The project's next publication replaces it.

## 📦 How a project publishes itself

A project connects with the skill of the action,
[`skills/vanity-action`](https://github.com/octomation/vanity-action/tree/main/skills/vanity-action):
it adds the job `hub` to the project's release workflow `cd.yml`, which calls
`.github/workflows/cd.hub.yml` with the released tag; there the step `link` of
every channel the project uses gathers the refs, and the job `vanity`
publishes. `check` runs in the project's CI on every pull request and push to
`main`. The skill also adds the block of this showcase to the project's
AGENTS.md and names what is left to people. How a project describes itself
(topics `<axis>--<value>`, the README's first lines, `docs/public/thumb.png`)
is in that block, not here.

A release writes `modules/<module path>.json`, `catalog/<name>/index.json`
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
- it publishes only its own module: `publish` of vanity-action keeps the
  names of the records, and the check of the catalog refuses a module name
  held by two `repository_id`.

### What a human sets up

- The OctoLab Releaser App installed on octolab/vanity with Contents: write
  and Variables: read (no Workflows, no Administration): `publish` reads
  `PUB_VANITY` with its token and refuses without it.
- `OCTOLAB_RELEASER_CLIENT_ID` and `OCTOLAB_RELEASER_KEY` visible to the
  project: an organization secret, or repository secrets for a private
  repository of an organization on the Free plan.
- The project's repository in the organization variable `PUB_VANITY`,
  `{"<repository id>": "owner/repo"}`: the admission of a publisher, one key
  per repository whatever modules it publishes. The id decides; the value
  only names the repository for the reader. `publish` of vanity-action
  reads it; this showcase does not.
- A tag ruleset protecting `v*` in the project, where the plan allows it.
- The rulesets of octolab/vanity, all active: `main` for branch `main`,
  rules restrict deletions, require linear history and require signed
  commits, no bypass; `main rewrites` for branch `main`, rule block force
  pushes, bypass the repository admin role, always, so the maintainer can
  reword a pushed commit and nothing else rewrites `main` (a bypass covers
  every rule of its ruleset, hence a ruleset of its own); `release tags` for
  `refs/tags/*--v*` and `refs/tags/**/*--v*`, rules restrict updates and
  restrict deletions, no bypass, so creation stays open to `publish`.

## 🗂 Records

```text
hugs.json                         the showcase: {"schema": 1, "type": "vanity", "site": "https://go.octolab.org"}
modules/<module path>.json        the entry of a module, what the import pages are built from
catalog/<name>/index.json         the card of a public module, thumb.png next to it
history/<name>/vX.Y.Z.json        the file of one version
revoked/<name>.json               the mark of a revoked module
ownership.yml                     the names the showcase holds: a line per name, its repository
```

`ownership.yml` holds every name of the showcase, one line each, sorted by
name, nothing else in the file:

```yaml
ecosystem/tablo: {"203407151": "octopot/tablo"}
```

The name is the module's name, as in `catalog/<name>/`; the key is the id
of the repository that holds it, the value its `owner/repo` for the reader.
The first publication of a name claims its line, in the same commit as its
records; a publication of another repository under a held name is refused.
The maintainer reserves a name by adding its line, and frees one only by
removing it; a revocation does not free a name. A name with records (an
entry, a card, a file of a version, a mark) and no line fails the check of
the catalog, and so does a record of another `repository_id` than its line.
`PUB_VANITY` admits publishers and does not read this file.

`modules/<module path>.json`, e.g. `modules/go.octolab.org/toolset/indexit.json`
(the root module: `modules/go.octolab.org.json`): the entry. Exactly these
keys in this order, two-space JSON, ASCII, a trailing newline:

| Key | Rule |
|:--|:--|
| `schema` | `1` |
| `name` | short unique name for catalog tags: kebab-case segments joined by `/`, at most 64 characters |
| `module` | the module path, under the host of the site; equals the file path between `modules/` and `.json`; a `/vN` suffix only for N ≥ 2, and `version` follows it |
| `repository` | `https://github.com/<owner>/<name>` |
| `branch` | the default branch (go-source links) |
| `visibility` | `public`, `private` or `internal` |
| `scope` | `all` or `root` (`root` ⇒ `packages` is `[""]`) |
| `packages` | package directories relative to the module, `""` first, sorted |
| `topics` | repository topics, sorted |
| `version` | the published `vX.Y.Z`, `null` for an entry seeded before its project published here |
| `commit` | the commit the packages were listed from |

`catalog/<name>/index.json` (and `thumb.png` next to it when the card says
so): the card, `#VanityRecord` of the contract of Hugs. Profile `published`
when the project's own release wrote it, `derived` when the initial filling
did. It carries facts, not addresses or commands: the project, the release,
`written_by` (the action and its version), the module, its packages and its
packages `main` at the card's tag, and `neighbors`, the refs of the other
channels the publisher passed (the type, the repository of that showcase, the
name, the tag and the facts of that channel). Hugs composes the commands and
the addresses of the neighbours from them.

`history/<name>/vX.Y.Z.json`: the file of one version, `#VanityVersion`: its
commit, the day it came to this showcase (`listed_at`), its slogan and
release, the release note, the module and its packages `main` at that tag.
The file of the card's tag agrees with the card.

`revoked/<name>.json`: the mark of a module the owner revoked. Its entry
stays, so that its import path still resolves for those who depend on it;
its card and its history are gone, and the site does not show it.

The catalog also holds: the root module of the host has an entry; no package
path is published by two entries, and no entry renders a parent page over
another entry's package; names are unique; a card belongs to a public module
with an entry of the same name, a file of version to a card. `vanity-action
vet` checks all of it.

An entry with `version: null` is a seed, listed from the repository before
its project published here; the project's next release displaces it.
`python3 bin/catalog.py progress` counts the seeds, and **Continuous
delivery** writes the same to its log and job summary.

### Private modules

vanity cannot read private repositories: what a private module publishes is
what its own release workflow writes. With `packages: auto` that is the module
root only, enough for `go get` in module mode by someone with access. A
private module has its import pages and no card, and no page of it links
pkg.go.dev; the index lists it by its path only (#499).

## 🔐 Security model

Two identities write to `main`: the maintainer (`kamilsk`, signed commits),
who also commits the initial filling and every revocation, and the Releaser
App, whose tokens any project with the key can mint. Like every showcase,
this one trusts the publish of vanity-action and checks its records after
the fact:

1. `publish` of vanity-action admits a publisher by `PUB_VANITY`, the
   owner's organization variable, and keeps the names by `ownership.yml`.
2. **Continuous delivery** checks the tree at the head of `main`, whoever
   pushed it: `vanity-action vet` at the commit the workflow pins (every
   record against the contract, one module name to one `repository_id` of
   its line in `ownership.yml` among them), the paths of the modules (`bin/catalog.py paths`) and the
   check of Hugs. It judges no push and reads no `PUB_VANITY`.
3. Then Hugs builds the site; `bin/verify.py` holds the build to its
   manifest and every import page to the entries; the deploy refuses a
   commit older than the live site (a re-run of an old run) and does not
   deploy when `main` has moved on with commits that change what the site is
   built from (their own run deploys them), and the live site must serve
   this build's `modules.yml` and index, every import page of its manifest,
   and a 404 for every page of the last deployment this build dropped.

The maintainer moves a card to a new name with its entry, deletes a card and
its picture by hand, and revokes a module with the `revoke` script of the
action's skill (in one commit it deletes the card and the history and
writes the mark in `revoked/`; it leaves `PUB_VANITY` as it is and prints
the command that removes the key of the repository, which also stops every
other module of it). While the repository stays admitted, the mark keeps the
module out all the same: `publish` refuses a revoked name, and
`vanity-action vet` refuses a card next to a mark. The revocation leaves
`ownership.yml` as it is: the line of the name stays, and only a commit of
the maintainer that removes it frees the name. A repository made again
under the same name is another repository: the owner admits its new id, and
the maintainer moves the line of the name to the new id first.

A failure deploys nothing and notifies Slack; a later commit that fixes the
tree clears it. Left to a key holder: claiming an unused module path,
editing branch, packages or topics of an entry, rewriting the texts of a
card.

## 🔗 Dependencies

- Python 3.9+ and Git: everything in `bin/` uses the standard library only,
  and the workflows run the `python3` of the runner image.
- Node.js 22+ for the check of the catalog (`make validate`), which runs
  `vanity-action vet` with `npx` at the pinned commit, and for the build of
  Hugs (`make`), from a checkout of [octolab/hugs][hugs] that `HUGS` names.
- Every `uses:` of the workflows is pinned to a commit with its version in a
  comment (`@<sha> # vX.Y.Z`), and `.github/settings.json` declares
  `sha_pinning_required`; `bin/tests/test_workflows.py` (`make test`) fails
  on a `uses:` pinned otherwise. Dependabot updates the pins weekly, Hugs
  (`uses: octolab/hugs@<sha>`) included. The action's own `npx` (the delivery,
  `Makefile`) is pinned the same way, to the commit of vanity-action v0.3.0;
  a new release of the action is pinned by hand.
- Bash 4+ and Go for the local tasks of `./Taskfile`: `make check`, the smoke
  test of the live site, and `make resolve`, the go command against a build.

## Build and verify

```sh
make validate             # the check of the catalog: vanity-action vet at the pinned commit
make HUGS=<hugs checkout> # Hugs checks the showcase and builds the site into _site/ (it downloads only its cue),
                          # with its manifest in _site.manifest.json; then bin/verify.py checks the build
make verify               # check the build in _site/ against its manifest and the entries again
make test                 # tests of the tools in bin/
make serve                # serve _site/ at http://127.0.0.1:8040/ as GitHub Pages would
make resolve              # run the go command against _site/ instead of the live site
```

`HUGS` names a checkout of [octolab/hugs][hugs], at the commit the workflows
pin for the same site the delivery builds; `make` refuses to run without it.
The same build in a workflow is the action of Hugs:

```yaml
- uses: octolab/hugs@<sha> # vX.Y.Z
  with: { command: build, root: ., out: _site, manifest: _site.manifest.json }
```

`./Taskfile demo` does `make` and `make serve` in one go, for a local
demonstration: open <http://127.0.0.1:8040/> and any import path under it,
or ask as the go command does:
`curl -sL 'http://127.0.0.1:8040/toolset/indexit?go-get=1' | grep go-import`.

`bin/verify.py _site --manifest _site.manifest.json` checks the build: the
folder holds exactly the files of the manifest with their SHA-256, with
`modules.yml` and `404.html`, every
import page of the entries is there and no other page is, and every page
against the entries: `go-import` and `go-source` (repository and branch)
exactly once and first in the head, no redirect, a link to pkg.go.dev for a
package of a public module and none for a private one. `make verify` also
runs `bin/catalog.py paths` against the manifest: no module path takes a
name the site keeps at its root, without regard to case, nor one too long
for a file system. With
`--url https://go.octolab.org` it checks the live site: the module roots, or
with `--packages --manifest` every import page of the build and its
`modules.yml`, and a 404 for an unknown path.

`make resolve` (`./Taskfile resolve`) runs the real go command against the
build in `_site/`: `bin/serve.py --go` serves it as go.octolab.org to a go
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
permanent redirect to `https://`, that the index, `modules.yml` and every
file the index loads are byte for byte those of the manifest of the build,
and that a missing path answers 404 (`python3 bin/pages.py smoke --manifest
<file>`). `python3 bin/pages.py doctor` runs the same checks on demand (the
bytes with `--manifest`), with the state of every workflow and of the SHA
pinning.

**Continuous delivery** needs no secret but `SLACK_WEBHOOK` and reads no
variable of the organization. Dependabot proposes updates of the actions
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
To check every import page of the live site, build it and run
`python3 bin/verify.py --url https://go.octolab.org --packages --manifest _site.manifest.json`.

Two maintainer scripts need `gh` signed in with read access (and admin of the
organizations for the second one):

```sh
HUGS=<hugs checkout> bin/verify-live.sh --packages  # green CD on main, the live site, every catalog tag
bin/releaser-secrets.sh --pem key  # prove a Releaser key, then set or rotate its secrets (--apply)
```

`bin/verify-live.sh` runs this checkout's `bin/verify.py` against the entries
of `main` read as data (with `--packages`, against the build of `main` by the
Hugs of `HUGS`), and checks that every catalog tag is a verified commit
of the Releaser App on `main` whose entry holds that version.

<p align="right">made with ❤️ for everyone by <a href="https://www.octolab.org/">OctoLab</a></p>

[indexit.cd]:       https://github.com/octopot/indexit/blob/main/.github/workflows/cd.yml
[vanity-action]:    https://github.com/octomation/vanity-action
[hugs]:             https://github.com/octolab/hugs

[social.preview]:   https://cdn.octolab.org/repo/vanity.png
[preview.config]:   https://socialify.git.ci/octolab/vanity?description=1&font=Raleway&language=1&name=1&owner=1&pattern=Circuit%20Board&theme=Light
[preview.fallback]: https://socialify.git.ci/octolab/vanity/image?description=1&font=Raleway&language=1&name=1&owner=1&pattern=Circuit%20Board&theme=Light

[mirror.page]:      https://bitbucket.org/kamilsk/vanity
[mirror.icon]:      https://img.shields.io/badge/mirror-bitbucket-blue
