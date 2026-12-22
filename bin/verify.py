#!/usr/bin/env python3
"""Check vanity discovery of a build against the entries in modules/, locally or over HTTPS.

Hugs builds the site; this is the independent check of what it serves, with
the manifest of the build (`hugs.mjs build --manifest`: the SHA-256 of every
file it wrote, by its address on the site) as the list of what the site holds.

Every page serves two readers. For the go command: go-import names the module
and its repository, go-source its repository and default branch, both exactly
once and first in the head, before any script or style, so that go's parser,
which reads the head until it meets something it cannot read, finds them.
For people: no redirect, and the page of a published package of a public
module links its documentation on pkg.go.dev; a page of a private module
links nothing there (pkg.go.dev never shows it).

Locally, the folder holds exactly the files of the manifest with their
SHA-256 and with modules.yml and 404.html, every import page of the entries (a page per published package and per directory up to the root of
its module) is there and no other page is. With --url, the module roots (or,
with --packages, every import page of the manifest and the served
modules.yml, which must have the SHA-256 of the manifest) are fetched over
verified HTTPS, and a path outside the catalog must answer 404.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
DOCS = "https://pkg.go.dev/"
# the files of Hugs at the root of a site of modules; a path segment of a module never starts with "_"
OWN = "_hub"


class Metadata(HTMLParser):
    """The discovery tags, the redirects and the links of a page, and whether the
    discovery tags come first in the head."""

    def __init__(self):
        super().__init__()
        self.meta = {}
        self.links = []
        self.in_head = False
        self.seen_other = False  # a script, style or link seen in the head
        self.late = []  # discovery tags after one of those, or outside the head

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "head":
            self.in_head = True
        elif tag == "body":
            self.in_head = False
        if tag == "meta":
            key = (attrs.get("name") or attrs.get("http-equiv") or "").lower()
            if key in ("go-import", "go-source", "refresh"):
                self.meta.setdefault(key, []).append(attrs.get("content", ""))
            if key in ("go-import", "go-source") and (self.seen_other or not self.in_head):
                self.late.append(key)
        elif tag in ("script", "style", "link", "noscript", "template"):
            self.seen_other = True
        elif tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False


def report(errors, warning=False):
    """Print errors (or warnings); on GitHub Actions as escaped ::error:: (::warning::) commands."""
    actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for error in errors:
        if actions:
            error = error.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print(f"::{'warning' if warning else 'error'}::{error}", file=sys.stderr)
        else:
            print(f"warning: {error}" if warning else error, file=sys.stderr)


def site_of(root):
    """The site of the showcase, https://<host>, from its hugs.json."""
    try:
        site = json.loads(Path(root, "hugs.json").read_text(encoding="utf-8"))["site"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError(f"{root}/hugs.json: no site of the showcase ({error})") from error
    if not isinstance(site, str) or not site.startswith("https://") or urlsplit(site).path not in ("",):
        raise ValueError(f"{root}/hugs.json: site {site!r} is not https://<host>")
    return site


def read_entry(raw, path):
    """An entry read from raw: the fields the pages come from. Its whole form
    is the check of vanity-action, which runs before a build."""
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise ValueError(f"{path}: not JSON: {error}") from error
    keys = ("module", "repository", "branch", "visibility", "packages")
    if not isinstance(value, dict) or any(k not in value for k in keys):
        raise ValueError(f"{path}: not an entry")
    return value


def entries(root):
    """The entries of the checkout at root, by module path."""
    base = Path(root) / "modules"
    if not base.is_dir():
        raise ValueError(f"{root}: no modules/ here: not the root of the catalog")
    found = {}
    for item in sorted(base.rglob("*")):
        if item.is_symlink():
            raise ValueError(f"{item.relative_to(root).as_posix()}: symbolic links are not allowed")
        if not item.is_file():
            continue
        if item.suffix != ".json":
            raise ValueError(f"{item.relative_to(root).as_posix()}: only entries (<module path>.json) belong under modules/")
        e = read_entry(item.read_bytes(), item.relative_to(root).as_posix())
        found[e["module"]] = e
    return found


def rendered(e):
    """The import pages of an entry: its packages and their parents inside the module."""
    pages = set()
    for p in e["packages"]:
        while True:
            pages.add(e["module"] + p)
            if not p:
                break
            p = p.rsplit("/", 1)[0]
    return pages


def owner(package, modules):
    """The module whose prefix is the longest one of package, or None."""
    candidates = [m for m in modules if package == m or package.startswith(m + "/")]
    return max(candidates, key=len) if candidates else None


def pages_of(modules):
    """Every import page of the catalog and the module it belongs to.

    A published package belongs to the entry that declares it; a parent
    directory of a package inside its module belongs to that module unless
    another entry declares it.
    """
    pages = {e["module"] + p: m for m, e in modules.items() for p in e["packages"]}
    for module, e in modules.items():
        for page in rendered(e):
            pages.setdefault(page, module)
    return pages


def expected(e):
    url, branch, module = e["repository"], e["branch"], e["module"]
    return {
        "go-import": [f"{module} git {url}"],
        "go-source": [
            f"{module} {url} {url}/tree/{branch}{{/dir}} {url}/blob/{branch}{{/dir}}/{{file}}#L{{line}}"
        ],
        "refresh": [],
    }


def verify(html, package, modules, pages=None):
    module = (pages or {}).get(package) or owner(package, modules)
    if module is None:
        raise ValueError(f"{package}: no module in the catalog serves it")
    e = modules[module]
    want = expected(e)
    page = Metadata()
    page.feed(html)
    got = {key: page.meta.get(key, []) for key in ("go-import", "go-source", "refresh")}
    for key in want:
        if got[key] != want[key]:
            raise ValueError(f"{package}: {key}: expected {want[key]}, got {got[key]}")
    if page.late:
        raise ValueError(f"{package}: {', '.join(page.late)} must come first in the head, "
                         "before any script, style or link")
    # links to the documentation of this module's own packages: the index at
    # / also links other modules, which are not the root module's
    def owned(link):
        path = link[len(DOCS):].split("?")[0].split("#")[0]
        return ((pages or {}).get(path) or owner(path, modules)) == module

    docs = [link for link in page.links if link.startswith(DOCS) and owned(link)]
    if e["visibility"] != "public":
        if docs:
            raise ValueError(f"{package}: a page of the private module {module} links pkg.go.dev: {docs[0]}")
    elif package[len(module):] in e["packages"] and DOCS + package not in docs:
        raise ValueError(f"{package}: no link to its documentation, {DOCS}{package}")


def read_manifest(path, site):
    """{path on the site: SHA-256} of a manifest of the build of site."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"{path}: not a manifest of a build: {error}") from error
    if not isinstance(data, dict) or not data:
        raise ValueError(f"{path}: not a manifest of a build")
    files = {}
    for address, digest in data.items():
        if not isinstance(address, str) or not address.startswith(site + "/") or not isinstance(digest, str):
            raise ValueError(f"{path}: {address!r} is not an address of {site}")
        files[address[len(site) + 1:]] = digest
    return files


def page_paths(files, host):
    """{import path: file} of the pages of a manifest outside the site's own files."""
    pages = {}
    for path in files:
        if path != "index.html" and not path.endswith("/index.html"):
            continue
        folder = path[:-len("index.html")].rstrip("/")
        if folder.split("/")[0] == OWN:
            continue
        pages[host + ("/" + folder if folder else "")] = path
    return pages


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def local(directory, modules, files, host):
    """Check the build in directory against its manifest (files) and the entries."""
    directory = Path(directory)
    held = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()}
    missing = sorted(set(files) - held)
    if missing:
        raise ValueError(f"Files of the manifest missing from {directory}: {', '.join(missing[:10])}")
    extra = sorted(held - set(files))
    if extra:
        raise ValueError(f"Files of {directory} outside the manifest: {', '.join(extra[:10])}")
    changed = sorted(p for p in files if sha256(directory / p) != files[p])
    if changed:
        raise ValueError(f"Files that differ from the manifest: {', '.join(changed[:10])}")
    if "modules.yml" not in files:
        raise ValueError("The build has no modules.yml")
    if "404.html" not in files:
        raise ValueError("The build has no 404.html: Pages would answer a missing path with its own")
    if "_hub/schema/catalog.v1.json" in files:
        for path in ("llms.txt", "_hub/llms.txt", "robots.txt", "sitemap.xml"):
            if path not in files:
                raise ValueError(f"Missing discovery file {path}")
        index = json.loads((directory / "index.json").read_text())
        for item in index["items"]:
            record = item["record"]
            if not record or record not in files or record != item["page"] + "index.json":
                raise ValueError(f"No record for {item['name']}")
            card = json.loads((directory / record).read_text())
            if card["name"] != item["name"] or card["version"] != item["version"] or card["channel"] != "vanity":
                raise ValueError(f"Unexpected card at {record}")
            if card["record"]["module"] == host and record != "_hub/root/index.json":
                raise ValueError("The root module needs a card of its own")
    rendered_pages = pages_of(modules)
    pages = page_paths(files, host)
    missing = sorted(set(rendered_pages) - set(pages))
    if missing:
        raise ValueError(f"Import paths without a page: {', '.join(missing[:10])}")
    extra = sorted(set(pages) - set(rendered_pages))
    if extra:
        raise ValueError(f"Pages outside the catalog: {', '.join(extra[:10])}")
    for package, path in pages.items():
        verify((directory / path).read_text(encoding="utf-8"), package, modules, rendered_pages)
    published = sum(len(e["packages"]) for e in modules.values())
    print(f"Verified {len(files)} files of the manifest, {len(modules)} module roots, "
          f"{published} packages and {len(pages)} pages")


