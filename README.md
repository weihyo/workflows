# workflows

Shared read-only GitHub Actions reusable workflows for `weihyo` repositories.

## Available workflows

### Actions Lint (`actions-lint.yml`)

Checks the caller's repository with arbitre and ShellCheck on one Ubuntu runner. The job needs only `contents: read` and no secrets. It verifies the arbitre download against a pinned SHA-256 digest and runs `arbitre --no-online --shellcheck shellcheck` at the repository root.

For repositories without Rust CI, add this job to an existing workflow with `contents: read`.

```yaml
jobs:
  actions-lint:
    uses: weihyo/workflows/.github/workflows/actions-lint.yml@v1
```

For Rust CI, enable `lint-actions` instead of adding a second job. Check existing findings locally before enabling it: a lint failure fails the workflow, including any release that requires it.

### Rust CI (`rust-ci.yml`)

Runs pinned-toolchain Rust checks and tests across Linux, macOS, and Windows with minimal `contents: read` permissions and `Swatinem/rust-cache` (saved only on `main`).

Caller workflow (`.github/workflows/ci.yml`):

```yaml
name: CI

on:
  workflow_call:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true

jobs:
  ci:
    uses: weihyo/workflows/.github/workflows/rust-ci.yml@v1
    with:
      lint-actions: true
```

#### Inputs

| Input | Default | Description |
| --- | --- | --- |
| `lint-actions` | `false` | Run Actions lint once, independently of the Rust matrix and `working-directory`. |
| `os` | `'["ubuntu-24.04", "macos-15", "windows-2025"]'` | JSON array of GitHub-hosted runner labels |
| `working-directory` | `'.'` | Relative path to the Cargo project and optional `scripts/ci.sh` |
| `linux-apt-packages` | `""` | Space-separated package names, for example `pkg-config libxdo-dev`. Only Linux runners install them, before Rust checks. |
| `timeout-minutes` | `30` | Job timeout in minutes for each runner in the matrix |

Leave `linux-apt-packages` empty to skip apt. Use plain package names from the runner's configured repositories. Options, version constraints and paths fail validation before apt runs.

#### Repository contract (`scripts/ci.sh`)

Repositories that match the standard Cargo commands need no script. When `scripts/ci.sh` is absent, `rust-ci.yml` runs:

- `Format` (Linux): `cargo fmt --all -- --check`
- `Lint` (all OS): `cargo clippy --locked --workspace --all-targets -- -D warnings`
- `Docs` (Linux): `RUSTDOCFLAGS="-D warnings" cargo doc --locked --workspace --no-deps`
- `Test` (all OS): `cargo test --locked --workspace --no-fail-fast`

Repositories with custom feature matrices, packaging checks, or OS-specific tests place a `scripts/ci.sh` script implementing four subcommands (`fmt`, `lint`, `doc`, `test`). When `scripts/ci.sh` exists, `rust-ci.yml` invokes `bash scripts/ci.sh <stage>` for each stage using `shell: bash` on all runners, and the repository's `Makefile` forwards matching targets to the same script. See `tests/fixtures/rust-script/` for a complete example.

### Rust Build (`rust-build.yml`)

Builds a locked Cargo binary for each caller-selected runner and target. Each `bin-<target>` artifact contains `<target>/<binary>` (with `.exe` on Windows). Download `bin-*` with `merge-multiple: true` to preserve these directories. The caller owns the tag trigger, CI gate, packaging, signing, and publishing. No secrets or write permissions are needed.

Example job in a tag-triggered workflow with a `check` job:

```yaml
jobs:
  build:
    needs: check
    permissions:
      contents: read
    uses: weihyo/workflows/.github/workflows/rust-build.yml@v1
    with:
      package: example-cli
      binary: example
      tag: ${{ github.ref_name }}
      targets: >-
        [
          {"os":"ubuntu-24.04","target":"x86_64-unknown-linux-gnu"},
          {"os":"macos-15","target":"aarch64-apple-darwin"},
          {"os":"windows-2025","target":"x86_64-pc-windows-msvc"}
        ]
```

Use a unique target triple per entry. The tag must match `tag-prefix` (default `v`, use `""` for bare versions) followed by the package version. Set `fat-lto: true` to override the Cargo release profile or `working-directory` to build a project outside the repository root. The binary name excludes the Windows extension.

## Versioning

All workflows in this repository share one version. Callers use `@v1` to receive compatible changes without editing their workflows. Grant only `contents: read` and pass no secrets. To lint these examples, merge the `unpinned-uses` exception from [`.github/arbitre.yaml`](.github/arbitre.yaml) into the caller's configuration. It accepts major tags for `actions/*` and reusable workflows in `weihyo/workflows` and `weihyo/homebrew-tap`. Pin other external actions and workflows to full commit SHAs. Within this repository, use `./.github/workflows/<file>.yml` to test the same revision.

Release fixes as patches and backward-compatible additions as minors. A change that breaks callers, such as removing a workflow path, making an input mandatory or changing artifact paths, needs a new major. Publish an immutable `vX.Y.Z` tag on the tested commit, then point `vX` at the same commit. Never move an older major to a breaking release.
