---
id: ARCH-004
title: Crates 领域业务上下文规范
version: V1.0.0
status: active
owner: project-architecture
created: 2026-12-06
updated: 2026-12-06
---

# Crates 领域业务上下文规范（DDD + 六边形架构）

- 文档编号：ARCH-004
- 版本：V1.0.0
- 状态：当前基线
- 适用范围：`crates/bc-*`

## 1. 定位

`crates/*` 是业务限界上下文（Bounded Context，BC）的所有权层。每个 `bc-*` 代表一个业务能力和业务模型边界，拥有该边界内的通用语言、领域模型、业务不变量、应用用例、业务数据、对外业务契约及相关适配器。

BC 不是按数据库表划分的 CRUD 集合，也不是按 Controller/Service/Repository 等技术角色拆分的目录。一个 BC 可以包含多个聚合和用例，但它们必须属于同一套业务语言和一致性边界。

一个 BC 默认由一个主要业务 crate 承载。只有在对外契约需要独立编译、独立版本或跨 BC 消费时，才允许在该 BC 目录下建立精简契约子包。这个子包仍由原 BC 拥有，不构成新的业务上下文。

初代工程已识别 `bc-identity` 与 `bc-notification` 两个目标业务上下文，但其当前源码仍是占位。`bc-identity` 拥有身份、账户及凭证相关业务生命周期，不统管所有 BC 的业务授权；每个 BC 对自己拥有的资源定义资源级授权规则。`bc-notification` 拥有通知业务模型和生命周期，通用投递调度与技术重试不属于其业务所有权。

## 2. DDD 领域建模要求

新建或调整 BC 时，必须先完成以下建模工作：

1. 描述业务能力、业务目标、参与者、触发条件和核心流程；
2. 识别限界上下文边界，说明上下游关系和不属于本 BC 的职责；
3. 建立通用语言，明确重要术语、状态、动作和业务含义；
4. 识别实体、值对象、聚合根、领域服务和领域事件；
5. 列出业务不变量及其必须成立的条件；
6. 明确聚合一致性边界、跨聚合流程和跨 BC 协作方式；
7. 识别应用用例、命令/查询、事务边界和失败场景；
8. 明确出站端口、持久化映射、对外契约和外部系统适配方式；
9. 为关键规则和用例定义 Given-When-Then 验收场景。

不得先按数据库表结构生成模型，再把 CRUD 包装成领域对象。领域模型必须表达业务意图和不变量。

## 3. 聚合与领域模型规则

### 3.1 聚合边界

- 聚合是业务不变量的强一致性边界，不是对象分类容器。
- 聚合根是外部访问聚合状态和行为的唯一入口。
- 聚合内部不变量由聚合自身保护，禁止通过公开字段、任意 setter 或绕过聚合根的方式修改。
- 聚合之间优先通过 ID 引用，不直接持有其他聚合的完整对象。
- 不把跨多个聚合的长流程塞入一个超大聚合；由 Application 用例或明确的流程管理器协调。
- 不为追求对象关系完整而将所有相关数据纳入同一事务；应根据业务一致性要求划定边界。

### 3.2 实体和值对象

- 值对象以值定义相等性，并在创建时校验自身不变量。
- 实体以身份连续性定义，状态变更通过有业务含义的方法完成。
- 业务 ID、金额、状态、业务日期和业务错误由所属 BC 定义；跨层共用的技术标识符与 UTC 时间原语可使用 Kernel 类型。
- 不因为多个 BC 都有“名称”“状态”或“金额”字段，就建立一个跨业务共享的万能类型。

### 3.3 领域服务

当业务规则不自然属于单个实体/聚合且仍属于该 BC 的领域模型时，使用领域服务。领域服务不承担数据库访问、HTTP 调用、消息发送或应用流程编排。

### 3.4 领域事件与集成事件

- Domain Event 由发生业务事实的 BC Domain 定义，表示本地领域中已发生的事实。
- Domain Event 不依赖 HTTP、消息中间件、序列化协议或传输 Envelope。
- Integration Event 是 BC 对外承诺的业务契约，由发布方 BC 拥有并版本化。
- Application 将需要对外发布的 Domain Event 映射为 Integration Event；不得直接把内部聚合或领域对象作为公共消息载荷。
- 是否发布、发布时机、载荷语义和业务幂等规则由发布方 BC 决定；平台负责通用投递机制。

## 4. 六边形架构分层

每个 BC 必须在逻辑上区分以下职责：

### 4.1 Domain

拥有实体、值对象、聚合、领域服务、领域事件、业务策略和不变量。Domain 不知道数据库、网络、消息中间件、应用入口或宿主生命周期。

