---
id: ARCH-005
title: Apps 宿主应用规范
version: V1.0.0
status: active
owner: project-architecture
created: 2026-12-06
updated: 2026-12-06
---

# Apps 宿主应用规范

- 文档编号：ARCH-005
- 版本：V1.0.0
- 状态：当前基线
- 适用范围：`apps/*`

## 1. 定位

`apps/*` 是应用宿主层和系统组合根。它将 Platforms、Foundations 和各 BC 的能力装配为可运行服务，负责进程入口、协议接入、配置、资源创建、依赖注入、启动/关闭、健康状态和宿主级故障处理。

本项目固定三个宿主：

1. `bff-gateway`：面向客户端/外部系统的 BFF/API 网关。
2. `worker`：后台执行宿主，负责消息消费、任务处理和定时任务。
3. `server`：统一服务入口，负责整体装配、启动和生命周期监督。

Apps 是运行时组合层，不是业务规则层。Apps 可以组织请求流程、前端数据组合和任务触发，但必须通过 BC Application API 执行业务行为。

## 2. 宿主之间的依赖规则

| 宿主 | 允许依赖 | 禁止依赖 |
|---|---|---|
| `bff-gateway` | Platforms、Foundations、BC 主 crate 的公开 Application API、BC 契约包 | Worker、Server、BC 内部 Domain/Repository/Adapter 私有模块 |
| `worker` | Platforms、Foundations、BC 主 crate 的公开 Application API、BC 契约包 | BFF、Server、BC 内部 Domain/Repository/Adapter 私有模块 |
| `server` | BFF/Worker 的公开库级 bootstrap/component API，以及整体装配所需 Platforms、Foundations、BC API | BFF/Worker 私有实现；不得被 BFF/Worker 反向依赖 |

只有 Server 可以依赖 BFF/Worker 的公开库级 API。BFF 与 Worker 不得互相依赖；三个宿主不得形成循环依赖。Server 不调用另一个 crate 的 `main()`，而调用明确的库级组件构建与运行 API。

## 3. `bff-gateway`：BFF/API 网关

### 3.1 职责

- 暴露 HTTP/API/WebSocket 等面向外部的协议入口；
- 解析路由、请求参数、Header、Cookie 和协议 DTO；
- 接入认证机制，建立可信执行上下文，并在入口执行适用的通用访问检查；业务资源级授权仍由对应 BC 在用例边界执行；
- 为通知中心等业务用例提供 HTTP/API 入口，但不拥有通知偏好、模板和通知状态；
- 将协议输入映射为 BC Application Command/Query；
- 编排单个请求所需的多个 BC 用例，完成展示层读模型和响应 DTO 组合；
- 处理 API 版本、协议校验、限流、超时、错误映射和文档输出；
- 提供 liveness/readiness 等宿主健康接口。

### 3.2 禁止事项

- 实现聚合规则、业务不变量或长期业务状态机；
- 绕过 BC Application API 直接访问业务数据库或 Repository；
- 将页面 DTO、HTTP Request、Router 或协议模型下沉到 BC Domain；
- 承担长期后台任务、消息重试和定时作业；
- 将 BFF 私有路由和进程生命周期泄漏给其他层；
- 将 BFF 的路由拦截或 UI 隐藏当作唯一业务资源授权措施，业务资源授权必须由拥有资源的 BC 在用例边界执行。

### 3.3 场景编排边界

纯展示组合、查询聚合和面向前端的 DTO 拼装可以留在 BFF。若一个流程具有持续业务语义、复杂业务状态、跨请求生命周期或需要独立重试/补偿，应由合适的 BC 或专门的流程上下文拥有；不得长期堆积在 BFF Handler 中。

BFF Handler 应保持薄：协议解析/校验 -> 身份上下文 -> 用例调用 -> 响应映射。

## 4. `worker`：后台执行宿主

### 4.1 职责

- 注册并运行消息消费者、后台任务处理器和定时任务；
- 解码、校验任务/消息输入，映射为 BC Application API 调用；
- 管理并发度、背压、超时、取消、租约和重试调度；
- 为后台任务建立明确的服务主体/任务执行上下文，并将可信上下文传入 BC 用例；
- 明确消息 ack/nack、死信、重复投递和幂等处理边界；
- 监控消费滞后、成功/失败率、重试次数、死信数量和任务执行时间；
- 在停止信号到来时停止拉取新任务，并在宽限期内处理在途工作。

