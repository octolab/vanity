#!/usr/bin/env python3
"""The site of go.octolab.org, built from the records of vanity-action.

Commands:
  build OUT   render the site into OUT: the import pages of bin/catalog.py,
              the catalog page at / and a page per public module, laid out
              as bin/hub.css lays them out, verified with bin/verify.py before it replaces OUT.
  pinned      read paths of records on stdin, print those of the pinned
              schema for cue vet; warn of the newer ones (make validate).

Inputs, all in the checkout; nothing is asked of another service:
  --root DIR      the checkout: modules/ (entry schema 1);
  --cards DIR     the records cards/<name>/index.json (+ thumb.png) that
                  vanity-action writes, profiles published and derived, with
                  the neighbours the publisher passed in `neighbors`
                  (default: ROOT/cards);
  --history DIR   one file per version, history/<name>/<tag>.json: the
                  day a version appeared here, its releases block and the
                  commands that install it (default: ROOT/history);
  --revoked DIR   revoked/<name>.json, a module the owner revoked: its
                  entry stays for the import path, the site does not show it
                  (default: ROOT/revoked).

Nothing is read over the network, neither the neighbours' hubs nor the
chronology, nor the tags or the git history of this hub.

The values of the core are shown as the records carry them: this file
never derives or corrects one. The commands and the packages of a module
too: a card carries its link (the page and the go install or go get
commands) and its packages, a file of version the commands of that version,
and the module pages and the catalog page show them as they are; a record
without them shows none. The import pages of bin/catalog.py keep their own
go get of a package. What it does on null (the name for a missing
title, 📦 for a missing emoji, a section for no theme) stays on the page and
goes into no record. An axis value outside the dictionaries is shown as it is.
The standard library only.
"""

import argparse
import calendar
import html
import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog  # noqa: E402

E = html.escape
HOST = catalog.HOST
CATALOG = "octolab/vanity"
SITE = f"https://{HOST}"
ASSETS = "_hub"
CSS = Path(__file__).with_name("hub.css")
WINDOW = 180 * 86400

# Site copy: the labels of the dictionaries of version 1 of the schema, their
# colours and the line under a family. Written by hand, by design.
THEMES = {
    "agents": ("Agents", "--t-agents"),
    "dev-workflow": ("Developer workflow", "--t-dev"),
    "knowledge": ("Knowledge", "--t-know"),
    "productivity": ("Productivity", "--t-prod"),
    "go-toolkit": ("Go toolkit", "--t-go"),
    "platform": ("Platform", "--t-platform"),
    None: ("Other", "--muted"),
}
THEME_ORDER = list(THEMES)
FAMILIES = {
    "tact": ("Tact", "Time and tasks, one timeline."),
    "sparkle": ("Sparkle", "A personal development framework and its tools."),
    "hugs": ("Hugs", "Services of a personal platform: forms, paywall, identity."),
    "lifeos": ("LifeOS", "The operating system of a life."),
}
SECTIONS = (
    ("install", ("cli", "service", "app"), "Install", "cli · service · app — go install, brew or a script"),
    ("import", ("library",), "Import", "library — go get, docs on pkg.go.dev"),
    ("start", ("template",), "Start from", "template — a new module, tool or service"),
)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class Log:
    def __init__(self):
        self.lines = []

    def warn(self, text):
        self.lines.append(text)
        print(f"warning: {text}", file=sys.stderr)


# ---------------------------------------------------------------- inputs


def parse_time(v):
    """Unix time of an RFC 3339 UTC time to the second (#Time), or None."""
    if not is_time(v):
        return None
    return calendar.timegm(time.strptime(v, "%Y-%m-%dT%H:%M:%SZ"))


def day(stamp):
    if not stamp:
        return None
    t = time.gmtime(stamp)
    return f"{t.tm_mday} {MONTHS[t.tm_mon - 1]} {t.tm_year}"


def read_json(path, where, log):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as err:
        log.warn(f"{where}: not JSON ({err}); set aside")
        return None


def read_cards(directory, entries, log):
    """{name: record}: the records of vanity-action, as they are. A record that
    is not JSON or names no module of the hub is set aside with a warning."""
    cards = {}
    if directory is None or not Path(directory).is_dir():
        return cards
    names = {e["name"]: e for e in entries}
    for path in sorted(Path(directory).rglob("index.json")):
        name = path.parent.relative_to(directory).as_posix()
        record = read_json(path, f"cards/{name}/index.json", log)
        if record is None:
            continue
        if name not in names:
            log.warn(f"cards/{name}/index.json: no entry under modules/ is named {name}; set aside")
            continue
        if not isinstance(record, dict) or not isinstance(record.get("project"), dict):
            log.warn(f"cards/{name}/index.json: no project block; set aside")
            continue
        # a card of a newer schema passed no check of this hub (CONTRACT §7
        # leaves it out with "update the pin"): none of its fields is read
        if record.get("schema") != 1:
            log.warn(f"cards/{name}/index.json: schema {record.get('schema')!r}, this hub reads 1; "
                     "set aside until the pin is updated")
            continue
        record["_dir"] = path.parent
        cards[name] = record
    return cards


def read_history(directory, entries, cards, log):
    """{name: {tag: file}}: the files of versions history/<name>/<tag>.json.
    The check of the hub holds them to the schema; the site reads
    the fields it shows and sets aside, with a warning, a file of another
    tag than its name, of another repository than the record, or of a
    newer schema. The files of a private module are not read."""
    found = {}
    if directory is None or not Path(directory).is_dir():
        return found
    names = {e["name"]: e for e in entries}
    for path in sorted(Path(directory).rglob("*.json")):
        name, tag = path.parent.relative_to(directory).as_posix(), path.stem
        where = f"history/{name}/{path.name}"
        if name not in names:
            log.warn(f"{where}: no entry under modules/ is named {name}; set aside")
            continue
        if names[name]["visibility"] != "public":
            continue
        value = read_json(path, where, log)
        if value is None:
            continue
        if not isinstance(value, dict) or value.get("schema") != 1:
            log.warn(f"{where}: not a file of version of schema 1; set aside")
            continue
        if value.get("tag") != tag or not catalog.full(catalog.VERSION, tag):
            log.warn(f"{where}: its tag is {value.get('tag')!r}; set aside")
            continue
        card = cards.get(name)
        if card is not None and value.get("repository_id") != card.get("repository_id"):
            log.warn(f"{where}: repository_id {value.get('repository_id')!r}, the record has "
                     f"{card.get('repository_id')!r}; set aside")
            continue
        found.setdefault(name, {})[tag] = value
    return found


