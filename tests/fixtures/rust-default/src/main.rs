//! Binary fixture for the cross-platform artifact contract.

use std::io::{self, Write};

fn main() -> io::Result<()> {
    writeln!(io::stdout().lock(), "{}", fixture_default::add(2, 3))
}