### 4.2 禁止事项

- 在消息 Handler 中实现领域规则；
- 绕过 BC Application API 直接修改业务数据；
- 直接读写其他 BC 的数据库表；
- 无限重试、吞掉异常或无条件确认消息；
- 把消息中携带的 Actor/Tenant ID 当作已验证身份；
- 丢弃任务句柄后失去对后台任务生命周期的控制。

### 4.3 消息处理约定

消息 Handler 保持薄：

```text
接收消息
  -> 解码与 Schema 校验
  -> 建立可信执行上下文
  -> 映射为本地 BC 用例输入
  -> 调用 Application API
  -> 按处理结果执行 ack / retry / dead-letter
```

消息至少一次投递时，消费方必须实现幂等处理。重试策略必须区分可重试技术错误、业务拒绝、不可恢复错误和重复消息。

## 5. `server`：统一服务入口与组合根

`server` 是用户启动整体服务时的唯一统一入口。它负责：

- 解析启动参数、运行模式和各宿主配置；
- 校验环境、端口、资源限制、外部依赖地址和 Secret 引用；
- 创建共享技术资源，例如 PostgreSQL Pool、Redis Client、HTTP Client 和 Observability Provider；
- 创建所需 Platform Runtime/Service，包括审计、可观测性、通知和安全能力（实际创建项以已纳入 Workspace 的 crate 为准）；
- 构建 BC Adapter、Unit of Work、外部服务适配器和 Host Bridge；
- 组装 BFF/Worker 的显式依赖对象；
- 启动组件并监督健康状态、任务退出和故障传播；
- 处理操作系统信号、启动失败回滚和优雅关闭；
- 统一输出启动失败原因、运行状态和退出码。

Server 不实现业务用例，不拥有 BC 领域规则、业务 SQL、业务表结构或业务 DTO。

## 6. 运行模式

### 6.1 整体启动模式

默认生产整体启动入口为 `server`。Server 在一个受控的应用进程中创建并启动 BFF 和 Worker 的库级组件，统一管理资源与生命周期。该模式适用于希望通过一个服务入口启动整套服务的部署形态。

### 6.2 独立宿主模式

`bff-gateway` 与 `worker` 必须提供可复用的库级 bootstrap API，并可按部署需要提供各自的独立可执行入口。独立运行时由各自入口创建所需资源；不能依赖 Server 的全局状态。

### 6.3 进程隔离

整体单进程启动与独立宿主部署是不同运行模式，不应混淆。若部署需要由 Server 启动独立子进程，必须另行定义进程协议、信号转发、退出码、资源隔离、重启策略和故障域；不能把进程启动简单实现为对 `main()` 的函数调用。

## 7. 组合根与依赖注入

- 具体实现选择、依赖构建和资源所有权只在 Apps 组合根发生。
- 使用构造函数注入或显式 Builder，依赖图必须可审查。
- BFF 和 Worker 的库级 API 接收明确的依赖结构体；避免 Service Locator 和无限膨胀的万能 `AppContext`。
- 配置解析在宿主入口完成，解析后的强类型配置显式传递给组件。
- 共享资源由 Server 创建并关闭；组件只持有明确约定的句柄。
- 独立宿主运行时，由自身入口构建同样的依赖图和资源。
- 不依赖隐式单例、全局可变状态或跨请求共享的可变业务状态。
- 敏感配置由 Secret Provider 获取，不得写入日志或错误文本。

## 8. 启动、关闭与故障处理

### 8.1 推荐启动顺序

1. 解析启动参数和配置；
2. 校验配置、Secret 引用、资源限制和必要依赖；
3. 创建基础设施资源；
4. 创建 Platform Runtime；
5. 创建 BC Adapter、用例依赖和 Host Bridge；
6. 构建并启动 BFF/Worker 组件；
7. 完成 readiness 检查后对外报告可用。

启动失败时必须释放已经创建的资源，并按依赖逆序回滚。

### 8.2 推荐关闭顺序

