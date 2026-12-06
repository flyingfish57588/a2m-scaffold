# platform-events

- 所属层级：Platforms 平台运行时
- Cargo manifest：`platforms/platform-events/Cargo.toml`
- 源码入口：`platforms/platform-events/src`
- 文档状态：初代脚手架说明；不是已实现能力验收报告

## 目标职责

提供跨 BC 通用事件运行机制，例如 Outbox 扫描、租约、投递、重试、死信及通用消费支撑。

## 当前实现状态

当前 manifest 依赖 `platform-kernel`、`platform-contract` 和 `foundation-postgres`，依赖方向符合 Platform Runtime 使用 Foundation 的规则；但 `src/lib.rs` 仍是初始化示例，不能视为事件运行时已实现。

## 依赖边界

必须遵守 `docs/architecture/01-脚手架总体架构规范.md` 及所属层级规范。新增依赖前先说明必要性，并运行：

```bash
python3 scripts/architecture/check_workspace_boundaries.py
```

## 测试与交付要求

测试应覆盖本 crate 的实际职责和失败路径。具体测试层级按 `docs/testing/测试策略与验证矩阵.md` 执行；开发流程按 `docs/process/项目开发流程与交付规范.md` 执行。

## 专题设计

当本 crate 进入正式功能开发前，应在 `docs/` 对应专题目录补充职责边界、公开 API、配置、错误、生命周期、安全、测试和验收标准，并更新 `docs/PROJECT-MAP.md`。
