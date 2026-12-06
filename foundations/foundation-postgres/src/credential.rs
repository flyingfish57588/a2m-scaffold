//! Opaque database credential type.
//!
//! The password is injected by the caller and zeroized on drop. The type
//! deliberately does not implement `Display`, `Serialize` or `Clone`, and its
//! `Debug` output never contains the secret value.

use std::fmt;

use zeroize::Zeroizing;

/// Database password supplied by the host composition root.
///
/// Construction is explicit; the value is only revealed through
/// [`DatabasePassword::expose_secret`] when building SQLx connection options.
pub struct DatabasePassword(Zeroizing<String>);

impl DatabasePassword {
    /// Wrap a caller-provided password.
    pub fn new(password: impl Into<String>) -> Self {
        Self(Zeroizing::new(password.into()))
    }

    /// Explicitly expose the secret to build a driver connection option.
    ///
    /// Do not log, format or persist the returned value.
    #[must_use]
    pub fn expose_secret(&self) -> &str {
        self.0.as_str()
    }
}

impl fmt::Debug for DatabasePassword {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("DatabasePassword(***)")
    }
}

#[cfg(test)]
mod tests {
    use super::DatabasePassword;

    // Traceability: TC-021
    // Traceability: TC-022
    #[test]
    fn debug_redacts_secret() {
        let password = DatabasePassword::new("super-secret-value");
        let debug = format!("{password:?}");

        assert_eq!(debug, "DatabasePassword(***)");
        assert!(!debug.contains("super-secret-value"));
    }

    // Traceability: TC-021
    #[test]
    fn explicit_accessor_returns_secret() {
        let password = DatabasePassword::new("secret-value");

        assert_eq!(password.expose_secret(), "secret-value");
    }
}
