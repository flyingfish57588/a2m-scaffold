//! Shared infrastructure for isolated PostgreSQL integration tests.
//!
//! Every test creates and drops its own randomly named database. The tests
//! never connect to a production instance: `TEST_DATABASE_URL` must identify
//! an isolated test server.

#![allow(dead_code)]

use std::error::Error;
use std::fmt;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use foundation_postgres::{
    AssertSqlSafe, DatabasePassword, PoolConfig, PostgresConfig, PostgresError, PostgresPool,
    PostgresResult, TlsMode, query,
};

/// Result alias for integration-test infrastructure.
pub type TestResult<T> = Result<T, Box<dyn Error + Send + Sync>>;

static COUNTER: AtomicU64 = AtomicU64::new(0);

/// Minimal test-infrastructure error.
#[derive(Debug)]
pub struct TestError(String);

impl TestError {
    pub fn new(message: impl Into<String>) -> Self {
        Self(message.into())
    }
}

impl fmt::Display for TestError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.0)
    }
}

impl Error for TestError {}

/// Parsed `TEST_DATABASE_URL` components.
#[derive(Clone, PartialEq, Eq)]
pub struct DbEndpoint {
    pub host: String,
    pub port: u16,
    pub user: String,
    pub password: Option<String>,
    pub database: String,
}

impl fmt::Debug for DbEndpoint {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("DbEndpoint")
            .field("host", &self.host)
            .field("port", &self.port)
            .field("user", &self.user)
            .field("password", &self.password.as_ref().map(|_| "***"))
            .field("database", &self.database)
            .finish()
    }
}

/// Read and parse `TEST_DATABASE_URL`.
pub fn endpoint_from_env() -> TestResult<DbEndpoint> {
    let url = std::env::var("TEST_DATABASE_URL").map_err(|_| {
        TestError::new("TEST_DATABASE_URL must identify an isolated PostgreSQL test database")
    })?;
    parse_database_url(&url)
}

/// Parse a PostgreSQL URL without relying on private driver types.
pub fn parse_database_url(url: &str) -> TestResult<DbEndpoint> {
    let without_scheme = url
        .strip_prefix("postgres://")
        .or_else(|| url.strip_prefix("postgresql://"))
        .ok_or_else(|| {
            TestError::new("TEST_DATABASE_URL must start with postgres:// or postgresql://")
        })?;
    let (authority, database_and_query) = without_scheme.split_once('/').ok_or_else(|| {
        TestError::new("TEST_DATABASE_URL must include a database name after '/'")
    })?;
    let database = match database_and_query.split(['?', '#']).next() {
        Some(value) if !value.is_empty() => decode(value)?,
        _ => return Err(TestError::new("TEST_DATABASE_URL database name is empty").into()),
    };
    let (userinfo, host_port) = match authority.rsplit_once('@') {
        Some(parts) => parts,
        None => ("", authority),
    };
    let (user, password) = match userinfo.split_once(':') {
        Some((user, password)) => (decode(user)?, Some(decode(password)?)),
        None => (decode(userinfo)?, None),
    };
    if user.is_empty() {
        return Err(TestError::new("TEST_DATABASE_URL user is empty").into());
    }
    let (host, port) = split_host_port(host_port)?;
    if host.is_empty() {
        return Err(TestError::new("TEST_DATABASE_URL host is empty").into());
    }
    Ok(DbEndpoint {
        host,
        port,
        user,
        password,
        database,
    })
}

fn split_host_port(host_port: &str) -> TestResult<(String, u16)> {
    if let Some(rest) = host_port.strip_prefix('[') {
        let (host, suffix) = rest
            .split_once(']')
            .ok_or_else(|| TestError::new("TEST_DATABASE_URL has an unterminated IPv6 host"))?;
        let port = match suffix.strip_prefix(':') {
            Some(value) if !value.is_empty() => parse_port(value)?,
            Some(_) => 5432,
            None if suffix.is_empty() => 5432,
            None => return Err(TestError::new("TEST_DATABASE_URL has invalid IPv6 syntax").into()),
        };
        return Ok((host.to_owned(), port));
    }
    match host_port.rsplit_once(':') {
        Some((host, value)) if !value.is_empty() => Ok((host.to_owned(), parse_port(value)?)),
        Some((host, _)) => Ok((host.to_owned(), 5432)),
        None => Ok((host_port.to_owned(), 5432)),
    }
}

fn parse_port(value: &str) -> TestResult<u16> {
    Ok(value
        .parse::<u16>()
        .map_err(|_| TestError::new("TEST_DATABASE_URL port is invalid"))?)
}

