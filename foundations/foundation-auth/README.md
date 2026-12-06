# foundation-auth

- 所属层级：Foundations 通用安全技术封装
- Cargo manifest：`foundations/foundation-auth/Cargo.toml`
- 源码入口：`foundations/foundation-auth/src`
- 文档状态：初代架构基线说明，不是已实现能力验收报告

## 目标职责

按实际需求提供无业务语义的认证/密码学技术能力，例如密码哈希与验证算法、Token 签名/验签、OAuth2/OIDC 协议适配、WebAuthn/Passkey 和 TOTP 等技术适配。具体技术范围在专项设计阶段确定。

## 明确不拥有

不管理用户/账户生命周期、凭证绑定业务、角色/权限业务模型、业务资源授权决策、认证业务工作流或平台安全运行时。上述职责分别由 `bc-identity`、资源所属 BC 和目标平台安全能力负责。

## 当前实现状态

当前 `src/lib.rs` 为初始化示例函数；认证技术封装尚未实现。

## 依赖边界

Foundations 除 `platform-kernel` 外不得依赖任何 Workspace crate；Foundation 之间禁止依赖。配置和生命周期由调用方显式提供。
