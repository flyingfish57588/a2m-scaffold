//! A2M 平台基础错误模型。
//!
//! 本模块提供跨模块通用的错误分类及稳定错误代码。
//!
//! ## 错误分层
//!
//! Domain Error：由业务 BC 定义。
//!
//! Application Error：由应用层或 Module API 定义。
//!
//! Adapter Error：由基础设施适配器定义。
//!
//! Platform Error：由本模块定义。
//!
//! ## 核心原则
//!
//! 1. PlatformError 只表达错误分类及稳定代码。
//! 2. 不携带动态错误消息。
//! 3. 不携带数据库 SQL 或敏感参数。
//! 4. 不替代业务错误类型。
//! 5. 不替代基础设施错误类型。
//! 6. 不自动丢弃底层错误链。
//! 7. 不负责 HTTP 状态码映射。
//! 8. 不负责错误日志。
//! 9. 不负责错误重试。
//!
//! 具体错误的原始信息及 source chain 应由对应的
//! Domain、Application 或 Adapter 错误类型持有。

use thiserror::Error;

/// 平台级错误分类。
///
/// 这是平台跨模块的稳定错误语义。
///
/// 新增分类应经过架构评审。
///
/// 使用 non_exhaustive，避免外部 Crate 的穷举匹配
/// 阻碍后续兼容性扩展。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum PlatformErrorKind {
    /// 输入数据不满足基本有效性要求。
    InvalidInput,

    /// 请求的资源不存在。
    NotFound,

    /// 当前请求缺少有效身份认证。
    Unauthenticated,

    /// 已认证主体没有执行当前操作的权限。
    Forbidden,

    /// 操作与当前资源或状态发生冲突。
    Conflict,

    /// 当前依赖暂时不可用。
    Unavailable,

    /// 操作超过允许的时间预算。
    DeadlineExceeded,

    /// 操作被主动取消。
    Cancelled,

    /// 无法安全归类的内部错误。
    Internal,
}

/// 平台基础错误。
///
/// 只包含：
///
/// - kind：统一错误分类。
/// - code：稳定、机器可读的错误代码。
///
/// 不包含动态 message、底层 source、SQL 或认证凭据。
///
/// 错误代码必须使用小写点分隔格式，例如：
///
/// - platform.input.invalid
/// - platform.auth.unauthenticated
/// - catalog.item.already_exists
/// - order.payment.conflict
///
/// 错误代码由真正拥有错误语义的模块定义。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Error)]
#[error("{code}")]
pub struct PlatformError {
    kind: PlatformErrorKind,

    code: &'static str,
}

impl PlatformError {
    /// 创建平台错误。
    ///
    /// code 必须是稳定的静态错误代码。
    ///
    /// 错误代码限制：
    ///
    /// - 非空。
    /// - 最长 128 字节。
    /// - 只允许小写 ASCII 字母、数字和点号。
    /// - 点号不能连续出现。
    /// - 不能以点号开头或结尾。
    ///
    /// 由于 code 使用 &'static str，
    /// 不允许直接使用客户端输入或动态错误消息。
    ///
    /// 无效代码表示开发阶段错误，构造时触发断言。
    pub const fn new(kind: PlatformErrorKind, code: &'static str) -> Self {
        assert!(
            is_valid_error_code(code),
            "PlatformError code must use valid lowercase dotted format"
        );

        Self { kind, code }
    }

    /// 获取错误分类。
    pub const fn kind(&self) -> PlatformErrorKind {
        self.kind
    }

    /// 获取稳定错误代码。
    pub const fn code(&self) -> &'static str {
        self.code
    }

    /// 是否属于指定错误分类。
    pub const fn is_kind(&self, kind: PlatformErrorKind) -> bool {
        matches!(
            (self.kind, kind),
            (
                PlatformErrorKind::InvalidInput,
                PlatformErrorKind::InvalidInput
            ) | (PlatformErrorKind::NotFound, PlatformErrorKind::NotFound)
                | (
                    PlatformErrorKind::Unauthenticated,
                    PlatformErrorKind::Unauthenticated
                )
                | (PlatformErrorKind::Forbidden, PlatformErrorKind::Forbidden)
                | (PlatformErrorKind::Conflict, PlatformErrorKind::Conflict)
                | (
                    PlatformErrorKind::Unavailable,
                    PlatformErrorKind::Unavailable
                )
                | (
                    PlatformErrorKind::DeadlineExceeded,
                    PlatformErrorKind::DeadlineExceeded
                )
                | (PlatformErrorKind::Cancelled, PlatformErrorKind::Cancelled)
                | (PlatformErrorKind::Internal, PlatformErrorKind::Internal)
        )
    }
}

/// 校验稳定错误代码格式。
///
/// 允许字符：
///
/// a-z
/// 0-9
/// .（分隔符）
/// _（仅允许出现在首个点号之后的错误名片段）
///
/// 首段作为命名空间，必须是纯小写字母/数字；
/// 后续片段允许下划线，便于表达 snake_case 错误名。
/// 每个点分隔的片段必须至少包含一个字符。
const fn is_valid_error_code(code: &str) -> bool {
    let bytes = code.as_bytes();

    if bytes.is_empty() || bytes.len() > 128 {
        return false;
    }

    let mut index = 0;
    let mut segment_length = 0;
    let mut seen_dot = false;

    while index < bytes.len() {
        let byte = bytes[index];

        let is_lowercase = byte >= b'a' && byte <= b'z';

        let is_digit = byte >= b'0' && byte <= b'9';

        let is_underscore = byte == b'_';

        if is_lowercase || is_digit || (seen_dot && is_underscore) {
            segment_length += 1;
        } else if byte == b'.' {
            if segment_length == 0 {
                return false;
            }

            segment_length = 0;
            seen_dot = true;
        } else {
            return false;
        }

        index += 1;
    }

    segment_length > 0
}

/// 平台级错误结果类型。
///
/// 业务专属错误和基础设施错误不应全部使用此类型。
/// 只有适合在平台公共边界表达的结果才使用 PlatformResult。
pub type PlatformResult<T> = Result<T, PlatformError>;
