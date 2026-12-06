# A2M Scaffold

基于 Rust Workspace 的通用项目脚手架。工程采用四层结构，并按功能内部职责而不是功能名称划分归属：

- `apps/`：BFF 网关、后台执行宿主、统一服务入口、配置装配和生命周期；
- `platforms/`：平台原语、中立契约、跨业务通用机制和平台运行时；
- `foundations/`：独立、无业务语义的驱动、协议、SDK 和技术资源封装；
- `crates/`：DDD 业务限界上下文、领域模型、用例、端口和适配器。

一个完整功能可以横跨多个层级。新增能力必须先按 ARCH-001 完成功能职责分解，明确业务所有权、平台机制、技术适配、宿主装配和依赖方向，再决定是否创建 Crate。

## 从哪里开始

- AI Agent：先阅读根目录 [`AGENTS.md`](AGENTS.md) 和精简 [`PROJECT-MAP.md`](docs/PROJECT-MAP.md)，再按任务阶段运行上下文路由器；不要求每次加载全部规范。
- 人类开发者：阅读 [`docs/README.md`](docs/README.md)。
- 项目全景：阅读 [`docs/PROJECT-MAP.md`](docs/PROJECT-MAP.md)。
- 开发流程：新功能按需加载 [`DEV-001`](docs/process/项目开发流程与交付规范.md) 和当前阶段指南；必须经过 G1 Crate 划分、G2 功能清单、G3 设计与测试审批、G4 编码授权；G4 前不修改功能源码。
- 功能文档：G3 批准后的正式设计进入 [`docs/features/`](docs/features/README.md)，讨论过程和临时材料不得堆积进正式文档。

## AI 上下文分级加载

新功能从 Discovery 开始：

```bash
python3 scripts/context/resolve_context.py --kind feature --stage discovery
```

进入架构分层、设计、测试或编码阶段后，按已确认层级添加 `--area`，恢复任务时添加 `--task-id`；实现阶段可添加 `--feature-doc-dir`。具体规则见 [CTX-001](docs/process/AI上下文分级加载规范.md)。

## 工具要求

- Rust 工具链由 [`rust-toolchain.toml`](rust-toolchain.toml) 指定。
- Python 3.11+ 用于运行标准库实现的项目地图、依赖边界和文档检查脚本。
- 不需要通过 Python 第三方包执行上述检查。

## 本地检查

```bash
python3 scripts/project-map/generate_crate_catalog.py
bash scripts/quality/check_all.sh
```

`check_all.sh` 会运行文档、地图和 Cargo 依赖边界检查，随后执行 Rust 格式、Clippy 与测试。若本机没有对应 Rust 工具链，Rust 检查会明确失败，不会被标记为通过。

## 实现状态说明

本压缩包保留上传工程的 Rust 源码与 Cargo 配置。多个 App、Foundation、Platform 和 BC 当前仍为初始化占位；`platform-kernel` 包含已有的基础原语实现。请以源码、测试和 [`docs/PROJECT-MAP.md`](docs/PROJECT-MAP.md) 中的状态说明为准，不要将目标架构误认为所有功能已经实现。
