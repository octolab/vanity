"""Tests of bin/catalog.py, bin/verify.py and bin/pages.py: python3 -m unittest discover -s bin/tests."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import catalog  # noqa: E402
import verify  # noqa: E402

KEYS = ("schema", "name", "module", "repository", "branch", "visibility", "scope", "packages", "topics", "version",
        "commit")


def entry(**fields):
    """An entry with its keys in canonical order."""
    return {"schema": 1, **{key: fields[key] for key in KEYS[1:]}}


def canonical(value):
    """Canonical bytes: two-space JSON, ASCII only, a trailing newline."""
    return (json.dumps(value, indent=2, ensure_ascii=True) + "\n").encode("ascii")


def write_entry(root, value):
    path = Path(root) / catalog.entry_path(value["module"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value))


ROOT_ENTRY = entry(
    module="go.octolab.org",
    name="pkg",
    repository="https://github.com/octolab/pkg",
    branch="main",
    visibility="public",
    scope="all",
    packages=["", "/errors", "/sync"],
    topics=["go", "octolab"],
    version="v0.12.2",
    commit="48e3b73f67d1e6d3f87b8e8862e03cb6e91c4d2a",
)
TOOL_ENTRY = entry(
    module="go.octolab.org/toolset/indexit",
    name="indexit",
    repository="https://github.com/octopot/indexit",
    branch="main",
    visibility="public",
    scope="all",
    packages=["", "/cmd/indexit", "/internal"],
    topics=[],
    version=None,
    commit="cbc7add36a6b87e57f0ee412626d91dd2d51d262",
)


def git(root, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com", GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          text=True, env=env).stdout.strip()


class Catalog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for e in (ROOT_ENTRY, TOOL_ENTRY):
            write_entry(self.root, e)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, bytes):
            target.write_bytes(value)
        else:
            target.write_bytes(canonical(value))

    def mutated(self, **changes):
        return {**TOOL_ENTRY, **changes}

    def test_progress_counts_seeds(self):
        found = catalog.entries(self.root)
        self.assertEqual(catalog.progress(found), (1, 2, ["indexit"]))
        self.assertEqual(catalog.progress_text(found), "Self-published: 1 of 2 modules; on seeds: 1 (indexit)")
        self.put(catalog.entry_path(TOOL_ENTRY["module"]), self.mutated(version="v0.4.1"))
        found = catalog.entries(self.root)
        self.assertEqual(catalog.progress_text(found), "Self-published: 2 of 2 modules; on seeds: 0")
        self.assertEqual(catalog.progress_summary(found),
                         "### Catalog: self-publishing\n\n**2 of 2** modules publish themselves; **0** still on seeds (`version: null`).\n")

    def test_cli_progress_appends_the_summary(self):
        summary = self.root / "summary.md"
        summary.write_text("before\n")
        result = subprocess.run(
            ["python3", "-I", str(Path(catalog.__file__)), "--root", str(self.root), "progress", "--summary", str(summary)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Self-published: 1 of 2 modules; on seeds: 1 (indexit)\n")
        text = summary.read_text()
        self.assertTrue(text.startswith("before\n### Catalog: self-publishing\n"))
        self.assertIn("**1 of 2** modules publish themselves; **1** still on seeds", text)
        self.assertIn("`indexit`", text)

    def test_cli_progress_refuses_a_folder_without_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                ["python3", "-I", str(Path(catalog.__file__)), "--root", tmp, "progress"],
                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")

    def test_error_commands_are_escaped(self):
        weird = "modules/x\n::warning::y.json: not an entry"
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}), \
                mock.patch.object(sys, "stderr", new_callable=io.StringIO) as stderr:
            catalog.report([weird])
        self.assertNotIn("\n::warning::", stderr.getvalue())
        self.assertEqual(stderr.getvalue(), "::error::modules/x%0A::warning::y.json: not an entry\n")


class Paths(unittest.TestCase):
    """The rule of the showcase for the paths of modules and packages."""

    def test_lengths_and_names_kept_free(self):
        host = "go.octolab.org"
        self.assertIsNone(catalog.reserved_problem("go.octolab.org/toolset/indexit", host))
        self.assertIn("keeps at its root", catalog.reserved_problem(host + "/LLMS.txt/pkg", host))
        self.assertIsNone(catalog.reserved_problem("go.octolab.org", host))
        for path in ("go.octolab.org/robots.txt", "go.octolab.org/OG.png/x", "go.octolab.org/404"):
            with self.subTest(path):
                self.assertIn("keeps at its root", catalog.reserved_problem(path, host))
        self.assertIn("longer than", catalog.reserved_problem("go.octolab.org/" + "a" * 101, host))
        self.assertIn("longer than", catalog.reserved_problem("go.octolab.org" + "/abc" * 100, host))
        self.assertIn("keeps at its root", catalog.reserved_problem("go.octolab.org/_HUB", host, {"_hub"}))

    def test_names_of_the_build_come_from_its_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_entry(root, ROOT_ENTRY)
            write_entry(root, {**TOOL_ENTRY, "module": "go.octolab.org/_Hub", "packages": [""]})
            (root / "hugs.json").write_text('{"schema": 1, "type": "vanity", "site": "https://go.octolab.org"}\n')
            manifest = root / "manifest.json"
            site = "https://go.octolab.org"
            manifest.write_text(json.dumps({f"{site}/{p}": "x" for p in (
                "index.html", "errors/index.html", "_hub/kit.css", "_Hub/index.html", "modules.yml", "CNAME")}))
            own = catalog.own_names(manifest, site, catalog.entries(root))
            self.assertEqual(own, {"index.html", "_hub", "modules.yml", "cname"})
            errors = catalog.path_problems(root, own)
            self.assertEqual(errors, ["modules/go.octolab.org/_Hub.json: /_Hub takes a name the site keeps at its root, "
                                      "not a module path"])
            self.assertEqual(catalog.path_problems(root), [])


HOST_MODULE = "go.octolab.org"


class Verify(unittest.TestCase):
    def setUp(self):
        self.modules = {e["module"]: e for e in (ROOT_ENTRY, TOOL_ENTRY)}

    def page(self, package, module="go.octolab.org/toolset/indexit", repo="https://github.com/octopot/indexit",
             branch="main", docs=None, head="", body=""):
        docs = docs or f"https://pkg.go.dev/{package}"
        return (
            f'<!DOCTYPE html><html><head>{head}'
            f'<meta name="go-import" content="{module} git {repo}">'
            f'<meta name="go-source" content="{module} {repo} {repo}/tree/{branch}{{/dir}} '
            f'{repo}/blob/{branch}{{/dir}}/{{file}}#L{{line}}">'
            f'<meta charset="utf-8"><script src="/x.js"></script></head>'
            f'<body><a href="{docs}">Documentation</a>{body}</body></html>'
        )

    def test_good_page(self):
        verify.verify(self.page("go.octolab.org/toolset/indexit/internal"), "go.octolab.org/toolset/indexit/internal",
                      self.modules)

    def test_wrong_branch(self):
        with self.assertRaisesRegex(ValueError, "go-source"):
            verify.verify(self.page("go.octolab.org/toolset/indexit", branch="master"),
                          "go.octolab.org/toolset/indexit", self.modules)

    def test_rejects_a_redirect(self):
        page = self.page("go.octolab.org/toolset/indexit",
                         head='<meta http-equiv="refresh" content="0; url=https://pkg.go.dev/go.octolab.org/toolset/indexit">')
        with self.assertRaisesRegex(ValueError, "refresh"):
            verify.verify(page, "go.octolab.org/toolset/indexit", self.modules)

    def test_requires_the_documentation_of_a_public_package(self):
        with self.assertRaisesRegex(ValueError, "no link to its documentation"):
            verify.verify(self.page("go.octolab.org/toolset/indexit", docs="https://evil.example/x"),
                          "go.octolab.org/toolset/indexit", self.modules)

    def test_a_directory_needs_no_documentation(self):
        tool = {**TOOL_ENTRY, "packages": ["", "/cmd/indexit"]}
        modules = {**self.modules, tool["module"]: tool}
        verify.verify(self.page("go.octolab.org/toolset/indexit/cmd", docs="https://example.org/"),
                      "go.octolab.org/toolset/indexit/cmd", modules)

    def test_private_pages_do_not_link_pkg_go_dev(self):
        private = {**TOOL_ENTRY, "visibility": "private"}
        modules = {**self.modules, private["module"]: private}
        with self.assertRaisesRegex(ValueError, "private module"):
            verify.verify(self.page("go.octolab.org/toolset/indexit"), "go.octolab.org/toolset/indexit", modules)
        verify.verify(self.page("go.octolab.org/toolset/indexit", docs="https://github.com/octopot/indexit"),
                      "go.octolab.org/toolset/indexit", modules)

    def test_discovery_tags_come_first_in_the_head(self):
        late = self.page("go.octolab.org/toolset/indexit", head='<script>var a = 1 < 2</script>')
        with self.assertRaisesRegex(ValueError, "first in the head"):
            verify.verify(late, "go.octolab.org/toolset/indexit", self.modules)
        styled = self.page("go.octolab.org/toolset/indexit", head='<link rel="stylesheet" href="/a.css">')
        with self.assertRaisesRegex(ValueError, "first in the head"):
            verify.verify(styled, "go.octolab.org/toolset/indexit", self.modules)
        twice = self.page("go.octolab.org/toolset/indexit",
                          body='<meta name="go-import" content="go.octolab.org/toolset/indexit git https://github.com/octopot/indexit">')
        with self.assertRaisesRegex(ValueError, "go-import"):
            verify.verify(twice, "go.octolab.org/toolset/indexit", self.modules)

    def test_a_private_root_page_may_link_other_modules(self):
        private_root = {**ROOT_ENTRY, "visibility": "private"}
        modules = {**self.modules, HOST_MODULE: private_root}
        catalog_page = self.page("go.octolab.org", "go.octolab.org", "https://github.com/octolab/pkg",
                                 docs="https://pkg.go.dev/go.octolab.org/toolset/indexit")
        verify.verify(catalog_page, "go.octolab.org", modules)
        with self.assertRaisesRegex(ValueError, "private module"):
            verify.verify(self.page("go.octolab.org", "go.octolab.org", "https://github.com/octolab/pkg",
                                    docs="https://pkg.go.dev/go.octolab.org/errors"), "go.octolab.org", modules)

    def test_wrong_repository(self):
        with self.assertRaisesRegex(ValueError, "go-import"):
            verify.verify(self.page("go.octolab.org/toolset/indexit", repo="https://github.com/evil/indexit"),
                          "go.octolab.org/toolset/indexit", self.modules)

    def test_explicit_owner_wins_over_longest_prefix(self):
        nested = {**TOOL_ENTRY, "module": "go.octolab.org/toolset/indexit/cmd", "name": "cmd",
                  "repository": "https://github.com/octopot/cmd", "packages": [""]}
        modules = {**self.modules, nested["module"]: nested}
        pages = verify.pages_of(modules)
        self.assertEqual(pages["go.octolab.org/toolset/indexit/cmd/indexit"], "go.octolab.org/toolset/indexit")
        self.assertEqual(pages["go.octolab.org/toolset/indexit/cmd"], "go.octolab.org/toolset/indexit/cmd")
        verify.verify(self.page("go.octolab.org/toolset/indexit/cmd/indexit"),
                      "go.octolab.org/toolset/indexit/cmd/indexit", modules, pages)

    def test_removed_pages_from_previous_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git(root, "init", "-q", "-b", "main")
            for e in self.modules.values():
                write_entry(root, e)
            git(root, "add", "-A")
            git(root, "commit", "-q", "-m", "before")
            previous = verify.previous_entries(root, "HEAD")
            now = {**previous, ROOT_ENTRY["module"]: {**ROOT_ENTRY, "scope": "root", "packages": [""]}}
            removed = set(verify.pages_of(previous)) - set(verify.pages_of(now))
            self.assertEqual(removed, {"go.octolab.org/errors", "go.octolab.org/sync"})

    def build(self, d, pages=None, extra=()):
        """A build of self.modules in d as Hugs lays it out, and its manifest."""
        pages = pages if pages is not None else sorted(verify.pages_of(self.modules))
        for package in pages:
            module = verify.owner(package, self.modules)
            e = self.modules[module]
            rel = package[len("go.octolab.org"):].lstrip("/")
            (d / rel).mkdir(parents=True, exist_ok=True)
            (d / rel / "index.html").write_text(self.page(package, e["module"], e["repository"], e["branch"]))
        (d / "modules.yml").write_text("- prefix: go.octolab.org\n")
        (d / "404.html").write_text("<p>not found</p>")
        (d / "_hub").mkdir(exist_ok=True)
        (d / "_hub/index.html").write_text("<p>the site's own</p>")
        for path in extra:
            (d / path).parent.mkdir(parents=True, exist_ok=True)
            (d / path).write_text("x")
        return {p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in d.rglob("*") if p.is_file()}

    def test_local_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            files = self.build(d)
            verify.local(d, self.modules, files, "go.octolab.org")
            (d / "toolset/indexit/stray").mkdir()
            (d / "toolset/indexit/stray/index.html").write_text(self.page("go.octolab.org/toolset/indexit/stray"))
            with self.assertRaisesRegex(ValueError, "outside the manifest"):
                verify.local(d, self.modules, files, "go.octolab.org")
            stray = {**files, "toolset/indexit/stray/index.html": hashlib.sha256(
                (d / "toolset/indexit/stray/index.html").read_bytes()).hexdigest()}
            with self.assertRaisesRegex(ValueError, "outside the catalog"):
                verify.local(d, self.modules, stray, "go.octolab.org")
            (d / "toolset/indexit/stray/index.html").unlink()
            (d / "toolset/indexit/internal/index.html").write_text("changed")
            with self.assertRaisesRegex(ValueError, "differ from the manifest"):
                verify.local(d, self.modules, files, "go.octolab.org")
            (d / "toolset/indexit/internal/index.html").unlink()
            with self.assertRaisesRegex(ValueError, "missing from"):
                verify.local(d, self.modules, files, "go.octolab.org")
            del files["toolset/indexit/internal/index.html"]
            with self.assertRaisesRegex(ValueError, "without a page"):
                verify.local(d, self.modules, files, "go.octolab.org")

    def test_local_tree_needs_every_directory_and_modules_yml(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            pages = [p for p in verify.pages_of(self.modules) if p != "go.octolab.org/toolset/indexit/cmd"]
            files = self.build(d, pages)
            with self.assertRaisesRegex(ValueError, "without a page: go.octolab.org/toolset/indexit/cmd"):
                verify.local(d, self.modules, files, "go.octolab.org")
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            files = self.build(d)
            (d / "modules.yml").unlink()
            del files["modules.yml"]
            with self.assertRaisesRegex(ValueError, "no modules.yml"):
                verify.local(d, self.modules, files, "go.octolab.org")
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            files = self.build(d)
            (d / "404.html").unlink()
            del files["404.html"]
            with self.assertRaisesRegex(ValueError, "no 404.html"):
                verify.local(d, self.modules, files, "go.octolab.org")

    def test_entries_refuse_a_symbolic_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_entry(root, ROOT_ENTRY)
            (root / "modules/go.octolab.org").mkdir()
            (root / "modules/go.octolab.org/link.json").symlink_to(root / "modules/go.octolab.org.json")
            with self.assertRaisesRegex(ValueError, "symbolic links"):
                verify.entries(root)

    def test_read_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "manifest.json")
            path.write_text(json.dumps({"https://go.octolab.org/index.html": "a", "https://go.octolab.org/_hub/x": "b"}))
            self.assertEqual(verify.read_manifest(path, "https://go.octolab.org"), {"index.html": "a", "_hub/x": "b"})
            with self.assertRaisesRegex(ValueError, "not an address of"):
                verify.read_manifest(path, "https://go.example.org")
            self.assertEqual(verify.page_paths({"index.html": "a", "_hub/index.html": "b", "x/y/index.html": "c",
                                                "modules.yml": "d"}, "go.octolab.org"),
                             {"go.octolab.org": "index.html", "go.octolab.org/x/y": "x/y/index.html"})

    def test_cli_verify_a_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for e in self.modules.values():
                write_entry(root, e)
            (root / "hugs.json").write_text('{"schema": 1, "type": "vanity", "site": "https://go.octolab.org"}\n')
            work = root / "_site"
            work.mkdir()
            files = self.build(work)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({f"https://go.octolab.org/{p}": h for p, h in files.items()}))
            run = ["python3", "-I", str(Path(verify.__file__)), "--root", str(root), str(work)]
            result = subprocess.run(run, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--manifest is required", result.stderr)
            result = subprocess.run([*run, "--manifest", str(manifest)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Verified 10 files of the manifest, 2 module roots, 6 packages and 7 pages\n")


class Pages(unittest.TestCase):
    """bin/pages.py: the smoke test of the live catalog page, offline parts."""

    def test_the_files_the_index_loads(self):
        sys.path.insert(0, str(Path(catalog.__file__).parent))
        import pages
        page = (b'<link rel="stylesheet" href="_hub/kit/kit.css"><link rel="icon" href="/_hub/icon.png">'
                b'<link rel="alternate" href="index.md"><link rel="canonical" href="https://go.octolab.org/">'
                b'<script src="https://cdn.example/x.js"></script><img src="./_hub/a.webp">')
        self.assertEqual(pages.local_loads(page, "https://go.octolab.org/"),
                         ["_hub/a.webp", "_hub/icon.png", "_hub/kit/kit.css", "index.html", "index.md"])

    def test_smoke_against_the_manifest(self):
        sys.path.insert(0, str(Path(catalog.__file__).parent))
        import pages
        site = "https://example.org/"
        served = {site: b'<link rel="stylesheet" href="_hub/kit.css">', f"{site}modules.yml": b"- prefix: x\n",
                  f"{site}_hub/kit.css": b"body{}"}
        manifest = {"index.html": pages.digest(served[site]), "modules.yml": pages.digest(served[f"{site}modules.yml"]),
                    "_hub/kit.css": pages.digest(served[f"{site}_hub/kit.css"])}

        def fake(url, method="GET"):
            if url in served:
                return 200, "text/html", None, served[url]
            return 404, "text/html", None, b""

        original = pages.probe
        pages.probe = fake
        try:
            self.assertEqual(pages.smoke_once(site, {}, "missing", manifest), [])
            self.assertEqual(pages.smoke_once(site, {}, "missing"), [])
            manifest["404.html"] = pages.digest(b"<p>the site's own 404</p>")
            self.assertIn("not the 404.html of this build", pages.smoke_once(site, {}, "missing", manifest)[0])
            del manifest["404.html"]
            served[f"{site}_hub/kit.css"] = b"older"
            self.assertIn("not the file of this build", pages.smoke_once(site, {}, "missing", manifest)[0])
            served[site] = b"<p>an older index</p>"
            self.assertIn("older than the catalog", pages.smoke_once(site, {}, "missing", manifest)[0])
        finally:
            pages.probe = original

    def test_the_pinning_of_actions(self):
        sys.path.insert(0, str(Path(catalog.__file__).parent))
        import pages
        self.assertEqual(pages.actions()["sha_pinning_required"], True)
        self.assertEqual(pages.pinning({"sha_pinning_required": True}, {"sha_pinning_required": True})[0], "ok")
        status, message = pages.pinning({"sha_pinning_required": True}, {"enabled": True})
        self.assertEqual(status, "fail")
        self.assertIn("sha_pinning_required=true", message)
        self.assertIn("-f allowed_actions=all ", message)

    def test_the_pinning_check(self):
        sys.path.insert(0, str(Path(catalog.__file__).parent))
        import pages
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / ".github").mkdir()
        (root / ".github/settings.json").write_text('{"actions": {"sha_pinning_required": true}}')
        same = {"enabled": True, "allowed_actions": "selected", "sha_pinning_required": True}
        self.assertEqual(pages.pinning_check(root, lambda: same),
                         ("ok", "SHA pinning of actions is required, as declared"))
        status, message = pages.pinning_check(root, lambda: {**same, "sha_pinning_required": False})
        self.assertEqual(status, "fail")
        self.assertTrue(message.endswith(
            "gh api -X PUT repos/octolab/vanity/actions/permissions "
            "-F enabled=true -f allowed_actions=selected -F sha_pinning_required=true"), message)
        (root / ".github/settings.json").write_text('{"actions": {"sha_pinning_required": false}}')
        status, message = pages.pinning_check(root, lambda: same)
        self.assertEqual(status, "fail")
        self.assertIn("-F sha_pinning_required=false", message)

        def forbidden():
            raise RuntimeError("HTTP 403: Resource not accessible by integration")
        status, message = pages.pinning_check(root, forbidden)
        self.assertEqual(status, "warn")
        self.assertIn("pages.py doctor", message)

        def broken():
            raise RuntimeError("HTTP 500: Internal Server Error")
        self.assertEqual(pages.pinning_check(root, broken)[0], "fail")

        def garbled():
            return json.loads("<html>")
        self.assertEqual(pages.pinning_check(root, garbled)[0], "fail")

    def test_smoke_probes_a_path_no_module_takes(self):
        sys.path.insert(0, str(Path(catalog.__file__).parent))
        import pages
        seen = []

        def fake(url, method="GET"):
            seen.append(url)
            if url in ("https://example.org/", "https://example.org/modules.yml"):
                return 200, "text/html", None, b"<html></html>"
            return 404, "text/html", None, b""

        original = pages.probe
        pages.probe = fake
        try:
            self.assertEqual(pages.smoke_once("https://example.org/", {}, "vanity-probe-of-a-missing-package-1"), [])
        finally:
            pages.probe = original
        self.assertIn("https://example.org/vanity-probe-of-a-missing-package-1/", seen)
        self.assertNotIn("https://example.org/vanity-smoke-missing-page/", seen)

    def test_settings(self):
        sys.path.insert(0, str(Path(catalog.__file__).parent))
        import pages
        want = {"cname": "go.octolab.org", "https_enforced": True, "build_type": "workflow"}
        good = {"cname": "go.octolab.org", "https_enforced": True, "build_type": "workflow",
                "https_certificate": {"state": "approved"}}
        self.assertEqual(pages.settings_errors(good, want), [])
        self.assertEqual(len(pages.settings_errors({**good, "https_enforced": False}, want)), 1)
        self.assertEqual(len(pages.settings_errors({**good, "cname": None, "build_type": "legacy"}, want)), 2)
        unknown = {k: v for k, v in good.items() if k != "https_enforced"}
        self.assertEqual(pages.settings_errors(unknown, want), [])


if __name__ == "__main__":
    unittest.main()
