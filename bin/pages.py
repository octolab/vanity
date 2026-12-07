#!/usr/bin/env python3
"""GitHub Pages of go.octolab.org: the settings, the deployed site, a doctor.

  settings            the Pages configuration on GitHub (source, custom domain,
                      Enforce HTTPS) against .github/settings.json; needs gh.
  smoke [SITE]        the deployed site (default https://go.octolab.org/): the
                      index and modules.yml; with --manifest (of the build
                      of Hugs, `hugs.mjs build --manifest`) the index,
                      modules.yml and every file the index loads from the
                      site have the SHA-256 of this build; a 404 for a path
                      no module takes (the 404.html of the build, when it
                      has one), http:// redirecting to https://
                      permanently (the page and ?go-get=1 alike) and the
                      default domain redirecting to the custom one.
                      --retries N tries again every 15 s while Pages still
                      serves the previous deployment.
  pinning             actions.sha_pinning_required on GitHub against
                      .github/settings.json: ok, or a failure with the gh
                      command that aligns them; only a warning when the token
                      may not read the permissions of actions (HTTP 403: the
                      workflow's cannot, they need Administration read).
                      Run by the delivery after the deploy.
  doctor              settings (Pages, the SHA pinning of actions), workflows
                      and the live site (smoke; --manifest as there), with
                      what to do.

The go command's side of the site (go-import and go-source of every page) is
bin/verify.py --url. The standard library only; settings and doctor ask
GitHub with the gh command.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ".github/settings.json"
REPOSITORY = "octolab/vanity"


def settings(root=ROOT):
    data = json.loads(Path(root, SETTINGS).read_text(encoding="utf-8"))
    return data.get("pages") or {}, data.get("workflows") or {}


def actions(root=ROOT):
    """The declared permissions of actions: {"sha_pinning_required": true}."""
    return json.loads(Path(root, SETTINGS).read_text(encoding="utf-8")).get("actions") or {}


def gh(*args):
    result = subprocess.run(["gh", *args], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip() or f"gh {' '.join(args)} failed")
    return result.stdout


def settings_errors(actual, want, slug=REPOSITORY):
    """The Pages configuration on GitHub against what settings.json declares."""
    where = f"https://github.com/{slug}/settings/pages"
    errors = []
    if actual.get("build_type") != want.get("build_type", "workflow"):
        errors.append(f"Pages builds from {actual.get('build_type')}; set Settings → Pages → Source: "
                      f"GitHub Actions ({where})")
    if (actual.get("cname") or None) != (want.get("cname") or None):
        errors.append(f"Pages domain is {actual.get('cname') or 'the default one'}, {SETTINGS} says "
                      f"{want.get('cname') or 'the default one'}; align them ({where})")
    if "https_enforced" in want and "https_enforced" not in actual:
        print(f"::warning::the Pages answer has no https_enforced; check Enforce HTTPS by hand ({where})",
              file=sys.stderr)
    elif "https_enforced" in want and bool(actual.get("https_enforced")) != want["https_enforced"]:
        errors.append(f"Enforce HTTPS is {'on' if actual.get('https_enforced') else 'off'}, {SETTINGS} wants "
                      f"{'on' if want['https_enforced'] else 'off'}; toggle it ({where}) or: gh api -X PUT "
                      f"repos/{slug}/pages -F https_enforced={str(want['https_enforced']).lower()}")
    certificate = (actual.get("https_certificate") or {}).get("state")
    if want.get("https_enforced") and certificate not in (None, "approved"):
        errors.append(f"the certificate of {actual.get('cname')} is {certificate}, not approved yet")
    return errors


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = build_opener(NoRedirect)


def probe(url, method="GET"):
    """(status, content type, location, body bytes) without following redirects."""
    request = Request(url, method=method, headers={"User-Agent": "vanity-pages-check"})
    try:
        with OPENER.open(request, timeout=20) as response:
            body = response.read() if method == "GET" else b""
            return response.status, response.headers.get("Content-Type", ""), None, body
    except HTTPError as error:
        body = error.read() if method == "GET" else b""
        return error.code, error.headers.get("Content-Type", ""), error.headers.get("Location"), body
    except (URLError, OSError) as error:
        return 0, "", None, str(getattr(error, "reason", error)).encode()


class Loads(HTMLParser):
    """The files a page loads: stylesheets, icons, scripts and images."""

    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("href"):
            self.found.append(attrs["href"])
        elif tag in ("script", "img") and attrs.get("src"):
            self.found.append(attrs["src"])


def local_loads(page, site):
    """The paths on site (from its root) of the files page loads from site itself."""
    parser = Loads()
    parser.feed(page.decode("utf-8", "replace"))
    paths = []
    for href in parser.found:
        url = urlsplit(urljoin(site, href))
        if f"{url.scheme}://{url.netloc}/" == site and url.path.startswith("/"):
            path = url.path.lstrip("/")
            paths.append(path + "index.html" if path == "" or path.endswith("/") else path)
    return sorted(set(paths))


def digest(body):
    return hashlib.sha256(body).hexdigest()


def smoke_once(site, pages, missing, manifest=None):
    """The problems of the deployed site at site: the index and modules.yml,
    with manifest ({path: SHA-256} of the build) byte for byte with every file
    the index loads from the site; a 404 for missing; the redirects."""
    errors = []
    status, kind, _, page = probe(site)
    if status != 200 or "text/html" not in kind:
        return [f"{site}: HTTP {status}, want the index of the site"]
    status, _, _, modules = probe(urljoin(site, "modules.yml"))
    if status != 200:
        errors.append(f"{urljoin(site, 'modules.yml')}: HTTP {status}")
    if manifest is not None:
        if digest(page) != manifest.get("index.html"):
            errors.append(f"{site}: not the index of this build; the site is older than the catalog, rebuild it")
        if status == 200 and digest(modules) != manifest.get("modules.yml"):
            errors.append(f"{urljoin(site, 'modules.yml')}: not the one of this build")
        for path in local_loads(page, site):
            if path not in manifest:
                errors.append(f"{site}: the index loads /{path}, which this build has not")
                continue
            status, _, _, body = probe(urljoin(site, path))
            if status != 200 or digest(body) != manifest[path]:
                errors.append(f"{urljoin(site, path)}: HTTP {status}, not the file of this build")
    status, _, _, body = probe(urljoin(site, f"{missing}/"))
    if status != 404:
        errors.append(f"{site}{missing}/: HTTP {status}, want 404")
    elif manifest is not None and "404.html" in manifest and digest(body) != manifest["404.html"]:
        errors.append(f"{site}{missing}/: not the 404.html of this build")
    # from outside only: the custom domain, Enforce HTTPS and the default domain
    if pages.get("cname") and pages.get("https_enforced") and site == f"https://{pages['cname']}/":
        for path in ("", "toolset/indexit?go-get=1"):
            plain, secure = f"http://{pages['cname']}/{path}", f"https://{pages['cname']}/{path}"
            status, _, location, _ = probe(plain)
            if status not in (301, 308) or location != secure:
                errors.append(f"{plain}: HTTP {status} to {location}, want a permanent redirect to {secure}; "
                              "turn on Enforce HTTPS")
        owner, name = REPOSITORY.split("/")
        fallback = f"https://{owner}.github.io/{name}/"
        status, _, location, _ = probe(fallback)
        if status not in (301, 302, 308) or not (location or "").startswith(site):
            errors.append(f"{fallback}: HTTP {status} to {location}, want a redirect to {site}")
    return errors


def smoke(site, retries=0, root=ROOT, manifest=None):
    """smoke_once until it passes or retries run out; manifest: the file of
    the manifest of the build, or None."""
    site = site.rstrip("/") + "/"
    try:
        modules = verify.entries(root)
        host = urlsplit(verify.site_of(root)).hostname
        files = verify.read_manifest(manifest, verify.site_of(root)) if manifest else None
    except ValueError as error:
        return str(error).splitlines()
    pages, _ = settings(root)
    # a path no entry publishes, nor a parent of one
    missing = verify.probe(modules, host)[len(host) + 1:]
    errors = []
    for attempt in range(retries + 1):
        errors = smoke_once(site, pages, missing, files)
        if not errors or attempt == retries:
            break
        print(f"Attempt {attempt + 1}/{retries + 1}: {len(errors)} problems; retrying in 15s", file=sys.stderr)
        time.sleep(15)
    return errors


def workflows(source=None):
    """The workflows of the repository: a saved API answer, or gh."""
    raw = Path(source).read_text(encoding="utf-8") if source else gh(
        "api", f"repos/{REPOSITORY}/actions/workflows", "--paginate", "--slurp")
    data = json.loads(raw)
    pages = data if isinstance(data, list) else [data]
    return [w for page in pages for w in page["workflows"]]


def pinning(declared, actual):
    """(status, message): actions.sha_pinning_required on GitHub against
    settings.json. The owner turns it on once main is pinned."""
    want = declared.get("sha_pinning_required")
    if want is None:
        return "ok", "settings.json declares no SHA pinning of actions"
    have = actual.get("sha_pinning_required")
    if bool(have) == want:
        return "ok", f"SHA pinning of actions is {'required' if want else 'not required'}, as declared"
    return "fail", (f"SHA pinning of actions is {'required' if have else 'not required'}, {SETTINGS} wants "
                    f"{'it' if want else 'none'}: gh api -X PUT repos/{REPOSITORY}/actions/permissions "
                    f"-F enabled=true -f allowed_actions={actual.get('allowed_actions') or 'all'} "
                    f"-F sha_pinning_required={str(want).lower()}")


def pinning_check(root=ROOT, read=None):
    """(status, message) of `pinning`: "warn" only when the token may not read
    the permissions of actions (HTTP 403, as with the workflow token); any
    other error fails; otherwise pinning()."""
    read = read or (lambda: json.loads(gh("api", f"repos/{REPOSITORY}/actions/permissions")))
    try:
        actual = read()
    except RuntimeError as error:
        if "HTTP 403" in str(error):
            return "warn", (f"this token may not read the permissions of actions ({error}); "
                            "run python3 bin/pages.py doctor with the owner's gh")
        return "fail", f"the permissions of actions are not readable: {error}"
    except ValueError as error:
        return "fail", f"the permissions of actions are not readable: {error}"
    return pinning(actions(root), actual)


def doctor(root=ROOT, manifest=None):
    report = []
    want, declared = settings(root)
    try:
        report.append(pinning(actions(root), json.loads(gh("api", f"repos/{REPOSITORY}/actions/permissions"))))
    except (RuntimeError, ValueError) as error:
        report.append(("fail", f"the permissions of actions are not readable: {error}"))
    try:
        found = workflows()
        for workflow in found:
            if not workflow["path"].startswith(".github/workflows/"):
                continue
            file = workflow["path"].rsplit("/", 1)[-1]
            state = (declared.get(file) or {}).get("state", "active")
            ok = workflow["state"] == state or (state == "disabled" and workflow["state"].startswith("disabled"))
            report.append(("ok" if ok else "fail",
                           f"{workflow['name']} is {workflow['state']}" if ok else
                           f"{workflow['name']} is {workflow['state']}, want {state}: "
                           f"gh workflow {'enable' if state == 'active' else 'disable'} {file} -R {REPOSITORY}"))
    except (RuntimeError, ValueError, KeyError) as error:
        report.append(("fail", f"workflows are not readable: {error}"))
    try:
        actual = json.loads(gh("api", f"repos/{REPOSITORY}/pages"))
        errors = settings_errors(actual, want)
        report += [("fail", e) for e in errors]
        if not errors:
            report.append(("ok", f"Pages publishes {actual.get('html_url')} from GitHub Actions, HTTPS enforced, "
                                 f"certificate {(actual.get('https_certificate') or {}).get('state')} until "
                                 f"{(actual.get('https_certificate') or {}).get('expires_at')}"))
    except (RuntimeError, ValueError) as error:
        report.append(("fail", f"Pages is not readable: {error}"))
    site = f"https://{want.get('cname')}/" if want.get("cname") else None
    if site:
        errors = smoke(site, root=root, manifest=manifest)
        report += [("fail", f"site: {e}") for e in errors]
        if not errors:
            report.append(("ok", f"{site} serves the index and modules.yml"
                                 f"{' of this build with the files the index loads' if manifest else ''}, "
                                 "a 404 for a missing path and redirects http:// to https://"))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT, help="catalog checkout")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("settings", help=f"the Pages configuration on GitHub against {SETTINGS}")
    s = sub.add_parser("smoke", help="the deployed site")
    s.add_argument("site", nargs="?")
    s.add_argument("--retries", type=int, default=0)
    s.add_argument("--manifest", type=Path, help="the manifest of the build of Hugs the site must serve")
    sub.add_parser("pinning", help=f"actions.sha_pinning_required on GitHub against {SETTINGS}")
    d = sub.add_parser("doctor", help="settings, workflows and the live site")
    d.add_argument("--manifest", type=Path, help="the manifest of the build of Hugs the site must serve")
    args = parser.parse_args()
    want, _ = settings(args.root)
    if args.command == "settings":
        try:
            errors = settings_errors(json.loads(gh("api", f"repos/{REPOSITORY}/pages")), want)
        except (RuntimeError, ValueError) as error:
            errors = [f"cannot read the Pages configuration: {error}"]
        verify.report(errors)
        if errors:
            raise SystemExit(1)
        print(f"Pages of {REPOSITORY} match {SETTINGS}: {want}")
    elif args.command == "smoke":
        site = args.site or f"https://{want['cname']}/"
        if not site.startswith(("https://", "http://127.0.0.1", "http://localhost")):
            parser.error("the site must be an https:// URL (or a local one)")
        errors = smoke(site, args.retries, args.root, args.manifest)
        verify.report(errors)
        if errors:
            raise SystemExit(1)
        print(f"{site} serves the index and modules.yml"
              f"{' of this build with the files the index loads' if args.manifest else ''}")
    elif args.command == "pinning":
        status, message = pinning_check(args.root)
        if status == "fail":
            print(f"::error::{message}")
            raise SystemExit(1)
        print(f"::warning::{message}" if status == "warn" else message)
    else:
        report = doctor(args.root, args.manifest)
        for status, message in report:
            print(f"{status:<5} {message}")
        if any(status == "fail" for status, _ in report):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
