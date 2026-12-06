# bc-identity

- 所属层级：Crates 业务限界上下文
- Cargo manifest：`crates/bc-identity/Cargo.toml`
- 源码入口：`crates/bc-identity/src`
- 文档状态：初代架构基线说明，不是已实现能力验收报告

## 目标职责

拥有系统身份、账户及凭证相关业务语义和生命周期，例如身份/账户建立与状态管理、账户激活/冻结/注销、凭证绑定与解绑、账户恢复等。具体聚合、用例和业务范围必须通过后续 DDD 专项设计确认。

`bc-identity` 不统管所有业务资源授权。订单、项目、通知等业务资源的访问规则由拥有资源的相应 BC 决定。平台层提供通用可信安全上下文和授权执行机制；Foundation 仅封装密码学及认证协议技术。

## 当前实现状态

当前 `src/lib.rs` 仍为初始化示例函数和 smoke test；身份、账户及凭证业务尚未实现。

## 依赖边界

遵守 ARCH-001/ARCH-004。Domain/Application 不依赖 Foundation 或平台 Runtime 私有实现；不得因 `bc-identity` 名称而接管其他 BC 的业务授权规则。初代不创建 `bc-access-control`。
