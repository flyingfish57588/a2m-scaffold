//! Explicit migration execution mechanism.

use sqlx::migrate::Migrator;
use tracing::Instrument;

use crate::error::{PostgresError, PostgresErrorKind, PostgresResult};
use crate::observability;
use crate::pool::PostgresPool;

impl PostgresPool {
    /// Execute owner-provided migrations exactly once per explicit call.
    ///
    /// The Foundation does not own migration files and never runs migrations
    /// automatically during pool construction or application startup.
    pub async fn run_migrations(&self, migrator: &Migrator) -> PostgresResult<()> {
        let span = observability::operation_span("migrate");
        let result = migrator
            .run(self.as_sqlx_pool())
            .instrument(span.clone())
            .await;

        match result {
            Ok(()) => Ok(()),
            Err(error) => {
                let error = PostgresError::with_diagnostic(
                    PostgresErrorKind::Migration,
                    "migrate",
                    Box::new(error),
                );
                observability::record_error(&span, &error);
                Err(error)
            }
        }
    }
}
