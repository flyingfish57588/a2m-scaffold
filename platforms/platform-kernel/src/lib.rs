#![deny(unsafe_code)]

//! A2M Platform Kernel Library
//!
//! 提供跨业务、跨模块共享的基础原语。
//!
//! ## 当前职责
//!
//! - 强类型平台标识符。
//! - 身份基础模型。
//! - 可信身份与租户执行上下文原语（不代表业务资源已获授权）。
//! - 执行关联元数据。
//! - 时间抽象与统一 UTC 时间戳。
//! - 平台基础错误模型。
//!
//! ## 明确不包含
//!
//! - 业务领域模型。
//! - 数据库连接和事务。
//! - HTTP 框架。
//! - JWT 身份认证。
//! - RBAC / ABAC 实现。
//! - Event Store。
//! - Outbox / Inbox 消息队列。
//! - Event Bus。
//!
//! Platform Kernel 不允许依赖上层业务和基础设施组件

// 生产代码禁止 panic; 测试代码允许使用 unwrap/expect 简化断言。

pub mod clock;
pub mod context;
pub mod error;
pub mod identifiers;
pub mod identity;
pub mod metadata;
pub mod timestamp;

// 平台标识符。
pub use identifiers::{ActorId, CausationId, CorrelationId, IdentifierError, TenantId};

// 执行关联元数据。
pub use metadata::ExecutionMetadata;

// 身份上下文。
pub use context::SecurityContext;

// 时间抽象。
pub use clock::{Clock, SystemClock};

// 统一 UTC 时间戳。
pub use timestamp::{TimestampError, UtcTimestamp};

// 平台基础错误。
pub use error::{PlatformError, PlatformErrorKind, PlatformResult};
