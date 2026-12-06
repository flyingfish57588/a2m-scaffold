#![deny(unsafe_code)]
#![cfg(feature = "integration-tests")]

//! Explicit migration execution against isolated PostgreSQL.

mod common;

use foundation_postgres::{Migrator, PoolConfig, PostgresErrorKind, PostgresPool, query_scalar};

use common::{TempMigrationDir, TestDatabase, TestResult, expect_error};

async fn migration_probe_exists(pool: &PostgresPool) -> TestResult<bool> {
    let found: Option<String> = query_scalar("SELECT to_regclass('migration_probe')::text")
        .fetch_one(pool.as_sqlx_pool())
        .await?;
    Ok(found.is_some())
}

async fn migrations_table_exists(pool: &PostgresPool) -> TestResult<bool> {
    let found: Option<String> = query_scalar("SELECT to_regclass('_sqlx_migrations')::text")
        .fetch_one(pool.as_sqlx_pool())
        .await?;
    Ok(found.is_some())
}

// Traceability: TC-019
// Traceability: TC-028
#[tokio::test]
async fn explicit_migrator_applies_owner_migrations() -> TestResult<()> {
    let database = TestDatabase::create("migrate_apply").await?;
    let pool = database.connect(PoolConfig::default()).await?;
    let migrations = TempMigrationDir::new();
    migrations.write(
        "0001_create_probe.sql",
        "CREATE TABLE migration_probe (id BIGINT PRIMARY KEY);",
    )?;
    let migrator = Migrator::new(migrations.path()).await?;

    pool.run_migrations(&migrator).await?;
    assert!(migration_probe_exists(&pool).await?);
    assert!(migrations_table_exists(&pool).await?);

    // Re-running the same migrator is a checked no-op.
    pool.run_migrations(&migrator).await?;

    drop(pool);
    database.cleanup().await
}

// Traceability: TC-019
#[tokio::test]
async fn failed_migration_is_classified() -> TestResult<()> {
    let database = TestDatabase::create("migrate_failure").await?;
    let pool = database.connect(PoolConfig::default()).await?;
    let migrations = TempMigrationDir::new();
    migrations.write("0001_broken.sql", "CREATE TABLE broken (")?;
    let migrator = Migrator::new(migrations.path()).await?;

    let error = expect_error(pool.run_migrations(&migrator).await)?;
    assert_eq!(error.kind(), PostgresErrorKind::Migration);

    drop(pool);
    database.cleanup().await
}

// Traceability: TC-020
#[tokio::test]
async fn pool_creation_and_health_do_not_run_migrations() -> TestResult<()> {
    let database = TestDatabase::create("migrate_auto").await?;
    let pool = database.connect(PoolConfig::default()).await?;

    assert!(!migrations_table_exists(&pool).await?);
    assert!(pool.health_check().await?.healthy);
    assert!(!migrations_table_exists(&pool).await?);

    let migrations = TempMigrationDir::new();
    migrations.write(
        "0001_create_probe.sql",
        "CREATE TABLE migration_probe (id BIGINT PRIMARY KEY);",
    )?;
    let migrator = Migrator::new(migrations.path()).await?;
    pool.run_migrations(&migrator).await?;
    assert!(migrations_table_exists(&pool).await?);

    drop(pool);
    database.cleanup().await
}
