//! TLS policy for PostgreSQL connections.
//!
//! Production builds default to `VerifyFull`. Disabling certificate
//! verification is only available through the explicit `test-tls-disable`
//! compile-time feature used by isolated integration tests.

use std::fmt;

/// TLS mode for PostgreSQL connections.
#[derive(Clone, PartialEq, Eq)]
#[non_exhaustive]
pub enum TlsMode {
    /// Verify the server certificate chain and host name.
    VerifyFull {
        /// Optional PEM-encoded root certificate bytes.
        root_cert_pem: Option<Vec<u8>>,
    },

    /// Disable TLS entirely; only available behind the `test-tls-disable` feature.
    #[cfg(feature = "test-tls-disable")]
    DisabledForLocalTests,
}

impl Default for TlsMode {
    fn default() -> Self {
        Self::VerifyFull {
            root_cert_pem: None,
        }
    }
}

impl fmt::Debug for TlsMode {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::VerifyFull { root_cert_pem } => formatter
                .debug_struct("VerifyFull")
                .field("root_cert_pem_configured", &root_cert_pem.is_some())
                .finish(),
            #[cfg(feature = "test-tls-disable")]
            Self::DisabledForLocalTests => formatter.write_str("DisabledForLocalTests"),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::TlsMode;

    // Traceability: TC-018
    #[test]
    fn default_is_verify_full() {
        assert!(matches!(
            TlsMode::default(),
            TlsMode::VerifyFull {
                root_cert_pem: None
            }
        ));
    }

    // Traceability: TC-018
    #[cfg(feature = "test-tls-disable")]
    #[test]
    fn test_only_disable_is_explicit() {
        assert!(matches!(
            TlsMode::DisabledForLocalTests,
            TlsMode::DisabledForLocalTests
        ));
    }
}
