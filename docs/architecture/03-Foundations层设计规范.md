---
id: ARCH-003
title: Foundations 层设计规范
version: V1.0.0
status: active
owner: project-architecture
created: 2026-12-06
updated: 2026-12-06
---

# Foundations 层设计规范

- 文档编号：ARCH-003
- 版本：V1.0.0
- 状态：当前基线
- 适用范围：`foundations/*`

## 1. 定位与硬约束

`foundations/*` 是通用技术基础设施封装层，负责隔离第三方 Rust 库、协议、驱动、基础设施服务和外部系统，为上层提供稳定、可配置、可测试、可观测的技术能力。

**Foundations 的 Workspace 依赖白名单只有 `platform-kernel`，且该依赖是可选的。** 除 Kernel 外，Foundation 不得依赖任何项目 crate，包括其他 Foundation、其他 Platform、BC 和 Apps。Foundation crate 之间禁止相互依赖。

该规则保证 Foundation 不知道项目业务、不知道平台运行时，也不被宿主应用的组合方式影响。多个 Foundation 的组合应发生在 Apps 或 Platform Runtime。

## 2. 职责范围

Foundations 负责：

- 第三方技术库封装和底层 API 隔离；
- 客户端、连接池、连接、通道与资源生命周期；
- 通用超时、取消、限流、熔断和安全重试原语；
- TLS、代理、协议、加密算法和密钥提供方技术适配；
- 技术健康检查、资源指标、Tracing 接入和错误归一化；
- 连接/协议错误分类、错误链保留和敏感信息脱敏；
- 可复用的技术测试工具或隔离测试服务启动支持。

Foundations 不负责：

- 业务规则、聚合、领域服务和业务用例；
- BC 的 Repository 接口、业务 SQL、业务 DTO、业务 Schema 或业务缓存键；
- 角色、权限、账号、租户成员关系和授权策略；
- 跨 BC 业务流程、Saga、业务补偿和领域事件定义；
- 宿主启动顺序、应用路由、业务编排和进程监督；
- 将多个技术能力组合成一个业务工作流。

## 3. 命名与拆分原则

使用 `foundation-<capability>` 命名，按稳定技术能力拆分，不按第三方 crate 的名称机械拆分，也不按业务领域拆分。

| crate | 应负责 | 不应负责 |
|---|---|---|
| `foundation-postgres` | PostgreSQL/SQLx 连接池、连接、低层事务/执行能力、连接健康检查 | BC Repository、业务 SQL、业务 Schema、业务迁移所有权、Outbox 业务决策 |
| `foundation-redis` | Redis 连接管理、通用命令/脚本执行、连接健康与重连 | 业务缓存键、会话业务规则、权限缓存策略 |
| `foundation-http-client` | HTTP Client 构建、TLS、代理、超时、连接池和通用重试能力 | BC 专属 API DTO、调用流程、业务补偿 |
| `foundation-http-server` | HTTP Server 运行组件、中间件技术封装、TLS、协议层能力 | BFF 路由、页面聚合、BC 用例与业务授权策略 |
| `foundation-secrets` | Secret Provider 接入、密钥读取与轮换技术能力 | 业务凭据生命周期、用户身份和授权决策 |
| `foundation-auth` | 密码哈希与验证、Token 签名/验签、OAuth2/OIDC、WebAuthn/Passkey 等认证协议和密码学技术适配 | 身份账户生命周期、凭证业务状态、用户/角色/权限业务模型、租户成员关系和业务授权决策 |
| `foundation-email`（按需创建） | 具体邮件供应商/SMTP SDK、协议与连接技术适配 | 通知业务模板、接收者偏好、通知状态和发送决策 |
| `foundation-sms`（按需创建） | 具体短信供应商 API/SDK 和技术错误适配 | 短信业务规则、用户订阅和通知生命周期 |
| `foundation-push`（按需创建） | 具体 Push 供应商 SDK、协议和设备推送技术接入 | 用户设备绑定业务、通知偏好和业务投递决策 |

