//! Explicit PostgreSQL configuration and validation.

use std::fmt;
use std::time::Duration;

use thiserror::Error;

use crate::credential::DatabasePassword;
use crate::retry::RetryPolicy;
use crate::tls::TlsMode;

const MAX_NAME_BYTES: usize = 63;
const MAX_HOST_BYTES: usize = 255;
const MAX_TIMEOUT: Duration = Duration::from_secs(24 * 60 * 60);

/// Configuration validation error.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Error)]
#[error("configuration field `{field}`: {reason}")]
pub struct ConfigError {
    field: &'static str,
    reason: &'static str,
}

impl ConfigError {
    pub(crate) const fn new(field: &'static str, reason: &'static str) -> Self {
        Self { field, reason }
    }
}

/// Connection pool, timeout and retry configuration.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PoolConfig {
    /// Minimum number of connections maintained by the pool.
    pub min_connections: u32,
    /// Maximum number of connections held by the pool.
    pub max_connections: u32,
    /// Maximum time to wait for a pooled connection.
    pub acquire_timeout: Duration,
    /// Maximum time to establish a new connection.
    pub connect_timeout: Duration,
    /// Optional idle timeout for pooled connections.
    pub idle_timeout: Option<Duration>,
    /// Optional maximum lifetime for pooled connections.
    pub max_lifetime: Option<Duration>,
    /// Optional PostgreSQL `statement_timeout` session setting.
    pub statement_timeout: Option<Duration>,
    /// Maximum time to wait for a graceful pool close.
    pub close_timeout: Duration,
    /// Maximum time for a health check.
    pub health_check_timeout: Duration,
    /// Bounded transient-failure retry policy.
    pub retry: RetryPolicy,
}

impl Default for PoolConfig {
    fn default() -> Self {
        Self {
            min_connections: 0,
            max_connections: 10,
            acquire_timeout: Duration::from_secs(5),
            connect_timeout: Duration::from_secs(5),
            idle_timeout: Some(Duration::from_secs(10 * 60)),
            max_lifetime: Some(Duration::from_secs(30 * 60)),
            statement_timeout: Some(Duration::from_secs(30)),
            close_timeout: Duration::from_secs(5),
            health_check_timeout: Duration::from_secs(3),
            retry: RetryPolicy::default(),
        }
    }
}

impl PoolConfig {
    fn validate(&self) -> Result<(), ConfigError> {
        if self.max_connections == 0 || self.max_connections > 1000 {
            return Err(ConfigError::new(
                "pool.max_connections",
                "must be between 1 and 1000",
            ));
        }
        if self.min_connections > self.max_connections {
            return Err(ConfigError::new(
                "pool.min_connections",
                "must not exceed max_connections",
            ));
        }

        validate_timeout("pool.acquire_timeout", self.acquire_timeout)?;
        validate_timeout("pool.connect_timeout", self.connect_timeout)?;
        validate_timeout("pool.close_timeout", self.close_timeout)?;
        validate_timeout("pool.health_check_timeout", self.health_check_timeout)?;
        validate_optional_timeout("pool.idle_timeout", self.idle_timeout)?;
        validate_optional_timeout("pool.max_lifetime", self.max_lifetime)?;
        validate_optional_timeout("pool.statement_timeout", self.statement_timeout)?;
        self.retry.validate()
    }
}

/// Complete PostgreSQL configuration.
///
/// The password is opaque and redacted from `Debug`; the type intentionally
/// does not implement serialization or cloning.
pub struct PostgresConfig {
    host: String,
    port: u16,
    database: String,
    user: String,
    password: Option<DatabasePassword>,
    tls: TlsMode,
    pool: PoolConfig,
    application_name: String,
}

impl PostgresConfig {
    /// Start a configuration builder.
    #[must_use]
    pub fn builder() -> PostgresConfigBuilder {
        PostgresConfigBuilder::default()
    }

