"""Exercise the actual reusable workflow steps offline on a clean Linux runner."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def workflow(name):
    path = f".github/workflows/mise-{name}.yml"
    return json.loads(subprocess.check_output(["yq", "-o=json", "explode(.)", path]))["jobs"]


CI = workflow("ci")
RELEASE = workflow("release")


def script(job, key):
    return next(
        s["run"] for s in job["steps"] if s.get("id") == key or s.get("name") == key
    )


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / "output"
        self.env = dict(
            RUNNER_TEMP=tmp.name,
            GITHUB_OUTPUT=str(self.output),
            GITHUB_ENV=str(self.root / "env"),
            MISE_CONFIG_DIR=str(self.root / "config"),
            MISE_TRUSTED_CONFIG_PATHS=tmp.name,
            RELEASE_VERSION="0.1.0",
            RELEASE_REVISION="a" * 40,
            BUNDLE="assets",
        )

    def execute(self, command, *, valid=True, bash=False, **env):
        result = subprocess.run(
            ["bash", "-ec", command] if bash else [sys.executable, "-I", "-c", command],
            cwd=self.root,
            env={**os.environ, **self.env, **env},
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode == 0, valid, result.stderr + result.stdout)

    def test_runner_selection_and_project_cache(self):
        settings = dict(PROJECT=".", MACOS="macos-latest", WINDOWS="windows-latest",
                        PLATFORMS='["linux","windows"]', CACHE_PATHS="build", CACHE_INPUTS="native.lock")
        prepare = script(CI["linux"], "prepare")
        keys = []
        for value in ("one", "two"):
            (self.root / "native.lock").write_text(value)
            self.execute(prepare, **settings)
            lines = self.output.read_text().splitlines()
            self.assertEqual(lines[-2], 'cross=["windows-latest"]')
            keys.append(lines[-1])
        self.assertNotEqual(*keys)
        for change in (dict(PLATFORMS='["linux","self-hosted"]'), dict(PLATFORMS="[]"),
                       dict(CACHE_PATHS="../outside"), dict(CACHE_INPUTS="missing"), dict(PROJECT="..")):
            self.execute(prepare, valid=False, **{**settings, **change})

    def test_missing_or_failing_project_task_blocks_the_gate(self):
        # A same-named global task must never hide a missing project task.
        config = self.root / "config"
        config.mkdir()
        (config / "config.toml").write_text('[tasks]\ntest = "true"\n')
        project = self.root / "mise.toml"
        project.write_text('[tasks]\ncheck = "true"\nverify = "true"\n')
        require = script(CI["linux"], "Require the project task contract")
        self.execute(require, valid=False, bash=True, SETUP="false")
        project.write_text(project.read_text() + 'test = "exit 42"\n')
        self.execute(require, bash=True, SETUP="false")
        self.execute(require, valid=False, bash=True, SETUP="true")
        self.execute(script(CI["linux"], "Test"), valid=False, bash=True)
        self.gate(False, LINUX="failure", CROSS="skipped")

    def gate(self, valid, **changes):
        env = dict(GITHUB_EVENT_NAME="pull_request", SCOPE="success", LINUX="success",
                   PLAN="full", CROSS="success", RUNNERS='["windows-latest"]',
                   REQUIRE_LINT="true", LINT="success")
        self.execute(CI["gate"]["steps"][0]["run"], bash=True, valid=valid, **{**env, **changes})

    def test_gate_requires_expected_jobs(self):
        self.gate(True)
        self.gate(True, PLAN="fast", CROSS="skipped")
        self.gate(True, RUNNERS="[]", CROSS="skipped")
        self.gate(False, LINT="failure")
        self.gate(False, PLAN="fast", GITHUB_EVENT_NAME="schedule", CROSS="skipped")
        self.gate(False, CROSS="skipped")
        self.gate(False, CROSS="cancelled")
        self.gate(False, SCOPE="failure")
        self.gate(False, RUNNERS="")

    def test_plan_rejects_untrusted_runner_and_target_names(self):
        plan = self.root / "plan.json"
        target = {"target": "opaque-01", "runner": "ubuntu-latest"}
        for rows in ([], [target, target], [target, dict(target, target="OPAQUE-01")],
                     [dict(target, target="../bad")], [dict(target, runner="self-hosted")],
                     [dict(target, command="true")], [target]):
            plan.write_text(json.dumps(rows))
            self.execute(script(RELEASE["plan"], "validate"),
                         RELEASE_PLAN=str(plan), valid=rows == [target])
        self.assertEqual(self.output.read_text().strip(), "targets=" + json.dumps([target]))

    def stage(self, name):
        path = self.root / "package"
        path.mkdir()
        (path / "data.bin").write_bytes(name.encode())
        self.execute(script(RELEASE["build"], "Record the verified files and their digests"),
                     RELEASE_TARGET=name)
        stage = self.root / "incoming" / f"assets-stage-{name}"
        stage.parent.mkdir(exist_ok=True)
        (self.root / "stage").rename(stage)
        return stage

    def collect(self, valid):
        rows = [{"target": t, "runner": "ubuntu-latest"} for t in ("first", "second")]
        self.execute(script(RELEASE["collect"], "verify"), valid=valid, PLANNED_TARGETS=json.dumps(rows))

    def test_single_download_is_flat_and_still_checked(self):
        stage = self.stage("first")
        for item in list(stage.iterdir()):
            item.rename(stage.parent / item.name)
        stage.rmdir()
        # One downloaded match cannot satisfy a plan with two targets.
        self.collect(False)
        (self.root / "bundle").rmdir()
        planned = json.dumps([{"target": "first", "runner": "ubuntu-latest"}])
        path = self.root / "incoming" / "files" / "data.bin"
        path.write_bytes(b"changed")
        self.execute(script(RELEASE["collect"], "verify"), valid=False, PLANNED_TARGETS=planned)
        (self.root / "bundle").rmdir()
        path.write_bytes(b"first")
        self.execute(script(RELEASE["collect"], "verify"), PLANNED_TARGETS=planned)
        self.assertEqual((self.root / "bundle" / "first" / "data.bin").read_bytes(), b"first")

    def test_bundle_preserves_bytes_and_relative_paths(self):
        for name in ("first", "second"):
            self.stage(name)
        self.collect(True)
        bundle = self.root / "bundle"
        manifest = (bundle / "manifest.json").read_bytes()
        self.assertEqual(self.output.read_text().strip(), "sha256=" + hashlib.sha256(manifest).hexdigest())
        data = json.loads(manifest)
        self.assertEqual(data["revision"], self.env["RELEASE_REVISION"])
        self.assertEqual(data["version"], self.env["RELEASE_VERSION"])
        self.assertEqual([a["path"] for a in data["artifacts"]], ["first/data.bin", "second/data.bin"])
        for item in data["artifacts"]:
            artifact = bundle / item["path"]
            self.assertEqual(artifact.read_text(), artifact.parent.name)
            self.assertEqual(hashlib.sha256(artifact.read_bytes()).hexdigest(), item["sha256"])

    def test_incomplete_or_changed_delivery_is_rejected(self):
        for fault in ("lost-target", "missing", "modified", "extra", "wrong-revision", "link"):
            with self.subTest(fault=fault):
                stage = self.stage("first")
                path = stage / "files" / "data.bin"
                if fault != "lost-target":
                    self.stage("second")
                if fault == "missing":
                    path.unlink()
                elif fault == "modified":
                    path.write_bytes(b"different")
                elif fault == "extra":
                    (stage / "files" / "extra").touch()
                elif fault == "wrong-revision":
                    manifest = stage / "manifest.json"
                    manifest.write_text(manifest.read_text().replace("a" * 40, "b" * 40))
                elif fault == "link":
                    (stage / "files" / "link").symlink_to(path)
                self.collect(False)
                shutil.rmtree(self.root / "incoming")
                shutil.rmtree(self.root / "bundle")


if __name__ == "__main__":
    unittest.main()
