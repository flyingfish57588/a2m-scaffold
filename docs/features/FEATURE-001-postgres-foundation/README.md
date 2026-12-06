---
id: FEATURE-001-INDEX
title: Foundation PostgreSQL 通用持久化封装 - 功能文档索引
version: V1.0.0
status: active
owner: project-engineering
created: 2026-12-06
updated: 2026-12-06
---

# Foundation PostgreSQL 通用持久化封装 - 功能文档索引

- Feature ID：`FEATURE-001-postgres-foundation`
- 归属层级：Foundation / `foundations/foundation-postgres`
- 风险等级：L3
- 安全影响：SI-2
- G1/G2/G3：已批准（2026-12-06）
- 追踪基线：`baseline_revision=1`
- 实施状态：设计已批准，G4 未批准，尚未修改源码/Cargo

## 1. 文档索引

| 文档 | 内容 |
|---|---|
| [01-需求规格与验收.md](01-需求规格与验收.md) | REQ-001~REQ-014、AC-001~AC-013 |
| [02-功能分层与Crate划分.md](02-功能分层与Crate划分.md) | 四层职责、Crate 边界、G1 批准记录 |
| [03-功能能力清单.md](03-功能能力清单.md) | CAP-001~CAP-027、MUST/SHOULD/OUT、G2 批准记录 |
| [04-安全影响评估.md](04-安全影响评估.md) | SI-2 资产、信任边界、威胁、缓解和残余风险 |
| [05-技术设计.md](05-技术设计.md) | DSN-001~DSN-014 公开 API、配置、池、事务、错误、TLS、迁移、Tracing |
| [06-测试规范.md](06-测试规范.md) | TC-001~TC-034、测试分层、隔离 PostgreSQL |
| [07-设计审查与G3批准.md](07-设计审查与G3批准.md) | 设计审查、决策、风险/回滚、G3 批准记录 |
| [10-需求交付追踪.json](10-需求交付追踪.json) | REQ/AC/CAP/DSN/TC 追踪矩阵 |

## 2. 范围摘要

- 复用现有 `foundations/foundation-postgres`，不新增 crate。
- 仅提供 Foundation 技术封装；不拥有业务 SQL、Schema、迁移文件或 Outbox 语义。
- 依赖 `sqlx`、`thiserror`、`tokio`、`tracing`、`zeroize`；不依赖任何项目 crate。
- 不包含：Apps 宿主集成、Secret Provider、ORM/查询构建器、自动迁移、非幂等写自动重试、业务租户路由、metrics listener。

## 3. 后续

- 按 DEV-002 创建唯一 `task-plan.json`，提交 G4 签名审批。
- CI PostgreSQL service 由独立 trust-root PR 提供，不与 Feature G4 源码 PR 混合。
- G4 通过前不得修改 `foundations/foundation-postgres` 源码、测试或 Cargo 配置。
