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

- 当前阶段：`IMPLEMENTING`
- 当前阶段退出条件：所有 Task DONE、验证证据完整、最终追踪校验通过。
- 当前阶段产物：G4 已签名并合并；`task-plan.json` 为 approved（plan_version=1）；TASK-001 源码与单元/契约测试已完成，处于 `REVIEW`，等待实施 PR 的必需检查与合并。
- G1/G2/G3/G4 批准：2026-12-06，`github:flyingfish57588`。
- 追踪基线：`baseline_revision=1`；planning 校验通过。
- 已核实事实：`foundation-postgres` 为占位实现；Workspace 已声明 sqlx 0.9.1 及所需 feature；ARCH-003 要求 Foundation 只依赖 Kernel（可选）和第三方库；CI Workflow 属于信任根。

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
| D-001 | CI PostgreSQL service | 独立 trust-root PR 添加隔离服务 | TASK-002/004 集成测试 EV | 执行前 | 待排期 |
| D-002 | cargo audit/cargo deny 未安装 | G4 前记录未执行或补充批准工具 | 安全验证 | G4 | 待处理 |

## 5. 证据与正式文档

- 项目事实证据：`foundations/foundation-postgres/README.md`、`Cargo.toml`、`src/lib.rs`；`Cargo.toml` workspace sqlx 声明；ARCH-003；TEST-001；SEC-001。
- 正式设计文档包：`docs/features/FEATURE-001-postgres-foundation/`（README、01-需求规格与验收、02-功能分层与Crate划分、03-功能能力清单、04-安全影响评估、05-技术设计、06-测试规范、07-设计审查与G3批准）。
- 正式测试规范：`docs/features/FEATURE-001-postgres-foundation/06-测试规范.md`（TC-001~034）。
- 需求交付追踪矩阵：`docs/features/FEATURE-001-postgres-foundation/10-需求交付追踪.json`（stage=planning，baseline_revision=1）。
- 唯一任务计划：`task-plan.json`（plan_version=1，status=approved，3 Work Packages / 4 Tasks）。
- G4 审批工件：`g4-approval.json` + `g4-approval.json.asc`（`approved_by=github:flyingfish57588`，有效期至 2026-12-13T12:52:30Z）。
- 追踪基线版本：1。
- 验证报告：尚未创建（G4 后）。
- 审查报告：G3 审查记录见 `07-设计审查与G3批准.md`。

## 6. 任务拆解与执行计划

- 当前计划版本：1（status=approved）。
- 追踪基线版本：1。
- G4 批准的 Plan Version / baseline_revision：1 / 1。
- Work Package / Task 数量：3 / 4。
- 任务计划校验结果：`validate_task_plan.py` PASS；`validate_traceability.py --all` PASS（implementation 阶段）。
- 任务计划文件：`task-plan.json`。

机器可读任务状态、依赖和执行波次只维护在 `task-plan.json`。

## 7. 恢复说明

继续工作时先读取 `workflow.json`、本文件、`task-plan.json` 和 `docs/features/FEATURE-001-postgres-foundation/` 下的正式文档；G1–G4 已批准，当前 `IMPLEMENTING`。每次只启动满足 DoR 的 `READY` Task，严格限制在该 Task 的 `allowed_paths`；TASK-002/TASK-004 的集成测试 EV 依赖独立 trust-root CI PostgreSQL service。