    pub(crate) fn host(&self) -> &str {
        &self.host
    }

    pub(crate) const fn port(&self) -> u16 {
        self.port
    }

    pub(crate) fn database(&self) -> &str {
        &self.database
    }

    pub(crate) fn user(&self) -> &str {
        &self.user
    }

    pub(crate) fn password(&self) -> Option<&DatabasePassword> {
        self.password.as_ref()
    }

    pub(crate) fn tls(&self) -> &TlsMode {
        &self.tls
    }

    pub(crate) const fn pool(&self) -> &PoolConfig {
        &self.pool
    }

    pub(crate) fn application_name(&self) -> &str {
        &self.application_name
    }
}

impl fmt::Debug for PostgresConfig {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("PostgresConfig")
            .field("host", &self.host)
            .field("port", &self.port)
            .field("database", &self.database)
            .field("user", &self.user)
            .field("password", &self.password.as_ref().map(|_| "***"))
            .field("tls", &self.tls)
            .field("pool", &self.pool)
            .field("application_name", &self.application_name)
            .finish()
    }
}

/// Builder for [`PostgresConfig`].
#[derive(Debug, Default)]
pub struct PostgresConfigBuilder {
    host: Option<String>,
    port: Option<u16>,
    database: Option<String>,
    user: Option<String>,
    password: Option<DatabasePassword>,
    tls: Option<TlsMode>,
    pool: Option<PoolConfig>,
    application_name: Option<String>,
}

impl PostgresConfigBuilder {
    /// Set the database host.
    #[must_use]
    pub fn host(mut self, host: impl Into<String>) -> Self {
        self.host = Some(host.into());
        self
    }

    /// Set the database port (defaults to 5432).
    #[must_use]
    pub const fn port(mut self, port: u16) -> Self {
        self.port = Some(port);
        self
    }

    /// Set the database name.
    #[must_use]
    pub fn database(mut self, database: impl Into<String>) -> Self {
        self.database = Some(database.into());
        self
    }

    /// Set the database user.
    #[must_use]
    pub fn user(mut self, user: impl Into<String>) -> Self {
        self.user = Some(user.into());
        self
    }

    /// Set the opaque database password.
    #[must_use]
    pub fn password(mut self, password: DatabasePassword) -> Self {
        self.password = Some(password);
        self
    }

    /// Set the TLS mode (defaults to `VerifyFull`).
    #[must_use]
    pub fn tls(mut self, tls: TlsMode) -> Self {
        self.tls = Some(tls);
        self
    }

    /// Set pool, timeout and retry configuration.
    #[must_use]
    pub const fn pool_config(mut self, pool: PoolConfig) -> Self {
        self.pool = Some(pool);
        self
    }

    /// Set the PostgreSQL application name.
    #[must_use]
    pub fn application_name(mut self, application_name: impl Into<String>) -> Self {
        self.application_name = Some(application_name.into());
        self
    }

    /// Validate and build the configuration.
    pub fn build(self) -> Result<PostgresConfig, ConfigError> {
        let host = self
            .host
            .ok_or_else(|| ConfigError::new("host", "is required"))?;
        validate_name("host", &host, MAX_HOST_BYTES)?;

        let port = self.port.unwrap_or(5432);
        if port == 0 {
            return Err(ConfigError::new("port", "must be non-zero"));
        }

        let database = self
            .database
            .ok_or_else(|| ConfigError::new("database", "is required"))?;
        validate_name("database", &database, MAX_NAME_BYTES)?;

        let user = self
            .user
            .ok_or_else(|| ConfigError::new("user", "is required"))?;
        validate_name("user", &user, MAX_NAME_BYTES)?;

        let application_name = self
            .application_name
            .unwrap_or_else(|| String::from("a2m-foundation"));
        validate_name("application_name", &application_name, MAX_NAME_BYTES)?;

        let pool = self.pool.unwrap_or_default();
        pool.validate()?;

        let tls = self.tls.unwrap_or_default();
        if matches!(
            &tls,
            TlsMode::VerifyFull {
                root_cert_pem: Some(pem),
            } if pem.is_empty()
        ) {
            return Err(ConfigError::new(
                "tls.root_cert_pem",
                "must not be empty when provided",
            ));
        }

        Ok(PostgresConfig {
            host,
            port,
            database,
            user,
            password: self.password,
            tls,
            pool,
            application_name,
        })
    }
}