def read_revoked(directory, entries, log):
    """{name}: the modules revoked by the owner: revoked/<name>.json
    beside an entry that stays so that its import path resolves for those who
    depend on it. Such a module is not shown: no row, no page of its own; its
    import pages keep answering the go command. The check of the hub holds
    the file to #Revoked; the site reads its name only."""
    found = set()
    if directory is None or not Path(directory).is_dir():
        return found
    names = {e["name"] for e in entries}
    for path in sorted(Path(directory).rglob("*.json")):
        name = path.relative_to(directory).as_posix().removesuffix(".json")
        if name not in names:
            log.warn(f"revoked/{name}.json: no entry under modules/ is named {name}; set aside")
            continue
        found.add(name)
    return found


def owner_name(url):
    return url.removeprefix("https://github.com/")


# The types of the common core of hub records, as schema/vanity.cue has them,
# written again here (no hub imports another's code): a neighbour's fact is
# shown only when it passes them.
URL = re.compile(r"https://[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:[0-9]+)?([/?#][A-Za-z0-9._~:/?#@!$&()*+,;=%-]*)?")
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")  # \d of RE2 is ASCII
INSTALL_ID = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
NOT_LINE = re.compile("[\x00-\x1f\x7f-\x9f   -     　]")


def is_line(v):
    return isinstance(v, str) and v != "" and v[0] != " " and v[-1] != " " and "  " not in v and not NOT_LINE.search(v)


TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
VALUE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def is_tag(v):
    """#Tag of the schema: a stable version, vX.Y.Z."""
    return isinstance(v, str) and TAG.fullmatch(v) is not None


def is_skills(v):
    """[#Value, ...#Value] & list.UniqueItems(): names of skills, at least one, each once."""
    return (isinstance(v, list) and bool(v) and all(isinstance(x, str) and VALUE.fullmatch(x) for x in v)
            and len(set(v)) == len(v))


def is_time(v):
    """#Time: RFC 3339 as Go's time.Parse reads it, UTC to the second. Year 0
    is valid there (and a leap year); the second 60 is not."""
    if not (isinstance(v, str) and TIME.fullmatch(v)):
        return False
    y, mo, d, h, mi, s = (int(x) for x in re.findall(r"[0-9]+", v))
    leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
    days = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return 1 <= mo <= 12 and 1 <= d <= days[mo - 1] and h < 24 and mi < 60 and s < 60


def is_url(v):
    return isinstance(v, str) and URL.fullmatch(v) is not None


def is_slogan(v):
    """#Slogan of schema/vanity.cue: a line of at most 48 characters that does
    not end in a single period."""
    return is_line(v) and len(v) <= 48 and not re.search(r"(^|[^.])\.$", v)


def is_install(v):
    return (isinstance(v, list) and all(isinstance(i, dict) and isinstance(i.get("id"), str)
                                        and INSTALL_ID.fullmatch(i["id"]) and is_line(i.get("command"))
                                        for i in v))


def commands_of(install, where, log):
    """The commands of a card's link or of a file of version, as they are:
    [command, ...] of the ids of this channel, go-install and go-get. None
    without install (a record of vanity-action v0.2.1 or older), with a
    warning when it is there and not valid."""
    if install is None:
        return None
    if not is_install(install) or not install:
        log.warn(f"{where}: install is not a list of commands; no command shown")
        return None
    return [i["command"] for i in install if i["id"] in ("go-install", "go-get")]


def packages_of(card, module, where, log):
    """The packages a card lists, full import paths under its module, as
    they are; None without them (a card of vanity-action v0.2.1 or older),
    with a warning when they are there and not valid."""
    value = card.get("packages") if card else None
    if value is None:
        return None
    if not (isinstance(value, list) and all(isinstance(x, str) and (x == module or x.startswith(module + "/"))
                                            and is_line(x) for x in value)):
        log.warn(f"{where}: packages is not a list of the module's packages; none shown")
        return None
    return value


# The neighbours this catalog shows and the facts it takes from each, as
# #Neighbors of schema/vanity.cue declares them. Every other channel and field is
# dropped without a word; a channel declared here and missing is no block.
# brew's life (the commands of an installed package by their role) is kept by
# the schema and not shown.
DECLARED = {
    "brew": {"url": is_url, "install": is_install, "service": lambda v: isinstance(v, bool)},
    "install": {"url": is_url, "install": is_install, "since": is_tag},
    "skills": {"url": is_url, "skills": is_skills},
    "changelog": {"url": is_url, "slogan": is_slogan},
}


def neighbours(record, where, log):
    """{channel: link} of the record's `neighbors`, by the rules of reception:
    an undeclared channel or field is dropped silently; a link
    without a valid url is dropped whole, a bad fact alone, each with a
    warning. Unknown ids of commands are skipped where commands are shown."""
    given = record.get("neighbors") if record else None
    if given is None:
        return {}
    if not isinstance(given, dict):
        log.warn(f"{where}: neighbors is not an object; no neighbours shown")
        return {}
    out = {}
    for channel, checks in DECLARED.items():
        link = given.get(channel)
        if link is None:
            continue
        if not isinstance(link, dict) or not is_url(link.get("url")):
            log.warn(f"{where}: neighbors.{channel} has no valid url; dropped")
            continue
        kept = {}
        for field, ok in checks.items():
            if field not in link:
                continue
            if ok(link[field]):
                kept[field] = link[field]
            else:
                log.warn(f"{where}: neighbors.{channel}.{field} is not valid; dropped")
        out[channel] = kept
    return out


