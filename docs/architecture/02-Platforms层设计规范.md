---
id: ARCH-002
title: Platforms 层设计规范
version: V1.0.0
status: active
owner: project-architecture
created: 2026-12-06
updated: 2026-12-06
---

# Platforms 层设计规范

- 文档编号：ARCH-002
- 版本：V1.0.0
- 状态：当前基线
- 适用范围：`platforms/*`

## 1. 定位与职责

`platforms/*` 是项目级平台能力层，向多个业务限界上下文和多个宿主提供稳定、可复用且不属于单一业务上下文的平台能力。Platforms 包含四类内容：

1. **Platform Kernel**：全工程共享的最底层通用原语。
2. **Platform Contract**：跨 BC/跨宿主使用的业务中立公共契约。
3. **Platform Facade / Service**：向获准消费者暴露稳定、业务中立的公共能力门面，例如审计采集和可观测性 API。
4. **Platform Runtime**：通用平台能力的运行时实现、调度、投递、治理和生命周期管理。

Platforms 不是业务公共模型仓库，也不是底层驱动集合。平台 crate 可以依赖 Foundations 获取技术能力，但不得依赖任何 BC 或 Apps。少数 Platform Facade 可按 ARCH-001 明确的边界被 BC Application/Adapter 使用；消费者只可使用稳定公共 API，不得访问运行时内部实现。

## 2. 平台 crate 分类与依赖关系

```text
platforms/
├── platform-kernel/          # 最低层通用原语
├── platform-contract/        # 通用跨边界契约
├── platform-events/          # 通用事件机制运行时
├── platform-audit/           # 通用审计服务
├── platform-observability/   # 通用可观测性服务
├── platform-notification/    # 通用通知投递运行时（目标能力，尚未创建 Workspace crate）
└── platform-security/        # 通用安全运行能力（目标能力，尚未创建 Workspace crate）
```

不要求一次性建立所有平台 crate。新增平台 crate 必须具有明确的跨 BC 或跨宿主需求，且不能由某个 BC 自己承担更合适。

依赖规则：

| 平台类型 | 允许依赖 | 禁止依赖 |
|---|---|---|
| `platform-kernel` | 必要的第三方基础库 | 任何其他 Workspace crate |
| `platform-contract` | Kernel、必要的纯类型/序列化依赖 | Foundation、Runtime、BC、Apps |
| Platform Runtime/Service | Kernel、Contract、Foundations、第三方库 | BC、Apps；默认不依赖其他 Runtime |
| Platform Facade（审计/可观测性稳定门面） | Kernel、Contract、必要的 Foundations/第三方库 | BC 专属模型、供应商 API 穿透、Apps |

BC 对 `platform-audit` 与 `platform-observability` 的依赖仅限获准稳定门面：审计通过 BC 自有端口及 Adapter 接入；可观测性通过 Application/Adapter 的稳定遥测 API 接入。该例外不允许 BC 依赖平台后台任务、Exporter、存储实现或其他私有 Runtime 模块。

平台 Runtime 之间如果确需复用，应优先把真正通用的稳定契约放入 `platform-contract`，或将技术实现放入 Foundation；禁止形成循环依赖或通过一个总控 Runtime 反向引用所有业务。

## 3. `platform-kernel` 规范

### 3.1 职责

Kernel 只承载跨层长期稳定、无业务语义、无具体技术驱动的最小原语，例如：

- 强类型通用标识符：`ActorId`、`TenantId`、`CorrelationId`、`CausationId` 等；
- 全平台统一的 UTC 时间表示；
- 时间抽象，例如 `Clock` 与系统时钟实现的接口；
- 仅用于跨层追踪和因果关联的执行元数据；
- 必要且稳定的基础错误/结果原语。

时间类型应统一，避免业务 crate 重复定义基础 UTC 时间类型或在边界之间反复转换。但“统一时间原语”不意味着 Kernel 拥有业务日期、账期、有效期规则、时区策略或时间计算业务语义；这些仍属于相应 BC。

### 3.2 禁止内容

Kernel 不得包含：

- 用户、账号、角色、权限、成员关系和租户业务模型；
- 登录、认证协议、授权决策、RBAC/ABAC 策略实现；
- 数据库、HTTP、缓存、消息客户端和连接池；
- BC Domain Event 或任何 BC 专属 Integration Event 载荷；
- Outbox/Inbox、事件总线、审计业务规则和任务调度实现；
- 宿主配置、环境变量读取、进程启动或资源生命周期协调。

