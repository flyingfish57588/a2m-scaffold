//! 平台级强类型标识符。
//!
//! 所有平台标识符均使用独立的强类型包装 UUID。
//!
//! 设计约束：
//! - 禁止不同语义 ID 之间隐式转换。
//! - 禁止 UUID Nil。
//! - 新生成 ID 使用 UUID v4。
//! - 支持透明 UUID 序列化。
//! - 反序列化时必须执行有效性检查。
//! - 不提供 Default。
//!
//! 业务 BC 自己的标识符不应默认进入 Kernel。

use std::{fmt, str::FromStr};

use serde::{Deserialize, Deserializer, Serialize, de::Error as DeError};

use thiserror::Error;
use uuid::Uuid;

/// 标识符输入错误。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Error)]
pub enum IdentifierError {
    /// UUID 格式不合法。
    #[error("标识符格式无效，必须是合法 UUID")]
    InvalidFormat,

    /// 不允许使用 UUID Nil。
    #[error("标识符不能使用 UUID Nil")]
    Nil,
}

/// 定义平台级 UUID 强类型。
///
/// 此宏仅在 Kernel 内部使用，不对外暴露。
macro_rules! define_uuid_id {
    ($name:ident, $description:literal) => {
        #[doc = $description]
        ///
        /// 使用独立类型防止不同业务含义的 UUID 混用。
        ///
        /// ```compile_fail
        /// use platform_kernel::{ActorId, TenantId};
        ///
        /// fn expects_tenant(_: TenantId) {}
        ///
        /// let actor_id = ActorId::new();
        /// expects_tenant(actor_id);
        /// ```
        #[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize)]
        #[serde(transparent)]
        pub struct $name(Uuid);

        // 平台 ID 没有自然默认值，ADR 明确禁止 Default。
        #[allow(clippy::new_without_default)]
        impl $name {
            /// 生成新的 UUID v4 标识符。
            pub fn new() -> Self {
                Self(Uuid::new_v4())
            }

            /// 从已有 UUID 创建标识符。
            ///
            /// UUID Nil 会被拒绝。
            pub fn try_from_uuid(value: Uuid) -> Result<Self, IdentifierError> {
                if value.is_nil() {
                    return Err(IdentifierError::Nil);
                }

                Ok(Self(value))
            }

            /// 返回底层 UUID 的不可变引用。
            pub const fn as_uuid(&self) -> &Uuid {
                &self.0
            }

            /// 显式取得底层 UUID。
            pub const fn into_uuid(self) -> Uuid {
                self.0
            }
        }

        impl fmt::Display for $name {
            fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
                fmt::Display::fmt(&self.0, formatter)
            }
        }

        impl FromStr for $name {
            type Err = IdentifierError;

            fn from_str(value: &str) -> Result<Self, Self::Err> {
                let uuid = Uuid::parse_str(value).map_err(|_| IdentifierError::InvalidFormat)?;

                Self::try_from_uuid(uuid)
            }
        }

        impl<'de> Deserialize<'de> for $name {
            fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
            where
                D: Deserializer<'de>,
            {
                let uuid = Uuid::deserialize(deserializer)?;

                Self::try_from_uuid(uuid).map_err(D::Error::custom)
            }
        }
    };
}

define_uuid_id!(ActorId, "系统内部执行主体的唯一标识符。");

define_uuid_id!(TenantId, "系统内部租户的唯一标识符。");

define_uuid_id!(CorrelationId, "一次完整执行流程的关联标识符。");

define_uuid_id!(CausationId, "直接触发当前执行操作的前序操作标识符。");