### 4.2 Application

拥有用例编排、命令/查询处理、事务边界协调、外部端口定义、跨聚合协调和用例级幂等/权限流程。Application 调用 Domain，并通过抽象端口访问外部能力；不得依赖具体 Adapter 或 Foundation。

### 4.3 Inbound Port

描述外部调用方可以请求 BC 执行的用例接口，通常表现为稳定的 Application Facade、Command/Query Handler 或用例服务。协议无关，不暴露 HTTP Request、Axum Handler、消息客户端或 CLI 参数类型。

### 4.4 Outbound Port

描述用例需要的外部能力，如 Repository、Unit of Work、时钟、外部服务、事件记录和文件存储。端口由使用它的 BC 拥有，不由 Foundation 或平台运行时反向定义。

Repository 接口通常归 Application；当接口本身直接表达领域集合语义时，可以归 Domain。一个端口必须只有一个明确所有者，禁止在 Domain 和 Application 重复定义同义接口。

### 4.5 Adapters

Adapter 把外部技术和 BC 端口相互转换。出站 Adapter 实现 BC 自己定义的 Outbound Port，拥有业务 SQL、数据库 Record 映射、外部系统 DTO 映射和技术错误到用例错误的转换。

HTTP 路由、消息监听、定时任务触发和 CLI 参数解析默认由 Apps 拥有；BC 内部只暴露协议无关的应用用例入口。只有不包含监听、进程配置和宿主生命周期且确有复用价值的适配器，才可以作为 BC 内部可选 Adapter。

BC 的 Application/Adapter 可以按 ARCH-001 使用获准的 `platform-observability` 稳定公共门面；Domain 不引用遥测 API。业务审计通过 BC 自己定义的出站端口表达业务事实，再由 Adapter 映射至 `platform-audit` 稳定采集 API。BC 不得直接依赖 Platform Runtime 的私有调度、存储或后台执行实现。

## 5. 推荐目录结构

```text
crates/bc-example/
├── Cargo.toml
├── README.md
└── src/
    ├── lib.rs
    ├── domain/
    │   ├── model/
    │   ├── service/
    │   ├── event/
    │   └── error.rs
    ├── application/
    │   ├── use_cases/
    │   ├── ports/
    │   ├── commands/
    │   ├── queries/
    │   └── error.rs
    ├── adapters/
    │   └── outbound/
    │       ├── persistence/
    │       ├── messaging/
    │       └── external/
    └── mapping/
```

只有确有跨 BC 发布需求时，才增加独立契约包：

```text
crates/bc-example/
└── contracts/
    ├── Cargo.toml              # package: bc-example-contracts
    └── src/
        ├── lib.rs
        ├── events/
        ├── api/                # 必要且稳定的同步公开契约
        └── schema/
```

契约子包必须保持轻量：只依赖 Kernel、通用 Platform Contract 和纯类型/序列化依赖；不得依赖 BC 主 crate、Foundation、Platform Runtime 或 Apps。消费者只依赖该契约包，不依赖发布方 BC 主实现。

目录按实际复杂度创建，不得为了形式完整而创建空模块。生产文件、函数规模、可见性和测试 Hybrid 组织必须遵循 [CODE-001](../engineering/Rust%20Crate代码组织与编码规范.md)：生产文件默认不超过 500 物理行，函数默认不超过 100 行；小型 Domain/Application 单测就近放置，测试增长后提取到对应模块旁的 `_tests.rs`，跨模块公开行为通过 `tests/` 集成测试验证。不得为了单测便利而将 Domain/Application 私有实现改为 `pub`。

## 6. BC 内部依赖方向

```text
Apps Inbound Adapter
        │
        ▼
Application Use Case / Inbound Port
        │
        ▼
      Domain

Application Outbound Port ◀──── BC Outbound Adapter
                                      │
                                      ▼
                                  Foundation
```

具体约束：

| 模块 | 允许依赖 | 禁止依赖 |
|---|---|---|
| `domain/` | 标准库、必要的纯计算库、少量 Kernel 原语 | Application、Adapters、Foundations、Platform Runtime、HTTP/SQLx/消息驱动 |
| `application/` | Domain、Kernel、自己的 Ports、必要的中立契约；可使用 `platform-observability` 稳定公共遥测门面 | Foundations、平台 Runtime 私有实现、具体 Adapter、HTTP/数据库/消息框架；不得在 Domain 引入遥测副作用 |
| `adapters/outbound/` | 本 BC Ports、Domain/Application 映射、Foundations、必要的纯 Contract；业务审计 Adapter 可使用 `platform-audit` 稳定采集 API | 其他 BC 私有模块、平台 Runtime 私有实现和供应商 SDK 向业务核心泄漏 |
| `contracts` 子包 | Kernel、Platform Contract、纯类型/序列化库 | BC 主实现、Foundation、Runtime、Apps |

