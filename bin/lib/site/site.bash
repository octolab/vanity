# shellcheck source=../git/core.bash # @root

# demo builds the whole site with Hugs (make compile, HUGS names a checkout
# of octolab/hugs) and serves it at http://127.0.0.1:8040/, as GitHub Pages
# would: the index at /, a page per module, package and directory.
demo() (
  cd "$(@root)" || return
  make compile && python3 bin/serve.py _site "${@}"
)

# resolve runs the go command against the build in _site/, not the live site
# (bin/serve.py --go), with an empty module cache, GOPROXY=direct and the
# checksum database on. It proves that go get keeps working with this build
# before it is deployed.
#
# By default it resolves the modules below, which the maintainer chose and
# sum.golang.org already knows: the root module, the toolkits that indexit
# depends on, and a package path, for which go asks for every prefix. The
# delivery blocks on them. With --all it resolves every released public module
# of the catalog at its version, without the checksum database for
# go.octolab.org (a first release is not on the live site yet, which
# sum.golang.org would ask); the delivery only warns about those, since what a
# publisher writes must never stop the deploy.
#
# Example: ./Taskfile resolve
# Example: ./Taskfile resolve --all
resolve() (
  cd "$(@root)" || return
  if [ "${1:-}" != --all ]; then
    python3 bin/serve.py _site --go -- mod download -json \
      go.octolab.org@v0.12.2 \
      go.octolab.org/toolkit/cli@v0.6.4 \
      go.octolab.org/toolkit/config@v0.0.5 >/dev/null || return
    echo 'resolved through this build: go.octolab.org@v0.12.2, toolkit/cli@v0.6.4, toolkit/config@v0.0.5'
    python3 bin/serve.py _site --go -- get go.octolab.org/toolkit/config/http@v0.0.5 || return
    echo 'resolved a package path: go.octolab.org/toolkit/config/http@v0.0.5'
    return
  fi
  local targets
  targets=$(python3 -I -c '
import sys
sys.path.insert(0, "bin")
import verify
entries = verify.entries(".")
print(" ".join(m + "@" + e["version"] for m, e in sorted(entries.items()) if e["visibility"] == "public" and e.get("version")))
') || return
  [ -n "${targets}" ] || { echo 'no released public module to resolve' && return; }
  # shellcheck disable=SC2086 # one argument per module@version
  python3 bin/serve.py _site --go --no-sumdb -- mod download -json ${targets} >/dev/null || return
  echo "resolved through this build: ${targets}"
)
