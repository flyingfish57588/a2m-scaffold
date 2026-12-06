//! Low-level transaction wrapper.

use std::fmt;

use sqlx::{PgConnection, Postgres, Transaction};

use crate::error::{PostgresError, PostgresResult};

/// Owned SQLx transaction with explicit commit and rollback.
///
/// The transaction owns its pooled connection. Dropping it without commit
/// leaves rollback to SQLx; callers should commit or roll back explicitly.
pub struct PostgresTransaction {
    inner: Transaction<'static, Postgres>,
}

impl PostgresTransaction {
    pub(crate) fn new(inner: Transaction<'static, Postgres>) -> Self {
        Self { inner }
    }

    /// Commit the transaction.
    pub async fn commit(self) -> PostgresResult<()> {
        self.inner
            .commit()
            .await
            .map_err(|error| PostgresError::from_sqlx("commit", error))
    }

    /// Roll back the transaction.
    pub async fn rollback(self) -> PostgresResult<()> {
        self.inner
            .rollback()
            .await
            .map_err(|error| PostgresError::from_sqlx("rollback", error))
    }

    /// Advanced access to the underlying connection for query execution.
    #[must_use]
    pub fn as_mut_connection(&mut self) -> &mut PgConnection {
        &mut self.inner
    }
}

impl fmt::Debug for PostgresTransaction {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("PostgresTransaction(..)")
    }
}
