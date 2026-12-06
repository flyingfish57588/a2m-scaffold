//! Bounded retry policy for transient connection failures.

use std::time::Duration;

use crate::config::ConfigError;
use crate::error::PostgresError;

/// Bounded retry policy.
///
/// Only transient connection establishment/acquire failures are retried.
/// Queries, transactions, migrations and non-idempotent writes are never
/// retried automatically.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RetryPolicy {
    /// Maximum number of attempts, including the first attempt.
    pub max_attempts: u32,
    /// Delay before the first retry.
    pub initial_backoff: Duration,
    /// Upper bound for any retry delay.
    pub max_backoff: Duration,
}

impl Default for RetryPolicy {
    fn default() -> Self {
        Self {
            max_attempts: 1,
            initial_backoff: Duration::from_millis(100),
            max_backoff: Duration::from_secs(1),
        }
    }
}

impl RetryPolicy {
    pub(crate) fn validate(&self) -> Result<(), ConfigError> {
        if self.max_attempts == 0 || self.max_attempts > 10 {
            return Err(ConfigError::new(
                "retry.max_attempts",
                "must be between 1 and 10",
            ));
        }
        if self.initial_backoff.is_zero() {
            return Err(ConfigError::new(
                "retry.initial_backoff",
                "must be greater than zero",
            ));
        }
        if self.max_backoff < self.initial_backoff {
            return Err(ConfigError::new(
                "retry.max_backoff",
                "must be greater than or equal to initial_backoff",
            ));
        }
        Ok(())
    }

    pub(crate) fn delay(&self, attempt: u32) -> Duration {
        let factor = 1_u32
            .checked_shl(attempt.saturating_sub(1))
            .unwrap_or(u32::MAX);
        let delay = self.initial_backoff.saturating_mul(factor);

        if delay > self.max_backoff {
            self.max_backoff
        } else {
            delay
        }
    }

    pub(crate) fn should_retry(&self, error: &PostgresError, attempt: u32) -> bool {
        attempt < self.max_attempts && error.is_retryable()
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::RetryPolicy;
    use crate::error::{PostgresError, PostgresErrorKind};

    // Traceability: TC-024
    #[test]
    fn default_policy_does_not_retry() {
        assert_eq!(RetryPolicy::default().max_attempts, 1);
    }

    // Traceability: TC-024
    #[test]
    fn rejects_invalid_policy() {
        let policy = RetryPolicy {
            max_attempts: 0,
            ..RetryPolicy::default()
        };

        assert!(policy.validate().is_err());
    }

    // Traceability: TC-024
    #[test]
    fn caps_exponential_backoff() {
        let policy = RetryPolicy {
            max_attempts: 5,
            initial_backoff: Duration::from_millis(100),
            max_backoff: Duration::from_millis(150),
        };

        assert_eq!(policy.delay(4), Duration::from_millis(150));
    }

    // Traceability: TC-024
    #[test]
    fn retries_only_transient_errors_and_respects_attempt_limit() {
        let policy = RetryPolicy {
            max_attempts: 3,
            ..RetryPolicy::default()
        };
        let transient = PostgresError::new(PostgresErrorKind::Connect, "connect");
        let rejected = PostgresError::new(PostgresErrorKind::Query, "query");

        assert!(policy.should_retry(&transient, 1));
        assert!(!policy.should_retry(&transient, 3));
        assert!(!policy.should_retry(&rejected, 1));
    }
}