### 3.3 类型准入原则

一个类型只有同时满足以下条件，才适合进入 Kernel：

1. 有多个真实层级/多个业务上下文消费者，或属于平台运行必需的基础原语；
2. 语义不依赖任何一个 BC 的通用语言；
3. 不含业务策略、技术驱动和外部系统对象；
4. 生命周期足够稳定，公开 API 和兼容责任明确；
5. 可以独立测试，并且不会迫使所有消费者接受不必要依赖。

“未来可能复用”不是准入理由。金额、业务状态、订单编号、业务错误、业务日期等应由拥有其语义的 BC 定义。

### 3.4 身份与信任边界

Kernel 中的 `ActorId`、`TenantId` 只是标识符，不代表身份已通过认证，也不代表已完成任何具体业务资源授权。`SecurityContext` 仅表达经过可信验证的主体与当前租户执行范围，不得表示“该主体已经获得所有资源权限”。

初代目标由 `platform-security` 提供跨宿主的可信安全上下文、认证集成、身份传播和通用授权执行机制；`bc-identity` 拥有身份、账户及凭证业务生命周期；每个 BC 对自己拥有的业务资源定义并执行资源级授权规则。`foundation-auth` 只封装密码哈希、Token 签验和 OAuth2/OIDC、WebAuthn 等技术协议/密码学能力。不得将 Identity、Authentication、Authorization 合并成一个不分边界的组件。 `SecurityContext` 只能由可信认证/身份映射路径建立；公开构造函数及其名称不构成身份真实性证明，不能直接使用外部请求提交的 ActorId/TenantId。安全专项设计必须明确受控构造边界及其自动化验证方式。

## 4. `platform-contract` 规范

### 4.1 职责

`platform-contract` 只承载跨 BC/跨宿主所需的、业务中立的公共协议，例如：

- 通用消息 Envelope 与消息头；
- Message ID、Correlation ID、Causation ID、Schema Version 等元数据；
- 通用传输状态、投递回执和失败描述；
- Outbox 追加所需的业务中立记录结构/追加契约（不包含数据库表和投递实现）；
- 跨宿主使用的通用执行/追踪协议；
- 必须由多个平台能力共同遵循的稳定接口类型。

### 4.2 业务契约与平台契约的区别

平台契约描述“不同上下文如何以统一方式交互”，不描述某个业务上下文的业务事实。

- `UserRegistered`、`NotificationRequested` 等有明确业务语义的事件载荷，由拥有该业务事实的 BC 发布。
- `EventEnvelope`、`MessageMetadata`、Schema 标识和通用投递回执，归 `platform-contract`。
- `platform-contract` 不得导入 BC crate，不得集中定义所有 BC 的命令、查询、DTO、聚合或领域事件。

### 4.3 API 设计要求

- 尽量使用稳定的纯 Rust 类型，不暴露 Axum、SQLx、Redis、Kafka 等驱动类型。
- 序列化协议和版本策略必须明确；不要仅依靠 Rust 类型名称作为跨进程 Schema。
- 兼容性变更需具备契约测试和迁移说明。
- 不为少量重复字段而引入无必要的高度泛型框架。
- 契约应最小化，避免让每个消费者都依赖无关能力。

## 5. Platform Runtime / Service 规范

### 5.1 职责

平台运行时实现跨 BC 的公共能力，例如：

- `platform-events`：事件路由、订阅注册、投递、Outbox Dispatcher、重试、租约、死信和重放；
- `platform-audit`：通用审计采集、结构化记录、路由、留存接口与投递；
- `platform-observability`：统一 Logs、Metrics、Tracing、上下文传播、采样、敏感字段过滤、导出及运行生命周期；业务指标语义和口径由对应 BC 所有。
- `platform-notification`：通用投递任务、渠道/供应商技术路由、调度、幂等、技术重试、限流和故障治理；不拥有用户通知偏好、业务模板、通知中心或业务状态。
- `platform-security`：统一可信安全上下文、认证集成、身份传播、会话运行机制和通用授权执行能力；不拥有账户业务和各 BC 的业务资源授权规则。
- 其他确有平台级复用价值的调度、策略执行或运行协调能力。

Runtime 负责通用机制，不拥有 BC 的业务语义和业务流程。

### 5.2 禁止事项

