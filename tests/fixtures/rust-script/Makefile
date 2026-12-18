.DEFAULT_GOAL := help

CARGO ?= cargo
export CARGO

.PHONY: help check fmt fmt-check clippy doc test

help: ## List available targets
	@awk 'BEGIN { FS = ":.*## " } /^[a-zA-Z0-9_-]+:.*## / { printf "  %-14s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

check: fmt-check clippy doc ## Check formatting, lints, and documentation without modifying sources

fmt: ## Format Rust sources
	$(CARGO) fmt --all

fmt-check: ## Check Rust formatting
	bash scripts/ci.sh fmt

clippy: ## Run Clippy checks
	bash scripts/ci.sh lint

doc: ## Build documentation and reject warnings
	bash scripts/ci.sh doc

test: ## Run the test suite
	bash scripts/ci.sh test