fn validate_name(field: &'static str, value: &str, max_bytes: usize) -> Result<(), ConfigError> {
    if value.is_empty() {
        return Err(ConfigError::new(field, "must not be empty"));
    }
    if value.len() > max_bytes {
        return Err(ConfigError::new(field, "exceeds maximum byte length"));
    }
    Ok(())
}

fn validate_timeout(field: &'static str, value: Duration) -> Result<(), ConfigError> {
    if value.is_zero() {
        return Err(ConfigError::new(field, "must be greater than zero"));
    }
    if value > MAX_TIMEOUT {
        return Err(ConfigError::new(field, "must not exceed 24 hours"));
    }
    Ok(())
}

fn validate_optional_timeout(
    field: &'static str,
    value: Option<Duration>,
) -> Result<(), ConfigError> {
    match value {
        Some(timeout) => validate_timeout(field, timeout),
        None => Ok(()),
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use crate::credential::DatabasePassword;

    use super::{ConfigError, PoolConfig, PostgresConfig};

    fn valid_config() -> Result<PostgresConfig, ConfigError> {
        PostgresConfig::builder()
            .host("localhost")
            .database("app")
            .user("app")
            .password(DatabasePassword::new("secret-value"))
            .build()
    }

    // Traceability: TC-001
    #[test]
    fn valid_configuration_builds() -> Result<(), ConfigError> {
        let config = valid_config()?;

        assert_eq!(config.port(), 5432);
        assert_eq!(config.database(), "app");
        assert_eq!(config.application_name(), "a2m-foundation");
        Ok(())
    }

    // Traceability: TC-002
    #[test]
    fn missing_required_field_is_rejected() {
        let result = PostgresConfig::builder()
            .host("localhost")
            .database("app")
            .build();

        assert!(result.is_err());
    }

    // Traceability: TC-002
    #[test]
    fn invalid_pool_limits_are_rejected() {
        let result = PostgresConfig::builder()
            .host("localhost")
            .database("app")
            .user("app")
            .pool_config(PoolConfig {
                max_connections: 0,
                ..PoolConfig::default()
            })
            .build();

        assert!(result.is_err());
    }

    // Traceability: TC-002
    #[test]
    fn zero_timeout_is_rejected() {
        let result = PostgresConfig::builder()
            .host("localhost")
            .database("app")
            .user("app")
            .pool_config(PoolConfig {
                acquire_timeout: Duration::ZERO,
                ..PoolConfig::default()
            })
            .build();

        assert!(result.is_err());
    }

    // Traceability: TC-003
    #[test]
    fn defaults_match_design() {
        let pool = PoolConfig::default();

        assert_eq!(pool.min_connections, 0);
        assert_eq!(pool.max_connections, 10);
        assert_eq!(pool.acquire_timeout, Duration::from_secs(5));
        assert_eq!(pool.connect_timeout, Duration::from_secs(5));
        assert_eq!(pool.close_timeout, Duration::from_secs(5));
        assert_eq!(pool.health_check_timeout, Duration::from_secs(3));
    }

    // Traceability: TC-003
    #[test]
    fn debug_redacts_password() -> Result<(), ConfigError> {
        let config = valid_config()?;
        let debug = format!("{config:?}");

        assert!(!debug.contains("secret-value"));
        assert!(debug.contains("password: Some(\"***\")"));
        Ok(())
    }
}
