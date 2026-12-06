#![deny(unsafe_code)]
#![cfg(feature = "integration-tests")]

//! Pool lifecycle, health and exhaustion behavior against isolated PostgreSQL.

mod common;

use std::time::{Duration, Instant};

use foundation_postgres::{PoolConfig, PostgresErrorKind, PostgresPool, TlsMode, query_scalar};

use common::{TestDatabase, TestError, TestResult, config_for, endpoint_from_env, expect_error};

// Traceability: TC-004
#[tokio::test]
async fn close_is_idempotent_and_closed_pool_rejects_acquire() -> TestResult<()> {
    let database = TestDatabase::create("pool_close").await?;
    let pool = database.connect(PoolConfig::default()).await?;

    pool.close().await?;
    pool.close().await?;

    let error = expect_error(pool.acquire().await)?;
    assert_eq!(error.kind(), PostgresErrorKind::Closed);

    database.cleanup().await
}

// Traceability: TC-005
#[tokio::test]
async fn close_is_bounded_by_close_timeout() -> TestResult<()> {
    let database = TestDatabase::create("pool_close_timeout").await?;
    let pool_config = PoolConfig {
        close_timeout: Duration::from_millis(150),
        ..PoolConfig::default()
    };
    let pool = database.connect(pool_config).await?;
    let connection = pool.acquire().await?;

    let started = Instant::now();
    let result = tokio::time::timeout(Duration::from_secs(2), pool.close()).await;
    let elapsed = started.elapsed();

    let error = match result {
        Ok(inner) => expect_error(inner)?,
        Err(_) => return Err(TestError::new("close did not return within two seconds").into()),
    };
    assert_eq!(error.kind(), PostgresErrorKind::Timeout);
    assert!(elapsed < Duration::from_secs(2));

    drop(connection);
    database.cleanup().await
}

// Traceability: TC-006
#[tokio::test]
async fn pool_exhaustion_maps_to_acquire_timeout() -> TestResult<()> {
    let database = TestDatabase::create("pool_exhaustion").await?;
    let pool_config = PoolConfig {
        min_connections: 0,
        max_connections: 1,
        acquire_timeout: Duration::from_millis(150),
        ..PoolConfig::default()
    };
    let pool = database.connect(pool_config).await?;
    let held = pool.acquire().await?;

    let started = Instant::now();
    let error = expect_error(pool.acquire().await)?;
    let elapsed = started.elapsed();

    assert_eq!(error.kind(), PostgresErrorKind::AcquireTimeout);
    assert!(elapsed >= Duration::from_millis(100));
    assert!(elapsed < Duration::from_secs(2));

    drop(held);
    database.cleanup().await
}

// Traceability: TC-007
#[tokio::test]
async fn health_check_reports_healthy_status_and_stats() -> TestResult<()> {
    let database = TestDatabase::create("pool_health").await?;
    let pool = database.connect(PoolConfig::default()).await?;

    let status = pool.health_check().await?;

    assert!(status.healthy);
    assert!(status.latency < Duration::from_secs(3));
    assert_eq!(status.stats.max, PoolConfig::default().max_connections);
    assert!(status.stats.in_use <= status.stats.size);

    database.cleanup().await
}

// Traceability: TC-008
#[tokio::test]
async fn health_check_on_closed_pool_is_bounded_and_classified() -> TestResult<()> {
    let database = TestDatabase::create("pool_health_closed").await?;
    let pool_config = PoolConfig {
        health_check_timeout: Duration::from_millis(200),
        ..PoolConfig::default()
    };
    let pool = database.connect(pool_config).await?;
    pool.as_sqlx_pool().close().await;

    let started = Instant::now();
    let error = expect_error(pool.health_check().await)?;
    assert_eq!(error.kind(), PostgresErrorKind::Closed);
    assert!(started.elapsed() < Duration::from_secs(2));

    database.cleanup().await
}

// Traceability: TC-026
#[tokio::test]
async fn isolated_database_supports_pool_create_health_and_close() -> TestResult<()> {
    let database = TestDatabase::create("pool_lifecycle").await?;
    let pool = database.connect(PoolConfig::default()).await?;

    let one: i32 = query_scalar("SELECT 1")
        .fetch_one(pool.as_sqlx_pool())
        .await?;
    assert_eq!(one, 1);

    let status = pool.health_check().await?;
    assert!(status.healthy);
    assert_eq!(pool.stats().max, PoolConfig::default().max_connections);

    pool.close().await?;
    database.cleanup().await
}

// Traceability: TC-029
#[tokio::test]
async fn connection_refusal_is_classified_and_service_recovers() -> TestResult<()> {
    let endpoint = endpoint_from_env()?;
    let mut refused_endpoint = endpoint.clone();
    refused_endpoint.port = 1;
    let refused_config = config_for(
        &refused_endpoint,
        &endpoint.database,
        PoolConfig {
            max_connections: 1,
            connect_timeout: Duration::from_millis(200),
            ..PoolConfig::default()
        },
        TlsMode::DisabledForLocalTests,
    )?;

    let error = expect_error(PostgresPool::connect(refused_config).await)?;
    assert!(matches!(
        error.kind(),
        PostgresErrorKind::Connect | PostgresErrorKind::Timeout
    ));

    let database = TestDatabase::create("pool_refusal_recovery").await?;
    let pool = database.connect(PoolConfig::default()).await?;
    assert!(pool.health_check().await?.healthy);

    database.cleanup().await
}
