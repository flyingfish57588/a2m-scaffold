# foundation-postgres

- 所属层级：Foundations 技术封装
- Cargo manifest：`foundations/foundation-postgres/Cargo.toml`
- 源码入口：`foundations/foundation-postgres/src`
- 文档状态：初代脚手架说明；不是已实现能力验收报告

## 目标职责

封装 PostgreSQL/SQLx 连接池、连接、低层执行与事务技术能力。

## 当前实现状态

当前 `src/lib.rs` 为初始化示例函数；连接池、配置、事务 API 和健康检查尚未实现。不得拥有 BC Repository、业务 Schema 或业务 Outbox 决策。

## 依赖边界

必须遵守 `docs/architecture/01-脚手架总体架构规范.md` 及所属层级规范。新增依赖前先说明必要性，并运行：

```bash
python3 scripts/architecture/check_workspace_boundaries.py
```

## 测试与交付要求

测试应覆盖本 crate 的实际职责和失败路径。具体测试层级按 `docs/testing/测试策略与验证矩阵.md` 执行；开发流程按 `docs/process/项目开发流程与交付规范.md` 执行。

## 专题设计

当本 crate 进入正式功能开发前，应在 `docs/` 对应专题目录补充职责边界、公开 API、配置、错误、生命周期、安全、测试和验收标准，并更新 `docs/PROJECT-MAP.md`。