一个 Foundation 不能因为名称中带有 `auth`、`user`、`tenant`、`email`、`sms` 或 `push` 就承载对应业务模型。若功能包含业务实体、状态机、业务不变量或权限策略，应归属相应 BC 或专门的平台能力，而不是 Foundation。邮件、短信和 Push Foundation 只有在确定真实供应商、SDK/协议集成需求和独立技术封装边界后才创建；不得为通知方案预先建立无实现、无消费者的空 crate。Foundation 之间仍禁止依赖，渠道适配不得通过依赖另一个 Foundation 绕过这一规则。

## 4. 依赖与 API 规则

1. Foundation 只能依赖 `platform-kernel`（确实需要通用标识符、UTC 时间或基础元数据时）和第三方库。
2. Foundation A 不得依赖 Foundation B。需要同时使用 PostgreSQL 和 Redis 时，由调用方同时注入两者。
3. 不得依赖 `platform-contract`、Platform Runtime 或 BC。
4. 不得定义业务 Port、Repository 接口、业务 DTO 或业务错误。
5. 不得把业务数据映射、业务 Schema 或业务 SQL 下沉到 Foundation。
6. 公开 API 默认隐藏底层驱动细节；确有必要暴露驱动句柄时，必须限制在明确的高级扩展接口中，并说明兼容性与替换成本。
7. Foundation 的配置结构和错误类型属于自身技术 API，不得引用任何上层应用配置类型。

## 5. 配置与资源生命周期

- Foundation 不得自行读取环境变量、配置文件、命令行参数或进程全局状态。
- 配置通过显式结构体、构造器或 Builder 注入；构建过程返回 `Result`，不得因外部配置错误 panic。
- 配置必须校验范围、单位、默认值和相互约束；日志输出必须脱敏。
- 资源由调用方创建、持有并按约定关闭。Foundation 不得创建不可管理的全局单例或隐式后台线程。
- 连接、flush、close 等操作必须定义超时、取消和错误语义。
- TLS 证书校验默认开启；生产配置不得提供容易误用的关闭验证开关。
- 连接池大小、超时、重试和并发限制必须可配置或有明确依据的默认值。
- 关闭操作应当幂等，或明确规定唯一关闭者及调用约束。

## 6. 在六边形架构中的位置

Foundation 只提供技术能力；具体业务适配器由 BC 自己拥有。

```text
BC Application
  └── 定义 Repository / ExternalService / Transaction 等 Outbound Port
          ▲
          │ implements
BC Outbound Adapter
  └── 业务 SQL、Record 映射、错误映射、业务幂等和技术调用
          │ uses
          ▼
Foundation API
  └── Pool / Client / Transaction Driver / Protocol Capability
          │
          ▼
Third-party Driver / External Infrastructure
```

Foundation 不知道调用它的 BC，不提供 `IdentityRepository`、`NotificationRepository` 等业务仓储实现。Foundation 也不负责决定事务属于哪个用例。

**Cargo 与模块边界：** 若 BC 主 crate 与 Adapter 同在一个 package，Cargo.toml 可以声明所需 Foundation 依赖；但 `domain/` 和 `application/` 不能引用 Foundation 符号。必须用 Rust 模块组织、私有化 API 和自动化架构测试执行该限制。

## 7. 数据库、事务与迁移

### 7.1 PostgreSQL 技术封装

`foundation-postgres` 可以提供：

- Pool/Connection 创建与生命周期；
- 事务开始、提交、回滚的低层技术能力；
- 执行器、连接健康检查和技术错误归一化；
- 通用迁移执行工具（仅作为执行机制）；
- 测试环境所需的连接和隔离支持。

### 7.2 业务数据所有权

- BC 拥有自己的表结构、Schema、业务 SQL、迁移文件和数据解释权。
- Platform Runtime 拥有自身平台数据结构和迁移。
- Foundation 不拥有或统一管理 BC 的业务 Schema。
- Foundation 可以执行迁移，但迁移文件由数据模型所有者提供，并由宿主/发布流程编排执行。
- 任何 BC 都不得直接读写其他 BC 拥有的表；跨 BC 读取应通过公开 API、集成事件或专门读模型。

