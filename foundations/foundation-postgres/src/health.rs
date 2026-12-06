//! Health check and pool statistics types.

use std::time::Duration;

/// Redacted pool statistics.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PoolStats {
    /// Current number of connections managed by the pool.
    pub size: u32,
    /// Number of idle connections.
    pub idle: u32,
    /// Number of checked-out connections.
    pub in_use: u32,
    /// Configured maximum number of connections.
    pub max: u32,
}

impl PoolStats {
    pub(crate) fn from_pool(pool: &sqlx::PgPool) -> Self {
        let size = pool.size();
        let idle = u32::try_from(pool.num_idle()).unwrap_or(u32::MAX);
        Self {
            size,
            idle,
            in_use: size.saturating_sub(idle),
            max: pool.options().get_max_connections(),
        }
    }
}

/// Result of a database health check.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct HealthStatus {
    /// Whether the probe succeeded.
    pub healthy: bool,
    /// Measured probe latency.
    pub latency: Duration,
    /// Pool statistics at the time of the probe.
    pub stats: PoolStats,
}
