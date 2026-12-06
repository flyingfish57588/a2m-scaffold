# 工作项：Foundation PostgreSQL 通用持久化封装

- Task ID：`FEATURE-001-postgres-foundation`
- Feature ID：`FEATURE-001-postgres-foundation`
- 风险等级：L3
- 当前状态：`DESIGN_PACKAGE`
- 安全影响：`SI-2`
- 工作流状态文件：`workflow.json`
- 任务计划文件：G3 通过后创建 `task-plan.json`

## 1. 目标、范围和验收

- 目标：为上层提供稳定、显式注入、无业务语义的 PostgreSQL/SQLx 技术封装。
- 范围：配置校验、连接池生命周期、健康检查、低层事务/执行、最小迁移执行器、受控 sqlx 暴露、TLS、超时、错误分类/脱敏、隔离 PostgreSQL 集成测试、公开 API 文档。
- 非目标：BC Repository/业务 SQL/Schema/迁移所有权、Outbox、Unit of Work、Secret Provider、环境/配置读取、全局单例、ORM/查询构建器、非幂等写自动重试、业务租户路由、Apps 宿主集成。
- 验收摘要：见 `design/01-需求与范围.md` 的 AC-001 至 AC-013；最终以 G3 测试规范和 TRACE-001 追踪矩阵为准。

## 2. 当前阶段摘要

- 当前阶段：`DESIGN_PACKAGE`
- 当前阶段退出条件：完成正式设计、独立测试规范、SI-2 安全评估和 G3 追踪基线，并通过设计审查。
- 当前阶段产物：G3 设计包草案（待创建）。
- G1 批准：2026-12-06，`github:flyingfish57588`。
- G2 批准：2026-12-06，`github:flyingfish57588`。
- 已核实事实：`foundation-postgres` 为占位实现；Workspace 已声明 sqlx 0.9.1 及所需 feature；ARCH-003 要求 Foundation 只依赖 Kernel（可选）和第三方库；CI Workflow 属于信任根。

## 3. 审批关口

| 关口 | 范围 | 状态 | 正式产物 |
|---|---|---|---|
| G1 | 四层职责及 Crate 划分 | 已批准（2026-12-06） | `design/02-功能分层与G1提案.md` |
| G2 | 功能能力清单及范围 | 已批准（2026-12-06） | `design/03-功能能力清单.md` |
| G3 | 设计规范、测试规范及追踪基线 | 未到达 |  |
| G4 | 编码实施授权 | 未到达 |  |

## 4. 当前待确认事项

| ID | 事项 | 推荐方案 | 影响 | 是否阻塞 | 状态 |
|---|---|---|---|---|---|
| Q-001 | 凭据类型封装 | 本地不透明类型 + `zeroize` | 公开 API/安全 | G3 | 待设计 |
| Q-002 | 测试环境 TLS 关闭 | 仅测试专用、显式命名 | 测试/安全 | G3 | 待设计 |
| Q-003 | CI PostgreSQL service | 独立 trust-root PR 添加隔离服务 | 测试/CI | G3/G4 | 待排期 |
| Q-004 | 迁移 API 形态 | 接受所有者提供的 `Migrator`/目录配置 | 公开 API | G3 | 待设计 |
| Q-005 | tracing/指标接入 | 首版显式 `tracing`，不引入 metrics 监听器 | 可观测性 | G3 | 待设计 |
| Q-006 | 池默认值 | 保守默认值并在文档说明 | 运行行为 | G3 | 待设计 |

## 5. 证据与正式文档

- 项目事实证据：`foundations/foundation-postgres/README.md`、`Cargo.toml`、`src/lib.rs`；`Cargo.toml` workspace sqlx 声明；ARCH-003；TEST-001；SEC-001。
- G2 能力清单：`design/03-功能能力清单.md`（已批准，2026-12-06）。
- 正式设计文档：尚未创建；G3 通过后进入 `docs/features/`。
- 测试规范：尚未创建。
- 需求交付追踪矩阵：尚未创建。
- 追踪基线版本：未建立。
- 验证报告：尚未创建。
- 审查报告：尚未创建。

## 6. 任务拆解与执行计划

- 当前计划版本：未开始。
- 追踪基线版本：未建立。
- G4 批准的 Plan Version / baseline_revision：未批准。
- Work Package / Task 数量：未拆解。
- 任务计划校验结果：未执行。
- 任务计划文件：G3 后创建 `task-plan.json`。

机器可读任务状态、依赖和执行波次只维护在 `task-plan.json`。

## 7. 恢复说明

继续工作时先读取 `workflow.json`、本文件和 `design/` 下的文档；G1 已批准，G2 批准前不得进入 G3，不得修改功能源码、测试源码或 Cargo manifest。
