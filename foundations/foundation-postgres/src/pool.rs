//! Pool lifecycle, connection acquisition and health checks.

use std::fmt;
use std::time::{Duration, Instant};

use sqlx::pool::PoolConnection;
use sqlx::postgres::{PgConnectOptions, PgPoolOptions, PgSslMode};
use sqlx::{PgConnection, PgPool, Postgres};
use tracing::Instrument;

use crate::config::{PoolConfig, PostgresConfig};
use crate::error::{PostgresError, PostgresErrorKind, PostgresResult};
use crate::health::{HealthStatus, PoolStats};
use crate::observability;
use crate::retry::RetryPolicy;
use crate::tls::TlsMode;
use crate::transaction::PostgresTransaction;

fn connect_options(config: &PostgresConfig) -> PgConnectOptions {
    let mut options = PgConnectOptions::new()
        .host(config.host())
        .port(config.port())
        .database(config.database())
        .username(config.user())
        .application_name(config.application_name());

    if let Some(password) = config.password() {
        options = options.password(password.expose_secret());
    }

    options = match config.tls() {
        TlsMode::VerifyFull { root_cert_pem } => {
            let options = options.ssl_mode(PgSslMode::VerifyFull);
            match root_cert_pem {
                Some(pem) => options.ssl_root_cert_from_pem(pem.clone()),
                None => options,
            }
        }
        #[cfg(feature = "test-tls-disable")]
        TlsMode::DisabledForLocalTests => options.ssl_mode(PgSslMode::Disable),
    };

    if let Some(statement_timeout) = config.pool().statement_timeout {
        options = options.options([(
            "statement_timeout",
            format!("{}ms", statement_timeout.as_millis()),
        )]);
    }

    options
}

fn pool_options(config: &PoolConfig) -> PgPoolOptions {
    PgPoolOptions::new()
        .min_connections(config.min_connections)
        .max_connections(config.max_connections)
        .acquire_timeout(config.acquire_timeout)
        .idle_timeout(config.idle_timeout)
        .max_lifetime(config.max_lifetime)
}

/// Owned PostgreSQL connection pool.
///
/// Clones share the same underlying SQLx pool. The host owns the lifecycle and
/// should call [`PostgresPool::close`] during shutdown.
#[derive(Clone)]
pub struct PostgresPool {
    inner: PgPool,
    close_timeout: Duration,
    health_check_timeout: Duration,
    retry: RetryPolicy,
}

impl fmt::Debug for PostgresPool {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("PostgresPool")
            .field(
                "max_connections",
                &self.inner.options().get_max_connections(),
            )
            .finish()
    }
}

impl PostgresPool {
    /// Create and connect the pool from explicit configuration.
    pub async fn connect(config: PostgresConfig) -> PostgresResult<Self> {
        let pool_config = *config.pool();
        let span = observability::operation_span("connect");
        let mut attempt = 1;

        loop {
            let options = connect_options(&config);
            let future = pool_options(&pool_config)
                .connect_with(options)
                .instrument(span.clone());
            let result = tokio::time::timeout(pool_config.connect_timeout, future).await;

            match result {
                Ok(Ok(inner)) => {
                    return Ok(Self {
                        inner,
                        close_timeout: pool_config.close_timeout,
                        health_check_timeout: pool_config.health_check_timeout,
                        retry: pool_config.retry,
                    });
                }
                Ok(Err(error)) => {
                    let error = PostgresError::from_sqlx("connect", error);
                    observability::record_error(&span, &error);
                    if pool_config.retry.should_retry(&error, attempt) {
                        tokio::time::sleep(pool_config.retry.delay(attempt)).await;
                        attempt += 1;
                        continue;
                    }
                    return Err(error);
                }
                Err(_) => {
                    let error = PostgresError::new(PostgresErrorKind::Timeout, "connect");
                    observability::record_error(&span, &error);
                    return Err(error);
                }
            }
        }
    }

