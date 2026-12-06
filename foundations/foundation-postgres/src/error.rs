//! Technical error taxonomy and redaction policy.

use std::error::Error as StdError;
use std::fmt;

/// Result alias for the PostgreSQL foundation.
pub type PostgresResult<T> = Result<T, PostgresError>;

/// Stable technical error classification.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum PostgresErrorKind {
    /// Invalid configuration or connection options.
    Config,
    /// Connection establishment failed.
    Connect,
    /// Waiting for a pooled connection timed out.
    AcquireTimeout,
    /// PostgreSQL cancelled a statement because of `statement_timeout`.
    StatementTimeout,
    /// TLS negotiation or certificate verification failed.
    Tls,
    /// Driver/protocol-level failure.
    Protocol,
    /// Query execution or row mapping failed.
    Query,
    /// Migration execution failed.
    Migration,
    /// Operation was cancelled.
    Cancelled,
    /// The pool is closed.
    Closed,
    /// A configured timeout elapsed.
    Timeout,
    /// Unclassified internal failure.
    Internal,
}

impl PostgresErrorKind {
    /// Stable lowercase classification name.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Config => "config",
            Self::Connect => "connect",
            Self::AcquireTimeout => "acquire_timeout",
            Self::StatementTimeout => "statement_timeout",
            Self::Tls => "tls",
            Self::Protocol => "protocol",
            Self::Query => "query",
            Self::Migration => "migration",
            Self::Cancelled => "cancelled",
            Self::Closed => "closed",
            Self::Timeout => "timeout",
            Self::Internal => "internal",
        }
    }
}

impl fmt::Display for PostgresErrorKind {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.as_str())
    }
}

/// Redacted technical error.
///
/// `Display` and `Debug` only expose the stable kind and operation. The raw
/// driver error is retained for explicit diagnostics through
/// [`PostgresError::diagnostic_source`]; it must never be logged directly
/// because it may contain sensitive database diagnostics.
pub struct PostgresError {
    kind: PostgresErrorKind,
    operation: &'static str,
    diagnostic: Option<Box<dyn StdError + Send + Sync>>,
}

impl PostgresError {
    pub(crate) fn new(kind: PostgresErrorKind, operation: &'static str) -> Self {
        Self {
            kind,
            operation,
            diagnostic: None,
        }
    }

    pub(crate) fn with_diagnostic(
        kind: PostgresErrorKind,
        operation: &'static str,
        diagnostic: Box<dyn StdError + Send + Sync>,
    ) -> Self {
        Self {
            kind,
            operation,
            diagnostic: Some(diagnostic),
        }
    }

    /// Error classification.
    #[must_use]
    pub const fn kind(&self) -> PostgresErrorKind {
        self.kind
    }

    /// Static operation name such as `connect` or `begin_transaction`.
    #[must_use]
    pub const fn operation(&self) -> &'static str {
        self.operation
    }

    /// Whether a bounded retry policy may retry this error.
    #[must_use]
    pub const fn is_retryable(&self) -> bool {
        matches!(
            self.kind,
            PostgresErrorKind::Connect | PostgresErrorKind::Protocol
        )
    }

    /// Explicit access to the retained driver diagnostic.
    ///
    /// The returned error may contain sensitive database details and must not
    /// be written to logs, error responses or telemetry.
    #[must_use]
    pub fn diagnostic_source(&self) -> Option<&(dyn StdError + 'static)> {
        self.diagnostic
            .as_ref()
            .map(|source| source.as_ref() as &(dyn StdError + 'static))
    }

    pub(crate) fn from_sqlx(operation: &'static str, error: sqlx::Error) -> Self {
        let kind = match &error {
            sqlx::Error::Configuration(_) => PostgresErrorKind::Config,
            sqlx::Error::Database(database) => {
                if database.code().as_deref() == Some("57014") {
                    PostgresErrorKind::StatementTimeout
                } else {
                    PostgresErrorKind::Query
                }
            }
            sqlx::Error::Io(_) => PostgresErrorKind::Connect,
            sqlx::Error::Tls(_) => PostgresErrorKind::Tls,
            sqlx::Error::Protocol(_) => PostgresErrorKind::Protocol,
            sqlx::Error::PoolTimedOut => PostgresErrorKind::AcquireTimeout,
            sqlx::Error::PoolClosed => PostgresErrorKind::Closed,
            sqlx::Error::Migrate(_) => PostgresErrorKind::Migration,
            _ => PostgresErrorKind::Internal,
        };

        Self::with_diagnostic(kind, operation, Box::new(error))
    }
}

impl fmt::Debug for PostgresError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("PostgresError")
            .field("kind", &self.kind)
            .field("operation", &self.operation)
            .finish()
    }
}

impl fmt::Display for PostgresError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(
            formatter,
            "postgres {} failed: {}",
            self.operation, self.kind
        )
    }
}

impl StdError for PostgresError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        None
    }
}

#[cfg(test)]
mod tests {
    use std::io;

    use super::{PostgresError, PostgresErrorKind};

    // Traceability: TC-015
    #[test]
    fn maps_driver_categories() {
        let acquire = PostgresError::from_sqlx("acquire", sqlx::Error::PoolTimedOut);
        let closed = PostgresError::from_sqlx("acquire", sqlx::Error::PoolClosed);
        let protocol =
            PostgresError::from_sqlx("connect", sqlx::Error::Protocol("bad frame".to_owned()));

        assert_eq!(acquire.kind(), PostgresErrorKind::AcquireTimeout);
        assert_eq!(closed.kind(), PostgresErrorKind::Closed);
        assert_eq!(protocol.kind(), PostgresErrorKind::Protocol);
    }

    // Traceability: TC-016
    #[test]
    fn debug_and_display_do_not_leak_diagnostics() {
        let error = PostgresError::with_diagnostic(
            PostgresErrorKind::Query,
            "query",
            Box::new(io::Error::other("secret-dsn-value")),
        );
        let debug = format!("{error:?}");
        let display = format!("{error}");

        assert!(!debug.contains("secret-dsn-value"));
        assert!(!display.contains("secret-dsn-value"));
        assert!(error.diagnostic_source().is_some());
    }

    // Traceability: TC-015
    #[test]
    fn retryable_classification_is_stable() {
        let connect = PostgresError::new(PostgresErrorKind::Connect, "connect");
        let query = PostgresError::new(PostgresErrorKind::Query, "query");

        assert!(connect.is_retryable());
        assert!(!query.is_retryable());
    }
}
