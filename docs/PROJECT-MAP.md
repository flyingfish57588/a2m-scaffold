---
id: MAP-001
title: 项目全景地图与 AI 导航规范
version: V1.0.0
status: active
owner: project-architecture
created: 2026-12-06
updated: 2026-12-06
---

# 项目全景地图与 AI 导航规范

本文件是低成本的项目总览和导航入口，不是完整架构手册。AI 新任务默认只加载本文件；按任务类型和当前阶段，通过 `scripts/context/resolve_context.py` 选择性读取详细规范、层级地图、专题文档和源码。

## 1. 项目是什么

A2M Scaffold 是 Rust Workspace 工程基线，采用文档驱动、DDD、六边形架构和 TDD。顶层结构固定为四层：

```text
a2m-scaffold/
├── apps/          # BFF Gateway、Worker、Server：宿主入口、组合根和生命周期
├── platforms/     # Kernel、Contract、平台 Runtime 与跨业务通用能力
├── foundations/  # 无业务语义的通用技术封装
├── crates/        # DDD 业务限界上下文（BC）
├── docs/          # 唯一正式规范与专题知识源
├── harness/       # 当前工作项状态、临时上下文与验证证据
└── scripts/       # 地图、依赖、文档、工作流和质量检查
```

## 2. 四层判定的一句话规则

- **Business / Crates**：拥有业务语义、业务规则、业务状态和业务数据。
- **Platform / Platforms**：提供跨 BC/宿主的稳定公共机制、契约和平台运行时，不拥有 BC 业务语义。
- **Foundation / Foundations**：封装数据库、协议、驱动、SDK、密码学等技术能力；不得依赖项目其他 crate（`platform-kernel` 是唯一可选例外）。
- **Host / Apps**：承接外部入口、配置绑定、依赖装配、进程和资源生命周期。

按职责而不是功能名称分类；一个完整功能可以跨层。先拆职责、所有权和依赖，再决定是否创建 Crate。完整标准见 [ARCH-001](architecture/01-脚手架总体架构规范.md)。

## 3. 当前 Workspace 快照

当前工程清单由 [当前工程清单](reference/当前工程清单.md) 自动生成；它是 Cargo manifests 的结构事实来源。本次基线包含 16 个 Workspace package。不要仅根据 crate 名称推断其实现成熟度；源码、测试和对应详细地图共同决定当前状态。

## 4. 已确定的跨层功能归属

| 功能 | Business | Platform | Foundation | Host |
|---|---|---|---|---|
| 审计 | 各 BC 定义业务审计事实；关键事实与业务事务同事务 Outbox | `platform-audit` 通用审计采集与治理 | 数据库、加密、密钥技术能力 | 采集配置、装配和生命周期 |
| 可观测性 | BC 定义业务指标语义，埋点主要位于 Application/Adapter | `platform-observability` 统一 Logs/Metrics/Tracing | 仅按需提供技术适配 | Provider 初始化、装配和关闭 |
| 通知 | `bc-notification` 拥有通知业务和业务状态 | 目标 `platform-notification` 提供通用投递运行时（尚未创建） | 按需创建邮件/短信/Push 适配 | BFF 入口、Worker 执行、Server 装配 |
| 身份/认证/授权 | `bc-identity` 拥有身份账户；各 BC 拥有自身资源授权规则 | 目标 `platform-security` 提供通用安全机制（尚未创建） | `foundation-auth` 提供认证协议和密码学技术 | 认证入口、服务主体和安全装配 |

初代不创建 `bc-audit`、`bc-access-control`；目标 Platform/Foundation 能力不代表 crate 已创建。详细职责见 [横切能力归属地图](maps/横切能力归属地图.md)。

## 5. 按需地图

| 任务涉及范围 | 加载详细地图 |
|---|---|
| Platforms | [平台能力地图](maps/平台能力地图.md) |
| Foundations | [基础设施封装地图](maps/基础设施封装地图.md) |
| Crates / BC / 事件协作 | [业务上下文与事件地图](maps/业务上下文与事件地图.md) |
| Apps / 宿主启动 | [宿主应用地图](maps/宿主应用地图.md) |
| 依赖、测试、变更影响 | [依赖测试与影响地图](maps/依赖测试与影响地图.md) |
| 审计、可观测性、通知、安全 | [横切能力归属地图](maps/横切能力归属地图.md) |