- 依赖 `bc-identity`、`bc-notification` 等任何 BC crate；
- 把 `platform-notification` 变成通知业务所有者，或在其中维护用户偏好、业务模板和通知中心；
- 把 `platform-security` 变成身份账户 BC，或替各 BC 决定业务资源是否授权；
- 把 `platform-observability` 当作业务指标定义的所有者；
- 定义或解释某 BC 的聚合、业务规则、业务表结构和专属 SQL；
- 决定某业务行为是否发生或是否必须发布业务事件；
- 替代 BC 决定业务事务边界、幂等含义、业务补偿策略或业务审计语义；
- 在内部隐式创建不可由宿主管理的全局连接、线程或后台任务。

### 5.3 资源与生命周期

- Runtime 的配置、客户端、后台任务和资源句柄必须显式创建并返回给调用方。
- Runtime 可以通过 Foundation 获取技术能力，但不能要求 Foundation 反向依赖 Runtime。
- Runtime 必须提供明确的启动、停止、取消、健康状态和关闭等待接口。
- 所有后台任务必须受宿主管理，不得丢弃 JoinHandle 后失去生命周期控制。
- 并发度、背压、超时、重试、幂等和取消语义必须成为公开配置或明确的固定策略。

## 6. Platform Runtime 与 BC 的集成边界

双方必须保持解耦：Runtime 不知道业务 crate 类型，BC 不知道 Runtime 的私有实现。

```text
BC Domain Event
      │
      ▼
BC Application：决定是否对外发布，并映射为 BC Integration Event
      │
      ▼
BC 自有 Outbound Port / Adapter
      │
      ▼
Apps Composition Root / Host Bridge
      │
      ▼
Platform Contract + Platform Runtime
      │
      ▼
Foundation 技术能力（数据库、消息代理等）
```

实际连接时：

1. BC 定义所需端口和业务事件契约。
2. BC Application 在业务用例内决定发布时机和语义。
3. BC Adapter/事务适配器完成业务模型到通用平台格式的映射。
4. Apps 将 Adapter 与 Platform Runtime 装配到一起。
5. Runtime 只处理通用格式，不解析 BC 聚合和业务规则。

不得由 Platform Runtime 直接实现 BC 专属 Trait，也不得由 BC 直接调用 Runtime 私有实现。

## 7. 事件、Outbox 与 Inbox 的责任边界

| 内容 | 责任所有者 | 规范要求 |
|---|---|---|
| Domain Event | 发布方 BC Domain | 表达本 BC 内部已经发生的业务事实 |
| Integration Event 载荷与版本 | 发布方 BC | 对外公开承诺，业务语义由发布方解释和维护 |
| 是否发布、何时发布 | 发布方 BC Application | 属于业务用例行为，不由消息中间件决定 |
| 业务数据与 Outbox 原子提交 | 发布方 BC 的用例事务边界及持久化适配器 | 必须在同一数据库事务提交边界内完成 |
| Outbox 扫描、租约、投递、重试和死信 | Platform Runtime | 只负责可靠投递，不改变业务载荷 |
| 数据库连接与事务驱动 | Foundation | 只提供技术能力，不拥有业务事件语义 |
| 消费幂等和业务处理结果 | 消费方 BC | 在本地用例和本地事务边界中完成 |
| 通用消费基础设施 | Platform Runtime | 可以提供通用机制，但不能替代消费方业务幂等规则 |

Transactional Outbox 的关键要求是业务数据和待投递事件记录同事务提交；投递通常是至少一次，因此消费者必须具备幂等处理。不得把“业务事务提交后再单独发消息”当作可靠事件发布方案。

平台事件能力拥有 Outbox/Inbox 的技术存储结构、投递状态字段和 Dispatcher；发布方 BC 拥有事件载荷与业务发布语义；`platform-contract` 提供不含存储实现的通用 Outbox 记录结构/追加契约。BC 的事务适配器使用该中立契约，在自身 Unit of Work 所使用的同一数据库事务中写入业务数据和 Outbox 记录；Platform Runtime 只读取已提交记录并执行投递。具体 Rust 事务句柄共享方式、追加 API、Schema 迁移接口、顺序键、唯一键、租约、重试退避、死信、Inbox 去重和保留策略，必须在事件能力专题设计及首个生产 BC 集成设计中明确，并通过集成和故障注入测试证明。不得通过引入 BC -> Platform Runtime 依赖解决事务协作。

## 8. 审计与可观测性的职责边界

### 8.1 通用审计

初代只建设 `platform-audit`，不创建 `bc-audit`。平台负责统一审计记录规范、采集接口、上下文关联、可靠接收/传输、存储及通用检索治理，不拥有业务审计语义。

