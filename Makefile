.DEFAULT_GOAL = compile

# the whole site from the files of this checkout, without the network: the
# import pages, the catalog page at / and a page per public module with its
# neighbours (the records' neighbors) and its versions (history/), verified
# page by page (bin/hub.py)
compile:
	@ python3 bin/hub.py build dist
.PHONY: compile

# the import pages and modules.yml only, without the catalog page
pages:
	@ python3 bin/catalog.py build dist
.PHONY: pages

list:
	@ python3 bin/catalog.py manifest
.PHONY: list

# the check of the hub, CONTRACT §7 of vanity-action, on the working copy
# (files not yet committed included): the schema with cue
# v0.18.0, then the bytes with the pinned action (VET overrides the command,
# e.g. VET='node <vanity-action>/scripts/vet.mjs' to check with a local copy).
# pinned to the commit of vanity-action v0.2.1
VET ?= npx --yes github:octomation/vanity-action\#26b8f11dc85ccbfdfa877083c0faa06130c33f08 vet
validate:
	@ python3 bin/catalog.py check
	@ set -e; entries=$$(git ls-files --cached --others --exclude-standard 'modules/*.json'); \
	  [ -n "$$entries" ] || { echo 'no modules/*.json here: not the root of a catalog' >&2; exit 1; }; \
	  cards=$$(git ls-files --cached --others --exclude-standard 'cards/*/index.json' | python3 bin/hub.py pinned); \
	  versions=$$(git ls-files --cached --others --exclude-standard 'history/*.json' 'revoked/*.json'); \
	  cue vet -c schema/vanity.cue --with-context -l '"files"' -l filename $$entries $$cards $$versions && echo 'cue: OK'
	@ $(VET) .
.PHONY: validate

verify:
	@ python3 bin/verify.py dist
.PHONY: verify

test:
	@ python3 -m unittest discover -s bin/tests
.PHONY: test

# the built site at http://127.0.0.1:8040/, served the way GitHub Pages serves it
serve:
	@ python3 bin/serve.py dist
.PHONY: serve

# the go command against this build, not the live site: the root module, the
# toolkits and a package path the maintainer chose (./Taskfile resolve --all for
# every released public module)
resolve:
	@ ./Taskfile resolve
.PHONY: resolve

check:
	@ ./Taskfile check
.PHONY: check