# ---------------------------------------------------------------- the model


def comparable(text):
    """Rule 1 of display: the simple lowercase mapping per code point (the
    first code point of str.lower, as for U+0130), letters and digits only."""
    return "".join(c for c in (ch.lower()[:1] for ch in text) if c.isalnum())


def display(record, links):
    """The rules of display 1-4 of hub records on one record, and in place
    of rules 5 and 6 what the record and its neighbours carry: {description,
    state, whats_new, notes, release}. links: the record's neighbours, as
    neighbours() accepted them."""
    p = record.get("project") or {}
    description, about = p.get("description"), p.get("about")
    if description is not None and (
            (about is not None and comparable(description) == comparable(about))  # rule 1
            or (p.get("title") is None and p.get("kind") != "template")  # rule 2
            or p.get("fork")):  # rule 3
        description = None
    state = "archived" if p.get("archived") else (p.get("status") or "active")  # rule 4
    changelog = links.get("changelog") or {}
    whats_new = record.get("slogan")  # the record's slogan, else the chronology's
    if whats_new is None:
        whats_new = changelog.get("slogan")
    release = (record.get("links") or {}).get("release")
    release = release if is_url(release) else None  # an href is https:// only, whoever wrote it
    return {"description": description, "state": state, "whats_new": whats_new,
            "notes": changelog.get("url"), "release": release}


def semver(tag):
    return tuple(int(x) for x in tag[1:].split("."))


def model(entries, cards, history, log, revoked=frozenset()):
    """One dict per module: what the pages show, computed from the record as it is."""
    stamps = [parse_time(f.get("listed_at")) for vs in history.values() for f in vs.values()]
    latest = max((s for s in stamps if s), default=None)
    out = []
    for e in entries:
        gone = e["name"] in revoked
        public = e["visibility"] == "public" and not gone
        card = cards.get(e["name"]) if public else None
        if gone and (e["name"] in cards or e["name"] in history):
            log.warn(f"{e['name']}: revoked, yet its record or history is still here; not shown")
        if e["visibility"] != "public" and e["name"] in cards:
            log.warn(f"cards/{e['name']}: a record of a private module; not shown")
        p = (card or {}).get("project") or {}
        rid = card.get("repository_id") if card else None
        repository = card.get("repository") if card and card.get("repository") else owner_name(e["repository"])
        if card and repository.lower() != owner_name(e["repository"]).lower():
            log.warn(f"{e['name']}: the record names {repository}, the entry {owner_name(e['repository'])}: "
                     "matched by repository_id")
        stale = bool(card) and card.get("tag") != e["version"]
        if stale:
            log.warn(f"{e['name']}: the record is at {card.get('tag')}, the entry at {e['version']}: "
                     "an outdated derived record; version from the entry")
        files = history.get(e["name"], {}) if public else {}
        if public and e["version"] and e["version"] not in files:
            log.warn(f"{e['name']}: no file of version history/{e['name']}/{e['version']}.json; "
                     "the version is shown without its day")
        # An outdated record belongs to an older tag: its slogan, its
        # release and its neighbours are not about the version on the page
        links = {} if stale or card is None else neighbours(card, f"cards/{e['name']}/index.json", log)
        view = dict(card or {"project": {}})
        if stale or card is None:
            view.update(slogan=None, links={"release": None})
        shown = display(view, links)
        site = p.get("url") if is_url(p.get("url")) else None  # an href is https:// only
        if site and urlsplit(site).hostname == HOST:
            site = None  # the own domain is not a site of the project
        mains = (card or {}).get("main_packages") or []  # of the card's tag, also when it is outdated
        where = f"cards/{e['name']}/index.json"
        releases = []
        for tag, f in files.items():
            notes = f.get("notes") if isinstance(f.get("notes"), dict) else {}
            release = (f.get("links") or {}).get("release") if isinstance(f.get("links"), dict) else None
            releases.append({"tag": tag, "listed": parse_time(f.get("listed_at")),
                             # what is new in that version: its slogan, else the note's
                             "slogan": next((x for x in (f.get("slogan"), notes.get("slogan")) if is_line(x)), None),
                             "href": next((u for u in (notes.get("url"), release) if is_url(u)), None),
                             # the commands of that very version, as its file carries them
                             "install": commands_of(f.get("install"), f"history/{e['name']}/{tag}.json", log) or []})
        if public and e["version"] and e["version"] not in files:
            # a publisher on the old pin wrote no file: the version of
            # the entry still has its line, without a day, a slogan, a link
            # or a command
            releases.append({"tag": e["version"], "listed": None, "slogan": None, "href": None, "install": []})
        # the commands of the module: its card's link, of the card's tag; an
        # outdated card's are of an older tag, so the version of the entry
        # gives them from its file of version, or none is shown
        link = (card or {}).get("link")
        if card is None:
            install = []
        elif stale:
            install = commands_of((files.get(e["version"]) or {}).get("install"),
                                  f"history/{e['name']}/{e['version']}.json", log) or []
        elif link is not None and not (isinstance(link, dict) and is_url(link.get("url"))):
            log.warn(f"{where}: link has no valid url; no command shown")
            install = []
        else:
            install = commands_of((link or {}).get("install"), f"{where}: link", log) or []
        # an outdated card's packages are of an older tag: none shown, as its
        # slogan and its neighbours
        packages = packages_of(card, e["module"], where, log) if public and not stale else None
        releases.sort(key=lambda r: semver(r["tag"]), reverse=True)
        listed = next((r["listed"] for r in releases if r["tag"] == e["version"]), None)
        recent = sum(1 for r in releases if r["listed"] and latest and latest - r["listed"] <= WINDOW)
        m = {
            "e": e, "card": card, "name": e["name"], "module": e["module"], "public": public,
            "rid": rid, "repository": repository,
            "anchor": e["name"] if "/" not in e["name"] and not reserved(e["name"]) else e["module"],
            "page": catalog.page_url(e["module"]),
            "title": p.get("title") or e["name"], "emoji": p.get("emoji") or "📦",
            "about": p.get("about"), "description": shown["description"], "kind": p.get("kind"),
            "theme": p.get("theme"), "family": p.get("family"), "state": shown["state"],
            "fork": p.get("fork"), "upstream": p.get("upstream"), "license": p.get("license"),
            "site": site,
            # the picture is shown when the record names it and the file lies next to it
            "thumb": bool(card and card.get("thumb") and (card["_dir"] / "thumb.png").is_file()),
            "stale": stale, "version": e["version"], "listed": listed, "releases": releases,
            "slogan": shown["whats_new"], "notes": shown["notes"], "release": shown["release"],
            "main": mains, "install": install, "links": links,
            # the packages the card lists, as paths under the module root; none without them
            "packages": [p[len(e["module"]):] for p in packages] if packages is not None else None,
            "k5": recent + 2 * sum(1 for c in ("brew", "install", "skills") if c in links),
            "imp": sum(1 for x in (packages or []) if "internal" not in x[len(e["module"]):].split("/")),
        }
        if gone:
            m["place"] = "revoked"
        elif not public:
            m["place"] = "private"
        elif card is None or not (m["about"] or m["description"]):
            m["place"] = "unlisted"
        elif m["state"] in ("archived", "legacy"):
            m["place"] = "earlier"
        else:
            m["place"] = "catalog"
        m["product"] = (m["place"] == "catalog" and m["kind"] in ("cli", "service", "app") and m["state"] == "active"
                        and site and m["about"] and m["description"] and m["version"])
        # where the row stands: the declared kind; without one, or with a kind
        # outside the sections (shown as it is, as a badge), the catalog's
        # own fallback from a field of its channel, never written anywhere
        m["section"] = next((k for k, kinds, _, _ in SECTIONS if m["kind"] in kinds),
                            "install" if mains else "import")
        out.append(m)
    return out


