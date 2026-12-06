//! 平台执行关联元数据。
//!
//! ExecutionMetadata 用于表达跨模块、跨任务的执行关联关系。
//!
//! ## 字段语义
//!
//! CorrelationId：
//! 标识一个完整执行流程。
//!
//! CausationId：
//! 标识直接触发当前操作的前序操作。
//!
//! ## 设计边界
//!
//! 本模块不负责：
//! - Domain Event
//! - Integration Event
//! - EventEnvelope
//! - Event Store
//! - Outbox / Inbox
//! - Event Bus
//! - OpenTelemetry Trace
//!
//! 它只负责提供可被其他模块复用的通用执行元数据。

use serde::{Deserialize, Deserializer, Serialize, de::Error as DeError};

use crate::identifiers::{CausationId, CorrelationId};

/// 平台执行关联元数据。
///
/// 一个执行流程通过 CorrelationId 保持关联。
///
/// 如果当前操作由另一个操作直接触发，
/// 则通过 CausationId 标记其直接因果来源。
///
/// ## 不变量
///
/// 1. CorrelationId 必须存在。
/// 2. CausationId 字段必须出现，但值可以为 null。
/// 3. 不允许 UUID Nil。
/// 4. 创建后不可修改。
/// 5. 不承担事件封套职责。
///
/// ## 序列化
///
/// 允许 Serialize / Deserialize，
/// 因为它不包含身份凭据或授权结果。
///
/// SecurityContext 不会因此获得序列化能力。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
pub struct ExecutionMetadata {
    correlation_id: CorrelationId,

    causation_id: Option<CausationId>,
}

/// 反序列化中间结构。
///
/// `causation_id` 使用 `Missing / Null / Value` 三态包装，确保字段缺失被拒绝，
/// 同时允许显式 `null`。
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct ExecutionMetadataWire {
    correlation_id: CorrelationId,

    #[serde(default)]
    causation_id: CausationIdPresence,
}

/// `causation_id` 字段存在性。
#[derive(Debug, Default)]
enum CausationIdPresence {
    #[default]
    Missing,
    Null,
    Value(CausationId),
}

impl<'de> Deserialize<'de> for CausationIdPresence {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        Option::<CausationId>::deserialize(deserializer).map(|value| match value {
            Some(causation_id) => Self::Value(causation_id),
            None => Self::Null,
        })
    }
}

impl<'de> Deserialize<'de> for ExecutionMetadata {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        let wire = ExecutionMetadataWire::deserialize(deserializer)?;

        let causation_id = match wire.causation_id {
            CausationIdPresence::Missing => {
                return Err(D::Error::missing_field("causation_id"));
            }
            CausationIdPresence::Null => None,
            CausationIdPresence::Value(causation_id) => Some(causation_id),
        };

        Ok(Self {
            correlation_id: wire.correlation_id,
            causation_id,
        })
    }
}

impl ExecutionMetadata {
    /// 创建一次新的执行流程的根元数据。
    ///
    /// 根操作没有前序因果来源。
    pub const fn root(correlation_id: CorrelationId) -> Self {
        Self {
            correlation_id,
            causation_id: None,
        }
    }

    /// 创建由前序操作触发的执行元数据。
    ///
    /// correlation_id 必须沿用原执行流程的关联标识。
    ///
    /// causation_id 代表直接触发当前操作的前序操作。
    pub const fn caused_by(correlation_id: CorrelationId, causation_id: CausationId) -> Self {
        Self {
            correlation_id,
            causation_id: Some(causation_id),
        }
    }

    /// 获取执行流程关联标识。
    pub const fn correlation_id(&self) -> CorrelationId {
        self.correlation_id
    }

    /// 获取直接因果来源。
    pub const fn causation_id(&self) -> Option<CausationId> {
        self.causation_id
    }

    /// 判断当前操作是否为执行流程的根操作。
    pub const fn is_root(&self) -> bool {
        self.causation_id.is_none()
    }
}