Rust 的 package 依赖检查无法表达同一个 crate 内的模块级禁用关系。因此，BC 主 crate 声明 Foundation 依赖时，必须同时通过以下方式约束：

- `domain` 与 `application` 模块默认不重导出 Adapter 依赖；
- `lib.rs` 只暴露必要用例 API，内部模块尽量私有；
- 架构测试扫描 Domain/Application 的 import/use 路径，禁止 Foundation 和具体驱动；
- 必要时将大型 Adapter 拆成位于同一 BC 目录下的辅助 package。

## 7. BC 对外契约与跨 BC 协作

### 7.1 契约所有权

业务公开契约由拥有业务事实的 BC 发布方拥有，包括 Integration Event、必要的同步 Facade、Schema、版本、兼容性和弃用计划。平台只提供业务中立的 Envelope、元数据和传输机制。

### 7.2 协作默认规则

- BC 之间默认不建立直接源码依赖。
- 优先通过发布方的版本化 Integration Event 异步协作。
- 确有强同步语义时，消费者只依赖发布方精简的 `bc-xxx-contracts` 契约包或明确公开的 Facade，不得依赖发布方主 crate 的内部实现。
- 禁止跨 BC 调用 Repository、读取或写入对方数据库表、复用对方聚合/领域服务或引用内部 DTO。
- 禁止循环依赖；双向协作应重新检查 BC 边界，或通过上层流程协调和事件通信解耦。

### 7.3 Context Map

每条跨 BC 关系必须在领域文档中记录：上游/下游、合作模式、公开语言、契约所有者、数据所有权、反腐层位置、失败责任、版本兼容和迁移方式。

## 8. 数据所有权与持久化

- 一个 BC 对自己的业务数据负责，拥有业务表、Schema、迁移和数据解释权。
- 其他 BC 不得直接访问该 BC 的表，即使物理上共用同一个 PostgreSQL 实例。
- 不同 BC 可以共享数据库服务器或连接资源，但不能共享业务表的写入所有权。
- Repository 接口由 BC 定义，Repository 实现和 SQL 由 BC Adapter 拥有；Foundation 仅提供连接、事务和驱动能力。
- 数据库 Record、Domain Model、API DTO 和 Integration Event 必须分离。
- 数据库 Schema 组织应体现 BC 数据所有权；可以采用独立 Schema 或清晰的表命名/权限边界，但必须由迁移与访问控制验证。

## 9. 事务、一致性与幂等

- 每个写用例必须明确事务边界和提交/回滚语义。
- 聚合内强一致性由聚合不变量和单一事务共同保护。
- 跨聚合和跨 BC 默认采用最终一致性，不默认使用分布式事务。
- 事务由 Application 用例通过 BC 自己的 Unit of Work/Transaction Port 协调；具体实现由 Adapter 借助 Foundation 技术 API 完成。
- 可靠发布集成事件时，业务写入和 Outbox 记录必须在同一事务提交边界完成。
- 消费方必须明确消息去重键、幂等作用域、重复消息行为和本地 Inbox/处理记录。
- 补偿动作必须表达业务语义，不能用数据库回滚或技术重试替代业务补偿。
- 重试必须基于幂等性和失败类别设计，不得对非幂等用例无条件重试。

Transactional Outbox 的业务正确性取决于同事务提交以及消费者幂等，而不是仅仅接入一个消息代理或后台投递进程。具体的事务句柄、Outbox Schema、Publisher 与 BC Adapter 集成方式必须在事件能力和首个生产 BC 的专题设计中定义并测试。

## 10. 身份、认证与业务授权边界

