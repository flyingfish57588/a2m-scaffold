//! 平台安全执行上下文。
//!
//! SecurityContext 表示经过可信身份验证并建立租户执行范围后的执行上下文。
//!
//! 它不表示当前主体已经获得所有业务资源的访问权限。具体资源和操作的
//! 授权必须由拥有相应业务资源及规则的业务 BC 在用例边界执行。
//!
//! 本模块只负责上下文数据模型，不负责认证和授权决策。
//!
//! ## 安全原则
//!
//! - ActorId 必须明确。
//! - TenantId 必须明确。
//! - ExecutionMetadata 必须明确。
//! - 所有字段私有。
//! - 创建后不可修改。
//! - 不支持外部 JSON 直接反序列化。
//! - 不存储 JWT 或其他认证凭据。

use crate::{ActorId, ExecutionMetadata, TenantId};

/// 可信租户执行上下文。
///
/// SecurityContext 与 ExecutionMetadata 的职责不同：
///
/// SecurityContext：
/// 表示当前操作以什么身份、在哪个租户范围内执行。
///
/// ExecutionMetadata：
/// 表示当前操作属于哪个执行流程、由什么操作触发。
///
/// SecurityContext 不实现 Serialize 或 Deserialize。
#[derive(Debug, Clone, PartialEq, Eq)]
#[must_use]
pub struct SecurityContext {
    actor_id: ActorId,
    tenant_id: TenantId,
    metadata: ExecutionMetadata,
}

impl SecurityContext {
    /// 根据已经验证的身份及其租户执行范围创建上下文。
    ///
    /// 调用方必须保证：
    ///
    /// 1. ActorId 来自可信认证结果及可信身份映射。
    /// 2. TenantId 是当前执行请求允许使用的租户上下文。
    /// 3. ExecutionMetadata 属于当前执行链。
    ///
    /// 此构造不表示主体已获准访问任何具体业务资源。资源级授权必须由
    /// 拥有该资源和业务规则的 BC 在相应用例中独立执行。
    /// 本方法本身不执行认证、租户成员关系查询或授权决策。
    pub fn from_verified_identity(
        actor_id: ActorId,
        tenant_id: TenantId,
        metadata: ExecutionMetadata,
    ) -> Self {
        Self {
            actor_id,
            tenant_id,
            metadata,
        }
    }

    /// 获取当前执行主体。
    pub const fn actor_id(&self) -> ActorId {
        self.actor_id
    }

    /// 获取当前租户。
    pub const fn tenant_id(&self) -> TenantId {
        self.tenant_id
    }

    /// 获取完整执行关联元数据。
    pub const fn metadata(&self) -> &ExecutionMetadata {
        &self.metadata
    }

    /// 获取执行流程关联标识。
    ///
    /// 为常见的日志、追踪和数据库上下文使用场景
    /// 提供便捷访问方法。
    pub const fn correlation_id(&self) -> crate::CorrelationId {
        self.metadata.correlation_id()
    }

    /// 获取直接因果来源。
    pub const fn causation_id(&self) -> Option<crate::CausationId> {
        self.metadata.causation_id()
    }
}