### 7.3 事务边界

事务边界由调用该业务用例的 BC Application 或平台用例确定；技术事务由对应 Adapter 使用 `foundation-postgres` 实现。若要求业务数据与 Outbox 事件原子提交，两者必须使用同一数据库事务提交边界。单独的消息发送、独立的第二次写入或事务提交后的异步补写均不能替代该保证。

Foundation 仅提供数据库事务技术能力，不定义 Unit of Work 的业务语义，也不决定 Outbox/Inbox 的业务幂等含义。

## 8. 错误、安全与可观测性

- 技术错误按配置、连接、超时、协议、资源耗尽、取消、TLS/证书等维度分类。
- 错误链保留底层诊断上下文，但不能输出密码、Token、Secret、完整 DSN 或敏感个人数据。
- 重试仅适用于明确可重试的技术失败；非幂等写操作不得默认自动重试。
- 超时必须有边界；禁止无限等待。
- 日志与指标不能泄露敏感信息；指标标签不得使用高基数的 ActorId、TenantId、CorrelationId 等值。
- Tracing 上下文和资源指标通过显式 API 或受控注入接入，不得形成全局可变状态。
- 密钥数据应尽量减少复制和驻留时间；适用时使用零化等安全技术。

## 9. 代码组织要求

Foundation 的 Rust 文件、函数、模块可见性和测试布局统一遵循 [CODE-001](../engineering/Rust%20Crate代码组织与编码规范.md)。推荐结构按配置、客户端/连接/资源、错误和实际驱动组织；不得为模板完整性创建空目录。

- 生产 Rust 文件默认不超过 500 物理行；函数默认不超过 100 行，超限按 P1 预警检查职责是否过多。
- 单元测试采用 Hybrid：小型配置/错误/边界单测就近放置，复杂测试提取为相邻 `_tests.rs`；真实驱动集成测试放入 `tests/`。
- `lib.rs` 仅暴露稳定技术 API；驱动细节、连接内部状态和供应商响应模型默认私有。
- 不得为了测试便利公开连接池内部状态或供应商 SDK 类型。

## 10. 测试要求

- 单元测试：配置校验、构造失败、错误分类、超时、取消、重试判断和脱敏。
- 契约测试：公开 API 输入/输出、错误语义和兼容性。
- 集成测试：使用隔离 PostgreSQL、Redis、HTTP Mock/测试服务验证真实驱动行为。
- 故障测试：连接拒绝、网络中断、服务端超时、资源耗尽、证书错误和恢复。
- 生命周期测试：重复关闭、关闭超时、取消和资源释放。
- 架构测试：Foundations 只依赖 Kernel 与第三方库；Foundation 之间不存在 Workspace 依赖。
- 测试不得依赖生产数据库、生产密钥或不可控外部服务。

## 11. 推荐 crate 结构

```text
foundation-xxx/
├── Cargo.toml
├── README.md
└── src/
    ├── lib.rs
    ├── config.rs
    ├── error.rs
    ├── client.rs / pool.rs / connection.rs
    ├── health.rs          # 适用时
```

按能力复杂度组织模块，不为模板完整性创建空目录。Foundation 是库 crate，不提供业务 `main.rs`。

## 12. README 必须包含

- 技术能力定位、适用场景和明确非目标；
- 允许依赖与禁止依赖；
- 配置项、默认值、校验范围和安全要求；
- 公开 API、错误类型和底层驱动关系；
- 资源创建/持有/关闭约定；
- 超时、取消、重试和健康检查行为；
- 本地测试、集成测试与故障模拟方式。

## 13. 验收标准

- Cargo 依赖只包含 Kernel（可选）和第三方库。
- Foundation 之间无依赖，无业务模型、业务 SQL、业务仓储或业务工作流。
- 配置由调用方显式注入；资源可被宿主管理和关闭。
- 技术错误、安全、超时和重试策略明确且可测试。
- 上层可以替换技术实现，而不修改 Domain/Application。
