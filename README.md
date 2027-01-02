# workflows

Shared read-only GitHub Actions reusable workflows for `weihyo` repositories.

## Mise workflows

[**Mise CI**](.github/workflows/mise-ci.yml) and [**Mise Release**](.github/workflows/mise-release.yml) run the same named tasks across projects. A new toolchain only changes the caller. Both workflows use GitHub-hosted runners, read-only contents and no secrets. The older [Rust CI](#rust-ci-rust-ciyml) and [Rust Build](#rust-build-rust-buildyml) entry points retain their v2 semantics.

### Adopt the task contract

1. Copy [the task template](templates/mise.toml) to the project or extend its existing mise configuration. Define tool versions and native commands there. The [Rust](tests/fixtures/rust-default/mise.toml), [Python](tests/fixtures/mise-python/mise.toml) and [Node](tests/fixtures/mise-node/mise.toml) fixtures show three implementations of the same interface.
2. Copy [ci.yml](templates/ci.yml) into `.github/workflows/`. Replace `REVIEWED_SHA` in caller templates with the **same reviewed provider commit** containing both workflows. Do not assume a published major already contains these files. Preserve the top-level `CI` job for branch protection and release evidence. Add any project-specific jobs to its dependencies and check their results.
3. On a clean runner, compare actual jobs, test suites, flags and platform coverage with the existing pipeline. Switch hooks and developer instructions before removing Makefiles and the `scripts/ci.sh` dispatcher. Removing that script while still calling Rust CI silently selects the default Cargo commands.

Both workflows pin mise and use the checked-out project's configuration. The installer uses locked installation when a project lockfile is present. Include all target platforms in the lock. Keep complex operations in focused scripts or file tasks. Expose native build commands for contributors who prefer them.

| Task | Contract |
| --- | --- |
| `setup` | Optional. Prepare system packages and project dependencies on the current runner. |
| `check` | Required. Read-only quality checks, for example `fmt:check`, `lint` and `doc`. Keep auto-fixes and tests separate. |
| `test` | Required. Run suites and feature combinations applicable to the current platform. |
| `verify` | Required local entry point. Run `check` then `test` once each, using ordered mise steps. |
| `dev`, `build`, `fmt`, `clean`, `test:integration`, `bench` | Optional project commands. |

Run `mise install` (or `mise install --locked`), then `mise run verify` in the project directory. Reproduce an individual CI failure with e.g. `mise run --no-global --force test`. CI runs `check` and `test` separately for useful logs. A missing or failing required task fails the job. Neither global tasks nor a built-in language fallback can satisfy the contract.

### Mise CI inputs

| Input | Default | Meaning |
| --- | --- | --- |
| `working-directory` | `.` | Project directory inside the checkout. |
| `platforms` | `["linux","macos","windows"]` | JSON array. Linux runs first. Full plans then fan out to the other requested platforms. |
| `setup`, `lint-actions` | `false` | Request project setup on every runner or one separate Actions lint job. |
| `full-paths` | Empty | Extra exact repository-relative file paths, one per line. Include native locks, version files and custom task sources. |
| `cache-paths`, `cache-inputs` | Empty | Opt in with both lists. Give checkout-relative cache directories and existing input files, one per line, without globs or traversal. |
| `timeout-minutes` | `30` | Limit per platform. |

Mise CI calls CI Scope with `mise: true`. This replaces the legacy lockfile list with mise configuration, locks, task directories, `full-paths` and `cache-inputs`. These win over fast-path allowlists on PRs and main pushes. The workflow returns `plan`. Cache keys include the OS, architecture, project location, mise files and caller-supplied paths and input digests. Only successful main pushes save a cache. Release builds use no project cache.

If Git cannot find a PR commit or read the diff, Mise CI runs the full plan (`git-unavailable`). Invalid path inputs still fail classification. Callers that omit `mise: true` keep the v2 error handling.

### Mise Release inputs and outputs

Use [release.yml](templates/release.yml) for tags. Its separate [Release Verify](#release-verify-release-verifyyml) job requires `actions: read` and proves the exact Git tree passed the named gate and required OS families. Align `required-os` with the CI platforms. For a **read-only rehearsal**, call Mise Release directly as in [the self-tests](.github/workflows/test.yml). Artifact assembly alone provides no authorization to publish.

Pass a required string `version` (the template passes the full tag), optional `working-directory`, `setup`, `timeout-minutes` (45 per target) and `artifact-name` (default `release-assets`, unique per call in a run). Project tasks must validate the version against the project. All tasks receive `RELEASE_VERSION` and `RELEASE_REVISION` (the checked-out event SHA).

1. `release:plan` writes a JSON array to the file named by `RELEASE_PLAN` on Linux. Each row contains exactly a supported hosted `runner` and a unique case-insensitive `target` ID. For example, `[{"runner":"ubuntu-latest","target":"cli-x64"},{"runner":"macos-latest","target":"desktop-arm64"}]`. The workflow validates the matrix before scheduling any targets.
2. Each fresh target runner receives `RELEASE_TARGET` and an empty absolute `RELEASE_DIR`. Run `build:release` once, then `release:package` to write final files there, then `release:verify` to check those files. Do not chain another build from the packaging or verification tasks. Archive files that need executable permissions. Hidden files and symlinks are rejected.
3. The workflow records relative paths and SHA-256 digests, transfers target artifacts, and recomputes all digests in a clean job without checking out or running the project. Missing targets, changed contents and extra files fail collection.
4. A trusted job can download the bundle by `artifact-id`. Check `manifest.json` against the `manifest-sha256` output, verify its revision and version, and check every listed file before signing or publishing those exact bytes. Keep OIDC, publishing permissions and credentials in the caller. The manifest has this shape.

```json
{
  "revision": "<event SHA>",
  "version": "v1.0.0",
  "artifacts": [{"path": "cli-x64/example.zip", "sha256": "<hex digest>"}]
}
```

## Existing workflows

### Actions Lint (`actions-lint.yml`)

Checks the caller's repository with arbitre and ShellCheck on one Ubuntu runner. The job needs only `contents: read` and no secrets. It verifies the arbitre download against a pinned SHA-256 digest and runs `arbitre --no-online --shellcheck shellcheck` at the repository root.

For repositories without Rust CI, add this job to an existing workflow with `contents: read`:

```yaml
jobs:
  actions-lint:
    uses: weihyo/workflows/.github/workflows/actions-lint.yml@v2
```

For Rust CI, enable `lint-actions` instead of adding a second job. Check existing findings locally before enabling it: a lint failure fails the workflow.

### CI Scope (`ci-scope.yml`)

Use [CI Scope](.github/workflows/ci-scope.yml) as the single decision point for execution plans (`fast` vs `full`) and centralized GitHub-hosted runner labels (`linux-runner`, `macos-runner`, `windows-runner`, `cross-os`). It requires only `contents: read` and no secrets.

#### Default v2 classification rules (fail-closed)

- `pull_request`: selects `fast` (`pr-light`) only when a nonempty diff against the unique merge base touches ordinary non-executable (`100644`) files matching the built-in non-platform allowlist (`.agents/`, `skills-lock.json`, `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/arbitre.yaml`, `.github/main-branch-protection.json`, `.github/CODEOWNERS`, `.github/FUNDING.yml`, `.github/SECURITY.md`, root `README.md`, `CHANGELOG.md`, `AGENTS.md`, `CONTRIBUTING*.md`, `LICENSE*`, `THIRD_PARTY_NOTICES.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `docs/**/*.md`, `hk.pkl`, `.gitignore`) or optional `extra-fast-paths` (exact repository-relative `.md` paths, one per line). Deletions are allowed only inside `.agents/`, `skills-lock.json`, and `.github/ISSUE_TEMPLATE/`. Symlinks, submodules, executable mode changes, cross-path renames, `.gitattributes`, `.github/workflows/**`, scripts, build manifests, and non-Markdown files under `docs/` always select `full`.
- `push` to `refs/heads/main`: selects `fast` (`main-fast`) unless the `before..after` diff touches a lockfile or toolchain file (`Cargo.lock`, `rust-toolchain.toml`, `build.zig.zon`, `package-lock.json`, `uv.lock`) or lineage cannot be verified, in which case it selects `full` (`main-lockfile`) to refresh default-branch caches.
- `workflow_dispatch`, `schedule`, `workflow_call`, and all other events always select `full`.

### Rust CI (`rust-ci.yml`)

Runs two-stage Linux-first Rust CI with pinned toolchains, `contents: read`, and `Swatinem/rust-cache` (saved only on `main`). Stage 1 (`linux`) validates `plan` and runs `fmt`, `lint`, `doc`, and `test` on `linux-runner`. Stage 2 (`cross`) runs `lint` and `test` across `cross-os` only after Stage 1 succeeds and `plan != 'fast'`.

Standard caller workflow (`.github/workflows/ci.yml`):

```yaml
name: CI

on:
  workflow_call:
  workflow_dispatch:
  pull_request:
  push:
    branches: [main]
  schedule:
    - cron: "17 19 * * 0"

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  scope:
    uses: weihyo/workflows/.github/workflows/ci-scope.yml@v2

  ci:
    needs: scope
    uses: weihyo/workflows/.github/workflows/rust-ci.yml@v2
    with:
      lint-actions: true
      plan: ${{ needs.scope.outputs.plan }}
      linux-runner: ${{ needs.scope.outputs.linux-runner }}
      cross-os: ${{ needs.scope.outputs.cross-os }}

  gate:
    name: CI
    if: always()
    needs: [scope, ci]
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - name: Require a valid plan and every planned job
        shell: bash
        env:
          PLAN: ${{ needs.scope.outputs.plan }}
          REASON: ${{ needs.scope.outputs.reason }}
          SCOPE_RESULT: ${{ needs.scope.result }}
          CI_RESULT: ${{ needs.ci.result }}
        run: |
          set -euo pipefail
          [[ "$PLAN" == full || ( ( "$GITHUB_EVENT_NAME" == pull_request || ( "$GITHUB_EVENT_NAME" == push && "$GITHUB_REF" == refs/heads/main ) ) && "$PLAN" == fast ) ]]
          [[ "$SCOPE_RESULT" == success && "$CI_RESULT" == success ]]
          echo "Passed $PLAN plan ($REASON)." >> "$GITHUB_STEP_SUMMARY"
```

#### Inputs

| Input | Default | Description |
| --- | --- | --- |
| `lint-actions` | `false` | Run Actions lint once from the repository root. |
| `plan` | `full` | Execution plan (`fast` or `full`). |
| `linux-runner` | `ubuntu-latest` | GitHub-hosted Linux runner label for Stage 1. |
| `cross-os` | `'["macos-latest", "windows-latest"]'` | Non-empty JSON array of cross-platform runner labels for Stage 2. |
| `working-directory` | `.` | Relative directory containing the Cargo project and optional `scripts/ci.sh`. |
| `linux-apt-packages` | `""` | Space-separated apt package names installed on Linux before Rust checks. |
| `timeout-minutes` | `30` | Job timeout in minutes for each runner. |

#### Repository contract (`scripts/ci.sh`)

Repositories that match the standard Cargo commands need no script. When `scripts/ci.sh` is absent, `rust-ci.yml` runs:

- `Format` (Linux): `cargo fmt --all -- --check`
- `Lint` (all OS): `cargo clippy --locked --workspace --all-targets -- -D warnings`
- `Docs` (Linux): `RUSTDOCFLAGS="-D warnings" cargo doc --locked --workspace --no-deps`
- `Test` (all OS): `cargo test --locked --workspace --no-fail-fast`

Repositories with custom feature matrices, packaging checks, or OS-specific tests place a `scripts/ci.sh` script implementing four subcommands (`fmt`, `lint`, `doc`, `test`). When `scripts/ci.sh` exists, `rust-ci.yml` invokes `bash scripts/ci.sh <stage>` using `shell: bash` on all runners, and the repository's `Makefile` forwards matching targets to the same script. See `tests/fixtures/rust-script/` for a complete example.

### Release Verify (`release-verify.yml`)

Verifies on a single Ubuntu runner that the release commit is an ancestor of `origin/main`, that the latest completed `main` CI run (if any) did not fail, and that a successful `ci.yml` run proved both the `CI` gate and every required OS family (`linux`, `macos`, `windows`) for the exact Git tree SHA (matching either the release commit itself or its rebase-merged `main` PR head). Outputs `verified-run-id`, `verified-sha`, and the centralized runner labels (`linux-runner`, `macos-runner`, `windows-runner`). Requires `contents: read` and `actions: read` with zero secrets.

```yaml
jobs:
  verify:
    permissions:
      contents: read
      actions: read
    uses: weihyo/workflows/.github/workflows/release-verify.yml@v2
```

### Rust Build (`rust-build.yml`)

Builds a locked Cargo binary for each caller-selected runner and target. Each `bin-<target>` artifact contains `<target>/<binary>` (with `.exe` on Windows). Download `bin-*` with `merge-multiple: true` to preserve these directories. The caller owns the tag trigger, release verification, packaging, signing, and publishing. No secrets or write permissions are needed.

```yaml
jobs:
  build:
    needs: verify
    permissions:
      contents: read
    uses: weihyo/workflows/.github/workflows/rust-build.yml@v2
    with:
      package: example-cli
      binary: example
      tag: ${{ github.ref_name }}
      targets: >-
        [
          {"os":"${{ needs.verify.outputs.macos-runner }}","target":"aarch64-apple-darwin"},
          {"os":"ubuntu-24.04","target":"x86_64-unknown-linux-gnu"},
          {"os":"ubuntu-24.04-arm","target":"aarch64-unknown-linux-gnu"},
          {"os":"${{ needs.verify.outputs.windows-runner }}","target":"x86_64-pc-windows-msvc"}
        ]
```

## Versioning

All workflows in this repository share one version. Callers use `@v2` to receive compatible updates without editing their workflows. Grant only read-only permissions and pass no secrets. To lint these examples, merge the `unpinned-uses` exception from [`.github/arbitre.yaml`](.github/arbitre.yaml) into the caller's configuration. Within this repository, use `./.github/workflows/<file>.yml` to test the same revision.

Release fixes as patches and backward-compatible additions as minors. A change that breaks callers needs a new major. Publish an immutable `vX.Y.Z` tag on the tested commit, then point `vX` at the same commit. Never move an older major to a breaking release.