def fetch(url):
    with urlopen(url, timeout=30) as response:
        if not response.url.startswith("https://"):
            raise ValueError(f"Redirected to insecure URL: {response.url}")
        return response.read()


def probe(modules, host):
    """A path under the root module that no entry publishes, nor a parent of one."""
    taken = {e["module"] + p for e in modules.values() for p in e["packages"]}
    n = 0
    while True:
        path = f"{host}/vanity-probe-of-a-missing-package-{n}"
        if not any(t == path or t.startswith(path + "/") for t in taken):
            return path
        n += 1


def previous_entries(root, rev):
    """The entries of the catalog at rev ({} before the catalog had entries)."""
    listing = subprocess.run(
        ["git", "-C", str(root), "ls-tree", "-r", "-z", "--name-only", rev, "--", "modules/"],
        capture_output=True, check=True).stdout
    found = {}
    for path in (p.decode() for p in listing.split(b"\0") if p):
        raw = subprocess.run(["git", "-C", str(root), "cat-file", "blob", f"{rev}:{path}"],
                             capture_output=True, check=True).stdout
        e = read_entry(raw, f"{rev[:12]}:{path}")
        found[e["module"]] = e
    return found


def gone(url):
    """Raise unless url answers 404."""
    try:
        fetch(url)
    except HTTPError as error:
        if error.code != 404:
            raise ValueError(f"{url}: expected 404, got {error.code}") from error
    else:
        raise ValueError(f"{url}: expected 404, got a page")


