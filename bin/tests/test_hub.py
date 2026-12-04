"""bin/hub.py: the rules of display of hub records against the cases of their
specification (bin/tests/fixtures/display.json, a copy of the shared rules of
display; HUB_PACKAGE names a package whose fixtures/rules/display.json is
read instead), the reception of the neighbours a record carries, the
files of versions and axis values outside the dictionaries.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import hub  # noqa: E402

CASES = (Path(os.environ["HUB_PACKAGE"], "fixtures/rules/display.json") if os.environ.get("HUB_PACKAGE")
         else Path(__file__).resolve().parent / "fixtures/display.json")


class Display(unittest.TestCase):
    def test_the_rules_of_the_specification(self):
        # rules 1-6 of the reference, 5 and 6 from the record: what is new and the
        # note from the record and its neighbors.changelog, the release apart
        cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(case["name"]):
                record = case["input"]["record"]
                got = hub.display(record, hub.neighbours(record, case["name"], hub.Log()))
                want = case["expected"]
                self.assertEqual(got["description"], want["description"]["value"] if want["description"]["shown"] else None)
                self.assertEqual(got["state"], want["state"])
                self.assertEqual(got["whats_new"], want["whats_new"]["value"] if want["whats_new"]["shown"] else None)
                self.assertEqual(got["notes"], want["notes_link"]["url"])
                self.assertEqual(got["release"], want["release_link"]["url"])
        self.assertGreaterEqual(len(cases), 28)

    def test_whats_new_and_the_two_links(self):
        record = {"slogan": None, "links": {"release": "https://github.com/a/b/releases/tag/v1.0.0"}, "project": {}}
        note = {"changelog": {"url": "https://kamil.samigullin.info/notes/b-v1/", "slogan": "Faster"}}
        got = hub.display(record, note)
        self.assertEqual((got["whats_new"], got["notes"], got["release"]),
                         ("Faster", "https://kamil.samigullin.info/notes/b-v1/", "https://github.com/a/b/releases/tag/v1.0.0"))
        got = hub.display({**record, "slogan": "Own."}, note)
        self.assertEqual(got["whats_new"], "Own.")
        got = hub.display(record, {})
        self.assertEqual((got["whats_new"], got["notes"]), (None, None))

    def test_an_href_is_https_only(self):
        record = {"slogan": None, "links": {"release": "javascript:alert(1)"}, "project": {}}
        self.assertIsNone(hub.display(record, {})["release"])

    def test_a_status_outside_the_dictionary_is_shown_as_it_is(self):
        self.assertEqual(hub.display({"project": {"status": "sunset"}}, {})["state"], "sunset")


GOOD = {
    "brew": {"url": "https://brew.octolab.org/maintainer/", "install": [{"id": "brew", "command": "brew install octolab/tap/maintainer"}],
             "service": True, "name": "maintainer", "service_url": "http://maintainer.localhost:17841/"},
    "install": {"url": "https://install.octolab.org/catalog/maintainer", "install": [{"id": "curl", "command": "curl -fsSL https://install.octolab.org/maintainer | sh"}],
                "since": "v0.6.2", "platforms": ["darwin/arm64"]},
    "skills": {"url": "https://skills.octolab.org/maintainer/", "install": [{"id": "claude", "command": "claude plugin install maintainer@octolab"}],
               "skills": ["maintainer", "review"]},
    "changelog": {"url": "https://kamil.samigullin.info/notes/maintainer-v0.6.2/", "slogan": "Hub in the browser"},
    "vanity": {"url": "https://go.octolab.org/toolset/maintainer", "install": []},
    "pkgsite": {"url": "https://pkg.go.dev/x"},
}


class Neighbours(unittest.TestCase):
    def take(self, neighbors):
        log = hub.Log()
        return hub.neighbours({"neighbors": neighbors}, "cards/x/index.json", log), log.lines

    def test_declared_fields_only_and_silently(self):
        got, warnings = self.take(GOOD)
        self.assertEqual(set(got), {"brew", "install", "skills", "changelog"})
        self.assertEqual(set(got["brew"]), {"url", "install", "service"})
        self.assertEqual(set(got["install"]), {"url", "install", "since"})
        self.assertEqual(set(got["skills"]), {"url", "skills"})
        self.assertEqual(warnings, [])

    def test_a_link_without_a_valid_url_is_dropped_whole(self):
        for url in (None, "http://brew.octolab.org/x", "not a url"):
            with self.subTest(url):
                link = {k: v for k, v in GOOD["brew"].items() if k != "url"}
                if url:
                    link["url"] = url
                got, warnings = self.take({"brew": link})
                self.assertEqual(got, {})
                self.assertEqual(len(warnings), 1)

    def test_a_bad_fact_is_dropped_alone(self):
        got, warnings = self.take({"install": {**GOOD["install"], "since": "v0.6 .2"},
                                   "changelog": {**GOOD["changelog"], "slogan": "x" * 49}})
        self.assertEqual(set(got["install"]), {"url", "install"})
        self.assertEqual(set(got["changelog"]), {"url"})
        self.assertEqual(len(warnings), 2)

    def test_facts_as_strict_as_the_schema(self):
        # since is #Tag, a stable version; skills are names (#Value), each once
        for since in ("banana", "v1.2", "v1.2.3-rc.1", "v01.2.3"):
            with self.subTest(since=since):
                got, warnings = self.take({"install": {**GOOD["install"], "since": since}})
                self.assertNotIn("since", got["install"])
                self.assertEqual(len(warnings), 1)
        for skills in (["review", "review"], ["Review"], ["a skill"], []):
            with self.subTest(skills=skills):
                got, warnings = self.take({"skills": {**GOOD["skills"], "skills": skills}})
                self.assertNotIn("skills", got["skills"])
                self.assertEqual(len(warnings), 1)

    def test_no_neighbours_is_no_block(self):
        self.assertEqual(self.take(None), ({}, []))
        self.assertEqual(hub.neighbours({}, "x", hub.Log()), {})

    def test_an_unknown_command_id_is_skipped(self):
        got, _ = self.take({"brew": {**GOOD["brew"], "install": [{"id": "nix", "command": "nix run x"},
                                                                   {"id": "brew", "command": "brew install x"}]}})
        self.assertEqual(hub.command_of({"links": got}, "brew", "brew"), "brew install x")


class Themes(unittest.TestCase):
    def test_a_theme_outside_the_dictionary_is_its_own_group(self):
        items = [{"theme": t} for t in ("agents", "music", None, "agents", "music", "music")]
        self.assertEqual([t for t, _ in hub.theme_groups(items)], ["music", "agents", None])
        self.assertEqual(hub.theme_of("music"), ("music", "--muted"))


class Anchors(unittest.TestCase):
    def test_names_the_page_uses_are_reserved(self):
        for name in ("install", "import", "start", "top", "how", "notes", "products", "install-agents",
                     "earlier-knowledge", "family-tact", "t1", "x-title", "resolver-a"):
            self.assertTrue(hub.reserved(name), name)
        for name in ("indexit", "maintainer", "pulse", "installer", "tact"):
            self.assertFalse(hub.reserved(name), name)


ROOT = Path(__file__).resolve().parents[2]


class Records(unittest.TestCase):
    """What a publisher writes reaches the page only as the gate let it through."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_card_of_another_schema_is_set_aside(self):
        entries = [{"name": "indexit"}]
        Path(self.dir, "indexit").mkdir()
        Path(self.dir, "indexit/index.json").write_text(json.dumps(
            {"schema": 2, "project": {"name": "indexit"}, "links": {"release": "javascript:alert(1)"}}))
        log = hub.Log()
        self.assertEqual(hub.read_cards(self.dir, entries, log), {})

    def test_files_of_versions(self):
        entries = [{"name": "indexit", "visibility": "public"}, {"name": "secret", "visibility": "private"}]
        cards = {"indexit": {"repository_id": 7}}
        base = {"schema": 1, "repository_id": 7, "tag": "v0.4.2", "listed_at": "2026-11-01T10:00:00Z"}
        files = {"indexit/v0.4.2.json": base, "indexit/v0.4.1.json": {**base, "tag": "v0.4.2"},
                 "indexit/v0.4.0.json": {**base, "tag": "v0.4.0", "repository_id": 8},
                 "indexit/v0.3.0.json": {**base, "tag": "v0.3.0", "schema": 2},
                 "secret/v1.0.0.json": {**base, "tag": "v1.0.0"}, "ghost/v1.0.0.json": {**base, "tag": "v1.0.0"}}
        for path, value in files.items():
            Path(self.dir, path).parent.mkdir(exist_ok=True)
            Path(self.dir, path).write_text(json.dumps(value))
        log = hub.Log()
        found = hub.read_history(self.dir, entries, cards, log)
        self.assertEqual({n: sorted(v) for n, v in found.items()}, {"indexit": ["v0.4.2"]})
        self.assertEqual(len(log.lines), 4)  # another tag, another repository, a newer schema, no entry

    def test_a_command_for_every_version_a_template_too(self):
        # the commands of a version are its file's install, as they are
        r = {"tag": "v1.0.0", "href": None, "slogan": None, "listed": None,
             "install": ["go get go.octolab.org/template/module@v1.0.0"]}
        self.assertIn("go get go.octolab.org/template/module@v1.0.0", hub.release_line({"kind": "template"}, r))
        r = {**r, "install": ["go install go.octolab.org/toolset/x/cmd/x@v1.0.0"]}
        self.assertIn("go install go.octolab.org/toolset/x/cmd/x@v1.0.0", hub.release_line({"kind": "cli"}, r))
        # a file of vanity-action v0.2.1 or older carries none: the line has no command
        self.assertNotIn("command", hub.release_line({"kind": "cli"}, {**r, "install": []}))

    def test_the_root_module_folds_its_versions_into_its_row(self):
        r = {"tag": "v0.12.2", "href": None, "slogan": None, "listed": None, "install": [f"go get {hub.HOST}@v0.12.2"]}
        self.assertIn("Versions (1)", hub.root_versions({"module": hub.HOST, "releases": [r]}))
        self.assertIn(f"go get {hub.HOST}@v0.12.2", hub.root_versions({"module": hub.HOST, "releases": [r]}))
        self.assertEqual(hub.root_versions({"module": hub.HOST, "releases": []}), "")
        self.assertEqual(hub.root_versions({"module": hub.HOST + "/x", "releases": [r]}), "")

    def test_commands_and_packages_are_the_records_own(self):
        log = hub.Log()
        install = [{"id": "go-install", "command": "go install go.octolab.org/toolset/x/cmd/x@v1.0.0"},
                   {"id": "brew", "command": "brew install x"}]
        # of this channel's ids only, as they are; none without install
        self.assertEqual(hub.commands_of(install, "w", log), ["go install go.octolab.org/toolset/x/cmd/x@v1.0.0"])
        self.assertIsNone(hub.commands_of(None, "w", log))
        self.assertEqual(log.lines, [])
        for bad in ("go install x", [{"id": "go-install"}], [{"id": "go-install", "command": "a\nb"}]):
            with self.subTest(bad=bad):
                log = hub.Log()
                self.assertIsNone(hub.commands_of(bad, "w", log))
                self.assertEqual(len(log.lines), 1)
        module = "go.octolab.org/toolset/x"
        card = {"packages": [module, module + "/cmd/x", module + "/internal/y"]}
        self.assertEqual(hub.packages_of(card, module, "w", hub.Log()), card["packages"])
        self.assertIsNone(hub.packages_of({}, module, "w", hub.Log()))
        log = hub.Log()
        self.assertIsNone(hub.packages_of({"packages": [module, "go.octolab.org/other"]}, module, "w", log))
        self.assertEqual(len(log.lines), 1)

    def test_the_pages_show_the_cards_commands_and_packages(self):
        # the built site of this catalog: the commands of each card's link
        # and the packages it lists, none derived
        out = self.dir / "site"
        run = subprocess.run([sys.executable, str(ROOT / "bin/hub.py"), "build", str(out), "--root", str(ROOT)],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        for card_path in sorted((ROOT / "cards").glob("**/index.json")):
            card = json.loads(card_path.read_text(encoding="utf-8"))
            module = card["module"]
            page = out / module[len(hub.HOST) + 1:] / "index.html" if module != hub.HOST else out / "index.html"
            if not page.is_file():
                continue
            text = page.read_text(encoding="utf-8")
            with self.subTest(card["project"]["name"]):
                # a template is started from, not installed: its page shows no command
                commands = [] if card["project"].get("kind") == "template" else card["link"]["install"]
                for i in commands:
                    self.assertIn(f'class="command">{hub.E(i["command"])}</div>', text)
                if module != hub.HOST:  # / is the catalog, with the rows of every card
                    self.assertEqual(text.count('class="command">'), len(commands))
                    self.assertIn(f'<dt>Packages</dt><dd>{len(card["packages"])}, ', text)

    def test_a_lagging_card_shows_no_packages_and_the_commands_of_the_entrys_version(self):
        # a card of an older tag than its entry: its packages are of that tag,
        # so none are shown; the commands are the file of the entry's version
        out = self.dir / "site"
        cards, history = self.dir / "cards", self.dir / "history"
        shutil.copytree(ROOT / "cards", cards)
        shutil.copytree(ROOT / "history", history)
        card = cards / "indexit/index.json"
        value = json.loads(card.read_text())
        value["tag"] = "v0.4.1"
        card.write_text(json.dumps(value))
        run = subprocess.run([sys.executable, str(ROOT / "bin/hub.py"), "build", str(out), "--root", str(ROOT),
                              "--cards", str(cards), "--history", str(history)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        page = (out / "toolset/indexit/index.html").read_text()
        self.assertNotIn("<dt>Packages</dt>", page)
        self.assertNotIn("Packages under the module root", page)
        self.assertIn('<div class="command">go install go.octolab.org/toolset/indexit@v0.4.2</div>', page)

    def test_the_terminal_shows_the_first_command_of_the_link(self):
        out = self.dir / "site"
        run = subprocess.run([sys.executable, str(ROOT / "bin/hub.py"), "build", str(out), "--root", str(ROOT)],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        home = (out / "index.html").read_text()
        terminal = home[home.index('class="terminal"'):home.index('</section>', home.index('class="terminal"'))]
        self.assertIn('<span class="c">$</span> go install go.octolab.org/toolset/maintainer@v0.6.2<br>', terminal)
        self.assertNotIn("$</span> go get go.octolab.org/toolset/", terminal)

    def test_a_card_without_its_link_shows_no_command(self):
        # a card of vanity-action v0.2.1: the page derives no command
        out = self.dir / "site"
        cards = self.dir / "cards"
        shutil.copytree(ROOT / "cards", cards)
        card = cards / "indexit/index.json"
        value = json.loads(card.read_text())
        value.pop("link"), value.pop("packages")
        card.write_text(json.dumps(value))
        run = subprocess.run([sys.executable, str(ROOT / "bin/hub.py"), "build", str(out), "--root", str(ROOT),
                              "--cards", str(cards), "--history", str(self.dir / "none")], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        page = (out / "toolset/indexit/index.html").read_text()
        self.assertNotIn("go install go.octolab.org/toolset/indexit", page)
        self.assertNotIn("<dt>Packages</dt>", page)

    def test_the_site_reads_no_tags_and_no_neighbour(self):
        source = Path(hub.__file__).read_text(encoding="utf-8")
        for word in ("urlopen", "for-each-ref", "neighbors.json", "rev-parse"):
            self.assertNotIn(word, source)

    def test_a_revoked_module_is_not_shown(self):
        out = self.dir / "site"
        revoked = self.dir / "revoked"
        revoked.mkdir()
        (revoked / "indexit.json").write_text(json.dumps({"schema": 1, "name": "indexit", "reason": "test"}))
        run = subprocess.run([sys.executable, str(ROOT / "bin/hub.py"), "build", str(out), "--root", str(ROOT),
                              "--history", str(self.dir / "none"), "--revoked", str(revoked)],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("revoked 1", run.stdout)
        home = (out / "index.html").read_text()
        self.assertNotIn('id="indexit"', home)
        self.assertNotIn("toolset/indexit<", home)  # nor in the list of private modules
        page = (out / "toolset/indexit/index.html").read_text()
        self.assertIn('<meta name="go-import" content="go.octolab.org/toolset/indexit git', page)
        self.assertNotIn('class="also"', page)
        self.assertNotIn("Versions (", page)

    def test_a_picture_of_a_name_with_a_slash(self):
        # ecosystem/tablo: the folder of its picture is made first
        out = self.dir / "site"
        cards = self.dir / "cards"
        shutil.copytree(ROOT / "cards", cards)
        card = cards / "ecosystem/tablo/index.json"
        value = json.loads(card.read_text())
        value["thumb"] = "thumb.png"
        card.write_text(json.dumps(value))
        shutil.copyfile(ROOT / "hub/og.png", card.parent / "thumb.png")
        run = subprocess.run([sys.executable, str(ROOT / "bin/hub.py"), "build", str(out), "--root", str(ROOT),
                              "--cards", str(cards), "--history", str(self.dir / "none")], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue((out / "_hub/thumb/ecosystem/tablo.png").is_file())
        self.assertFalse((out / "index.json").exists())


if __name__ == "__main__":
    unittest.main()