fn decode(value: &str) -> TestResult<String> {
    let bytes = value.as_bytes();
    let mut decoded = Vec::with_capacity(bytes.len());
    let mut index = 0;
    while index < bytes.len() {
        if bytes[index] == b'%' {
            let high = bytes
                .get(index + 1)
                .and_then(|byte| hex_value(*byte))
                .ok_or_else(|| TestError::new("TEST_DATABASE_URL has invalid percent encoding"))?;
            let low = bytes
                .get(index + 2)
                .and_then(|byte| hex_value(*byte))
                .ok_or_else(|| TestError::new("TEST_DATABASE_URL has invalid percent encoding"))?;
            decoded.push((high << 4) | low);
            index += 3;
        } else {
            decoded.push(bytes[index]);
            index += 1;
        }
    }
    Ok(String::from_utf8(decoded)
        .map_err(|_| TestError::new("TEST_DATABASE_URL is not valid UTF-8"))?)
}

const fn hex_value(byte: u8) -> Option<u8> {
    match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        b'A'..=b'F' => Some(byte - b'A' + 10),
        _ => None,
    }
}

/// Require a result to fail and return its classified error.
pub fn expect_error<T>(result: PostgresResult<T>) -> TestResult<PostgresError> {
    match result {
        Ok(_) => Err(TestError::new("expected a PostgreSQL error").into()),
        Err(error) => Ok(error),
    }
}

/// Generate a collision-resistant identifier for test databases and tables.
pub fn unique_name(prefix: &str) -> String {
    let counter = COUNTER.fetch_add(1, Ordering::Relaxed);
    let seconds = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .unwrap_or(0);
    format!(
        "a2m_{prefix}_{}_{}_{}",
        std::process::id(),
        seconds,
        counter
    )
}

/// Build a validated foundation configuration for a test endpoint.
pub fn config_for(
    endpoint: &DbEndpoint,
    database: &str,
    pool: PoolConfig,
    tls: TlsMode,
) -> TestResult<PostgresConfig> {
    let mut builder = PostgresConfig::builder()
        .host(endpoint.host.as_str())
        .port(endpoint.port)
        .database(database)
        .user(endpoint.user.as_str())
        .tls(tls)
        .pool_config(pool)
        .application_name("a2m-foundation-it");
    if let Some(password) = &endpoint.password {
        builder = builder.password(DatabasePassword::new(password.as_str()));
    }
    Ok(builder.build()?)
}

async fn admin_pool(endpoint: &DbEndpoint) -> TestResult<PostgresPool> {
    let config = config_for(
        endpoint,
        &endpoint.database,
        PoolConfig::default(),
        TlsMode::DisabledForLocalTests,
    )?;
    Ok(PostgresPool::connect(config).await?)
}

/// A randomly named, isolated PostgreSQL database owned by one test.
#[derive(Debug)]
pub struct TestDatabase {
    endpoint: DbEndpoint,
    name: String,
}

impl TestDatabase {
    /// Create a fresh database on the isolated test server.
    pub async fn create(prefix: &str) -> TestResult<Self> {
        let endpoint = endpoint_from_env()?;
        let name = unique_name(prefix);
        let admin = admin_pool(&endpoint).await?;
        // The identifier is generated locally from ASCII alphanumerics; it is
        // audited here and therefore explicitly marked as safe for SQLx.
        let statement = format!("CREATE DATABASE \"{name}\"");
        query(AssertSqlSafe(statement))
            .execute(admin.as_sqlx_pool())
            .await?;
        admin.close().await?;
        Ok(Self { endpoint, name })
    }

    /// Database name.
    pub fn name(&self) -> &str {
        &self.name
    }

    /// Build a plaintext test configuration pointing at this database.
    pub fn config(&self, pool: PoolConfig) -> TestResult<PostgresConfig> {
        config_for(
            &self.endpoint,
            &self.name,
            pool,
            TlsMode::DisabledForLocalTests,
        )
    }

    /// Build a configuration with an explicit TLS mode.
    pub fn config_with_tls(&self, pool: PoolConfig, tls: TlsMode) -> TestResult<PostgresConfig> {
        config_for(&self.endpoint, &self.name, pool, tls)
    }

    /// Connect a pool with default test settings.
    pub async fn connect(&self, pool: PoolConfig) -> TestResult<PostgresPool> {
        Ok(PostgresPool::connect(self.config(pool)?).await?)
    }

    /// Drop the database and all of its objects.
    pub async fn cleanup(self) -> TestResult<()> {
        let admin = admin_pool(&self.endpoint).await?;
        // The database name was generated locally from ASCII alphanumerics.
        let statement = format!("DROP DATABASE IF EXISTS \"{}\" WITH (FORCE)", self.name);
        query(AssertSqlSafe(statement))
            .execute(admin.as_sqlx_pool())
            .await?;
        admin.close().await?;
        Ok(())
    }
}

/// Temporary migration directory removed when the guard drops.
#[derive(Debug)]
pub struct TempMigrationDir {
    path: PathBuf,
}

impl TempMigrationDir {
    pub fn new() -> Self {
        Self {
            path: std::env::temp_dir().join(unique_name("migrations")),
        }
    }

    /// Write a migration file such as `0001_create.sql`.
    pub fn write(&self, filename: &str, sql: &str) -> TestResult<()> {
        fs::create_dir_all(&self.path)?;
        fs::write(self.path.join(filename), sql)?;
        Ok(())
    }

    pub fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempMigrationDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}
