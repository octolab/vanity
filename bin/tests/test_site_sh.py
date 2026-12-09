#!/usr/bin/env python3
"""bin/lib/site/current.sh, newer.sh and superseded.sh against a fake gh: whether a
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

    def live(self, commit, status, main=None):
        # one successful deployment of commit; the compare of it with SHA
        answers = {DEPLOYMENTS: [{"id": 0, "sha": commit}], f"{DEPLOYMENTS}/0/statuses": [{"state": "success"}],
                   f"repos/o/r/compare/{commit}...{SHA}": {"status": status}}
        if main:
            answers["repos/o/r/commits/main"] = {"sha": main}
        return answers

    def test_newer_lets_the_head_go_over_an_older_site(self):
        for status in ("ahead", "identical"):
            self.assertEqual(self.run_sh("newer.sh", "o/r", SHA, answers=self.live(MAIN, status))[0], 0, status)

    def test_newer_refuses_a_roll_back(self):
        code, out = self.run_sh("newer.sh", "o/r", SHA, answers=self.live(MAIN, "behind"))
        self.assertEqual(code, 1)
        self.assertIn("roll the site back", out)

    def test_newer_lets_the_head_of_a_rewritten_main_replace_a_lost_site(self):
        # main reworded and pushed with force after the deploy: the live
        # commit is in no history of main, the head of main is the site
        code, out = self.run_sh("newer.sh", "o/r", SHA, answers=self.live(MAIN, "diverged", main=SHA))
        self.assertEqual(code, 0)
        self.assertIn("main was rewritten", out)

    def test_newer_refuses_a_diverged_commit_that_is_not_the_head(self):
        code, out = self.run_sh("newer.sh", "o/r", SHA, answers=self.live(MAIN, "diverged", main="c" * 40))
        self.assertEqual(code, 1)
        self.assertIn("not the head of main", out)

    def test_newer_fails_when_the_api_fails(self):
        self.assertNotEqual(self.run_sh("newer.sh", "o/r", SHA, answers={})[0], 0)

    def test_newer_treats_a_live_commit_it_cannot_compare_as_lost(self):
        answers = self.live(MAIN, "diverged", main=SHA)
        del answers[f"repos/o/r/compare/{MAIN}...{SHA}"]
        self.assertEqual(self.run_sh("newer.sh", "o/r", SHA, answers=answers)[0], 0)
        answers["repos/o/r/commits/main"] = {"sha": "c" * 40}
        self.assertEqual(self.run_sh("newer.sh", "o/r", SHA, answers=answers)[0], 1)

    def test_newer_fails_when_main_cannot_be_read(self):
        self.assertNotEqual(self.run_sh("newer.sh", "o/r", SHA, answers=self.live(MAIN, "diverged"))[0], 0)

    def test_newer_refuses_an_unknown_status_without_a_roll_back(self):
        code, out = self.run_sh("newer.sh", "o/r", SHA, answers=self.live(MAIN, "null"))
        self.assertEqual(code, 1)
        self.assertNotIn("roll the site back", out)

    def test_newer_takes_the_last_successful_deployment(self):
        answers = self.live(MAIN, "ahead")
        answers[DEPLOYMENTS] = [{"id": 1, "sha": "c" * 40}, {"id": 0, "sha": MAIN}]
        answers[f"{DEPLOYMENTS}/1/statuses"] = [{"state": "failure"}]
        self.assertEqual(self.run_sh("newer.sh", "o/r", SHA, answers=answers)[0], 0)

    def test_newer_lets_the_first_deployment_go(self):
        self.assertEqual(self.run_sh("newer.sh", "o/r", SHA, answers={DEPLOYMENTS: []})[0], 0)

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
