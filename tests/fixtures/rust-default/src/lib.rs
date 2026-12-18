//! Minimal Rust crate exercising the default path of `rust-ci.yml`.

/// Adds two signed 32-bit integers using wrapping arithmetic.
#[must_use]
pub const fn add(left: i32, right: i32) -> i32 {
    left.wrapping_add(right)
}

#[cfg(test)]
mod tests {
    use super::add;

    #[test]
    fn adds_two_numbers() {
        assert_eq!(add(2, 3), 5);
    }
}
