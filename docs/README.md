---
id: DOCS-INDEX-001
title: 项目规范文档总索引
version: V1.0.0
status: active
owner: project-architecture
created: 2026-12-06
updated: 2026-12-06
---

# 项目规范文档总索引

本文件是规范目录索引，不是 AI 每次任务启动的必读文件。AI 启动入口为根目录 `AGENTS.md`，精简项目地图为 `PROJECT-MAP.md`；按任务阶段运行 `scripts/context/resolve_context.py` 选择性加载。

## 1. 顶层架构规范

| 编号 | 文档 | 用途 |
|---|---|---|
| ARCH-001 | [脚手架总体架构规范](architecture/01-脚手架总体架构规范.md) | 四层职责、功能分解、依赖和运行模型 |
| ARCH-002 | [Platforms 层规范](architecture/02-Platforms层设计规范.md) | 平台原语、契约和 Runtime |
| ARCH-003 | [Foundations 层规范](architecture/03-Foundations层设计规范.md) | 通用技术封装和依赖边界 |
| ARCH-004 | [Crates 领域规范](architecture/04-Crates领域业务上下文规范.md) | DDD、六边形架构、BC 所有权 |
| ARCH-005 | [Apps 宿主规范](architecture/05-Apps宿主应用规范.md) | BFF、Worker、Server |
| ARCH-006 | [Docs 文档治理规范](architecture/06-Docs文档体系管理规范.md) | 文档权威性、元数据、收敛和清理 |

## 2. 工程编码与测试规范

- [CODE-001 Rust Crate 代码组织与编码规范](engineering/Rust%20Crate代码组织与编码规范.md)：统一生产文件/函数规模、模块可见性、Hybrid 单元测试与分级自动化治理。
- [CI-001 自动化质量门禁与持续集成规范](engineering/CI-001-自动化质量门禁与持续集成规范.md)：定义 GitHub Actions 触发、只读权限、P0/P1/P2 门禁、Rust 验证、签名 G4 文件范围校验和分支保护要求。
- [测试策略与验证矩阵](testing/测试策略与验证矩阵.md)：测试分层、测试文件布局和覆盖要求。

## 3. 安全规范

- [SEC-001 安全开发与 AI 工具权限规范](security/SEC-001-安全开发与AI工具权限规范.md)：安全影响分级、AI 工具权限、Secret/数据保护、供应链和安全验证；同时约束 G4 签名审批身份。
- G4 受信任审批人名单及公钥管理：`.github/g4-approvers/README.md`.

## 4. 开发与上下文规范

- [DEV-001 项目开发流程与交付规范](process/项目开发流程与交付规范.md)：Feature 生命周期、G1–G4 和交付门禁。
- [DEV-002 项目任务拆解与执行编排规范](process/项目任务拆解与执行编排规范.md)：Work Package/Task 层级、DAG、执行波次、并行约束、DoR/DoD 和失败恢复。
- [TRACE-001 需求与交付全链路追踪规范](process/需求与交付全链路追踪规范.md)：REQ/AC/CAP/DSN/TASK/TC/代码/EV 的唯一关联、阶段校验和覆盖完整性。
- [AI 上下文分级加载规范 CTX-001](process/AI上下文分级加载规范.md)：L0–L3 加载模型和阶段路由。
- [阶段指南](process/stages/)：需求探索、架构分层、设计测试、任务拆解、编码交付、文档清理、维护任务；只在对应阶段加载。
- [功能设计文档规范](features/README.md)：G3 通过后的正式功能文档包。

## 5. 项目地图

- [精简项目地图](PROJECT-MAP.md)：每个任务启动时读取。
- [Platforms 地图](maps/平台能力地图.md)
- [Foundations 地图](maps/基础设施封装地图.md)
- [Crates 与事件地图](maps/业务上下文与事件地图.md)
- [Apps 地图](maps/宿主应用地图.md)
- [依赖、测试与影响地图](maps/依赖测试与影响地图.md)
- [横切能力归属地图](maps/横切能力归属地图.md)
- [当前 Workspace 自动清单](reference/当前工程清单.md)

## 6. 模板与工具

模板位于 `harness/templates/`。安全评估与 OP-3 单次操作授权分别使用 `安全影响评估模板.md`、`安全操作单次授权模板.md`。机器可读任务计划使用 `task-plan模板.json`，需求交付追踪使用 `需求交付追踪矩阵模板.json`，测试规范使用 `测试规范模板.md`；唯一执行状态保存在当前工作项 `task-plan.json`，唯一跨工件关联保存在 Feature `10-需求交付追踪.json`。上下文路由器：

```bash
python3 scripts/context/resolve_context.py --kind overview --stage discovery --stats
python3 scripts/context/resolve_context.py --kind feature --stage discovery
python3 scripts/context/resolve_context.py --kind feature --stage design --area crates --security-review
python3 scripts/context/resolve_context.py --kind security --stage security
python3 scripts/context/resolve_context.py --kind ci --stage ci
```

追踪校验：

```bash
python3 scripts/traceability/validate_traceability.py docs/features/<feature-id>-<slug>/10-需求交付追踪.json --stage planning
```

完整质量检查：

```bash
bash scripts/quality/check_all.sh
```

## 7. 文档维护规则

`docs/` 是唯一长期有效知识源。正式结论原位合并；不记录逐轮聊天、重复总结或已否决方案；临时材料留在当前工作项并在结束时清理。具体要求见 ARCH-006 和 DEV-001。

## 8. 仓库运维参考

- [仓库保护与 PR 流程](reference/仓库保护与PR流程.md)：当前 GitHub Branch Protection、Environment 和单人维护阶段的 PR 流程。
