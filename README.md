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

#### Repository contract (`scripts/ci.sh`)

Repositories that match the standard Cargo commands need no script. When `scripts/ci.sh` is absent, `rust-ci.yml` runs:

- `Format` (Linux): `cargo fmt --all -- --check`
- `Lint` (all OS): `cargo clippy --locked --workspace --all-targets -- -D warnings`
- `Docs` (Linux): `RUSTDOCFLAGS="-D warnings" cargo doc --locked --workspace --no-deps`
- `Test` (all OS): `cargo test --locked --workspace --no-fail-fast`

Repositories with custom feature matrices, packaging checks, or OS-specific tests place a `scripts/ci.sh` script implementing four subcommands (`fmt`, `lint`, `doc`, `test`). When `scripts/ci.sh` exists, `rust-ci.yml` invokes `bash scripts/ci.sh <stage>` for each stage using `shell: bash` on all runners, and the repository's `Makefile` forwards matching targets to the same script. See `tests/fixtures/rust-script/` for a complete example.

## Versioning

- Moving major tags (such as `@v1`) track compatible updates and runner/action refreshes.
- Breaking interface changes introduce a new major tag (such as `@v2`).
