# 工作项：Foundation PostgreSQL 通用持久化封装

- Task ID：`FEATURE-001-postgres-foundation`
- Feature ID：`FEATURE-001-postgres-foundation`
- 风险等级：L3
- 当前状态：`IMPLEMENTING`
- 安全影响：`SI-2`
- 工作流状态文件：`workflow.json`
- 任务计划文件：G3 通过后创建 `task-plan.json`

## 1. 目标、范围和验收

- 目标：为上层提供稳定、显式注入、无业务语义的 PostgreSQL/SQLx 技术封装。
- 范围：配置校验、连接池生命周期、健康检查、低层事务/执行、最小迁移执行器、受控 sqlx 暴露、TLS、超时、错误分类/脱敏、隔离 PostgreSQL 集成测试、公开 API 文档。
- 非目标：BC Repository/业务 SQL/Schema/迁移所有权、Outbox、Unit of Work、Secret Provider、环境/配置读取、全局单例、ORM/查询构建器、非幂等写自动重试、业务租户路由、Apps 宿主集成。
- 验收摘要：见 `docs/features/FEATURE-001-postgres-foundation/01-需求规格与验收.md` 的 AC-001 至 AC-013；测试见正式测试规范和 TRACE-001 追踪矩阵。

## 2. 当前阶段摘要

- 当前阶段：`ACCEPTED`
- 当前阶段退出条件：全部 Task DONE、TC-031 在 CI PostgreSQL service 上通过、`validate_traceability.py --stage final` 通过；均已满足。
- 当前阶段产物：TASK-001~004 已 `DONE`；EV-001~EV-034 全部 `passed`；本地隔离 PostgreSQL 17.9 与 CI `postgres:17.9-alpine`（run 47655641738）上集成/故障测试均通过；验证与审查记录见 `foundations/foundation-postgres/README.md` 第 13 节。
- G1/G2/G3/G4 批准：2026-12-06，`github:flyingfish57588`。
- 追踪基线：`baseline_revision=1`；implementation 阶段校验通过。
- 已核实事实：`foundation-postgres` 已实现配置、池、健康检查、事务、迁移、TLS、错误、重试与受控重导出；Workspace 声明 sqlx 0.9.1；ARCH-003 要求 Foundation 只依赖 Kernel（可选）和第三方库；CI Workflow 属于信任根。

## 3. 审批关口

| 关口 | 范围 | 状态 | 正式产物 |
|---|---|---|---|
| G1 | 四层职责及 Crate 划分 | 已批准（2026-12-06） | `docs/features/FEATURE-001-postgres-foundation/02-功能分层与Crate划分.md` |
| G2 | 功能能力清单及范围 | 已批准（2026-12-06） | `docs/features/FEATURE-001-postgres-foundation/03-功能能力清单.md` |
| G3 | 设计规范、测试规范及追踪基线 | 已批准（2026-12-06） | `docs/features/FEATURE-001-postgres-foundation/07-设计审查与G3批准.md` |
| G4 | 编码实施授权 | 已批准（2026-12-06） | `harness/work-items/FEATURE-001-postgres-foundation/g4-approval.json` + `.asc` |

## 4. 当前待确认事项

| ID | 事项 | 推荐方案 | 影响 | 是否阻塞 | 状态 |
|---|---|---|---|---|---|
| D-001 | CI PostgreSQL service | 独立 trust-root PR 添加隔离服务 | TASK-004/TC-031 的 CI EV；本地隔离实例已执行其余集成测试 | 否 | 已完成（PR #11，`c776510`） |
| D-002 | cargo audit/cargo deny 未安装 | 记录未执行，不以其他检查冒充 | 安全验证 | 否 | 已记录未执行 |

## 5. 证据与正式文档

- 项目事实证据：`foundations/foundation-postgres/README.md`、`Cargo.toml`、`src/lib.rs`；`Cargo.toml` workspace sqlx 声明；ARCH-003；TEST-001；SEC-001。
- 正式设计文档包：`docs/features/FEATURE-001-postgres-foundation/`（README、01-需求规格与验收、02-功能分层与Crate划分、03-功能能力清单、04-安全影响评估、05-技术设计、06-测试规范、07-设计审查与G3批准）。
- 正式测试规范：`docs/features/FEATURE-001-postgres-foundation/06-测试规范.md`（TC-001~034）。
- 需求交付追踪矩阵：`docs/features/FEATURE-001-postgres-foundation/10-需求交付追踪.json`（stage=final，baseline_revision=1，20 条关系与 EV-001~EV-034）。
- 唯一任务计划：`task-plan.json`（plan_version=1，status=completed，3 Work Packages / 4 Tasks；TASK-001~004 DONE）。
- G4 审批工件：`g4-approval.json` + `g4-approval.json.asc`（`approved_by=github:flyingfish57588`，有效期至 2026-12-13T12:52:30Z）。
- 追踪基线版本：1。
- 验证证据：EV-001~EV-034 记录于追踪矩阵且均为 `passed`；TC-031 由 CI run 47655641738 的实际集成步骤证明。D-002（cargo audit/deny）仍未执行，不得报告为通过。
- 审查报告：G3 审查记录见 `07-设计审查与G3批准.md`。

## 6. 任务拆解与执行计划

- 当前计划版本：1（status=completed）。
- 追踪基线版本：1。
- G4 批准的 Plan Version / baseline_revision：1 / 1。
- Work Package / Task 数量：3 / 4；TASK-001~004 DONE。
- 任务计划校验结果：`validate_task_plan.py` PASS；`validate_traceability.py --all` PASS（final 阶段）。
- 验证与审查报告：`foundations/foundation-postgres/README.md` 第 13 节。
- 任务计划文件：`task-plan.json`。

机器可读任务状态、依赖和执行波次只维护在 `task-plan.json`。

## 7. 恢复说明

继续工作时先读取 `workflow.json`、本文件、`task-plan.json` 和 `docs/features/FEATURE-001-postgres-foundation/` 下的正式文档；G1–G4 已批准，当前 `IMPLEMENTING`。每次只启动满足 DoR 的 `READY` Task，严格限制在该 Task 的 `allowed_paths`；TASK-002/TASK-004 的集成测试 EV 依赖独立 trust-root CI PostgreSQL service。
