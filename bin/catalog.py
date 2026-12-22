#!/usr/bin/env python3
"""The rules of go.octolab.org for its records that vanity-action does not hold.

Commands:
  paths     the rule of the showcase for the paths of modules and packages
            under the host of hugs.json: no segment longer than 100 bytes and
            no path longer than 400, no first segment that takes a name kept
            free at the root of the site, compared without regard to case;
            with --manifest FILE (of the build of Hugs) also no first segment
            that takes a file or folder Hugs writes for itself there.
  progress  how many modules publish themselves and which still sit on seeds
            (version null, dumped from the submodules); --summary FILE appends
            it as Markdown, e.g. to $GITHUB_STEP_SUMMARY.

The form of every record, the invariants of modules/ and the agreement of the
records, one module name to one repository_id among them, are the check of
vanity-action (`vanity-action vet`), which runs before this one. Both read the
tree as it is, not who wrote it: the admission of publishers is the publish of
vanity-action, not a check of this showcase.

The standard library only.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

# file systems cap a name at 255 bytes; leave room for what a build adds
MAX_SEGMENT, MAX_PATH = 100, 400
# names at the root of the site no module path may take. Hugs writes none of
# them, so no manifest of a build names them; Pages, crawlers and links to the
# earlier site of this host ask for them. The names Hugs writes for itself
# come from the manifest of the build (paths --manifest), not from this list;
# it adds the collisions that differ only in case: one in the same case is
# refused by the check of Hugs itself
RESERVED = ("404", "icon.svg", "index.txt", "og.png", "llms.txt", "robots.txt", "sitemap.xml")


def entry_path(module):
    return f"modules/{module}.json"


def read_entry(raw):
    """The entry in raw (bytes): a JSON object with a string name, module and
    repository, or None. Its whole form is the check of vanity-action."""
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or not all(isinstance(value.get(k), str) for k in ("name", "module", "repository")):
        return None
    return value


def entries(root):
    """The entries under root/modules that read as entries, by module path."""
    found = []
    base = Path(root) / "modules"
    for item in sorted(base.rglob("*.json")) if base.is_dir() else []:
        if item.is_symlink() or not item.is_file():
            continue
        value = read_entry(item.read_bytes())
        if value is not None:
            found.append(value)
    return sorted(found, key=lambda e: e["module"])


def host_of(root):
    """The host of the site of the showcase, from its hugs.json."""
    try:
        site = json.loads(Path(root, "hugs.json").read_text(encoding="utf-8"))["site"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError(f"{root}/hugs.json: no site of the showcase ({error})") from error
    if not isinstance(site, str) or not re.fullmatch(r"https://[a-z0-9.-]+", site):
        raise ValueError(f"{root}/hugs.json: site {site!r} is not https://<host>")
    return site[len("https://"):]


def own_names(manifest, site, found):
    """The first segments of the files and folders a build wrote for itself,
    lowercased: those of its manifest that no import path of found takes."""
    try:
        data = json.loads(Path(manifest).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"{manifest}: not a manifest of a build: {error}") from error
    if not isinstance(data, dict):
        raise ValueError(f"{manifest}: not a manifest of a build")
    host = site[len("https://"):]
    taken = {(e["module"] + p)[len(host):].lstrip("/").split("/")[0]
             for e in found for p in (e.get("packages") or [""]) if isinstance(p, str)}
    names = set()
    for address in data:
        if not isinstance(address, str) or not address.startswith(site + "/"):
            raise ValueError(f"{manifest}: {address!r} is not an address of {site}")
        first = address[len(site) + 1:].split("/")[0]
        if first not in taken:
            names.add(first.lower())
    return names


def reserved_problem(path, host, own=frozenset()):
    """Why an import path under host may not be one, or None: a segment or the
    path too long for a file system, or a first segment that takes a name kept
    free at the root of the site, without regard to case, as a Mac builds on
    a file system that ignores case."""
    if path != host and not path.startswith(host + "/"):
        return f"{path} is not under {host}"
    segments = path[len(host):].lstrip("/").split("/")
    if any(len(s.encode()) > MAX_SEGMENT for s in segments) or len(path.encode()) > MAX_PATH:
        return f"a path segment is longer than {MAX_SEGMENT} bytes or the path longer than {MAX_PATH}"
    first = segments[0].lower()
    if first and (first in RESERVED or first in own):
        return f"/{segments[0]} takes a name the site keeps at its root, not a module path"
    return None


def path_problems(root, own=frozenset()):
    """The problems of the paths of every entry and its packages."""
    host = host_of(root)
    errors = []
    for e in entries(root):
        packages = e.get("packages") if isinstance(e.get("packages"), list) else [""]
        for p in packages:
            problem = reserved_problem(e["module"] + p if isinstance(p, str) else e["module"], host, own)
            if problem and f"{entry_path(e['module'])}: {problem}" not in errors:
                errors.append(f"{entry_path(e['module'])}: {problem}")
    return errors


def progress(found):
    """(published, total, seeds): a seed is an entry no release has written yet
    (version null, dumped from the submodules); a release displaces it."""
    seeds = sorted(e["name"] for e in found if e.get("version") is None)
    return len(found) - len(seeds), len(found), seeds


def progress_text(found):
    published, total, seeds = progress(found)
    line = f"Self-published: {published} of {total} modules; on seeds: {len(seeds)}"
    return line + (f" ({', '.join(seeds)})" if seeds else "")


def progress_summary(found):
    """The same as Markdown for a job summary."""
    published, total, seeds = progress(found)
    out = ["### Catalog: self-publishing", "",
           f"**{published} of {total}** modules publish themselves; **{len(seeds)}** still on seeds (`version: null`)."]
    if seeds:
        out += ["", ", ".join(f"`{name}`" for name in seeds)]
    return "\n".join(out) + "\n"


def report(errors, warning=False):
    """Print errors (or warnings); on GitHub Actions as escaped ::error:: (::warning::) commands."""
    actions = os.environ.get("GITHUB_ACTIONS") == "true"
    for error in errors:
        if actions:
            error = error.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            print(f"::{'warning' if warning else 'error'}::{error}", file=sys.stderr)
        else:
            print(f"warning: {error}" if warning else error, file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="catalog checkout (default: the one holding this file)")
    sub = parser.add_subparsers(dest="command", required=True)
    pa = sub.add_parser("paths", help="the rule of the showcase for the paths of modules and packages")
    pa.add_argument("--manifest", type=Path, metavar="FILE",
                    help="the manifest of the build of Hugs: its own names at the root are kept free too")
    pr = sub.add_parser("progress", help="how many modules publish themselves, which are still seeds")
    pr.add_argument("--summary", type=Path, metavar="FILE",
                    help="also append it as Markdown to FILE, e.g. $GITHUB_STEP_SUMMARY")
    args = parser.parse_args()

    if args.command == "paths":
        try:
            found = entries(args.root)
            own = own_names(args.manifest, f"https://{host_of(args.root)}", found) if args.manifest else frozenset()
            errors = path_problems(args.root, own)
        except ValueError as error:
            errors = [str(error)]
        if errors:
            report(errors)
            raise SystemExit(1)
        print(f"Checked the paths of {len(found)} entries" + (f" against {len(own)} names of the build" if args.manifest else ""))
        return

    if args.command == "progress":
        found = entries(args.root)
        if not found:
            report([f"{args.root}: no entries under modules/"])
            raise SystemExit(1)
        print(progress_text(found))
        if args.summary:
            with args.summary.open("a", encoding="utf-8") as f:
                f.write(progress_summary(found))
        return


if __name__ == "__main__":
    main()
