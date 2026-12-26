//! Minimal Rust crate exercising the `scripts/ci.sh` hook contract.

/// Multiplies a value by two using wrapping arithmetic.
#[must_use]
pub const fn double(value: i32) -> i32 {
    value.wrapping_mul(2)
}

/// Multiplies a value by three when the `extra` feature is enabled.
#[cfg(feature = "extra")]
#[must_use]
pub const fn triple(value: i32) -> i32 {
    value.wrapping_mul(3)
}

#[cfg(test)]
mod tests {
    use super::double;

    #[test]
    fn test_hook_selects_the_requested_features() {
        let mode = std::env::var("RUST_CI_FIXTURE_MODE");
        // Allow direct cargo test locally, but require the hook on Actions.
        if mode.is_err() && std::env::var("GITHUB_ACTIONS").as_deref() != Ok("true") {
            return;
        }
        let features = (cfg!(feature = "default"), cfg!(feature = "extra"));
        std::assert_matches!(
            (mode.as_deref(), features),
            (Ok("minimal"), (false, false)) | (Ok("all"), (true, true)),
            "scripts/ci.sh test must select the requested feature set"
        );
    }

    #[test]
    fn doubles_value() {
        assert_eq!(double(4), 8);
    }

    #[cfg(feature = "extra")]
    #[test]
    fn triples_value_when_extra_enabled() {
        assert_eq!(super::triple(4), 12);
    }

    #[cfg(windows)]
    #[test]
    #[ignore = "executed by scripts/ci.sh on Windows"]
    fn windows_specialized_regression() {
        assert_eq!(double(21), 42);
    }
}
