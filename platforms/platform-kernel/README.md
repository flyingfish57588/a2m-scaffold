# platform-kernel

- 所属层级：Platforms 平台原语
- Cargo manifest：`platforms/platform-kernel/Cargo.toml`
- 源码入口：`platforms/platform-kernel/src`
- 文档状态：初代架构基线说明；不是已实现能力验收报告

## 目标职责

提供跨业务共享且语义中立的最小平台原语，例如强类型标识符、UTC 时间、执行元数据、平台错误以及可信身份/租户执行上下文数据模型。

## 身份与授权边界

`ActorId`、`TenantId` 是标识符，不证明主体已经认证。`SecurityContext` 只表达由可信认证/身份映射流程建立的主体及租户执行范围，不代表该主体已获准访问任何具体业务资源。具体资源和操作的授权必须由拥有该资源及业务规则的 BC 在用例边界执行。构造 `SecurityContext` 的调用方必须来自可信验证路径，不能直接信任外部请求提供的身份字段。

## 当前实现状态

当前包含 `identifiers`、`clock`、`error`、`metadata`、`identity`、`timestamp`、`context` 等模块。当前 `SecurityContext::from_verified_identity` 是公开构造函数，方法名本身不能证明输入身份真实可信；调用方必须来自已验证的可信路径，不能直接传入外部请求中的 ActorId/TenantId。后续安全专项设计必须进一步评估如何通过受控工厂/能力边界强化构造权限。新增类型必须经过跨消费者必要性、语义中立性和稳定性审查。

## 依赖边界

`platform-kernel` 不得依赖其他 Workspace crate。详细规则见 ARCH-001/ARCH-002。
