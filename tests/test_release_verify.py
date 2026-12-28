"""Offline unit tests for release-verify.yml and runner label consistency."""

import importlib.util
import sys
import unittest
from pathlib import Path
from unittest import mock


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ReleaseVerifyTest(unittest.TestCase):
    def setUp(self):
        self.mod = load_module(VERIFY_SCRIPT, "release_verify")

    def test_runner_labels_match_ci_scope(self):
        scope_text = SCOPE_SCRIPT.read_text(encoding="utf-8")
        verify_text = VERIFY_SCRIPT.read_text(encoding="utf-8")
        for const in ("LINUX_RUNNER", "MACOS_RUNNER", "WINDOWS_RUNNER"):
            scope_line = next(
                line.strip()
                for line in scope_text.splitlines()
                if line.strip().startswith(f"{const} =")
            )
            verify_line = next(
                line.strip()
                for line in verify_text.splitlines()
                if line.strip().startswith(f"{const} =")
            )
            self.assertEqual(scope_line, verify_line)

    def test_check_run_coverage_requires_gate_and_all_os(self):
        full_jobs = [
            {
                "name": "CI",
                "status": "completed",
                "conclusion": "success",
                "labels": ["ubuntu-latest"],
            },
            {
                "name": "Rust (Linux)",
                "status": "completed",
                "conclusion": "success",
                "labels": ["ubuntu-latest"],
            },
            {
                "name": "Rust (macos-latest)",
                "status": "completed",
                "conclusion": "success",
                "labels": ["macos-latest"],
            },
            {
                "name": "Rust (windows-latest)",
                "status": "completed",
                "conclusion": "success",
                "labels": ["windows-latest"],
            },
        ]
        ok, missing = self.mod.check_run_coverage(
            full_jobs, "CI", ["linux", "macos", "windows"]
        )
        self.assertTrue(ok)
        self.assertEqual(missing, [])

        # Fast-only run (macOS & Windows skipped) must be rejected.
        fast_jobs = [
            full_jobs[0],
            full_jobs[1],
            {
                "name": "Rust (macos-latest)",
                "status": "completed",
                "conclusion": "skipped",
                "labels": ["macos-latest"],
            },
        ]
        ok, missing = self.mod.check_run_coverage(
            fast_jobs, "CI", ["linux", "macos", "windows"]
        )
        self.assertFalse(ok)
        self.assertEqual(missing, ["macos", "windows"])

        # Gate job alone does not count as linux test coverage.
        ok, missing = self.mod.check_run_coverage([full_jobs[0]], "CI", ["linux"])
        self.assertFalse(ok)
        self.assertEqual(missing, ["linux"])

    def test_verify_release_accepts_tree_identical_merged_pr_when_main_ran_fast(self):
        target_sha = "a" * 40
        pr_head = "b" * 40
        tree_sha = "c" * 40

        def fake_gh_json(path: str):
            if f"runs?head_sha={target_sha}" in path:
                return {
                    "workflow_runs": [
                        {
                            "id": 200,
                            "head_sha": target_sha,
                            "head_branch": "main",
                            "event": "push",
                            "status": "completed",
                            "conclusion": "success",
                        }
                    ]
                }
            if path.startswith(f"repos/o/r/commits/{target_sha}/pulls"):
                return [
                    {
                        "base": {"ref": "main"},
                        "merged_at": "2026-12-28T10:00:00Z",
                        "head": {"sha": pr_head},
                    }
                ]
            if path == f"repos/o/r/commits/{pr_head}":
                return {"commit": {"tree": {"sha": tree_sha}}}
            if f"runs?head_sha={pr_head}" in path:
                return {
                    "workflow_runs": [
                        {
                            "id": 150,
                            "head_sha": pr_head,
                            "head_branch": "feat",
                            "event": "pull_request",
                            "status": "completed",
                            "conclusion": "success",
                        }
                    ]
                }
            raise AssertionError(f"Unexpected path: {path}")

        def fake_jobs(_repo: str, run_id: int):
            if run_id == 200:
                return [
                    {
                        "name": "CI",
                        "status": "completed",
                        "conclusion": "success",
                        "labels": ["ubuntu-latest"],
                    },
                    {
                        "name": "Rust (Linux)",
                        "status": "completed",
                        "conclusion": "success",
                        "labels": ["ubuntu-latest"],
                    },
                ]
            if run_id == 150:
                return [
                    {
                        "name": "CI",
                        "status": "completed",
                        "conclusion": "success",
                        "labels": ["ubuntu-latest"],
                    },
                    {
                        "name": "Rust (Linux)",
                        "status": "completed",
                        "conclusion": "success",
                        "labels": ["ubuntu-latest"],
                    },
                    {
                        "name": "Rust (macos-latest)",
                        "status": "completed",
                        "conclusion": "success",
                        "labels": ["macos-latest"],
                    },
                    {
                        "name": "Rust (windows-latest)",
                        "status": "completed",
                        "conclusion": "success",
                        "labels": ["windows-latest"],
                    },
                ]
            raise AssertionError(run_id)

        with (
            mock.patch.object(self.mod, "gh_json", side_effect=fake_gh_json),
            mock.patch.object(self.mod, "gh_run_jobs", side_effect=fake_jobs),
        ):
            run_id, verified_sha = self.mod.verify_release(
                "o/r", target_sha, tree_sha, "ci.yml", ["linux", "macos", "windows"], "CI"
            )
        self.assertEqual(run_id, 150)
        self.assertEqual(verified_sha, pr_head)

    def test_verify_release_rejects_mismatched_tree_and_failed_main(self):
        target_sha = "a" * 40
        pr_head = "b" * 40
        tree_sha = "c" * 40

        def failed_main(_path: str):
            return {
                "workflow_runs": [
                    {
                        "id": 300,
                        "head_sha": target_sha,
                        "head_branch": "main",
                        "event": "push",
                        "status": "completed",
                        "conclusion": "failure",
                    }
                ]
            }

        with mock.patch.object(self.mod, "gh_json", side_effect=failed_main):
            with self.assertRaisesRegex(RuntimeError, "refusing release"):
                self.mod.verify_release(
                    "o/r", target_sha, tree_sha, "ci.yml", ["linux", "macos"], "CI"
                )

        def mismatched_tree(path: str):
            if "runs?" in path:
                return {"workflow_runs": []}
            if "/pulls" in path:
                return [
                    {
                        "base": {"ref": "main"},
                        "merged_at": "2026-12-28T10:00:00Z",
                        "head": {"sha": pr_head},
                    }
                ]
            if path == f"repos/o/r/commits/{pr_head}":
                return {"commit": {"tree": {"sha": "d" * 40}}}
            raise AssertionError(path)

        with mock.patch.object(self.mod, "gh_json", side_effect=mismatched_tree):
            with self.assertRaisesRegex(RuntimeError, "Release blocked"):
                self.mod.verify_release(
                    "o/r", target_sha, tree_sha, "ci.yml", ["linux", "macos"], "CI"
                )


if __name__ == "__main__":
    VERIFY_SCRIPT = Path(sys.argv.pop(1)).resolve()
    SCOPE_SCRIPT = Path(sys.argv.pop(1)).resolve()
    unittest.main()
