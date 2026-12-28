# workflows

Shared read-only GitHub Actions reusable workflows for `weihyo` repositories.

## Entry Points

- Environment and tools: repository file checks use `hk`, `uv`, and `python3`. See [hk.pkl](hk.pkl) for the minimum `hk` version. For workflow changes, install [arbitre](https://arbitre.jdx.dev/install) and ShellCheck. Use the arbitre version pinned in [actions-lint.yml](.github/workflows/actions-lint.yml) to match CI. Fixture verification uses the pinned Rust toolchain in each fixture's `rust-toolchain.toml` (`1.100.1`).
- Workflows: name reusable workflows `.github/workflows/<domain>-<task>.yml` with a matching title (e.g. `Rust Build`). Use kebab-case for job IDs, inputs and outputs. Self-tests run via `.github/workflows/test.yml`.
- Fixtures: `tests/fixtures/rust-default/` tests the built-in Cargo defaults without `scripts/ci.sh`; `tests/fixtures/rust-script/` tests the `scripts/ci.sh` hook contract including feature flags and Windows-only regression handling.
- Local checks: run `hk check --all` for repository file and YAML/TOML/shell executable checks; extract and run `tests/test_ci_scope.py` and `tests/test_release_verify.py`, run `bash -n tests/fixtures/rust-script/scripts/ci.sh`, and execute `cargo` / `make check` / `make test` inside fixture directories when modifying workflow commands or fixtures.
- Usage documentation: see [README.md](./README.md).

## Working Constraints

- Read the affected workflows, fixtures, and `README.md` before editing; keep changes scoped to the request and preserve unrelated edits.
- Keep workflow definitions, fixture tests, and documentation owning their own facts without duplicating step lists unnecessarily.
- Keep checks and fixes separate. Review diffs after any hook fix and never auto-stage files.

## Contributions

For any change intended for commit, read [contribute](.agents/skills/contribute/SKILL.md) before starting. Keep the [pinned copy](.agents/contribute.lock.json) unchanged between upgrades. Put project rules here.

- Write PRs in English. No changelog is maintained.
- Follow the [local checks](#entry-points). Before merge, require the `CI` aggregate gate and every planned [Test workflows](.github/workflows/test.yml) job to pass on the latest PR head, including scope classification, unit tests, shell and Actions lint, both Rust CI fixture matrices, the cross-platform build and artifact verification.

## Project Boundaries

- **Read-only workflows only**: reusable workflows in this repository must require at most read-only permissions (`contents: read`, plus `actions: read` when inspecting workflow runs in `release-verify.yml`) and zero secrets. Release pipelines with write permissions, OIDC tokens, or deploy keys do not belong here.
- **Pinned actions**: every third-party `uses:` step inside reusable workflows and self-tests must pin a full 40-character commit SHA with a trailing version comment, and `actions/checkout` must set `persist-credentials: false`.
- **Compatibility**: compare the change with the current major and its callers. Check paths, inputs and defaults, outputs, permissions, required checks, script hooks and artifact layout. Exercise affected callers or fixtures and recommend the [version bump](README.md#versioning). If compatibility is uncertain, do not move the major tag.
- **Self-tested before release**: changes to reusable workflows must pass `.github/workflows/test.yml` (`arbitre`, `shellcheck`, unit tests, and 3-OS fixture runs) before merging to `main` or moving a major tag. Verify the released commit and both tag targets when authorized to publish.
