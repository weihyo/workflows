#!/usr/bin/env bash
set -euo pipefail

CARGO="${CARGO:-cargo}"

case "${RUNNER_OS:-$(uname -s)}" in
  Linux) os="linux" ;;
  macOS | Darwin) os="macos" ;;
  Windows | MINGW* | MSYS* | CYGWIN*) os="windows" ;;
  *)
    echo "Unsupported OS: ${RUNNER_OS:-$(uname -s)}" >&2
    exit 2
    ;;
esac

case "${1:-}" in
  fmt)
    if [[ "$os" == linux && "${GITHUB_ACTIONS:-}" == true ]]; then
      # The fixture caller requests these tools before the first Rust check.
      command -v figlet
      command -v tree
    fi
    "$CARGO" fmt --all -- --check
    ;;
  lint)
    "$CARGO" clippy --locked --no-default-features --all-targets -- -D warnings
    "$CARGO" clippy --locked --all-features --all-targets -- -D warnings
    ;;
  doc)
    RUSTDOCFLAGS="-D warnings" "$CARGO" doc --locked --no-deps --all-features
    ;;
  test)
    RUST_CI_FIXTURE_MODE=minimal "$CARGO" test --locked --no-default-features
    RUST_CI_FIXTURE_MODE=all "$CARGO" test --locked --all-features
    if [[ "$os" == windows ]]; then
      RUST_CI_FIXTURE_MODE=all "$CARGO" test --locked --all-features --lib windows_specialized_regression -- --include-ignored
    fi
    ;;
  *)
    echo "Usage: $0 <fmt|lint|doc|test>" >&2
    exit 2
    ;;
esac
