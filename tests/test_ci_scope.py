"""Run the workflow's classifier against real Git histories in a temporary repository."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ScopeTest(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "CI")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        (self.repo / "code.lua").write_text("return 1\n")
        (self.repo / "README.md").write_text("Install\n")
        self.base = self.commit()

    def classify(
        self, head, *, base=None, event="pull_request", docs="README.md\nCHANGELOG.md\n"
    ):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "output"
            env = dict(
                os.environ,
                GITHUB_EVENT_NAME=event,
                GITHUB_OUTPUT=str(output),
                BASE_SHA=base or self.base,
                HEAD_SHA=head,
                DOCS_FILES=docs,
            )
            subprocess.run(
                [sys.executable, "-I", CLASSIFIER], cwd=self.repo, env=env, check=True
            )
            return output.read_text().strip()

    def test_exact_paths_and_event(self):
        (self.repo / "README.md").write_text("Usage\n")
        (self.repo / "CHANGELOG.md").write_text("Release\n")
        head = self.commit()
        self.assertEqual(self.classify(head), "scope=docs")
        self.assertEqual(self.classify(head, docs="README.md"), "scope=full")
        self.assertEqual(self.classify(head, docs=""), "scope=full")
        self.assertEqual(self.classify(head, event="push"), "scope=full")
        self.assertEqual(self.classify(head, base=head), "scope=full")
        self.assertEqual(self.classify(head, base="unknown"), "scope=full")

    def test_uses_merge_base_not_branch_tips_or_last_commit(self):
        (self.repo / "code.lua").write_text("return 2\n")
        advanced_base = self.commit()
        self.git("checkout", "-q", "--detach", self.base)
        (self.repo / "README.md").write_text("Usage\n")
        head = self.commit()
        self.assertEqual(self.classify(head, base=advanced_base), "scope=docs")
        (self.repo / "code.lua").unlink()
        self.commit()
        (self.repo / "CHANGELOG.md").write_text("Release\n")
        self.assertEqual(self.classify(self.commit()), "scope=full")

    def test_code_and_docs_in_one_commit(self):
        (self.repo / "code.lua").write_text("return 2\n")
        (self.repo / "README.md").write_text("Usage\n")
        self.assertEqual(self.classify(self.commit()), "scope=full")

    def test_rename_to_allowed_path(self):
        (self.repo / "code.lua").rename(self.repo / "CHANGELOG.md")
        self.assertEqual(self.classify(self.commit()), "scope=full")

    def test_unusual_filename_is_not_two_allowed_paths(self):
        (self.repo / "README.md\nCHANGELOG.md").write_text("other\n")
        self.assertEqual(self.classify(self.commit()), "scope=full")

    def test_symlink_is_not_documentation(self):
        (self.repo / "CHANGELOG.md").symlink_to("code.lua")
        self.assertEqual(self.classify(self.commit()), "scope=full")


if __name__ == "__main__":
    CLASSIFIER = Path(sys.argv.pop(1)).resolve()
    unittest.main()
