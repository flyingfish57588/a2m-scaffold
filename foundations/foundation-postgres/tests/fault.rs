#![deny(unsafe_code)]
#![cfg(feature = "integration-tests")]

//! TLS and connection-failure classification against isolated PostgreSQL.

mod common;

use std::time::Duration;

use foundation_postgres::{PoolConfig, PostgresErrorKind, PostgresPool, TlsMode};

use common::{TestDatabase, TestResult, config_for, endpoint_from_env, expect_error};

// Traceability: TC-017
#[tokio::test]
async fn verify_full_rejects_plaintext_server() -> TestResult<()> {
    let database = TestDatabase::create("fault_tls_verify").await?;
    let config = database.config_with_tls(
        PoolConfig::default(),
        TlsMode::VerifyFull {
            root_cert_pem: None,
        },
    )?;

    let error = expect_error(PostgresPool::connect(config).await)?;
    assert_eq!(error.kind(), PostgresErrorKind::Tls);

    database.cleanup().await
}

// Traceability: TC-030
#[tokio::test]
async fn tls_failure_and_connection_interruption_are_classified() -> TestResult<()> {
    let database = TestDatabase::create("fault_tls_modes").await?;

    let verify_config = database.config_with_tls(
        PoolConfig::default(),
        TlsMode::VerifyFull {
            root_cert_pem: None,
        },
    )?;
    let tls_error = expect_error(PostgresPool::connect(verify_config).await)?;
    assert!(matches!(
        tls_error.kind(),
        PostgresErrorKind::Tls | PostgresErrorKind::Connect
    ));

    let pool = database.connect(PoolConfig::default()).await?;
    assert!(pool.health_check().await?.healthy);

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
    let refusal = expect_error(PostgresPool::connect(refused_config).await)?;
    assert!(matches!(
        refusal.kind(),
        PostgresErrorKind::Connect | PostgresErrorKind::Timeout
    ));

    drop(pool);
    database.cleanup().await
}
