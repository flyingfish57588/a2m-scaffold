# platform-observability

- 所属层级：Platforms 平台通用可观测性能力
- Cargo manifest：`platforms/platform-observability/Cargo.toml`
- 源码入口：`platforms/platform-observability/src`
- 文档状态：初代架构基线说明，不是已实现能力验收报告

## 目标职责

提供跨 BC、跨宿主的稳定可观测性公共能力：结构化 Logs、Metrics、Tracing、上下文传播、采样、敏感信息过滤、导出及运行生命周期管理。业务指标的语义、定义和计算口径由对应 BC 所有。

BC 仅可在 ARCH-001 规定的 Application/Adapter 模块使用稳定公共 API，不得依赖具体 Exporter、供应商 SDK 或平台内部管道。Domain 不应因遥测产生技术副作用。Apps 负责初始化、配置、装配和关闭时的必要 flush。

## 当前实现状态

当前 `src/lib.rs` 仅包含职责说明，没有可供业务调用的实际遥测 API。不得将 crate 存在视为可观测性能力已实现。

## 依赖边界

遵守 ARCH-001/ARCH-002。平台实现可以按需依赖 Foundation 技术能力，但不得依赖任何 BC 或 Apps。BC 对本 crate 的依赖仅限未来正式定义的稳定公共门面；包级依赖检查不替代模块级架构测试。

## 测试与交付要求

后续专项设计和实现应覆盖上下文关联、指标标签基数、采样、敏感字段过滤、Exporter 故障、flush 与关闭生命周期。