def reserved(name):
    """Whether the page itself uses `name` as an id: a module
    with such a name is anchored at its module path instead."""
    sections = {k for k, _, _, _ in SECTIONS}
    fixed = {"top", "latest", "products", "catalog", "ecosystems", "earlier", "unlisted", "private", "how", "notes"}
    return (name in fixed | sections or re.fullmatch(r"t\d+", name) is not None
            or name.startswith(tuple(f"{k}-" for k in sections | {"earlier", "family"}))
            or name.endswith("-title") or name.startswith("resolver-"))


def by_activity(m):
    return (m["state"] != "active", -m["k5"], -(m["listed"] or 0), m["name"])


def theme_groups(items):
    groups = {}
    for m in items:
        groups.setdefault(m["theme"], []).append(m)
    # Other last; a theme outside the dictionary after the known ones of its size
    return sorted(groups.items(), key=lambda kv: (kv[0] is None, -len(kv[1]),
                                                  THEME_ORDER.index(kv[0]) if kv[0] in THEMES else len(THEMES),
                                                  kv[0] or ""))


# ---------------------------------------------------------------- pages


def head(title, description, discovery="", extra=""):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
{discovery}<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(description)}">
<link rel="icon" href="/icon.svg">
<link rel="stylesheet" href="/{ASSETS}/style.css">
{extra}</head>
<body>
<header class="nav"><div class="wrap">
  <a class="wordmark" href="/"><span>🤴</span>go.octolab.org</a>
  <nav aria-label="Catalog"><a href="/#products">Products</a><a href="/#install">Install</a><a href="/#import">Import</a><a href="/#start">Start from</a><a href="/#how">How it works</a></nav>
  <button class="theme-btn" type="button" onclick="document.documentElement.classList.toggle('dark')">light / dark</button>
</div></header>
"""


FOOT = """<footer class="wrap"><span>The Go modules of OctoLab at <a href="/">go.octolab.org</a> · <a href="/modules.yml">modules.yml</a></span></footer>
</body>
</html>
"""


def theme_of(theme):
    """(label, colour) of a theme: a value outside the dictionary is shown as
    it is, in the colour of no theme."""
    return THEMES.get(theme) or (theme, "--muted")


def theme_label(m):
    return theme_of(m["theme"])


def badges(m, products=False):
    out = []
    if m["kind"]:
        out.append(f'<span class="badge">{E(m["kind"])}</span>')
    if products and m["theme"]:
        label, var = theme_label(m)
        out.append(f'<span class="badge theme" style="color:var({var})">{E(label.lower())}</span>')
    if m["state"] == "experimental":
        out.append('<span class="badge exp">experimental</span>')
    elif m["state"] != "active":  # legacy, archived, or a status outside the dictionary
        out.append(f'<span class="badge">{E(m["state"])}</span>')
    if m["fork"]:
        out.append(f'<span class="badge">fork{" of " + E(m["upstream"]) if m["upstream"] else ""}</span>')
    if m["family"] and m["family"] != "octolab":
        out.append(f'<span class="badge">{E(m["family"])}</span>')
    if m["version"] and int(m["version"][1:].split(".")[0]) >= 1:
        out.append('<span class="badge">v1+</span>')
    for channel in ("brew", "install", "skills"):
        if channel in m["links"]:
            out.append(f'<a class="badge n" href="{E(m["links"][channel]["url"])}">{channel}</a>')
    if m["packages"] is not None:
        out.append(f'<span class="badge">{m["imp"]} package{"s" if m["imp"] != 1 else ""}</span>')
    return "".join(out)


def version(m):
    if not m["version"]:
        return '<span class="version">not released through the catalog yet</span>'
    href = m["notes"] or m["release"]
    v = f'<a href="{E(href)}">{E(m["version"])}</a>' if href else E(m["version"])
    return f'<span class="version">{v}{" · " + day(m["listed"]) if m["listed"] else ""}</span>'


def commands(m, kind_id):
    """The commands of the card's link, as they are."""
    if m["kind"] == "template":
        return ""  # a template is started from, not installed (Use this template, on its page)
    return "".join(f'<div class="command small">{E(c)}</div>' for c in m["install"])


