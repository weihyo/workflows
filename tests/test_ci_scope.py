"""Run the workflow's classifier against real Git histories in a temporary repository."""

import json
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

    def write(self, rel_path: str, content: str = "x\n"):
        target = self.repo / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        return target

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "CI")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.write("code.lua", "return 1\n")
        self.write("README.md", "Install\n")
        self.write("Cargo.lock", "version = 4\n")
        self.write(".agents/skills/contribute/SKILL.md", "# Contribute\n")
        self.write(".github/ISSUE_TEMPLATE/bug.yml", "name: Bug\n")
        self.base = self.commit()

    def classify(
        self,
        head,
        *,
        base=None,
        before=None,
        after=None,
        event="pull_request",
        ref="refs/pull/1/merge",
        extra="",
        mise=False,
        full_paths="",
    ) -> dict[str, str]:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "output"
            env = dict(
                os.environ,
                GITHUB_EVENT_NAME=event,
                GITHUB_REF=ref,
                GITHUB_OUTPUT=str(output),
                BASE_SHA=base or self.base,
                HEAD_SHA=head,
                BEFORE_SHA=before or "",
                AFTER_SHA=after or "",
                EXTRA_FAST_PATHS=extra,
                SCOPE_MISE=str(mise).lower(),
                FULL_PATHS=full_paths,
            )
            subprocess.run(
                [sys.executable, "-I", CLASSIFIER],
                cwd=self.repo,
                env=env,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            pairs: dict[str, str] = {}
            for line in output.read_text().splitlines():
                key, _, value = line.partition("=")
                pairs[key] = value
            return pairs

    def main_push(self, head, **kwargs):
        return self.classify(
            head,
            event="push",
            ref="refs/heads/main",
            before=self.base,
            after=head,
            **kwargs,
        )

    def test_builtin_fast_paths_and_runner_outputs(self):
        self.write("README.md", "Usage\n")
        self.write("CHANGELOG.md", "Release\n")
        self.write("AGENTS.md", "Rules\n")
        self.write("LICENSE-MIT", "MIT\n")
        self.write("docs/guide/intro.md", "Intro\n")
        self.write("hk.pkl", 'min_hk_version = "2.19.0"\n')
        self.write(".gitignore", "target/\n")
        self.write(".github/arbitre.yaml", "ignores: []\n")
        self.write(".github/PULL_REQUEST_TEMPLATE.md", "## Summary\n")
        self.write(".agents/contribute.lock.json", "{}\n")
        head = self.commit()

        result = self.classify(head)
        self.assertEqual(result["plan"], "fast")
        self.assertEqual(result["reason"], "pr-light")
        self.assertEqual(result["linux-runner"], "ubuntu-latest")
        self.assertEqual(result["macos-runner"], "macos-latest")
        self.assertEqual(result["windows-runner"], "windows-latest")
        self.assertEqual(
            json.loads(result["cross-os"]), ["macos-latest", "windows-latest"]
        )

    def test_deletable_prefixes_allow_deletions_but_docs_forbid_deletions(self):
        (self.repo / ".agents/skills/contribute/SKILL.md").unlink()
        (self.repo / ".github/ISSUE_TEMPLATE/bug.yml").unlink()
        head = self.commit()
        self.assertEqual(self.classify(head)["plan"], "fast")

        (self.repo / "README.md").unlink()
        head2 = self.commit()
        self.assertEqual(self.classify(head2)["plan"], "full")

    def test_redline_files_always_require_full(self):
        for rel in (
            ".gitattributes",
            ".github/workflows/ci.yml",
            "docs/report.html",
            "scripts/ci.sh",
            "Makefile",
        ):
            self.git("checkout", "-q", "--detach", self.base)
            self.write(rel, "changed\n")
            head = self.commit()
            self.assertEqual(self.classify(head)["plan"], "full", rel)

    def test_extra_fast_paths_must_be_markdown(self):
        self.write("NOTES.md", "extra\n")
        head = self.commit()
        self.assertEqual(self.classify(head)["plan"], "full")
        self.assertEqual(self.classify(head, extra="NOTES.md\n")["plan"], "fast")
        with self.assertRaises(subprocess.CalledProcessError) as error:
            self.classify(head, extra="script.sh\n")
        self.assertIn(b"extra-fast-paths", error.exception.stderr)

    def test_uses_merge_base_not_branch_tips_or_last_commit(self):
        self.write("code.lua", "return 2\n")
        advanced_base = self.commit()
        self.git("checkout", "-q", "--detach", self.base)
        self.write("README.md", "Usage\n")
        head = self.commit()
        self.assertEqual(self.classify(head, base=advanced_base)["plan"], "fast")
        (self.repo / "code.lua").unlink()
        self.commit()
        self.write("CHANGELOG.md", "Release\n")
        self.assertEqual(self.classify(self.commit())["plan"], "full")

    def test_code_rename_symlink_and_executable_mode_require_full(self):
        self.write("code.lua", "return 2\n")
        self.write("README.md", "Usage\n")
        self.assertEqual(self.classify(self.commit())["plan"], "full")

        self.git("checkout", "-q", "--detach", self.base)
        (self.repo / "code.lua").rename(self.repo / "CHANGELOG.md")
        self.assertEqual(self.classify(self.commit())["plan"], "full")

        self.git("checkout", "-q", "--detach", self.base)
        (self.repo / "CHANGELOG.md").symlink_to("code.lua")
        self.assertEqual(self.classify(self.commit())["plan"], "full")

        self.git("checkout", "-q", "--detach", self.base)
        doc = self.write("docs/exec.md", "# hi\n")
        doc.chmod(0o755)
        self.assertEqual(self.classify(self.commit())["plan"], "full")

    def test_push_main_fast_vs_lockfile_and_fail_closed(self):
        self.write("code.lua", "return 2\n")
        after_code = self.commit()
        res_fast = self.classify(
            after_code,
            event="push",
            ref="refs/heads/main",
            before=self.base,
            after=after_code,
        )
        self.assertEqual(res_fast["plan"], "fast")
        self.assertEqual(res_fast["reason"], "main-fast")

        self.write("Cargo.lock", "version = 5\n")
        after_lock = self.commit()
        res_lock = self.classify(
            after_lock,
            event="push",
            ref="refs/heads/main",
            before=after_code,
            after=after_lock,
        )
        self.assertEqual(res_lock["plan"], "full")
        self.assertEqual(res_lock["reason"], "main-lockfile")

        # Initial push / non-main push / force push fail closed to full.
        self.assertEqual(
            self.classify(
                after_code,
                event="push",
                ref="refs/heads/main",
                before="0" * 40,
                after=after_code,
            )["plan"],
            "full",
        )
        self.assertEqual(
            self.classify(
                after_code,
                event="push",
                ref="refs/tags/v1.0.0",
                before=self.base,
                after=after_code,
            )["plan"],
            "full",
        )

    def test_manual_and_schedule_always_full(self):
        self.assertEqual(
            self.classify(self.base, event="workflow_dispatch", ref="refs/heads/main")[
                "reason"
            ],
            "manual",
        )
        self.assertEqual(
            self.classify(self.base, event="schedule", ref="refs/heads/main")["reason"],
            "schedule",
        )

    def test_mise_replaces_legacy_lockfiles_with_exact_project_paths(self):
        self.write("Cargo.lock", "version = 5\n")
        head = self.commit()
        self.assertEqual(self.main_push(head)["reason"], "main-lockfile")
        self.assertEqual(self.main_push(head, mise=True)["plan"], "fast")

        self.write("pkg/inputs.lock")
        head = self.commit()
        opts = dict(mise=True, full_paths="inputs.lock\nother/inputs.lock")
        self.assertEqual(self.main_push(head, **opts)["plan"], "fast")
        opts["full_paths"] += "\npkg/inputs.lock\n"
        result = self.main_push(head, **opts)
        self.assertEqual(result["plan"], "full")
        self.assertEqual(result["reason"], "main-input")

    def test_mise_uses_full_when_a_pr_commit_is_unavailable(self):
        missing = "f" * 40
        with self.assertRaises(subprocess.CalledProcessError):
            self.classify(missing)
        result = self.classify(missing, mise=True)
        self.assertEqual(result["plan"], "full")
        self.assertEqual(result["reason"], "git-unavailable")
        self.assertEqual(json.loads(result["cross-os"]), ["macos-latest", "windows-latest"])

    def test_mise_uses_full_when_git_cannot_read_the_diff(self):
        # The commit and its parent are visible to merge-base, but its tree is absent.
        self.write("README.md", "Updated\n")
        commit = self.git("cat-file", "commit", self.commit())
        _, body = commit.split("\n", 1)
        path = self.write("commit", "tree " + "f" * 40 + "\n" + body + "\n")
        head = self.git("hash-object", "-w", "-t", "commit", str(path))
        self.assertEqual(self.git("merge-base", self.base, head), self.base)
        for classify in (self.classify, self.main_push):
            with self.subTest(event=classify.__name__):
                with self.assertRaises(subprocess.CalledProcessError):
                    classify(head)
                result = classify(head, mise=True)
                self.assertEqual(result["plan"], "full")
                self.assertEqual(result["reason"], "git-unavailable")

    def test_mise_inputs_require_full_even_in_nested_projects(self):
        for path in (
            "mise.toml",
            "pkg/mise.lock",
            "pkg/.mise.ci.toml",
            "pkg/mise-tasks/test/unit",
            "pkg/.mise-tasks/test",
            "pkg/.mise/locks/tool.json",
            "pkg/.config/mise/tasks/test",
            "pkg/mise/conf.d/tools.toml",
            "pkg/.tool-versions",
        ):
            with self.subTest(path=path):
                self.git("checkout", "-q", "--detach", self.base)
                self.write(path)
                head = self.commit()
                self.assertEqual(self.main_push(head)["plan"], "fast")
                self.assertEqual(self.main_push(head, mise=True)["plan"], "full")

    def test_full_inputs_override_pr_allowlists(self):
        self.write("docs/inputs.md")
        head = self.commit()
        self.assertEqual(self.classify(head, mise=True)["plan"], "fast")
        self.assertEqual(
            self.classify(head, mise=True, full_paths="docs/inputs.md")["plan"], "full"
        )
        self.write(".agents/demo/mise-tasks/test")
        head = self.commit()
        self.assertEqual(self.classify(head)["plan"], "fast")
        self.assertEqual(self.classify(head, mise=True)["plan"], "full")

    def test_invalid_full_path_rejected(self):
        for path in ("/tmp/lock", "a/../b", "*.lock", "a\\b", "misleading "):
            with self.subTest(path=path):
                with self.assertRaises(subprocess.CalledProcessError) as error:
                    self.classify(self.base, mise=True, full_paths=path)
                self.assertIn(b"full-paths", error.exception.stderr)


if __name__ == "__main__":
    CLASSIFIER = Path(sys.argv.pop(1)).resolve()
    unittest.main()
