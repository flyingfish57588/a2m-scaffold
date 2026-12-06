# bff-gateway

- 所属层级：Apps 宿主
- Cargo manifest：`apps/bff-gateway/Cargo.toml`
- 源码入口：`apps/bff-gateway/src`
- 文档状态：初代脚手架说明；不是已实现能力验收报告

## 目标职责

面向外部的 BFF/API 协议入口、请求映射和前端场景组合。

## 当前实现状态

当前仅有基础 `src/main.rs` 入口；路由、认证中间件、库级组件 API 和 BC 用例装配尚未实现。

## 依赖边界

必须遵守 `docs/architecture/01-脚手架总体架构规范.md` 及所属层级规范。新增依赖前先说明必要性，并运行：

```bash
python3 scripts/architecture/check_workspace_boundaries.py
```

## 测试与交付要求

测试应覆盖本 crate 的实际职责和失败路径。具体测试层级按 `docs/testing/测试策略与验证矩阵.md` 执行；开发流程按 `docs/process/项目开发流程与交付规范.md` 执行。

## 专题设计

当本 crate 进入正式功能开发前，应在 `docs/` 对应专题目录补充职责边界、公开 API、配置、错误、生命周期、安全、测试和验收标准，并更新 `docs/PROJECT-MAP.md`。
