#![deny(unsafe_code)]
#![cfg(feature = "integration-tests")]

//! Transaction commit, rollback and drop semantics against isolated PostgreSQL.

mod common;

use foundation_postgres::{PoolConfig, PostgresPool, query, query_scalar};

use common::{TestDatabase, TestResult};

const CREATE_TABLE: &str = "CREATE TABLE tx_probe (id BIGINT PRIMARY KEY)";
const INSERT_ROW: &str = "INSERT INTO tx_probe (id) VALUES ($1)";
const COUNT_ROWS: &str = "SELECT count(*) FROM tx_probe";

async fn create_table(database: &TestDatabase) -> TestResult<PostgresPool> {
    let pool = database.connect(PoolConfig::default()).await?;
    query(CREATE_TABLE).execute(pool.as_sqlx_pool()).await?;
    Ok(pool)
}

// Traceability: TC-009
// Traceability: TC-027
#[tokio::test]
async fn commit_makes_changes_visible() -> TestResult<()> {
    let database = TestDatabase::create("tx_commit").await?;
    let pool = create_table(&database).await?;

    let mut transaction = pool.begin().await?;
    query(INSERT_ROW)
        .bind(1_i64)
        .execute(transaction.as_mut_connection())
        .await?;
    transaction.commit().await?;

    let count: i64 = query_scalar(COUNT_ROWS)
        .fetch_one(pool.as_sqlx_pool())
        .await?;
    assert_eq!(count, 1);

    drop(pool);
    database.cleanup().await
}

// Traceability: TC-010
// Traceability: TC-027
#[tokio::test]
async fn rollback_hides_changes() -> TestResult<()> {
    let database = TestDatabase::create("tx_rollback").await?;
    let pool = create_table(&database).await?;

    let mut transaction = pool.begin().await?;
    query(INSERT_ROW)
        .bind(2_i64)
        .execute(transaction.as_mut_connection())
        .await?;
    transaction.rollback().await?;

    let count: i64 = query_scalar(COUNT_ROWS)
        .fetch_one(pool.as_sqlx_pool())
        .await?;
    assert_eq!(count, 0);

    drop(pool);
    database.cleanup().await
}

// Traceability: TC-011
#[tokio::test]
async fn dropped_uncommitted_transaction_rolls_back_and_releases_connection() -> TestResult<()> {
    let database = TestDatabase::create("tx_drop").await?;
    let pool = create_table(&database).await?;

    let mut transaction = pool.begin().await?;
    query(INSERT_ROW)
        .bind(3_i64)
        .execute(transaction.as_mut_connection())
        .await?;
    drop(transaction);

    let mut connection = pool.acquire().await?;
    let count: i64 = query_scalar(COUNT_ROWS)
        .fetch_one(connection.as_mut_sqlx_connection())
        .await?;
    assert_eq!(count, 0);

    let one: i32 = query_scalar("SELECT 1")
        .fetch_one(connection.as_mut_sqlx_connection())
        .await?;
    assert_eq!(one, 1);

    drop(connection);
    drop(pool);
    database.cleanup().await
}