1. 停止接收新 HTTP 请求；
2. 停止拉取新消息和新任务；
3. 在配置的宽限期内等待在途请求/任务；
4. 按策略取消超时任务并保留可恢复状态；
5. 停止 Platform Runtime 后台工作；
6. flush 日志/Tracing/Telemetry；
7. 释放数据库、缓存、HTTP 等共享资源。

### 8.3 必须定义的生命周期语义

- startup timeout 与 shutdown grace period；
- 组件启动失败的回滚策略；
- 哪些组件失败会导致整体进程退出；
- BFF 在途请求的取消/排空策略；
- Worker 在途消息的 ack/retry/恢复策略；
- liveness 与 readiness 的不同含义；
- 资源创建者、使用者和唯一关闭者；
- 关闭超时与强制退出的运维行为。

## 9. 推荐 crate 结构

```text
apps/bff-gateway/
├── Cargo.toml
├── README.md
└── src/
    ├── lib.rs                 # 库级组件 API
    ├── main.rs                # 独立入口（按需）
    ├── bootstrap.rs
    ├── config.rs
    ├── routes/
    ├── middleware/
    └── dto/

apps/worker/
├── Cargo.toml
├── README.md
└── src/
    ├── lib.rs                 # 库级组件 API
    ├── main.rs                # 独立入口（按需）
    ├── bootstrap.rs
    ├── config.rs
    └── handlers/

apps/server/
├── Cargo.toml
├── README.md
└── src/
    ├── main.rs                # 整体启动入口
    ├── config.rs
    ├── composition.rs         # 依赖与资源装配
    ├── supervisor.rs          # 组件监督
    └── shutdown.rs            # 信号与关闭编排
```

按真实复杂度创建模块，不得为了模板完整性建立空目录。BFF/Worker 的库级 API 与二进制入口必须分离，便于 Server 复用和独立部署。

### 9.1 宿主代码组织约束

宿主代码结构、文件与函数规模、可见性和测试布局遵循 [CODE-001](../engineering/Rust%20Crate代码组织与编码规范.md)。

- 生产 Rust 文件默认不超过 500 物理行；函数默认不超过 100 行，超限按 P1 预警审查。
- `main.rs` 保持最小入口；复杂启动逻辑放入 `bootstrap.rs`，资源装配放入 `composition/`，协议入口按实际宿主组织。
- 小型配置/映射单测可就近放置；较大型单测提取到相邻测试文件；宿主集成和 E2E 测试独立放入 `tests/` 或专用测试包。
- 不允许为了测试方便暴露内部启动状态或资源句柄。

## 10. 测试要求

- 配置解析、校验、默认值和敏感字段脱敏测试；
- BFF 路由、认证中间件、DTO 映射、协议错误和限流测试；
- Worker 消息解码、ack/retry/dead-letter、幂等、取消和背压测试；
- Server 依赖装配和组件启动测试；
- 启动失败回滚、信号处理、关闭超时和故障传播测试；
- 共享资源只关闭一次、关闭顺序正确的生命周期测试；
- 整体启动模式与独立宿主模式的关键行为一致性测试；
- 从真实宿主入口执行核心用户旅程的 E2E 测试。

测试应通过可替换依赖、测试服务或隔离容器完成，不得要求连接生产资源。

## 11. README 必须包含

每个宿主 README 必须说明目标运行模式、职责与非目标、启动参数、配置结构、依赖装配、资源所有权、健康检查、日志指标、优雅关闭、错误退出行为和测试方式。Server 还必须说明整体组件拓扑和共享资源生命周期。

## 12. 验收标准

- 三种宿主的职责边界明确，Server 是整体启动入口。
- Server 只通过 BFF/Worker 的公开库 API 组合组件。
- BFF/Worker 可独立运行，且不依赖 Server。
- Apps 不绕过 BC Application API 访问业务数据。
- 配置、资源、并发、故障传播与生命周期均显式。
- 启动、关闭、部分失败、恢复和健康状态有自动化测试。


## 安全操作与宿主权限

Apps 的启动、配置、外部连接和生产操作必须遵循 [SEC-001](../security/SEC-001-安全开发与AI工具权限规范.md) 的最小权限与 OP 等级；宿主装配不自动授予 AI 生产访问、部署或 Secret 读取权限。
