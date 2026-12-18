---
name: contribution-flow
description: Repository contribution workflow for weihyo/workflows changes intended for commit. Covers Issue handling, branch setup, verification gates, commit and PR conventions, pre-merge squash-rebase, CI checks, rebase merge authorization, and local cleanup.
---

# Contribution flow

Run commands from the repository root. Follow `AGENTS.md` for workflow and testing rules. Stop at the user's requested stage; implementing a change does not by itself authorize committing, pushing, or merging.

## Project settings

Maintain these repository-specific settings to match the project configuration; reference `.github/` templates instead of duplicating their checklists:

- **Default branch**: `main`
- **Language**: `English`
- **Issue policy**: `optional; no .github/ISSUE_TEMPLATE/ configured`
- **PR template**: `.github/PULL_REQUEST_TEMPLATE.md`
- **Local gate**: `hk check --all` (plus `make -C tests/fixtures/rust-script check test` and `cargo` checks in `tests/fixtures/rust-default` when fixture behavior changes)
- **Required CI checks**: `Test workflows` (`.github/workflows/test.yml`: `lint`, `rust-default`, `rust-script` across Linux, macOS, and Windows)
- **Merge strategy**: `rebase merge after rebasing onto the latest main and squashing branch commits locally`
- **Commit convention override**: `inherit the default rules below`
- **Changelog**: `none`

## Commit and PR conventions

Apply these rules to final branch commits and PR titles (because merges use `--rebase`, the final commits on the branch land directly on `main`):

- **No `type:` prefix**: Do not use Conventional Commits prefixes (`feat:`, `fix:`, `chore:`, etc.).
- **Subject**: Write one imperative sentence describing the observable outcome, not the action, with no trailing period. Keep it within about 70 characters in English.
- **Body**: Explain why the change is needed and any constraints callers or maintainers need to know. Include a body only when the subject cannot convey the motivation or the change is substantial.
- **Atomicity**: Keep one verifiable goal per final commit, with workflow definitions, fixtures, and docs together.
- **Trailers**: Never add `Signed-off-by` or fabricate `Co-authored-by` emails.
- **Branch naming**: Use a short, descriptive lowercase `kebab-case` slug (prefix with `<issue>-` when linked to an Issue).
- **Body files**: Allocate a separate `mktemp` file for each Issue or PR body, carry its absolute path across shells, delete only that file after successful creation, and retain it on failure for retry.

## 1. Workspace and branch

Inspect Git status before writing or switching branches. When `coord` is active in this checkout, inspect active sessions and follow the coordinator's rules. For an ordinary clean, unoccupied checkout, branch from fresh `main`:

```sh
git checkout main && git pull --ff-only &&
  git checkout -b "<kebab-slug>"
```

## 2. Implement and run the gate

Follow `AGENTS.md` and run `hk check --all` (plus fixture checks when relevant).

## 3. Commit, push, and open the PR

Stage only ready task files, review `git diff --cached`, and commit without bypassing hooks. Push the branch and create the PR with `--base main` using a `mktemp` body file, then delete the temporary body file.

## 4. Review, pre-merge squash-rebase, and CI

Before merging, rebase onto `origin/main`, squash intermediate commits into clean atomic commit(s), rerun local checks, push with `--force-with-lease`, and wait for all jobs in `Test workflows` to pass on the rebased head SHA.

## 5. Merge when authorized and clean up

Merge only on explicit user instruction using:

```sh
gh pr merge "<pr>" --rebase --match-head-commit "<head-sha>"
```

After merge, verify `MERGED` at the local tip SHA and `git cherry origin/main <branch>` parity, then switch to `main`, pull `--ff-only`, remove the verified local branch, and prune remotes.
