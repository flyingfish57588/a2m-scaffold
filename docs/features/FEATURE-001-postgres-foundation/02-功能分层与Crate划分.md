---
id: FEATURE-001-G1
title: 功能分层与 Crate 划分 - Foundation PostgreSQL 通用持久化封装
version: V1.0.0
status: active
owner: project-engineering
created: 2026-12-06
updated: 2026-12-06
---

# 功能分层与 Crate 划分：Foundation PostgreSQL 通用持久化封装

- Feature ID：`FEATURE-001-postgres-foundation`
- 阶段：G1 已批准（2026-12-06）
- 状态：已批准
- 风险等级：`L3`
- 安全影响：`SI-2`

## 1. 四层职责分解

| 层级 | 是否适用 | 职责 | 数据/契约所有权 | 本 Feature 范围 |
|---|---|---|---|---|
| Business / Crates | 不适用 | 无业务规则、用例或业务数据；BC Repository 和业务 SQL 由未来 BC Adapter 拥有 | — | 不涉及 |
| Platform / Platforms | 不适用 | 不依赖 `platform-contract`、Platform Runtime 或其他平台能力；`platform-kernel` 也非必需 | — | 不涉及 |
| Foundation / Foundations | 适用 | PostgreSQL/SQLx 技术封装：配置、连接池、健康检查、低层事务/执行、迁移执行机制、TLS、超时、错误归一化 | 仅技术 API 和连接池运行状态；不拥有业务数据或迁移文件 | 全部实现范围 |
| Host / Apps | 未来适用 | 宿主组合根解析配置和 Secret，构造并持有 Pool，注入 BC Adapter | — | 本次不做 |

## 2. 候选 Crate

| 项目 | 内容 |
|---|---|
| 候选 Crate | `foundations/foundation-postgres`（复用现有占位 crate） |
| 唯一职责 | PostgreSQL/SQLx 的连接池、连接、低层执行/事务、健康检查、迁移执行机制和技术错误归一化 |
| 非职责 | BC Repository/业务 SQL/业务 Schema/迁移所有权/Outbox；Secret Provider；环境/配置读取；全局单例；ORM/查询构建器；业务租户路由 |
| 数据所有者 | 不拥有业务数据；仅持有连接池和连接技术状态 |
| 契约所有者 | `foundation-postgres` 自身拥有公开技术 API |
| 真实消费者 | 未来 BC Outbound Adapter 和 Apps 组合根；当前由 crate 的集成测试验证 |
| 允许依赖 | 第三方 `sqlx`、`thiserror`、`tokio`、`tracing`、`zeroize`；可选 `platform-kernel` 本 Feature 不需要 |
| 禁止依赖 | 其他 Foundation、`platform-contract`、Platform Runtime、BC、Apps |
| 是否新建 Crate | 否。现有 `foundation-postgres` 已具备独立技术职责和稳定边界，无需新增 crate |
| 复用理由 | 避免重复封装 sqlx；符合 ARCH-003 的 `foundation-<capability>` 命名和 Foundation 分层 |

## 3. 已确认的范围决策

| 决策 | 用户选择 | 影响 |
|---|---|---|
| 迁移执行工具 | 包含最小执行器 | `sqlx::migrate` 作为执行机制；迁移文件由 BC/平台所有者提供，必须显式调用 |
| sqlx 暴露方式 | 受控重导出 + 高级访问器 | 默认 API 隐藏驱动细节；BC Adapter 可使用受控 sqlx 类型/宏和 `as_sqlx_pool()` |
| 集成测试环境 | 独立 trust-root PR 添加 CI PostgreSQL service | CI Workflow 变更不与 Feature 源码 PR 混合；Feature 测试通过隔离服务执行 |
| 凭据注入 | 调用方注入不透明凭据 | 本地 `zeroize` + 脱敏 Debug 类型；不依赖 `foundation-secrets`，不读取环境 |

## 4. 依赖与依赖方向

```text
foundation-postgres
  ├── sqlx (PostgreSQL/SQLx 驱动与迁移机制)
  ├── thiserror (技术错误)
  ├── tokio (异步运行时/超时能力，按需)
  ├── tracing (可观测性，按需)
  └── zeroize (凭据内存清理)

未来：BC Outbound Adapter / Apps 组合根
  └── 依赖 foundation-postgres
```

- 不新增任何项目内路径依赖。
- `platform-kernel` 不列入本 Feature 依赖；若 G3 发现需要 `UtcTimestamp`/ID 等类型再加，并重新评估。
- `scripts/architecture/check_workspace_boundaries.py` 必须保持通过。

## 5. 风险与待确认

| 风险/事项 | 影响 | 处理 |
|---|---|---|
| 当前没有真实 BC Adapter 消费者 | 可能设计过度或 API 不实用 | 以集成测试覆盖真实驱动行为；公开 API 保持最小；未来 Adapter 再评估扩展 |
| CI PostgreSQL service 属于信任根变更 | 需要独立环境审批和隔离 PR | G3 设计测试策略；独立 trust-root PR 添加服务；Feature G4 不包含 Workflow 路径 |
| sqlx 重导出会形成兼容性承诺 | 升级 sqlx 可能影响消费者 | 只重导出稳定子集；高级访问器明确兼容性风险 |
| 凭据/DSN 泄露 | SI-2 安全风险 | 不透明凭据、脱敏 Debug、无 DSN 日志、错误分类、Secret 扫描 |
| TLS 测试需要关闭校验 | 容易误用到生产 | 仅测试专用显式配置；生产默认 verify-full |
| 迁移执行误用 | 可能执行非所有者迁移或自动运行 | 仅显式调用；迁移文件由所有者提供；文档和测试约束 |
| 事务/池超时语义复杂 | 取消、重试和资源释放行为不确定 | G3 明确超时/取消/关闭语义；故障测试覆盖 |

## 6. G1 批准记录

已批准的 G1 范围：

1. 四层职责：Business/Platform 不适用；Foundation 由 `foundation-postgres` 承担；Host 集成不在本 Feature。
2. 复用现有 `foundation-postgres`，不创建新 crate。
3. 不依赖任何项目 crate（包括 `platform-kernel`，除非 G3 重新批准）。
4. 范围为连接池、配置、健康检查、低层事务/执行、最小迁移执行器、错误/脱敏、TLS、超时、受控 sqlx 暴露、集成测试和文档；不包含业务语义、Secret Provider、ORM、自动迁移和非幂等写重试。

G1 状态：`approved`（2026-12-06，`github:flyingfish57588`）。批准范围：仅 Foundation 层；复用 `foundation-postgres`；不新增 crate；不依赖项目 crate；Host 集成不在本 Feature。G2 能力清单见 `03-功能能力清单.md`。