def link(m):
    return "/" if m["module"] == HOST else m["page"]


def row(m, kind_id):
    line = m["about"] or m["description"] or ""
    return (f'<article class="row" id="{E(m["anchor"])}"><span class="emoji">{E(m["emoji"])}</span><div>'
            f'<h5><a href="{link(m)}">{E(m["title"])}</a>{badges(m)}</h5>'
            + (f'<p>{E(line)}</p>' if line else "")
            + f'<span class="path">{E(m["module"])}</span>{root_versions(m)}</div>'
            f'<div class="row-side">{version(m)}{commands(m, kind_id)}</div></article>')


def root_versions(m):
    """The root module has no page of its own: / is the catalog. Its block of
    versions folds into its row there."""
    if m["module"] != HOST or not m["releases"]:
        return ""
    return (f'<details class="row-versions"><summary>Versions ({len(m["releases"])})</summary>'
            f'<ul class="releases versions">' + "".join(release_line(m, r) for r in m["releases"]) + '</ul></details>')


def cover(m, page=False):
    _, var = theme_label(m)
    if m["thumb"]:
        return (f'<div class="{"page-cover " if page else ""}cover"><img src="/{ASSETS}/thumb/{E(m["name"])}.png" '
                f'alt="" style="width:100%;height:100%;object-fit:cover;border-radius:inherit"></div>')
    return (f'<div class="{"page-cover " if page else ""}cover" '
            f'style="background:color-mix(in srgb,var({var}) 16%,var(--card))">{E(m["emoji"])}</div>')


def main_command(m):
    for channel, kind in (("brew", "brew"), ("install", "curl")):
        found = command_of(m, channel, kind)
        if found:
            return found
    return m["install"][0] if m["install"] else None


def command_of(m, channel, kind):
    """The first command of id `kind` in the neighbour's link; another id is
    skipped (the list of ids is open)."""
    return next((i["command"] for i in m["links"].get(channel, {}).get("install", []) if i["id"] == kind), None)


def product(m, first):
    cmd = main_command(m)
    return (f'<article class="product{" popular" if first else ""}">'
            + ('<span class="popular-tag">MOST ACTIVE</span>' if first else "") + cover(m)
            + f'<div class="product-head"><div><h3><a href="{link(m)}">{E(m["title"])}</a></h3>{version(m)}</div>'
            f'<span class="emoji">{E(m["emoji"])}</span></div><div class="badges">{badges(m, products=True)}</div>'
            f'<p class="tagline">{E(m["about"])}</p><p class="summary">{E(m["description"])}</p>'
            + (f'<div class="command small">{E(cmd)}</div>' if cmd else "")
            + f'<nav class="links"><a href="{E(m["site"])}">{E(urlsplit(m["site"]).hostname)} ↗</a>'
            f'<a href="{catalog.DOCS_URL}{E(m["module"])}">pkg.go.dev</a>'
            f'<a href="https://github.com/{E(m["repository"])}">Repository</a>'
            + (f'<a href="{E(m["notes"])}">Release notes</a>' if m["notes"] else "")
            + (f'<a href="{E(m["release"])}">GitHub release</a>' if m["release"] else "")
            + f'<a href="{m["page"]}">Module page</a><a href="#{E(m["anchor"])}">In the catalog</a></nav></article>')


