//! 平台统一时间抽象
//!
//! 本模块提供跨业务、跨模块共享的时间获取能力。
//!
//! ## 核心类型
//!
//! Clock:
//! 时间获取抽象，允许业务应用使用可替换的时间来源。
//!
//! SystemClock:
//! 基于 Rust 标准库 SystemTime 的生产实现。
//!
//! ## 时间语义
//!
//! SystemTime 表示系统墙上时钟时间。
//! 它描述一个时间点，不携带时区信息。
//!
//! ## 设计边界
//!
//! 本模块不负责：
//! - 定时任务调度
//! - Cron 表达式解析
//! - Sleep 等阻塞等待
//! - Timeout 等超时处理
//! - 时间格式化
//! - 时区转换
//! - 时间同步
//! - 数据库时间类型映射
//!
//! 耗时测量和超时控制应使用 Instant 或具体运行时定时器。

use std::time::SystemTime;

/// 统一时间获取接口
///
/// ## 设计要求
///
/// 1. 不依赖具体运行时。
/// 2. 支持 Send + Sync。
/// 3. 支持 Trait Object。
/// 4. 只负责获取当前墙上时钟时间。
///
/// ## 使用方式
///
/// 应用组合根负责注入 Clock。
///
/// ```
/// use std::sync::Arc;
///
/// use platform_kernel::{
///    Clock,
///    SystemClock,
/// };
///
/// let clock: Arc<dyn Clock> = Arc::new(SystemClock);
///
/// let current_time = clock.now();
/// ```
///
/// ## 业务使用原则
///
/// 优先在 Application 层取得当前时间，
/// 再将明确的时间参数传递给 Domain 操作。
///
/// 避免领域规则直接依赖全局系统时间。
pub trait Clock: Send + Sync {
    /// 获取当前系统时间
    ///
    /// 返回值为 SystemTime，表示一个时间点。
    ///
    /// 不保证系统时钟单调递增。
    /// 不应该使用此方法测量耗时或计算超时。
    fn now(&self) -> SystemTime;
}

/// 基于系统墙上时钟的生产实现。
///
/// 本类型不持有状态，允许按需创建或共享。
#[derive(Debug, Clone, Copy, Default)]
pub struct SystemClock;

impl Clock for SystemClock {
    fn now(&self) -> SystemTime {
        SystemTime::now()
    }
}
