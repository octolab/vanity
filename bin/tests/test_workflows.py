"""The workflows and local actions of the hub pin every `uses:` by a commit
SHA with its version in a comment, as .github/settings.json requires of
GitHub (actions.sha_pinning_required)."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
USES = re.compile(r"^\s*(-\s+)?uses:\s*(?P<ref>.*)$")
PINNED = re.compile(r"^[^\s@]+@[0-9a-f]{40} # v\d+\.\d+\.\d+$")


def files(root=ROOT):
    workflows = sorted(Path(root, ".github/workflows").glob("*.y*ml"))
    actions = sorted(Path(root, ".github/actions").glob("*/action.y*ml"))
    return workflows + actions


def unpinned(path):
    """The `uses:` lines of a file that are neither local nor pinned."""
    bad = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        match = USES.match(line)
        if not match:
            continue
        ref = match["ref"].strip().strip("'\"")
        if ref.startswith("./") or PINNED.match(match["ref"].strip()):
            continue
        bad.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    return bad


class Pinning(unittest.TestCase):
    def test_every_uses_is_pinned_by_sha_with_its_version(self):
        found = files()
        self.assertTrue(found, "no workflows under .github/workflows")
        self.assertEqual([line for path in found for line in unpinned(path)], [])

    def test_the_rule_rejects_a_tag_a_branch_and_a_sha_without_its_version(self):
        sha = "0" * 40
        for ref in ("actions/checkout@v7", "actions/checkout@main", f"actions/checkout@{sha}",
                    f"actions/checkout@{sha} # v7", f"actions/checkout@{sha[:12]} # v7.0.1",
                    "docker://rhysd/actionlint:1.7.12"):
            with self.subTest(ref):
                self.assertIsNone(PINNED.match(ref))
        self.assertIsNotNone(PINNED.match(f"actions/checkout@{sha} # v7.0.1"))

    def test_settings_require_sha_pinning(self):
        settings = json.loads(Path(ROOT, ".github/settings.json").read_text(encoding="utf-8"))
        self.assertIs(settings["actions"]["sha_pinning_required"], True)


if __name__ == "__main__":
    unittest.main()