def home(models, log):
    models = [m for m in models if m["place"] != "revoked"]  # revoked: not shown
    public = [m for m in models if m["public"]]
    released = sorted((m for m in public if m["version"] and m["listed"]), key=lambda m: (-m["listed"], m["name"]))
    products = sorted((m for m in public if m["product"]), key=lambda m: (-m["k5"], -(m["listed"] or 0), m["name"]))
    root = next((m for m in models if m["module"] == HOST), None)
    total = len(models)
    packages = sum(len(m["e"]["packages"]) for m in models)
    out = []
    w = out.append
    w('<main class="wrap">')
    hero = released[:3]
    w('<section class="hero" id="top"><div>')
    if hero:
        h = hero[0]
        w(f'<a class="release-pill" href="#{E(h["anchor"])}">Last release · <b>{E(h["title"])} {E(h["version"])}</b>'
          f' · {day(h["listed"])} ↓</a>')
    w('<p class="eyebrow">THE GO MODULES OF OCTOLAB</p><h1>One import path, <em>two readers.</em></h1>'
      '<p class="hero-lead">Tools, libraries and templates of OctoLab live under <code>go.octolab.org</code>. '
      'Open an import path in a browser and you get the module’s page; the same address tells '
      '<code>go get</code> where the code is.</p>')
    if root and root["install"]:
        w(f'<div class="command">{E(root["install"][0])}</div>')
    w(f'<p class="hero-note">{total} modules · {packages} packages · '
      f'{sum(1 for m in models if m["version"])} released through the catalog · '
      f'{len(public)} public, {total - len(public)} private</p></div>')
    if hero:
        w('<div class="terminal" aria-label="Latest releases">'
          + "".join(f'<input type="radio" name="t" id="t{i + 1}"{" checked" if i == 0 else ""}>' for i in range(len(hero)))
          + '<div class="tabs">' + "".join(f'<label for="t{i + 1}">{E(m["emoji"])} {E(m["title"])}</label>'
                                           for i, m in enumerate(hero)) + '</div><div class="term-body">')
        for i, m in enumerate(hero):
            brew = [x for x in (command_of(m, "brew", "brew"),) if x]
            # the first command of the card's link, as it is; none derived
            first = f'<span class="c">$</span> {E(m["install"][0])}<br>' if m["install"] else ""
            w(f'<div class="pane p{i + 1}">{first}'
              f'<span class="m"># ?go-get=1 → head of the page</span><br><span class="g">&lt;meta name="go-import"</span> '
              f'content="{E(m["module"])} git {E(m["e"]["repository"])}"&gt;<br>'
              + (f'<span class="c">$</span> {E(brew[0])}' if brew else "") + '</div>')
        w('</div></div>')
    w('</section>')
    if released:
        w('<section class="block" id="latest" style="margin-top:28px"><p class="eyebrow">LATEST RELEASES</p><div class="just">'
          + "".join(f'<a class="chip" href="#{E(m["anchor"])}">{E(m["emoji"])} {E(m["title"])} '
                    f'<small>{E(m["version"])} · {day(m["listed"])}'
                    + (f' — {E(m["slogan"])}' if m["slogan"] else "") + '</small></a>' for m in released[:6])
          + '</div></section>')
    empty = '<p class="section-lead">No public module here yet.</p>'
    w('<section class="block" id="products"><div class="section-heading"><p class="eyebrow">01 / PRODUCTS</p>'
      '<h2>Programs with a site of their own.</h2><p class="section-lead">Active programs that released through '
      'the catalog and describe themselves. The frame marks the most active one: releases of the last '
      'half-year and the hubs that list it.</p></div><div class="product-grid">'
      + "".join(product(m, i == 0) for i, m in enumerate(products)) + '</div>'
      + (empty if not products else "") + '</section>')
    w('<section class="block" id="catalog"><div class="section-heading"><p class="eyebrow">02 / THE CATALOG</p>'
      '<h2>What you do with a module, then what it is about.</h2></div>')
    for kind_id, kinds, title, sub in SECTIONS:
        items = [m for m in public if m["place"] == "catalog" and m["section"] == kind_id]
        w(f'<div class="kind-section" id="{kind_id}"><h3>{title} <small>{sub}</small></h3>')
        if not items:
            w(empty + '</div>')
            continue
        groups = theme_groups(items)
        root_first = kind_id == "import"
        order = (lambda m: (not (root_first and m["module"] == HOST), *by_activity(m)))
        if len(groups) == 1:
            w('<div class="rows" style="margin-top:14px">' + "".join(row(m, kind_id) for m in sorted(items, key=order))
              + '</div>')
        else:
            for theme, ms in groups:
                label, var = theme_of(theme)
                w(f'<div class="theme-group" id="{kind_id}-{E(theme or "other")}"><h4 style="color:var({var})">{E(label)} '
                  f'<small>{len(ms)} module{"s" if len(ms) != 1 else ""}</small></h4><div class="rows">'
                  + "".join(row(m, kind_id) for m in sorted(ms, key=order)) + '</div></div>')
        w('</div>')
    w('</section>')
    families = {}
    for m in public:
        if m["place"] in ("catalog", "earlier") and m["family"] in FAMILIES:
            families.setdefault(m["family"], []).append(m)
    bands = sorted(((f, ms) for f, ms in families.items() if len(ms) >= 2), key=lambda kv: (-len(kv[1]), kv[0]))
    if bands:
        w('<section class="block" id="ecosystems"><div class="section-heading"><p class="eyebrow">03 / ECOSYSTEMS</p>'
          '<h2>Modules that work together.</h2></div><div class="eco">'
          + "".join(f'<div id="family-{f}"><h4>{E(FAMILIES[f][0])}</h4><p>{E(FAMILIES[f][1])}</p><div class="badges">'
                    + "".join(f'<a class="chip" href="#{E(m["anchor"])}">{E(m["emoji"])} {E(m["title"])}</a>'
                              for m in sorted(ms, key=by_activity)) + '</div></div>' for f, ms in bands)
          + '</div></section>')
    earlier = [m for m in public if m["place"] == "earlier"]
    if earlier:
        groups = theme_groups(earlier)
        w('<section class="block" id="earlier"><div class="section-heading"><p class="eyebrow">04 / EARLIER</p>'
          '<h2>Utilities and services of earlier years.</h2><p class="section-lead">Still resolvable under their '
          'import paths; go get takes the latest tag or commit of the repository.</p></div>'
          f'<details class="earlier"><summary>{len(earlier)} modules in {len(groups)} themes</summary>'
          + "".join(f'<div class="theme-group" id="earlier-{E(t or "other")}"><h4 style="color:var({theme_of(t)[1]})">'
                    f'{E(theme_of(t)[0])}</h4><div class="rows">'
                    + "".join(row(m, "earlier") for m in sorted(ms, key=by_activity)) + '</div></div>'
                    for t, ms in groups)
          + '</details></section>')
    unlisted = sorted((m for m in public if m["place"] == "unlisted"), key=lambda m: (-(m["listed"] or 0), m["module"]))
    if unlisted:
        w('<section class="block" id="unlisted"><div class="section-heading"><p class="eyebrow">NOT DESCRIBED YET</p>'
          f'<h2>{len(unlisted)} published, not described yet.</h2><p class="section-lead">Their pages and '
          '<code>go get</code> work; the description arrives with the record of the module.</p></div>'
          '<div class="rows">' + "".join(row(m, "unlisted") for m in unlisted) + '</div></section>')
    private = [m for m in models if not m["public"]]
    if private:
        w('<section class="block" id="private"><div class="private"><div><p class="eyebrow">PRIVATE MODULES</p>'
          f'<h2>{len(private)} more, for those with access.</h2><p>Their import paths resolve here like any other, '
          'but the code stays in private repositories: <code>go get</code> works for those who can read them, with '
          '<code>GOPRIVATE</code> set. Only their paths are listed; no other hub gets a link to them.</p>'
          '<div class="command small">go env -w GOPRIVATE=go.octolab.org/&lt;path&gt;</div></div><ul>'
          + "".join(f'<li>{E(m["module"].removeprefix(HOST + "/"))}</li>' for m in private) + '</ul></div></section>')
    w('<section class="block" id="how"><div class="section-heading"><p class="eyebrow">HOW IT WORKS</p>'
      '<h2>The same address answers you and the go command.</h2></div><div class="how">'
      '<div><b>01 / You</b><p>Open an import path: the module’s page with its version, packages, commands and links.</p></div>'
      '<div><b>02 / go get</b><p>The go command asks with ?go-get=1 and reads go-import and go-source from the head.</p></div>'
      '<div><b>03 / A release</b><p>A release publishes the module, its record and the file of its version with '
      'vanity-action, with links to the other hubs it publishes to; the site is rebuilt and checked.</p></div>'
      '</div></section>')
    if root:
        w(f'<p class="section-lead"><a href="{catalog.DOCS_URL}{HOST}">{HOST} on pkg.go.dev</a></p>')
    w('</main>')
    return "\n".join(out)


