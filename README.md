# workflows

Shared read-only GitHub Actions reusable workflows for `weihyo` repositories.

## Available workflows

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
```

#### Inputs

| Input | Default | Description |
| --- | --- | --- |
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

### Rust CLI build (`rust-build.yml`)

Builds a locked Cargo binary for each caller-selected runner and target. Each `bin-<target>` artifact contains `<target>/<binary>` (with `.exe` on Windows). Download `bin-*` with `merge-multiple: true` to preserve these directories. The caller owns the tag trigger, CI gate, packaging, signing, and publishing. No secrets or write permissions are needed.

Example job in a tag-triggered workflow with a `check` job. Replace `COMMIT_SHA` with a reviewed commit containing this workflow before use.

```yaml
jobs:
  build:
    needs: check
    uses: weihyo/workflows/.github/workflows/rust-build.yml@COMMIT_SHA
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

- Moving major tags (such as `@v1`) track compatible updates and runner/action refreshes.
- Breaking interface changes introduce a new major tag (such as `@v2`).