- `bc-identity` 拥有身份、账户、凭证绑定/解绑及账户安全生命周期等身份业务；具体业务范围仍需在该 BC 专题设计中确认。
- Authentication 负责证明主体身份；Authorization 负责判断主体是否能对特定资源执行特定操作。认证成功不等于业务资源授权成功。
- 各 BC 拥有自己业务资源的授权规则和最终业务判断。例如订单审批权限归订单上下文，而不是由 Identity 统一解释。
- `platform-security` 提供跨宿主的可信安全上下文、认证集成、身份传播、会话运行机制和通用授权执行/策略接入能力；不拥有用户账户业务和各 BC 的业务资源授权规则。
- `foundation-auth` 仅提供密码哈希、Token 签验、OAuth2/OIDC、WebAuthn 等协议和密码学技术适配。
- `platform-kernel` 的 ActorId/TenantId 是标识符；SecurityContext 表示经过可信验证的主体及租户执行范围，不表示已获准访问全部业务资源。
- Apps/Worker 接入认证并建立可信主体上下文，但资源级授权必须在拥有资源和规则的 BC 用例边界执行；不能只依赖 BFF 隐藏按钮或入口路由限制。
- 初代不创建 `bc-access-control`。只有未来存在独立的跨 BC 角色/授权管理领域、具有独立业务语言、数据和生命周期时，才重新评估该 BC。
- Domain 只接收执行业务规则所需的最小身份信息，不依赖 HTTP Request、JWT 或完整认证 SDK 对象。

## 11. DTO 与模型映射

以下模型必须有清晰边界：

- 外部协议 DTO；
- Application Command/Query；
- Domain Entity/Value Object/Aggregate；
- 数据库 Record；
- BC Integration Event/公开 API Contract。

禁止把 ORM Entity 直接作为 API 响应或领域聚合。协议 DTO 映射在 Apps；数据库 Record 映射在 BC Persistence Adapter；业务事件映射由 BC Application 完成。模型转换应显式、可测试，不使用隐式反射/自动映射掩盖语义差异。

## 12. 错误模型

- Domain Error：表达业务不变量未满足或领域操作被业务规则拒绝。
- Application Error：表达用例执行失败、前置条件不满足、端口调用失败或事务失败。
- Adapter Error：表达数据库、网络、消息协议和序列化等技术失败，并映射为应用可理解的错误。
- Apps Error：负责将用例结果映射为 HTTP 状态、消息 ack/retry/dead-letter、进程退出码和运维告警。

不得将底层 SQLx、HTTP 或消息驱动错误直接泄漏为稳定业务 API。

## 13. 文档驱动与测试驱动

每个 BC 开始实现前，至少具备：

- BC 职责、非目标和上下文边界；
- 通用语言词汇表；
- 关键业务流程和领域模型；
- 聚合、不变量和领域事件；
- 应用用例清单及端口；
- 数据所有权和事务边界；
- 对外契约和 Context Map；
- 验收场景与测试计划。

测试顺序：

1. 先写 Domain 测试，覆盖不变量、边界值和状态转换；
2. 用 Fake/Stub Port 编写 Application 用例测试，覆盖成功、拒绝、失败、回滚和幂等；
3. 编写 Adapter 集成测试，验证真实 SQL、约束、映射和外部协议；
4. 编写契约测试，验证 Schema、版本和消费者兼容性；
5. 编写架构测试，验证模块依赖、公开 API 和跨 BC 边界；
6. 通过宿主入口编写关键旅程 E2E 测试。

测试名称应描述业务行为，例如 `rejects_transfer_when_balance_is_insufficient`，而不是只描述内部方法名。

## 14. BC README 必须包含

- 业务目的、上下文边界、非目标和通用语言；
- 主要业务流程、实体/值对象/聚合及不变量；
- Application 用例 API 和 Outbound Ports；
- 数据所有权、迁移、事务和一致性策略；
- 对外契约、消费者与 Context Map；
- Adapter 与 Foundation 依赖；
- 身份、授权和租户隔离要求；
- 单元、用例、集成、契约、架构和 E2E 测试方式；
- 本地运行、测试数据和故障诊断方法。

## 15. 验收标准

- BC 边界由业务能力和模型一致性决定，不由技术层或表结构决定。
- Domain/Application 不依赖外部技术；Adapter 实现 BC 自己的端口。
- 一个 BC 拥有自己的业务数据、业务事件和业务公开契约。
- 跨 BC 协作只使用公开契约，不共享内部模型或数据库表。
- 事务、Outbox、幂等、授权和失败恢复有明确可验证规则。
- 关键领域规则有先行测试；架构边界有自动化检查。

## 16. 参考资料

- Microsoft Learn：Use Domain Analysis to Model Microservices，介绍限界上下文、通用语言和 Context Map。<https://learn.microsoft.com/en-us/azure/architecture/microservices/model/domain-analysis>
- Microsoft Learn：Use Tactical DDD to Design Microservices，介绍聚合、应用服务、领域事件与集成事件的边界。<https://learn.microsoft.com/en-us/azure/architecture/microservices/model/tactical-ddd>
- AWS Prescriptive Guidance：Transactional Outbox Pattern，说明同事务 Outbox 与消费者幂等要求。<https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html>