def remote(base, targets, modules, host, manifest=None, removed=()):
    """Check the live site at base: the pages of targets, a 404 for every page
    of removed and for a path no module takes; with manifest, the SHA-256 of
    the served modules.yml."""
    base = base.rstrip("/")
    pages = pages_of(modules)
    if manifest is not None:
        served = hashlib.sha256(fetch(f"{base}/modules.yml")).hexdigest()
        if served != manifest.get("modules.yml"):
            raise ValueError(f"{base}/modules.yml is not the one of this build")

    def url(package):
        return f"{base}/{package[len(host):].lstrip('/')}?go-get=1"

    def one(package):
        try:
            html = fetch(url(package)).decode("utf-8")
        except HTTPError as error:
            raise ValueError(f"{package}: {url(package)} answered {error.code}") from error
        verify(html, package, modules, pages)

    with ThreadPoolExecutor(max_workers=16) as pool:
        futures = [pool.submit(one, package) for package in targets]
        # pages of the previous deployment that this one no longer serves
        futures += [pool.submit(gone, url(package)) for package in removed]
        futures.append(pool.submit(gone, url(probe(modules, host))))
        for future in futures:
            future.result()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("directory", nargs="?", type=Path, default=ROOT / "_site")
    parser.add_argument("--root", type=Path, default=ROOT, help="catalog checkout with hugs.json and modules/")
    parser.add_argument("--manifest", type=Path,
                        help="the manifest of the build (hugs.mjs build --manifest); "
                             "required for a directory and for --url --packages")
    parser.add_argument("--url", help="check the live site at this HTTPS URL instead of a directory")
    parser.add_argument("--module", action="append", help="limit --url checks to this module (repeatable)")
    parser.add_argument("--packages", action="store_true",
                        help="with --url and --manifest, check every import page of the build")
    parser.add_argument("--previous", metavar="REV",
                        help="with --url --packages, require 404 for pages the catalog at REV had and this one has not")
    parser.add_argument("--attempts", type=int, default=1, help="with --url, tries before failing")
    parser.add_argument("--delay", type=int, default=30, help="with --url, seconds between tries")
    args = parser.parse_args()
    if (args.module or args.packages or args.attempts != 1) and not args.url:
        parser.error("--module, --packages and --attempts require --url")
    if args.previous and (not args.packages or args.module):
        parser.error("--previous requires --packages and no --module")
    if args.packages and args.module:
        parser.error("--packages checks every import page of the build: drop --module")
    if args.attempts < 1 or args.delay < 0:
        parser.error("--attempts must be at least 1 and --delay not negative")
    if (not args.url or args.packages) and not args.manifest:
        parser.error("--manifest is required for a directory and for --url --packages")
    site, modules = site_of(args.root), entries(args.root)
    host = urlsplit(site).hostname
    files = read_manifest(args.manifest, site) if args.manifest else None
    if not args.url:
        local(args.directory, modules, files, host)
        return
    if not args.url.startswith("https://"):
        parser.error("--url must use HTTPS")
    for module in args.module or []:
        if module not in modules:
            parser.error(f"Unknown module: {module}")
    if args.packages:
        targets = sorted(page_paths(files, host))
        outside = sorted(set(targets) - set(pages_of(modules)))
        if outside:
            raise ValueError(f"Pages of the manifest outside the catalog: {', '.join(outside[:10])}")
        missing = sorted(set(pages_of(modules)) - set(targets))
        if missing:
            raise ValueError(f"Import paths without a page in the manifest: {', '.join(missing[:10])}")
    else:
        targets = sorted(set(args.module or modules))
    removed = []
    if args.previous:
        removed = sorted(set(pages_of(previous_entries(args.root, args.previous))) - set(pages_of(modules)))
        print(f"{len(removed)} pages of {args.previous[:12]} must be gone")
    for attempt in range(1, args.attempts + 1):
        try:
            remote(args.url, targets, modules, host, manifest=files if args.packages else None, removed=removed)
            break
        except (OSError, ValueError) as error:
            if attempt == args.attempts:
                raise
            print(f"Attempt {attempt}/{args.attempts}: {error}; retrying in {args.delay}s", file=sys.stderr)
            time.sleep(args.delay)
    print(f"Verified HTTPS discovery for {len(targets)} {'pages' if args.packages else 'modules'}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
