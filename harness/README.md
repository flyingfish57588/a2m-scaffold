# Harness：AI/人工开发工作区

`harness/` 保存当前工作项的执行状态、必要上下文和验证证据。它不是正式设计文档库，也不是聊天记录归档库。

## 1. 文档权威边界

- `docs/`：正式架构、领域、技术、功能、测试和运维知识的唯一长期来源。
- `harness/work-items/<task-id>/`：当前工作项唯一状态、未决事项、短上下文和实际验证证据。
- `harness/templates/`：创建任务与正式功能设计包时使用的模板。
- 源码、Cargo、测试和 CI：描述实际工程状态，不能被地图或 Harness 记录覆盖。

## 2. 分级上下文加载

每个新任务先读取根 `AGENTS.md` 和精简 `docs/PROJECT-MAP.md`。随后按类型与阶段运行上下文路由器：

```bash
python3 scripts/context/resolve_context.py --kind feature --stage discovery
python3 scripts/context/resolve_context.py --kind feature --stage architecture --area platforms --area crates
python3 scripts/context/resolve_context.py --kind feature --stage design --area platforms --area crates --security-review
python3 scripts/context/resolve_context.py --kind feature --stage planning --area platforms --area crates --task-id <task-id>
python3 scripts/context/resolve_context.py --kind feature --stage implementation --area crates --task-id <task-id>
```

安全敏感任务使用 `--security-review` 追加 SEC-001、安全影响评估模板和安全测试规则；OP-3 必须使用 `安全操作单次授权模板.md` 单独授权。详细规则见 [SEC-001](../docs/security/SEC-001-安全开发与AI工具权限规范.md) 与 [AI 上下文分级加载规范](../docs/process/AI上下文分级加载规范.md)。不得每次读取所有 ARCH、所有地图、所有 Crate README 和全部源码。进入相关审批或修改阶段时，必须加载对应权威规则和实际代码证据。

## 3. 工作项目录

```text
harness/work-items/<task-id>/
├── workflow.json
├── task-plan.json  # G3 后唯一机器可读 Task DAG/状态；G4 批准
├── tasks/          # 仅按需存放复杂 Task 补充说明
├── work-item.md
├── context.md
├── design/       # G1/G2 后形成、供 G3 审批的唯一设计草案
├── validation.md
└── review.md
```

只创建当前任务需要的文件。`workflow.json` 是 Feature 阶段与 G1–G4 审批的唯一机器可读状态；`task-plan.json` 是 Work Package/Task、依赖 DAG、执行波次和 Task 状态的唯一机器可读来源。审批字段只记录最新有效状态和范围，不记录逐轮对话。G4 签名授权模板为 `harness/templates/G4编码授权模板.json`，草稿生成工具为 `scripts/authorization/prepare_g4_approval.py`，签名与 Diff 校验为 `scripts/authorization/validate_g4_changes.py`。

G4 不只填写 JSON 状态：使用 `scripts/authorization/prepare_g4_approval.py` 生成未签名草稿；受信任人工审批者核对范围后填写规范身份和有效期、设为 `approved` 并使用 GPG 签名。`g4-approval.json` 与 `.asc` 必须先进入受保护 base 分支，后续源码 PR 才可通过 Git Diff 授权门禁。可信身份名单格式见 `.github/g4-approvers/README.md`；初始名单为空，配置前源码变更会 fail closed。

## 4. 生命周期与清理

1. 新功能执行 DEV-001 的 G1–G4 状态机。
2. G4 前不修改功能源码、测试源码、Cargo manifests、迁移、运行/部署配置或 CI。
3. 当前阶段、未决事项和恢复上下文原位更新，不为每轮讨论新建文件。
4. `context.md` 只记已核实事实、仍有效假设及继续工作所需信息，不复制正式文档。
5. G1/G2 后唯一设计草案留在当前工作项 `design/`；G3 通过后提升至 `docs/features/`。
6. G3 后按 DEV-002 创建 `task-plan.json`；G4 批准后，该文件是 Task 状态、依赖和执行波次的唯一机器可读来源。
7. 任务结束时将长期知识合并进 docs，清理重复草稿、被否决方案、讨论摘记和无效上下文；保留必要验证/审查证据。已验收 Feature 必须保留 TRACE-001 所引用的唯一 `task-plan.json` 及最小 `workflow.json` 审批元数据，不能删除导致需求交付追踪失效。
8. 不保存聊天转录，不建立 ADR 或讨论归档库。

## 5. 状态校验

```bash
python3 scripts/workflow/validate_work_item.py harness/work-items/<task-id>/workflow.json
python3 scripts/workflow/validate_work_item.py --all
python3 scripts/workflow/validate_task_plan.py --all
```

任务计划模板：`harness/templates/task-plan模板.json`；追踪矩阵模板：`harness/templates/需求交付追踪矩阵模板.json`。工作项 `workflow.json` 在 Discovery 记录 `security_impact_level` 与安全评估状态；Task Plan 每项 Task 记录 `security_impact`、`required_permission`，OP-3 执行前必须填入单次授权引用。任务拆解、DAG、执行波次、并行资源、DoR/DoD、失败恢复和变更规则以 [DEV-002](../docs/process/项目任务拆解与执行编排规范.md) 为准；全链路关联以 [TRACE-001](../docs/process/需求与交付全链路追踪规范.md) 为准。