## 6. 工程代码组织标准

所有 Rust Crate 的文件/模块组织、生产文件 500 行默认上限、函数 100 行默认上限、Hybrid 单元测试布局和分级自动化治理，以 [CODE-001 Rust Crate 代码组织与编码规范](engineering/Rust%20Crate代码组织与编码规范.md) 为唯一权威来源；测试覆盖以 [测试策略与验证矩阵](testing/测试策略与验证矩阵.md) 为准。只在进入设计、测试或编码相关阶段时通过上下文路由器加载，不纳入每次 L0 启动。

## 7. 任务加载入口

先读取仓库根 `AGENTS.md` 和本文件。需要核对 L0 启动清单时运行 `--kind overview`；完成任务分类后，再按当前阶段运行路由器。例如：

```bash
# 仅列出 L0 最小启动上下文
python3 scripts/context/resolve_context.py --kind overview --stage discovery --stats

# 新功能开始：加载 Discovery 当前阶段所需内容
python3 scripts/context/resolve_context.py --kind feature --stage discovery

# 功能分层与 Crate 提案：按候选层级加载规范
python3 scripts/context/resolve_context.py --kind feature --stage architecture --area platforms --area foundations --area crates --area apps

# 进入设计：加载已确认范围对应的架构与测试规则
python3 scripts/context/resolve_context.py --kind feature --stage design --area crates --area platforms

# 维护某个业务 crate
python3 scripts/context/resolve_context.py --kind maintenance --stage maintenance --area crates
```

路由器输出应读取的文件路径，不要求一次性加载所有 ARCH、所有层级地图或所有专题文档。进入已批准功能的实现阶段，可用 `--feature-doc-dir docs/features/<feature-id>-<slug>` 加载该功能正式文档；恢复已有工作项时传入 `--task-id <task-id>`。`--stats` 只统计文件字节/字符，不是 Token 计量。实际修改前还必须检查目标 Cargo manifest、源码、测试和变更 diff。

## 8. CI 与自动质量门禁

CI 规范见 [CI-001](engineering/CI-001-自动化质量门禁与持续集成规范.md)。初代 GitHub Actions Workflow 位于 `.github/workflows/repository-quality.yml`，包含 Repository Policy 与 Rust Quality 两个必需 Job；`scripts/ci/validate_workflows.py` 检查 Action SHA、只读权限、触发器、超时和 Checkout 凭据策略。Workflow 不能自动启用 GitHub Branch Protection，必须由仓库管理员在 Rulesets/Branch Protection 中单独配置。

## 9. 安全治理入口

安全影响分级、AI 工具操作权限、Secret/数据保护、供应链与安全验证以 [SEC-001](security/SEC-001-安全开发与AI工具权限规范.md) 为准。Discovery 进行 SI 初筛；SI-2/SI-3 或安全相关任务通过上下文路由器的 `--security-review` 加载完整规范及评估模板。Security policy 不表示目标 `platform-security` 已经创建或实现。

## 10. 权威来源与冲突处理

- 四层职责和依赖规则：`docs/architecture/` 中适用的 ARCH 规范。
- 工作阶段、G1–G4 和编码授权：`docs/process/项目开发流程与交付规范.md`。
- 当前项目导航：本文件；详细层级事实见 `docs/maps/`。
- 实际 package、依赖和源码文件：`docs/reference/当前工程清单.md`、Cargo manifests 和源码。
- 测试分层：`docs/testing/测试策略与验证矩阵.md`。
- CI 自动门禁：`docs/engineering/CI-001-自动化质量门禁与持续集成规范.md` 与 `.github/workflows/`。
- 当前任务阶段与审批：对应 `harness/work-items/<task-id>/workflow.json`；Task DAG 与 Task 状态：同目录唯一 `task-plan.json`。
- 需求到交付关联：Feature `10-需求交付追踪.json`，规则见 [TRACE-001](process/需求与交付全链路追踪规范.md)；实际测试/提交/验证事实来自源码、CI 与 EV 证据。

若地图、规范和源码不一致，不得自行“猜一个正确状态”：记录差异，以正式规范判断目标，以源码/manifest/测试描述当前状态，并提出需要修订的唯一权威文档。
