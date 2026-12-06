# Repository maintenance scripts

本目录存放可重复执行的工程维护工具。脚本应使用 Python 标准库或系统工具，输出可定位结果，并可在本地与 CI 重复运行。

| 脚本 | 职责 |
|---|---|
| `project-map/generate_crate_catalog.py` | 从 Workspace manifests 和源码目录生成 `docs/reference/当前工程清单.md` |
| `architecture/check_workspace_boundaries.py` | 检查 Cargo Workspace 本地依赖是否违反 ARCH-001 的层级白名单 |
| `docs/check_documentation.py` | 检查正式文档 Front Matter、ID 唯一性和相对 Markdown 链接 |
| `code/check_rust_organization.py` | 统计四层生产 Rust 文件行数，输出超过 500 行的 P1 预警 |
| `code/test_check_rust_organization.py` | 验证代码组织检查器的行数、测试文件和生成代码识别行为 |
| `context/resolve_context.py` | 按任务类型、阶段和层级输出最小上下文文件清单 |
| `context/test_resolve_context.py` | 验证 L0/L1/L2 路由选择性和确定性 |
| `workflow/validate_work_item.py` | 检查 Feature 工作流状态、G1–G4 审批及 task-plan 生命周期引用 |
| `workflow/validate_task_plan.py` | 检查 Work Package/Task 归属、Task 字段、DAG、执行波次、并行资源冲突和任务状态 |
| `authorization/prepare_g4_approval.py` | 根据已批准 Task Plan 与追踪基线生成未签名的 G4 审批草稿；不代表批准 |
| `authorization/validate_g4_changes.py` | 使用 base commit 的受信任 GPG 身份、公钥和签名记录，对实际 Git Diff 执行 G4 Task 路径白名单校验 |
| `authorization/test_validate_g4_changes.py` | 验证签名、身份映射、计划摘要、base 状态、过期、路径越界和 fail-closed 场景 |
| `security/check_unsafe_policy.py` | P0 检查标准 Rust crate/二进制/示例/集成测试入口是否启用 `#![deny(unsafe_code)]` |
| `security/test_check_unsafe_policy.py` | 验证 unsafe 默认拒绝策略的入口识别和负向场景 |
| `security/check_secrets.py` | 扫描高置信度 Secret 特征和敏感凭据文件；只输出位置/规则，不输出匹配值 |
| `security/test_check_secrets.py` | 验证 Secret 扫描器的检测、占位符、二进制和排除规则 |
| `traceability/validate_traceability.py` | 按 design/planning/implementation/final 阶段校验需求、能力、设计、Task、测试、源码和 EV 证据映射 |
| `traceability/test_validate_traceability.py` | 验证追踪校验器的完整链路和常见违规场景 |
| `ci/validate_workflows.py` | 静态检查 GitHub Actions 的 SHA pin、只读权限、触发器、超时和 Checkout 凭据策略 |
| `ci/test_validate_workflows.py` | 验证 CI Workflow 策略检查器的正向和负向场景 |
| `quality/check_all.sh` | 运行地图、依赖、文档、工作流状态、CI Workflow 策略、格式、Lint 和测试检查 |

## 使用

```bash
python3 scripts/project-map/generate_crate_catalog.py
python3 scripts/project-map/generate_crate_catalog.py --check
python3 scripts/architecture/check_workspace_boundaries.py
python3 scripts/docs/check_documentation.py
python3 scripts/security/test_check_unsafe_policy.py
python3 scripts/security/check_unsafe_policy.py
python3 scripts/security/test_check_secrets.py
python3 scripts/security/check_secrets.py
python3 scripts/ci/test_validate_workflows.py
python3 scripts/ci/validate_workflows.py
python3 scripts/code/test_check_rust_organization.py
python3 scripts/code/check_rust_organization.py
python3 scripts/workflow/validate_work_item.py --all
python3 scripts/workflow/test_validate_task_plan.py
python3 scripts/workflow/validate_task_plan.py --all
python3 scripts/traceability/test_validate_traceability.py
python3 scripts/traceability/validate_traceability.py docs/features/<feature-id>-<slug>/10-需求交付追踪.json --stage design
python3 scripts/traceability/validate_traceability.py docs/features/<feature-id>-<slug>/10-需求交付追踪.json --stage planning
python3 scripts/traceability/validate_traceability.py docs/features/<feature-id>-<slug>/10-需求交付追踪.json --stage implementation
python3 scripts/traceability/validate_traceability.py docs/features/<feature-id>-<slug>/10-需求交付追踪.json --stage final
bash scripts/quality/check_all.sh
```

`check_workspace_boundaries.py` 只验证 Cargo package 层的 Workspace path dependencies，不解析同一 crate 内 Rust 模块引用，因此不能替代模块级架构测试和代码审查。

`validate_work_item.py` 校验 Feature 状态机、G1–G4 和 task-plan 生命周期引用；`validate_task_plan.py` 校验机器可读任务计划结构、依赖 DAG、执行波次及任务状态。两者不代替用户授权，也不能仅凭 JSON 状态证明用户确实批准。`validate_g4_changes.py` 才是受保护代码变更的签名身份与 Git Diff 范围门禁；可信身份名单为空时 fail closed。AI 不得自行创建、签署或伪造人工 G4 审批。

`security/check_secrets.py` 是高置信度基础扫描，不是完整 Secret 扫描器；发布/CI 应使用项目批准的专业扫描器。

`check_all.sh` 可通过 `SKIP_RUST_CHECKS=1` 仅运行仓库脚本检查；该模式不代表 Rust 格式、Clippy 或 Cargo 测试已通过。

## 上下文分级加载

`scripts/context/resolve_context.py` 根据任务类型、当前阶段和涉及层级，输出应读取的最小文档清单。它只做路由和文件大小统计，不读取文件、不访问模型，也不伪造 Token 用量。Feature 的 G1/G2 阶段只加载 ARCH-001 和相关精简地图；G1 通过后，G3 设计阶段再加载已确定层级的完整 ARCH 规范。

```bash
python3 scripts/context/resolve_context.py --kind overview --stage discovery --stats
python3 scripts/context/resolve_context.py --kind feature --stage discovery --stats
python3 scripts/context/resolve_context.py --kind feature --stage design --area crates --security-review
python3 scripts/context/resolve_context.py --kind security --stage security
python3 scripts/context/resolve_context.py --kind ci --stage ci
python3 scripts/context/resolve_context.py --kind feature --stage architecture --area platforms --area crates --stats
python3 scripts/context/resolve_context.py --kind feature --stage implementation --area crates --task-id TASK-2026-001 --feature-doc-dir docs/features/FEATURE-001-notification
```

## CI 工作流检查

`.github/workflows/repository-quality.yml` 是初代 GitHub Actions 质量门禁。`scripts/ci/validate_workflows.py` 检查所有 Workflow 的不可变 Action SHA、最小权限、触发器、超时与 Checkout 凭据配置；它不验证 GitHub 分支保护是否已经在托管端启用。分支保护必须由仓库管理员在 Rulesets/Branch Protection 中单独设置。

## Rust 代码组织检查

- `scripts/code/check_rust_organization.py`：扫描四层 crate 的生产 Rust 源文件；超过 500 物理行输出 P1 预警，不单独阻断 CI。
- `scripts/code/test_check_rust_organization.py`：检查规模扫描器本身。
- 函数 100 行阈值由根目录 `clippy.toml` 配置的 `clippy::too_many_lines` 提供；统一质量入口单独输出 P1 提示，和 P0 Clippy 门禁分离。
