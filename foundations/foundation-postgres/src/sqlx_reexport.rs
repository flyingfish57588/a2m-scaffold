//! Curated SQLx re-exports for adapter extensions.
//!
//! Compile-time `query!` macros are intentionally not re-exported. Adapters
//! that need them may depend on SQLx directly and use the advanced pool
//! accessor; this compatibility cost is documented in the crate README.

pub use sqlx::migrate::Migrator;
pub use sqlx::postgres::{PgConnection, PgPool, PgRow};
pub use sqlx::{Executor, FromRow, Row, query, query_as, query_scalar};

#[cfg(test)]
mod tests {
    use std::any::type_name;

    use super::{Migrator, PgConnection, PgPool, PgRow, query};

    // Traceability: TC-012
    #[test]
    fn curated_reexports_are_available() {
        let _query = query::<sqlx::Postgres>("SELECT 1");
        let _pool = type_name::<PgPool>();
        let _connection = type_name::<PgConnection>();
        let _row = type_name::<PgRow>();
        let _migrator = type_name::<Migrator>();
    }
}
