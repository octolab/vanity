.DEFAULT_GOAL = compile

# Hugs builds the site: HUGS names a checkout of octolab/hugs, e.g.
# make HUGS=../hugs; the delivery takes it by the commit cd.urls.yml pins
HUGS ?=
MANIFEST ?= _site.manifest.json

# the whole site from the files of this checkout (Hugs downloads its cue once,
# unless CUE_BIN names one; the build reads nothing else from the network): Hugs
# checks the showcase and builds the import pages, the cards and modules.yml
# into _site/ with the manifest of what it wrote, then bin/verify.py checks
# every page of it against the entries
compile:
	@ [ -n "$(HUGS)" ] || { echo 'HUGS names a checkout of octolab/hugs: make HUGS=<dir>' >&2; exit 1; }
	@ node "$(HUGS)/hub/hugs.mjs" build --root . --repository octolab/vanity --out _site --manifest $(MANIFEST)
	@ $(MAKE) --no-print-directory verify
.PHONY: compile

# the check of the catalog by vanity-action on the working copy (files not
# yet committed included): hugs.json, every record against the contract, the
# bytes, the invariants of modules/ and the agreement of the records, on the
# tree as it is; no PUB_VANITY is needed here. VET overrides the command,
# e.g. VET='node <vanity-action>/bin/vanity-action.mjs vet' for a local copy.
# Use the same commit as the check in CI and delivery.
READER := $(shell sed -nE 's|^    - uses: octomation/vanity-action@([a-f0-9]{40}) .*|\1|p' .github/actions/reader/action.yml)
VET ?= npx --yes --ignore-scripts github:octomation/vanity-action\#$(if $(filter 1,$(words $(READER))),$(READER),$(error expected one vanity-action pin)) vet
validate:
	@ $(VET) .
.PHONY: validate

# every page of the build against its manifest and the entries, and the paths
# of the modules against the names the build keeps at its root
verify:
	@ python3 bin/verify.py _site --manifest $(MANIFEST)
	@ python3 bin/catalog.py paths --manifest $(MANIFEST)
.PHONY: verify

test:
	@ python3 -m unittest discover -s bin/tests
.PHONY: test

# the built site at http://127.0.0.1:8040/, served the way GitHub Pages serves it
serve:
	@ python3 bin/serve.py _site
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
