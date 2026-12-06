#![deny(unsafe_code)]

//! A2M PostgreSQL technical foundation.
//!
//! This crate provides explicit configuration, an owned SQLx connection pool,
//! bounded health checks, low-level transactions, explicit migration execution,
//! redacted technical errors and a curated SQLx re-export surface.
//!
//! It has no business semantics: it does not own BC repositories, business SQL,
//! schemas, migration files or Outbox decisions. It does not read environment
//! variables or configuration files; the host composition root injects all
//! configuration and credentials explicitly.
//!
//! ## Public API
//!
//! - [`PostgresConfig`] and [`PostgresConfigBuilder`] for validated configuration.
//! - [`DatabasePassword`] for opaque, zeroized credentials.
//! - [`PostgresPool`] for connection, health, transaction and migration operations.
//! - [`PostgresError`] for redacted technical error classification.
//! - A curated SQLx re-export subset for BC adapters and advanced accessors.
//!
//! ## Non-goals
//!
//! Business repositories, ORM/query builders, automatic migrations, automatic
//! retries for non-idempotent writes, business tenant routing, Secret Provider
//! integration and host composition are intentionally out of scope.

mod config;
mod credential;
mod error;
mod health;
mod migrate;
mod observability;
mod pool;
mod retry;
mod sqlx_reexport;
mod tls;
mod transaction;

pub use config::{ConfigError, PoolConfig, PostgresConfig, PostgresConfigBuilder};
pub use credential::DatabasePassword;
pub use error::{PostgresError, PostgresErrorKind, PostgresResult};
pub use health::{HealthStatus, PoolStats};
pub use pool::{PostgresConnection, PostgresPool};
pub use retry::RetryPolicy;
pub use sqlx_reexport::*;
pub use tls::TlsMode;
pub use transaction::PostgresTransaction;
