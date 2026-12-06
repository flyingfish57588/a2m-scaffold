---
id: CTX-001
title: AI 项目上下文分级加载规范
version: V1.0.0
status: active
owner: project-engineering
created: 2026-12-06
updated: 2026-12-06
---

# AI 项目上下文分级加载规范

## 1. 目标

减少每次新任务的固定上下文成本，同时确保 AI 在做出架构判断、修改代码或验收前读取足够的权威规则和真实工程证据。采用“最小启动、任务路由、阶段追加、源码按需”的加载方式；不允许为节省 Token 而跳过与当前决策直接相关的强制规范。

## 2. 四级加载模型

| 级别 | 名称 | 加载时机 | 文件范围 |
|---|---|---|---|
| L0 | 最小启动上下文 | 每个新任务开始 | 根 `AGENTS.md`、精简 `docs/PROJECT-MAP.md`；恢复任务时另加当前 `workflow.json` 和 `work-item.md` |
| L1 | 任务流程与领域路由 | 判断任务类型后 | Feature 加载 DEV-001 及当前阶段 playbook；文档任务加载 ARCH-006；测试任务加载测试策略；维护任务加载维护指南 |
| L2 | 相关架构与专题上下文 | 即将作出分层、依赖、契约或设计决定时 | ARCH-001 和实际涉及的层级 ARCH；相关 `docs/maps/` 页面；已批准功能文档；目标 crate README/Cargo |
| L3 | 实施与验证上下文 | G4 后或维护任务获准实施时 | 具体源码、测试、迁移、配置、调用方、Cargo 依赖、CI 和验证命令；只读取相关路径 |

## 3. 新功能的分阶段加载

L0 单独检查命令：

```bash
python3 scripts/context/resolve_context.py --kind overview --stage discovery --stats
```

新功能第一次进入 Discovery：

```bash
python3 scripts/context/resolve_context.py --kind feature --stage discovery --stats
```

| 工作阶段 | 必须加载 | 不应默认加载 |
|---|---|---|
| DISCOVERY | L0、DEV-001、需求探索 playbook；当前工作项（恢复时）；执行 SI 初筛 | 所有 ARCH、所有层级地图、全部 crate 源码、完整测试规范、完整 SEC-001（除非触发安全专项） |
| REQUIREMENTS | Discovery 已加载上下文；按需补充直接相关的 BC/现有功能资料 | 尚未涉及的层级规范和供应商文档 |
| ARCHITECTURE_PROPOSAL | ARCH-001、按候选层级加载精简详细地图和实际 Cargo 事实；G1 只判断职责归属和 Crate 边界 | 候选范围尚未确认前，不默认加载完整 ARCH-002 至 ARCH-005 和所有 crate README |
| CAPABILITY_CATALOG | 已批准的 G1 产物、能力清单模板、TRACE-001 的 ID/覆盖规则、相关层级地图/规范 | 与已批准范围无关的源码和规范 |
| DESIGN_PACKAGE | ARCH-001、实际涉及层级的完整 ARCH、CODE-001、TRACE-001 与追踪矩阵模板、相关 crate 专题、已批准 G1/G2 产物；SI-2/SI-3 加载 SEC-001 和安全评估模板 | 不涉及的层级规范、无关 crate 的代码和文档 |
| TEST_SPECIFICATION | 测试策略、CODE-001、TRACE-001、设计包和唯一需求交付追踪矩阵、适用架构规则；SI-2/SI-3 加载 SEC-001 | 与本功能无关的测试工具和 crate 内容 |
| DESIGN_REVIEW / G3 | 设计文档包、测试规范、所有适用架构规则和文档索引 | 全 Workspace 源码；仅检查受影响依赖和接口 |
| TASK_PLANNING / TASK_REVIEW | DEV-002、任务拆解 playbook、task-plan 模板、TRACE-001 与唯一追踪矩阵、G3 正式设计/测试文档、受影响层级的精简地图、CODE-001 和 TEST-001 | 无关 Crate 源码、所有层级完整规范、历史讨论 |
| IMPLEMENTATION_READY / WAIT_G4 | G3 批准的功能文档包、DEV-002 任务计划、编码前审批模板、剩余未决事项 | 源码树全量读取、无关架构专题 |
| IMPLEMENTATION / VERIFYING | G3/G4 批准文档、TRACE-001 与唯一追踪矩阵、DEV-002 Task Plan、CODE-001、相关 crate README/Cargo/source/tests、依赖调用方、CI 和验证脚本 | 重新加载无关架构专题或历史讨论 |

## 4. 任务类型路由

运行 `scripts/context/resolve_context.py` 获取推荐文件清单。`--kind overview` 只列出 L0；Feature、Maintenance、Documentation、Testing、Architecture、Operations、Security、CI 按任务类型路由；CI 专项使用 `--kind ci --stage ci` 加载 CI-001、SEC-001、测试策略和脚本维护说明。G1/G2 阶段只加载 ARCH-001 和相关层级地图；G1 批准后，G3 设计阶段再加载已确认层级的完整 ARCH。G3/G4 通过后，编码阶段以批准的功能设计/测试文档为主要依据，不重复加载全部层级规范；遇到设计偏差或架构变更再定向补充读取。跨层任务通过多个 `--area` 显式声明；无法确定层级时先加载 ARCH-001 和精简地图，再缩小范围。

安全影响初筛按 DEV-001/SEC-001 执行；SI-2/SI-3 或需要安全专项审查时使用 `--security-review`，自动追加 SEC-001、安全评估模板和适用测试规则。独立安全任务可使用 `--kind security --stage security`。路由器输出文件清单和大小统计，不会自动读取文件，也不保证模型平台实际 Token 数。AI 必须检查输出，确认任务所需的权威文档均已覆盖。

## 5. 源码读取原则

- 先用 Cargo 清单/源码地图定位，再读取目标 crate 的 manifest、README、模块入口、相关实现和测试。
- 采用按符号、调用链、测试或文件范围读取；避免全 Workspace 全量扫描。
- 涉及公共 API、契约或依赖变更时，必须搜索所有消费者；不因首轮上下文小而省略影响面检查。
- 运行时配置、迁移、安全边界和持久化一致性变更必须读取对应完整专题规则及实际配置。
- 会话恢复优先读取 `workflow.json`、当前工作项摘要、最新正式文档和未完成验证，不重放聊天历史。

## 6. Token 成本测量与报告

本次分级加载改造的文件量基线（2026-12-06，按仓库实际文件统计）：旧强制启动集合为 59,549 bytes / 30,365 字符；新 L0 最小启动集合为 10,866 bytes / 6,242 字符；新 Feature Discovery 集合为 23,267 bytes / 13,141 字符。与旧强制启动集合相比，新 Feature Discovery 的字符量减少约 56.7%。这些是文件体积/字符量比较，不是 Token Usage，也不包含模型系统提示、工具元数据和上下文缓存开销。

路由器默认报告字节数、字符数和文件列表。只有使用与实际模型/编码一致的 Tokenizer 或模型 API Usage 数据时，才可报告精确 Token；基于字符比例的估算必须标记为估算，不得称为实际消耗。需要比较启动成本时，分别记录 L0、L1、L2、L3 的文件清单与计量来源，避免把源码实施成本混入启动成本。

优化目标是降低无关上下文，而不是牺牲正确性。L2/L3 的按需加载是决策和实施的必要条件，不得为了减少 Token 跳过。
