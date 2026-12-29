# workflows

Shared read-only GitHub Actions reusable workflows for `weihyo` repositories.

## Available workflows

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

#### Classification rules (fail-closed)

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
