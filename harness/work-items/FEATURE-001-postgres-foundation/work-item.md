# 工作项：Foundation PostgreSQL 通用持久化封装

- Task ID：`FEATURE-001-postgres-foundation`
- Feature ID：`FEATURE-001-postgres-foundation`
- 风险等级：L3
- 当前状态：`DESIGN_REVIEW`
- 安全影响：`SI-2`
- 工作流状态文件：`workflow.json`
- 任务计划文件：G3 通过后创建 `task-plan.json`

## 1. 目标、范围和验收

- 目标：为上层提供稳定、显式注入、无业务语义的 PostgreSQL/SQLx 技术封装。
- 范围：配置校验、连接池生命周期、健康检查、低层事务/执行、最小迁移执行器、受控 sqlx 暴露、TLS、超时、错误分类/脱敏、隔离 PostgreSQL 集成测试、公开 API 文档。
- 非目标：BC Repository/业务 SQL/Schema/迁移所有权、Outbox、Unit of Work、Secret Provider、环境/配置读取、全局单例、ORM/查询构建器、非幂等写自动重试、业务租户路由、Apps 宿主集成。
- 验收摘要：见 `design/01-需求与范围.md` 的 AC-001 至 AC-013；最终以 G3 测试规范和 TRACE-001 追踪矩阵为准。

## 2. 当前阶段摘要

- 当前阶段：`DESIGN_REVIEW`
- 当前阶段退出条件：用户批准 G3 设计/测试/安全/追踪基线及 G2 映射修正。
- 当前阶段产物：`04-安全影响评估.md`、`05-技术设计.md`、`06-测试规范.md`、`07-设计审查与G3申请.md`、`10-需求交付追踪.json`。
- G1 批准：2026-12-06，`github:flyingfish57588`。
- G2 批准：2026-12-06，`github:flyingfish57588`。
- G3 追踪基线：`baseline_revision=1`，design 阶段校验通过。
- 已核实事实：`foundation-postgres` 为占位实现；Workspace 已声明 sqlx 0.9.1 及所需 feature；ARCH-003 要求 Foundation 只依赖 Kernel（可选）和第三方库；CI Workflow 属于信任根。

## 3. 审批关口

| 关口 | 范围 | 状态 | 正式产物 |
|---|---|---|---|
| G1 | 四层职责及 Crate 划分 | 已批准（2026-12-06） | `design/02-功能分层与G1提案.md` |
| G2 | 功能能力清单及范围 | 已批准（2026-12-06） | `design/03-功能能力清单.md` |
| G3 | 设计规范、测试规范及追踪基线 | 待批准（审查中） | `design/07-设计审查与G3申请.md` |
| G4 | 编码实施授权 | 未到达 |  |

## 4. 当前待确认事项

| ID | 事项 | 推荐方案 | 影响 | 是否阻塞 | 状态 |
|---|---|---|---|---|---|
| G3-01 | 批准 G3 设计/测试/安全/追踪基线及 G2 映射修正 | 按 `07-设计审查与G3申请.md` 批准 | 决定是否进入任务拆解 | 是 | 待用户确认 |
| D-001 | CI PostgreSQL service | 独立 trust-root PR 添加隔离服务 | 集成测试 EV | G4 | 待排期 |
| D-002 | cargo audit/cargo deny 未安装 | G4 前记录未执行或补充批准工具 | 安全验证 | G4 | 待处理 |

## 5. 证据与正式文档

- 项目事实证据：`foundations/foundation-postgres/README.md`、`Cargo.toml`、`src/lib.rs`；`Cargo.toml` workspace sqlx 声明；ARCH-003；TEST-001；SEC-001。
- G2 能力清单：`design/03-功能能力清单.md`（已批准，2026-12-06）。
- G3 设计/测试/安全：`design/04-安全影响评估.md`、`design/05-技术设计.md`、`design/06-测试规范.md`、`design/07-设计审查与G3申请.md`。
- G3 追踪矩阵：`design/10-需求交付追踪.json`（baseline_revision=1，design 校验通过）。
- 正式设计文档：尚未提升；G3 通过后进入 `docs/features/`。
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

继续工作时先读取 `workflow.json`、本文件和 `design/` 下的文档；G1/G2 已批准，G3 审查中，G3 批准前不得进入任务拆解/编码，不得修改功能源码、测试源码或 Cargo manifest。