各 BC 自己决定哪些业务行为构成审计事实，并负责提供准确的业务主体、动作和业务上下文。关键业务审计事实必须通过 BC 自己的事务 Outbox 与关键业务数据原子提交；普通平台运行/安全审计使用 Platform Audit 自身的可靠采集机制。两类来源不能混为普通日志，也不能依赖可采样的 Trace/Debug Log 保证完整性。未来只有出现独立的业务审计档案、合规审查、证据管理或业务审计工作流等领域需求时，才重新评估 `bc-audit`。

### 8.2 通用可观测性

初代可观测性统一归属 `platform-observability`，提供 Logs、Metrics、Tracing、上下文传播、采样、敏感信息过滤、导出和运行生命周期。各 BC 拥有业务指标的语义、定义和计算口径；埋点主要位于 Application/Adapter，Domain 不得因遥测技术产生副作用。BC 只能使用稳定公共遥测 API，不得依赖具体 Exporter、供应商 SDK 或内部管道实现。Apps 负责初始化、配置、装配与关闭时的 flush。

### 8.3 审计与遥测不可互相替代

审计用于保留需要受控、可追责的事实；可观测性用于运行诊断和系统行为分析。Trace 可以采样，普通日志可以按策略清理，但关键审计事实必须按审计可靠性、访问控制、完整性与保留要求独立保障。

## 9. 命名、拆分与目录规范

- 平台 crate 使用 `platform-<capability>` 命名。
- 平台 crate 的文件/模块、函数规模、可见性和测试物理布局遵循 [CODE-001](../engineering/Rust%20Crate代码组织与编码规范.md)；平台公共 API 由 `lib.rs` 显式、最小化重导出。
- 生产 Rust 文件默认不超过 500 物理行，函数默认不超过 100 行；超限按 P1 预警处理，不得为了达标制造无意义的过度拆分。
- 平台内部小型单元测试就近放置；较大型单测使用相邻 `_tests.rs`；契约/Runtime/架构集成测试放入 `tests/` 或独立验证包。
- Kernel 和 Contract 是明确的基础平台 crate；其他平台能力按职责独立拆分。
- 不为了“完整目录”提前创建空 crate。
- 当一个能力同时包含纯契约和复杂运行时实现时，先通过模块隔离；当依赖、版本或发布生命周期确实不同，再拆分 Cargo package。
- 一个平台 crate 不应同时承担事件、审计、认证、配置和全部运行时编排。

## 10. 测试要求

- Kernel：标识符、时间类型、序列化边界、比较/排序、不变量和属性测试。
- Contract：序列化 Golden Test、Schema 兼容测试、版本兼容测试和消费者契约测试。
- Runtime：状态机、并发、超时、取消、背压、资源关闭和故障注入测试。
- Events：同事务 Outbox 原子性、重复投递、幂等、租约超时、重试、死信、顺序与重放测试。
- Audit：业务审计 Outbox 原子性、平台运行审计可靠采集、记录完整性、脱敏、保留与访问控制测试。
- Observability：上下文关联、指标标签基数、采样、敏感字段过滤、Exporter 故障和 flush/关闭生命周期测试。
- Security：可信主体建立、上下文伪造拒绝、会话失效、授权默认拒绝及 BC 资源级授权边界测试（具体场景由专项设计定义）。
- 架构测试：Kernel 无 Workspace 上层依赖；Contract 无 Foundation/Runtime/BC/Apps 依赖；Runtime 无 BC/Apps 依赖。

## 11. crate 文档要求

每个 Platform crate 的 README/专题文档必须说明：职责与非目标、消费者、公共 API、依赖白名单、配置、资源所有权、生命周期、错误模型、并发模型、失败恢复、测试方式和验收标准。对有持久化状态的 Runtime，还必须说明 Schema 所有权、迁移、事务与数据保留策略。

## 12. 验收标准

- Kernel 仅承载稳定、业务中立的基础原语。
- Platform Contract 不承载 BC 专属业务载荷。
- Platform Runtime 可以使用 Foundations，但不依赖 BC 或 Apps。
- BC 与 Runtime 通过通用契约和宿主装配桥接。
- 业务事件语义、事务提交责任、投递机制与技术驱动边界清晰。
- 每个平台能力有明确生命周期、故障语义和自动化验证。

## 13. 参考资料

- AWS Prescriptive Guidance：Transactional Outbox Pattern，说明业务数据与 Outbox 记录必须在同一事务写入，并考虑重复投递与消费者幂等。<https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html>
