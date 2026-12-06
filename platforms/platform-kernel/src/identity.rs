//! 平台身份基础模型。
//!
//! 本模块提供平台范围的身份标识。
//!
//! ## 身份语义
//!
//! ActorId：
//! 系统内部执行操作的身份主体，可以代表用户、服务账号或系统任务。
//!
//! TenantId：
//! 系统内部租户的唯一标识。
//!
//! ## 设计边界
//!
//! 本模块只定义身份标识，不负责：
//! - 用户账号管理
//! - JWT 验证
//! - Principal 映射
//! - 租户成员关系验证
//! - RBAC / ABAC 授权
//! - 用户角色及权限查询
//!
//! 身份认证和授权由上层 Authentication / Application 组件负责。

pub use crate::identifiers::{ActorId, TenantId};