def module_page(m):
    """The page of a public module: the import page of the module root with
    the project's card, its neighbours and its releases."""
    e = m["e"]
    parts = m["module"].split("/")
    crumbs = " / ".join([f'<a href="/">{E(parts[0])}</a>'] + [E(x) for x in parts[1:-1]] + [f'<b>{E(parts[-1])}</b>'])
    label, var = theme_label(m)
    out = [f'<main class="wrap"><section class="page" style="margin-top:28px">',
           f'<p class="crumbs">{crumbs}' + (f' · <span style="color:var({var})">{E(label.lower())}</span>'
                                            if m["theme"] else "") + '</p>', cover(m, page=True),
           f'<h2><span>{E(m["emoji"])}</span> {E(m["title"])}</h2>',
           f'<div class="badges" style="margin:10px 0">{badges(m, products=True)}</div>']
    if m["about"]:
        out.append(f'<p class="tagline">{E(m["about"])}</p>')
    if m["description"]:
        out.append(f'<p class="summary" style="max-width:720px">{E(m["description"])}</p>')
    if m["version"] and m["slogan"]:
        out.append(f'<p class="summary"><b>New in {E(m["version"])}:</b> {E(m["slogan"])}</p>')
    if m["kind"] == "template":
        out.append(f'<p><a class="release-pill" href="https://github.com/{E(m["repository"])}/generate">'
                   'Use this template →</a></p>')
    else:
        out += [f'<div class="command">{E(c)}</div>' for c in m["install"]]
    also = []
    brew, curl, skills = (m["links"].get(c) for c in ("brew", "install", "skills"))
    if brew:
        cmd = command_of(m, "brew", "brew")
        note = " · runs as a service" if brew.get("service") else ""
        also.append(f'<div><b>Homebrew</b><div>' + (f'<div class="command small">{E(cmd)}</div>' if cmd else "")
                    + f'<a class="version" href="{E(brew["url"])}">in the tap{note} →</a></div></div>')
    if curl:
        cmd = command_of(m, "install", "curl")
        since = f' since {E(curl["since"])}' if curl.get("since") else ""
        also.append(f'<div><b>Script</b><div>' + (f'<div class="command small">{E(cmd)}</div>' if cmd else "")
                    + f'<a class="version" href="{E(curl["url"])}">install script{since} →</a></div></div>')
    if skills:
        names = skills.get("skills") or []
        what = f'{len(names)} skill{"s" if len(names) != 1 else ""}' if names else "Skills"
        also.append(f'<div><b>Skills</b><div><a href="{E(skills["url"])}">{what} for Claude Code and Codex →</a>'
                    + (f' <span class="version">· {E(", ".join(names))}</span>' if names else "") + '</div></div>')
    if also:
        out.append('<div class="also" aria-label="Also on">' + "".join(also) + '</div>')
    links = []
    if m["site"]:
        links.append(f'<a href="{E(m["site"])}">{E(urlsplit(m["site"]).hostname)} ↗</a>')
    links.append(f'<a href="{catalog.DOCS_URL}{E(m["module"])}">pkg.go.dev</a>')
    links.append(f'<a href="https://github.com/{E(m["repository"])}">{E(m["repository"])}</a>')
    if m["notes"]:
        links.append(f'<a href="{E(m["notes"])}">Release notes</a>')
    if m["release"]:
        links.append(f'<a href="{E(m["release"])}">GitHub release</a>')
    links.append(f'<a href="/#{E(m["anchor"])}">In the catalog</a>')
    out.append('<nav class="links">' + "".join(links) + '</nav>')
    if m["releases"]:
        out.append(f'<h3 style="margin:28px 0 8px">Versions ({len(m["releases"])})</h3><ul class="releases versions">'
                   + "".join(release_line(m, r) for r in m["releases"]) + '</ul>')
    facts = [("Version", (E(m["version"]) + (f" · published {day(m['listed'])}" if m["listed"] else ""))
              if m["version"] else "not released through the catalog yet: go get takes the latest tag or commit"),
             ("Commit", E(e["commit"] or "—")),
             ("Repository", f'{E(m["repository"])} · {E(e["branch"])}'),
             ("Visibility", E(e["visibility"]))]
    if m["license"]:
        facts.append(("License", E(m["license"])))
    if m["packages"] is not None:
        facts.append(("Packages", f'{len(m["packages"])}, {m["imp"]} of them outside internal'))
    out.append('<h3 style="margin:28px 0 8px">Facts</h3><dl class="facts">'
               + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts) + '</dl>')
    below = sorted((p for p in m["packages"] or [] if p), key=lambda p: ("internal" in p.split("/"), p))
    if below:
        out.append(f'<h3 style="margin:28px 0 8px">Packages under the module root ({len(below)})</h3><ul class="releases">'
                   + "".join(f'<li><a href="{catalog.page_url(m["module"] + p)}">{E(p[1:])}</a>'
                             f'<span>{"internal" if "internal" in p.split("/") else ""}</span></li>' for p in below)
                   + '</ul>')
    out.append(f'<details><summary>This page also answers the go command</summary><pre>{E(catalog.discovery(e))}</pre>'
               '</details></section></main>')
    og = f'<meta property="og:image" content="{SITE}/{ASSETS}/thumb/{E(m["name"])}.png">\n' if m["thumb"] else ""
    description = m["description"] or m["about"] or f"{m['module']}: a Go module on go.octolab.org."
    return head(m["module"], description, catalog.discovery(e), og) + "\n".join(out) + FOOT