    /// Acquire a pooled connection.
    pub async fn acquire(&self) -> PostgresResult<PostgresConnection> {
        let span = observability::operation_span("acquire");
        let mut attempt = 1;

        loop {
            let result = self.inner.acquire().instrument(span.clone()).await;

            match result {
                Ok(inner) => return Ok(PostgresConnection::new(inner)),
                Err(error) => {
                    let error = PostgresError::from_sqlx("acquire", error);
                    observability::record_error(&span, &error);
                    if self.retry.should_retry(&error, attempt) {
                        tokio::time::sleep(self.retry.delay(attempt)).await;
                        attempt += 1;
                        continue;
                    }
                    return Err(error);
                }
            }
        }
    }

    /// Run a bounded health probe and return redacted pool statistics.
    pub async fn health_check(&self) -> PostgresResult<HealthStatus> {
        let span = observability::operation_span("health_check");
        let started = Instant::now();
        let stats = self.stats();
        let probe = async {
            let mut connection = self.acquire().await?;
            sqlx::query("SELECT 1")
                .execute(connection.as_mut_sqlx_connection())
                .await
                .map_err(|error| PostgresError::from_sqlx("health_check", error))?;
            Ok::<(), PostgresError>(())
        };

        match tokio::time::timeout(self.health_check_timeout, probe.instrument(span.clone())).await
        {
            Ok(Ok(())) => Ok(HealthStatus {
                healthy: true,
                latency: started.elapsed(),
                stats,
            }),
            Ok(Err(error)) => {
                observability::record_error(&span, &error);
                Err(error)
            }
            Err(_) => {
                let error = PostgresError::new(PostgresErrorKind::Timeout, "health_check");
                observability::record_error(&span, &error);
                Err(error)
            }
        }
    }

    /// Current redacted pool statistics.
    #[must_use]
    pub fn stats(&self) -> PoolStats {
        PoolStats::from_pool(&self.inner)
    }

    /// Advanced access to the underlying SQLx pool.
    #[must_use]
    pub fn as_sqlx_pool(&self) -> &PgPool {
        &self.inner
    }

    /// Close the pool with a bounded wait.
    ///
    /// Calling this more than once is safe.
    pub async fn close(&self) -> PostgresResult<()> {
        match tokio::time::timeout(self.close_timeout, self.inner.close()).await {
            Ok(()) => Ok(()),
            Err(_) => Err(PostgresError::new(PostgresErrorKind::Timeout, "close")),
        }
    }

    /// Begin a low-level transaction.
    pub async fn begin(&self) -> PostgresResult<PostgresTransaction> {
        let span = observability::operation_span("begin_transaction");
        let result = self.inner.begin().instrument(span.clone()).await;

        match result {
            Ok(transaction) => Ok(PostgresTransaction::new(transaction)),
            Err(error) => {
                let error = PostgresError::from_sqlx("begin_transaction", error);
                observability::record_error(&span, &error);
                Err(error)
            }
        }
    }
}

/// Owned pooled connection with an advanced SQLx accessor.
pub struct PostgresConnection {
    inner: PoolConnection<Postgres>,
}

impl PostgresConnection {
    fn new(inner: PoolConnection<Postgres>) -> Self {
        Self { inner }
    }

    /// Advanced access to the underlying SQLx connection.
    #[must_use]
    pub fn as_mut_sqlx_connection(&mut self) -> &mut PgConnection {
        &mut self.inner
    }
}

impl fmt::Debug for PostgresConnection {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("PostgresConnection(..)")
    }
}

#[cfg(test)]
mod tests {
    use sqlx::{PgConnection, PgPool};

    use super::{PostgresConnection, PostgresPool};

    // Traceability: TC-013
    #[test]
    fn advanced_accessors_are_available() {
        let _pool_accessor: for<'a> fn(&'a PostgresPool) -> &'a PgPool = PostgresPool::as_sqlx_pool;
        let _connection_accessor: for<'a> fn(&'a mut PostgresConnection) -> &'a mut PgConnection =
            PostgresConnection::as_mut_sqlx_connection;
    }
}
