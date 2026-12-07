#!/usr/bin/env python3
"""bin/lib/site/current.sh and superseded.sh against a fake gh: whether a
build goes live, and whether a failed live check saw a newer site."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "lib/site"

# the fake gh answers from ANSWERS, a JSON map of the API path to its body;
# --jq is applied with jq, as gh does
FAKE = """#!/usr/bin/env bash
set -euo pipefail
[[ $1 == api ]] || exit 2
path=$2; shift 2
jqf=.
while (($#)); do case $1 in --jq) jqf=$2; shift 2 ;; *) shift ;; esac; done
path=${path%%\\?*}
body=$(jq -c --arg p "$path" '.[$p] // error("no answer for " + $p)' "$ANSWERS")
jq -r "$jqf" <<< "$body"
"""

SHA, MAIN = "a" * 40, "b" * 40
DEPLOYMENTS = "repos/o/r/deployments"


class Site(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        gh = self.dir / "gh"
        gh.write_text(FAKE)
        gh.chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def run_sh(self, script, *args, answers):
        path = self.dir / "answers.json"
        path.write_text(json.dumps(answers))
        env = {**os.environ, "PATH": f"{self.dir}:{os.environ['PATH']}", "ANSWERS": str(path)}
        r = subprocess.run(["bash", str(SITE / script), *args], capture_output=True, text=True, env=env)
        return r.returncode, r.stdout.strip()

    def deployments(self, *created):
        answers = {DEPLOYMENTS: [{"id": i, "created_at": c} for i, c in enumerate(created)]}
        for i, _ in enumerate(created):
            answers[f"{DEPLOYMENTS}/{i}/statuses"] = [{"state": "success"}]
        return answers

    def test_the_head_of_main_goes_live(self):
        answers = {**self.deployments("2026-12-05T00:00:00Z"), "repos/o/r/commits/main": {"sha": SHA}}
        self.assertEqual(self.run_sh("current.sh", "o/r", SHA, "2026-12-06T00:00:00Z", answers=answers),
                         (0, "deployed=true"))

    def test_newer_commits_of_the_site_deploy_themselves(self):
        answers = {**self.deployments(), "repos/o/r/commits/main": {"sha": MAIN},
                   f"repos/o/r/compare/{SHA}...{MAIN}": {"status": "ahead", "files": [
                       {"filename": "README.md"}, {"filename": "x.json", "previous_filename": "catalog/a/index.json"}]}}
        self.assertEqual(self.run_sh("current.sh", "o/r", SHA, answers=answers), (0, "deployed=false"))

    def test_newer_commits_outside_the_site_do_not_stop_it(self):
        answers = {**self.deployments(), "repos/o/r/commits/main": {"sha": MAIN},
                   f"repos/o/r/compare/{SHA}...{MAIN}": {"status": "ahead", "files": [{"filename": "README.md"}]}}
        self.assertEqual(self.run_sh("current.sh", "o/r", SHA, answers=answers), (0, "deployed=true"))

    def test_main_behind_is_refused(self):
        answers = {**self.deployments(), "repos/o/r/commits/main": {"sha": MAIN},
                   f"repos/o/r/compare/{SHA}...{MAIN}": {"status": "behind", "files": []}}
        self.assertEqual(self.run_sh("current.sh", "o/r", SHA, answers=answers)[0], 1)

    def test_a_site_live_since_the_start_wins(self):
        # the same commit built again with newer indexes of the neighbours
        answers = {**self.deployments("2026-12-06T00:05:00Z"), "repos/o/r/commits/main": {"sha": SHA}}
        self.assertEqual(self.run_sh("current.sh", "o/r", SHA, "2026-12-06T00:00:00Z", answers=answers),
                         (0, "deployed=false"))
        self.assertEqual(self.run_sh("current.sh", "o/r", SHA, "2026-12-06T00:00:00Z", "live", answers=answers)[0], 1)

    def test_live_only_asks_nothing_of_main(self):
        answers = self.deployments("2026-12-05T00:00:00Z")  # no answer for commits/main: not asked
        self.assertEqual(self.run_sh("current.sh", "o/r", SHA, "2026-12-06T00:00:00Z", "live", answers=answers),
                         (0, "deployed=true"))

    def test_superseded(self):
        newer = self.deployments("2026-12-06T00:10:00Z", "2026-12-06T00:01:00Z")
        self.assertEqual(self.run_sh("superseded.sh", "o/r", "2026-12-06T00:02:00Z", answers=newer)[0], 0)
        own = self.deployments("2026-12-06T00:01:00Z")
        self.assertEqual(self.run_sh("superseded.sh", "o/r", "2026-12-06T00:02:00Z", answers=own)[0], 1)

    def test_site_paths_are_the_paths_of_the_delivery(self):
        # a newer commit counts only when it changes what the site is built
        # from: the paths of push of cd.urls.yml, history/ and revoked/ too
        import re
        flow = (SITE.parents[2] / ".github/workflows/cd.urls.yml").read_text()
        block = flow.split("paths:", 1)[1].split("\n\n", 1)[0]
        paths = re.findall(r"^\s+- '([^']+)'", block, re.M)
        pattern = re.search(r"^SITE_PATHS='([^']+)'", (SITE / "current.sh").read_text(), re.M).group(1)
        self.assertIn("history/**", paths)
        self.assertIn("revoked/**", paths)
        self.assertIn("hugs.json", paths)
        for path in paths:
            sample = path.replace("**", "x/y.json")
            self.assertRegex(sample, pattern, path)
        self.assertNotRegex("docs/x.md", pattern)


if __name__ == "__main__":
    unittest.main()
