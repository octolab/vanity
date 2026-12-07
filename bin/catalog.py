#!/usr/bin/env python3
"""The judge of what publishers wrote to go.octolab.org since the last deployment.

Commands:
  check     the rules for what a publisher wrote (--untrusted, --untrusted-from,
            --transitions-from; see README, "Security model"): an entry is not
            deleted and keeps its repository and name, a card keeps its place
            and its repository_id, a file of version names its own tag and the
            repository of its record, and goes only with the card of a module
            that is no longer public.
  paths     the rule of the showcase for the paths of modules and packages
            under the host of hugs.json: no segment longer than 100 bytes and
            no path longer than 400, no first segment that takes a name kept
            free at the root of the site, compared without regard to case;
            with --manifest FILE (of the build of Hugs) also no first segment
            that takes a file or folder Hugs writes for itself there.
  progress  how many modules publish themselves and which still sit on seeds
            (version null, dumped from the submodules); --summary FILE appends
            it as Markdown, e.g. to $GITHUB_STEP_SUMMARY.

The form of every record, the invariants of modules/, the agreement of the
records and the admission by PUB_VANITY as they stand are the check of
vanity-action (`vanity-action vet`), which runs before this one; this file
judges how the records changed, commit by commit.

The standard library only. The deploy gate runs this file as it is at the last
deployed revision, so keep it self-contained and keep --root explicit there.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

COMMIT = re.compile(r"[0-9a-f]{40}")
ENTRY_PATH = re.compile(r"modules/(.+)\.json")
# a card of contract 1 and its picture: catalog/<name>/index.json, thumb.png
CARD_PATH = re.compile(r"catalog/([a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*)/(index\.json|thumb\.png)")
# a file of version: history/<name>/<tag>.json, one per version
HISTORY_PATH = re.compile(r"history/([a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*)/"
                          r"(v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))\.json")
OPEN = "modules/<module path>.json, catalog/<name>/{index.json,thumb.png} and history/<name>/<tag>.json"
# file systems cap a name at 255 bytes; leave room for what a build adds
MAX_SEGMENT, MAX_PATH = 100, 400
# names at the root of the site no module path may take. Hugs writes none of
# them, so no manifest of a build names them; Pages, crawlers and links to the
# earlier site of this host ask for them. The names Hugs writes for itself
# come from the manifest of the build (paths --manifest), not from this list;
# it adds the collisions that differ only in case: one in the same case is
# refused by the check of Hugs itself
RESERVED = ("404", "icon.svg", "index.txt", "og.png", "robots.txt", "sitemap.xml")


def entry_path(module):
    return f"modules/{module}.json"


def read_entry(raw):
    """The entry in raw (bytes): a JSON object with a string name, module and
    repository, or None. Its whole form is the check of vanity-action; the
    judge reads only what ties an entry to its repository and its name."""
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


def git_show(root, rev, path):
    """Bytes of path at rev, or None if it does not exist there."""
    result = subprocess.run(
        ["git", "-C", str(root), "cat-file", "blob", f"{rev}:{path}"],
        capture_output=True,
    )
    return result.stdout if result.returncode == 0 else None


def card_identity(raw, path):
    """(repository_id, project.name) of a card's bytes, or a problem. The form of
    a card is the contract's, checked by vanity-action; this reads only what
    ties a card to its repository and its place."""
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None, f"{path}: not JSON"
    project = value.get("project") if isinstance(value, dict) else None
    name = project.get("name") if isinstance(project, dict) else None
    if CARD_PATH.fullmatch(path).group(1) != name:
        return None, f"{path}: project.name is not {CARD_PATH.fullmatch(path).group(1)}"
    return (value.get("repository_id"), name), None


def admitted():
    """{name: repository_id} of PUB_VANITY, the owner's admission of publishers,
    which the gate passes in the environment; {} without it."""
    try:
        value = json.loads(os.environ.get("PUB_VANITY") or "{}")
    except ValueError:
        return {}
    return {k: v for k, v in value.items() if isinstance(v, int)} if isinstance(value, dict) else {}


def untrusted_card(root, path, transitions):
    """A card a publisher or describe wrote. It may come and go (describe drops
    the card of a module that is no longer public); it keeps the repository it
    describes: describe finds a repository by repository_id, so another id
    would bring another repository's texts onto this module.

    When PUB_VANITY (the owner's registry) names the card, the card as
    it is now has the id admitted for the name: that is also the one way to a
    new id (a repository made again under the same full_name). A name the
    registry does not hold (a derived card needs no admission) may keep its
    card, be rewritten or deleted, but gets no new card from a publisher.
    Without a registry every id the card had, before or after each
    transition, now, and in its last version in history (a deletion deployed
    in between included), is one and the same."""
    errors = []
    current = Path(root) / path
    if current.is_symlink():
        return [f"{path}: a symbolic link"]
    if not path.endswith("/index.json"):
        return errors
    seen = []
    if current.is_file():
        now, problem = card_identity(current.read_bytes(), path)
        if problem:
            errors.append(problem)
        else:
            seen.append((now[0], "now"))
    for commit, changed in transitions:
        if changed != path:
            continue
        where = f"{path} in {commit[:12]}"
        after, before = git_show(root, commit, path), git_show(root, f"{commit}^", path)
        if after is not None:
            now, problem = card_identity(after, path)
            if problem:
                errors.append(f"{where}: {problem.split(': ', 1)[1]}")
                continue
            seen.append((now[0], commit[:12]))
        if before is not None:
            then, problem = card_identity(before, path)
            if problem:
                if after is not None:
                    errors.append(f"{where}: the card before it is invalid; a maintainer must change it")
                continue
            seen.append((then[0], f"{commit[:12]}^"))
    name = CARD_PATH.fullmatch(path).group(1)
    gate = admitted()
    # where the card comes from before these transitions: its last version in
    # history, also when a deployed commit deleted it since
    created = [c for c, ch in transitions if ch == path and git_show(root, f"{c}^", path) is None]
    earlier = None
    for commit in created:
        found = last_version(root, f"{commit}^", path)
        if found is not None:
            earlier = (found, f"before {commit[:12]}")
    if name in gate:
        # the one change of id there is: the repository was made again under
        # the same full_name and the owner moved PUB_VANITY to it. Only the
        # card as it is now: a commit in the range may still hold the old id
        # (describe wrote it before the owner moved the registry)
        written = [(i, w) for i, w in seen if w == "now"]
        if any(i != gate[name] for i, _ in written):
            errors.append(f"{path}: repository_id is not {gate[name]}, the one PUB_VANITY admits for {name}")
    elif gate and created and earlier is None:
        # publish writes a card only for an admitted name, describe only from
        # a card it has or from the registry: a new card outside it is no one's
        errors.append(f"{path}: a new card of a name PUB_VANITY does not admit")
    else:
        if earlier is not None and earlier[0] is not None:
            seen.append(earlier)
        if len({str(i) for i, _ in seen}) > 1:
            errors.append(f"{path}: a publisher may not change repository_id "
                          f"({', '.join(sorted({str(i) for i, _ in seen}))} in {', '.join(w for _, w in seen)}); "
                          "a maintainer writes the card with the new id, or the owner admits it in PUB_VANITY")
    return errors


def last_version(root, rev, path):
    """The repository_id of the last version of a card at rev or before it
    (None for a card that never was), read past a deletion: a card deleted
    and deployed keeps its identity for the publishers."""
    log = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%H", rev, "--", path],
                         capture_output=True, text=True)
    commit = log.stdout.strip() if log.returncode == 0 else ""
    if not COMMIT.fullmatch(commit):
        return None
    raw = git_show(root, commit, path)
    if raw is None:  # deleted in that commit: the version before it
        raw = git_show(root, f"{commit}^", path)
    if raw is None:
        return None
    identity, problem = card_identity(raw, path)
    return identity[0] if identity else None


def untrusted_history(root, path, transitions):
    """A file of version a publisher wrote: it names its own tag and
    the repository of the record: the id PUB_VANITY admits for the name, or
    without it the id of the card as it is now.

    It stays, with one exception: a module that is no longer public loses its
    card, and the contract holds every file of version to a card, so its
    history goes with it. A publisher may delete a file of version only when
    the entry of the name is now private, the name has no card now, and the
    file deleted was of the same repository (the id PUB_VANITY admits, or
    the card's before the commit). Revocation of a public module is a push of
    the maintainer."""
    name, tag = HISTORY_PATH.fullmatch(path).groups()
    current = Path(root) / path
    if current.is_symlink():
        return [f"{path}: a symbolic link"]
    gate = admitted()
    for commit, changed in transitions:
        if changed == path and git_show(root, commit, path) is None:
            problem = gone_private(root, name, commit, git_show(root, f"{commit}^", path), gate)
            if problem:
                return [f"{path} in {commit[:12]}: a publisher may not delete a file of version: {problem}"]
    if not current.is_file():
        problem = gone_private(root, name, None, None, gate)
        return [f"{path}: a publisher may not delete a file of version: {problem}"] if problem else []
    try:
        value = json.loads(current.read_bytes())
    except (UnicodeDecodeError, ValueError, RecursionError):
        return [f"{path}: not JSON"]
    if not isinstance(value, dict) or value.get("tag") != tag:
        return [f"{path}: tag is not {tag}"]
    if name in gate:
        want, whose = gate[name], "the one PUB_VANITY admits"
    else:
        card = Path(root) / "catalog" / name / "index.json"
        identity, problem = card_identity(card.read_bytes(), f"catalog/{name}/index.json") if card.is_file() else (None, "none")
        if problem:
            return [f"{path}: no valid record catalog/{name}/index.json to hold it to"]
        want, whose = identity[0], "the record's"
    if value.get("repository_id") != want:
        return [f"{path}: repository_id is not {want}, {whose} for {name}"]
    return []


def gone_private(root, name, commit, before, gate):
    """Why the history of name may not go, or None: in the state the deletion
    left (commit, or the checkout as it is now when commit is None) the entry
    of the name is private and the name has no card, and the file deleted in
    commit (its bytes before) was of the repository of the name. Each
    deletion is judged in its own commit: a module may go private and come
    back public between two deployments."""
    entry = next((e for e in entries(root) if e["name"] == name), None)
    if entry is None:
        return "no entry of the name"
    card = f"catalog/{name}/index.json"
    if commit is None:
        visibility, has_card = entry.get("visibility"), (Path(root) / card).exists()
    else:
        raw = git_show(root, commit, entry_path(entry["module"]))
        then = read_entry(raw) if raw is not None else None
        if then is None or then.get("name") != name:
            return f"no entry of the name in {commit[:12]}"
        visibility, has_card = then.get("visibility"), git_show(root, commit, card) is not None
    if visibility == "public":
        return "the module is public (revocation is the maintainer's)"
    if has_card:
        return f"{card} is still there"
    if commit is None:
        return None
    try:
        old = json.loads(before) if before is not None else None
    except (UnicodeDecodeError, ValueError, RecursionError):
        old = None
    if not isinstance(old, dict):
        return "the file before it is not a file of version"
    if name in gate:
        want = gate[name]
    else:
        card = git_show(root, f"{commit}^", f"catalog/{name}/index.json")
        identity, problem = card_identity(card, f"catalog/{name}/index.json") if card is not None else (None, "none")
        if problem:
            return f"no card catalog/{name}/index.json before {commit[:12]} to hold it to"
        want = identity[0]
    if old.get("repository_id") != want:
        return f"it was of repository {old.get('repository_id')}, not {want}"
    return None


def check(root, paths=(), transitions=()):
    """Rules for what a publisher (any push not by the maintainer) wrote.

    paths: the paths whose last writer since the last deployment is a
    publisher; each must be an entry that exists now, a card or its picture,
    or a file of version. transitions: (commit, path) for every path such a
    commit changed; the entry must survive the commit and keep the
    repository and name it had in the commit's parent; a card keeps its
    repository_id.
    """
    root = Path(root)
    errors = []
    for path in paths:
        if CARD_PATH.fullmatch(path):
            errors += untrusted_card(root, path, transitions)
            continue
        if HISTORY_PATH.fullmatch(path):
            errors += untrusted_history(root, path, transitions)
            continue
        if not ENTRY_PATH.fullmatch(path):
            errors.append(f"{path}: a publisher may change {OPEN} only")
            continue
        current = root / path
        if current.is_symlink() or not current.is_file():
            errors.append(f"{path}: a publisher may not delete an entry")
            continue
        if read_entry(current.read_bytes()) is None:
            errors.append(f"{path}: not an entry")
    for commit, path in transitions:
        where = f"{path} in {commit[:12]}"
        if not COMMIT.fullmatch(commit):
            errors.append(f"{where}: not a commit")
            continue
        if CARD_PATH.fullmatch(path):
            if path not in paths:  # judged with the paths above
                errors += untrusted_card(root, path, [(commit, path)])
            continue
        if HISTORY_PATH.fullmatch(path):
            if path not in paths and git_show(root, commit, path) is None:
                errors.append(f"{where}: a publisher may not delete a file of version")
            continue
        if not ENTRY_PATH.fullmatch(path):
            errors.append(f"{where}: a publisher may change {OPEN} only")
            continue
        after = git_show(root, commit, path)
        if after is None:
            errors.append(f"{where}: a publisher may not delete an entry")
            continue
        value = read_entry(after)
        if value is None:
            errors.append(f"{where}: not an entry")
            continue
        if path != entry_path(value["module"]):
            errors.append(f"{where}: the entry of {value['module']} belongs in {entry_path(value['module'])}")
            continue
        before = git_show(root, f"{commit}^", path)
        if before is None:
            continue
        previous = read_entry(before)
        if previous is None:
            errors.append(f"{where}: the entry before it is invalid; a maintainer must change it")
            continue
        for key in ("repository", "name"):
            if previous[key] != value[key]:
                errors.append(
                    f"{where}: a publisher may not change {key} "
                    f"({previous[key]} -> {value[key]}); a maintainer moves it"
                )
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
    c = sub.add_parser("check", help="judge what publishers wrote since the last deployment")
    c.add_argument("--untrusted", action="append", default=[], metavar="PATH",
                   help="a path whose last writer is a publisher (repeatable)")
    c.add_argument("--untrusted-from", type=Path, metavar="FILE",
                   help="read more such paths from FILE, one per line")
    c.add_argument("--transitions-from", type=Path, metavar="FILE",
                   help="read <commit> TAB <path> lines: what each publisher commit changed")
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

    paths = list(args.untrusted)
    if args.untrusted_from:
        paths += [line for line in args.untrusted_from.read_text().splitlines() if line]
    transitions = []
    if args.transitions_from:
        for line in args.transitions_from.read_text().splitlines():
            if line:
                commit, _, path = line.partition("\t")
                transitions.append((commit, path))
    errors = check(args.root, paths, transitions)
    if errors:
        report(errors)
        raise SystemExit(1)
    print(f"Judged {len(paths)} publisher-written paths, {len(transitions)} publisher changes")


if __name__ == "__main__":
    main()