def release_line(m, r):
    """One version of the block of versions: the tag, the day it
    appeared here, its slogan, the link to its note or release, and the
    commands of this very version as its file of version carries them, a
    template's too."""
    tag = f'<a href="{E(r["href"])}">{E(r["tag"])}</a>' if r["href"] else E(r["tag"])
    cmd = "".join(f'<div class="command small">{E(c)}</div>' for c in r["install"])
    return (f'<li><div>{tag}' + (f' — {E(r["slogan"])}' if r["slogan"] else "") + f'{cmd}</div>'
            f'<span>{day(r["listed"]) or ""}</span></li>')


def items_for(models):
    """What bin/catalog.py needs for the pages of packages, from the model."""
    items = {}
    for m in models:
        item = catalog.describe(m["e"], None, {})
        if m["public"] and m["place"] != "unlisted":
            item.update(described=True, kind=m["kind"], emoji=m["emoji"], title=m["title"],
                        tagline=m["about"] or "", summary=m["description"] or "", site=m["site"],
                        releaseNotes=m["notes"] or m["release"], command=None, anchor=m["anchor"])
        items[m["module"]] = item
    return items


# ---------------------------------------------------------------- build


def build(root, out, cards_dir, history_dir, revoked_dir=None):
    import verify

    log = Log()
    root = Path(root)
    entries, errors = catalog.load(root)
    if errors and not (errors == ["modules/ is missing"]):
        raise ValueError("\n".join(errors))
    cards = read_cards(cards_dir, entries, log)
    history = read_history(history_dir, entries, cards, log)
    revoked = read_revoked(revoked_dir if revoked_dir is not None else root / "revoked", entries, log)
    models = model(entries, cards, history, log, revoked)
    for m in models:
        if m["public"] and m["card"] is None:
            log.warn(f"{m['name']}: no record in cards/; listed under Not described yet")
    target = Path(out).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".hub.", dir=target.parent))
    try:
        pages = catalog.render(entries, work, items_for(models))
        for m in models:
            if m["public"] and m["module"] != HOST:
                catalog.page_file(work, m["module"]).write_text(module_page(m), encoding="utf-8")
        root_entry = next((e for e in entries if e["module"] == HOST), None)
        page = head("go.octolab.org — the Go modules of OctoLab",
                    "Tools, libraries and templates of OctoLab under one import path.",
                    catalog.discovery(root_entry) if root_entry else "") + home(models, log) + FOOT
        (work / "index.html").write_text(page, encoding="utf-8")
        (work / "404.html").write_text(head("Not found · go.octolab.org", "No module or package at this address.")
                                       + '<main class="wrap"><section class="block"><h2>Nothing here.</h2>'
                                       '<p><a href="/">The catalog</a></p></section></main>' + FOOT, encoding="utf-8")
        assets = work / ASSETS
        (assets / "thumb").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(CSS, assets / "style.css")
        for m in models:
            if m["thumb"]:
                picture = assets / "thumb" / f"{m['name']}.png"
                picture.parent.mkdir(parents=True, exist_ok=True)  # a name may hold /: ecosystem/tablo
                shutil.copyfile(m["card"]["_dir"] / "thumb.png", picture)
        for name in ("icon.svg", "og.png"):
            if (root / "hub" / name).is_file():
                shutil.copyfile(root / "hub" / name, work / name)
        if entries:
            verify.local(work, {e["module"]: e for e in entries}, catalog_page=True)
        shutil.rmtree(target, ignore_errors=True)
        work.rename(target)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    shown = {p: sum(1 for m in models if m.get("place") == p)
             for p in ("catalog", "earlier", "unlisted", "private", "revoked")}
    print(f"Built {target}: {pages} pages; catalog {shown['catalog']}, earlier {shown['earlier']}, "
          f"not described {shown['unlisted']}, private {shown['private']}, revoked {shown['revoked']}; "
          f"products {', '.join(m['name'] for m in sorted((m for m in models if m['product']), key=lambda m: (-m['k5'], -(m['listed'] or 0), m['name'])))}; "
          f"versions {sum(len(m['releases']) for m in models)}; "
          f"neighbours {sum(len(m['links']) for m in models)}; {len(log.lines)} warning(s)")
    return models


def newer_schema(path):
    """A card of a schema newer than the pinned one: kept as it is and left
    out of the check, as the gate and describe do (CONTRACT §7)."""
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return False  # the check says what is wrong with it
    schema = value.get("schema") if isinstance(value, dict) else None
    return isinstance(schema, (int, float)) and not isinstance(schema, bool) and schema > 1


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("pinned")
    p = sub.add_parser("build")
    p.add_argument("out", type=Path)
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    p.add_argument("--cards", type=Path, default=None, help="default: ROOT/cards")
    p.add_argument("--history", type=Path, default=None, help="default: ROOT/history")
    p.add_argument("--revoked", type=Path, default=None, help="default: ROOT/revoked")
    args = parser.parse_args()
    if args.command == "pinned":
        for path in sys.stdin.read().split():
            if newer_schema(path):
                print(f"warning: {path}: a schema newer than schema/vanity.cue; update the pin", file=sys.stderr)
            else:
                print(path)
        return 0
    try:
        build(args.root, args.out, args.cards or args.root / "cards", args.history or args.root / "history",
              args.revoked or args.root / "revoked")
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
