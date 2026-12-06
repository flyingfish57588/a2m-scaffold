//! Curated SQLx re-exports for adapter extensions.
//!
//! Compile-time `query!` macros are intentionally not re-exported. Adapters
//! that need them may depend on SQLx directly and use the advanced pool
//! accessor; this compatibility cost is documented in the crate README.
//!
//! SQLx 0.9 requires dynamic SQL to be explicitly audited. [`AssertSqlSafe`]
//! is exposed for callers that must build SQL strings dynamically (for
//! example, schema-qualified identifiers in migrations); literal SQL remains
//! the default and is never wrapped.

pub use sqlx::migrate::Migrator;
pub use sqlx::postgres::{PgConnection, PgPool, PgRow};
pub use sqlx::{AssertSqlSafe, Executor, FromRow, Row, query, query_as, query_scalar};

#[cfg(test)]
mod tests {
    use std::any::type_name;

    use super::{AssertSqlSafe, Migrator, PgConnection, PgPool, PgRow, query};

    // Traceability: TC-012
    #[test]
    fn curated_reexports_are_available() {
        let _query = query::<sqlx::Postgres>("SELECT 1");
        let _dynamic = query::<sqlx::Postgres>(AssertSqlSafe(String::from("SELECT 1")));
        let _pool = type_name::<PgPool>();
        let _connection = type_name::<PgConnection>();
        let _row = type_name::<PgRow>();
        let _migrator = type_name::<Migrator>();
    }
}
