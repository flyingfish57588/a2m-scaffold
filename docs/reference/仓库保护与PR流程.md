---
id: REF-001
title: 仓库保护与 PR 流程
version: V1.0.0
status: active
owner: project-engineering
created: 2026-12-06
updated: 2026-12-06
---

# 仓库保护与 PR 流程

本文记录当前 GitHub 仓库的实际保护配置和单人维护阶段的操作方式。规范目标见 [CI-001](../engineering/CI-001-自动化质量门禁与持续集成规范.md)；实际配置以 GitHub 仓库设置为准。

## 1. 当前配置

- 仓库可见性：公开。GitHub 免费计划下，私有仓库不支持 Branch Protection、Rulesets 和 Environment required reviewers。
- `main` Branch Protection：
  - 所有变更必须通过 Pull Request；
  - 必需检查：`Repository policy, architecture and security checks`、`Rust formatting, Clippy and workspace tests`；
  - 分支必须与 `main` 保持最新（strict）；
  - 禁止强推和删除分支；
  - 管理员同样受保护规则约束；
  - 必需审批数为 0，未启用 Code Owner Review（单人维护阶段限制）。
- `trust-root-maintenance` Environment：
  - Required reviewer：仓库所有者；
  - 允许自审；
  - 管理员绕过仍可用。
- `ci-readonly` Environment 由普通 PR 使用，无保护规则。

## 2. 单人维护阶段的限制

当前只有一个可写 GitHub 账号，GitHub 不允许用户批准自己的 PR，因此无法同时启用强制人工审批和 Code Owner Review。当前配置优先保证：

- PR 与两个 CI 必需检查不可绕过；
- 信任根变更进入受保护 Environment 并需要人工确认。

尚未强制：独立人工审批、Code Owner Review、禁止自审、禁止管理员绕过。增加第二个可写账号或安全责任人后，应把 Branch Protection 调整为 1 个必需审批并启用 Code Owner Review，同时将 `trust-root-maintenance` 配置为双人审批并禁止自审。

## 3. 日常流程

1. 从 `main` 创建分支并提交变更；
2. 推送分支并创建 PR；
3. 等待两个必需检查通过；
4. 涉及信任根路径时，在 Actions 页面批准 `trust-root-maintenance` Environment；
5. 合并 PR（单人阶段无需人工审批）；
6. 删除分支并同步本地 `main`。

受保护代码变更还必须满足 G4 签名授权，详见 [AGENTS.md](../../AGENTS.md) 和 [DEV-001](../process/项目开发流程与交付规范.md)。
