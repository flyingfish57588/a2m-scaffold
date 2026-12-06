# bc-notification

- 所属层级：Crates 业务限界上下文
- Cargo manifest：`crates/bc-notification/Cargo.toml`
- 源码入口：`crates/bc-notification/src`
- 文档状态：初代架构基线说明，不是已实现能力验收报告

## 目标职责

拥有通知业务语义和业务数据，例如用户通知中心、订阅与偏好、免打扰业务规则、业务模板与内容、已读/未读/归档及通知业务生命周期。具体业务范围、模型和用例须在后续 DDD 专项设计中确认。

业务重新发送决策属于 BC；临时网络故障后的技术重试、投递调度、幂等和技术渠道路由属于目标 `platform-notification`。邮件、短信和 Push 供应商 SDK/协议适配属于按实际需要建立的 Foundations。

BC 与通知投递运行时通过稳定的中立公开契约及异步桥接协作，不共享数据库、不让平台依赖本 BC，也不允许本 BC 依赖平台 Runtime 私有实现。业务通知记录与投递意图的一致性要求在专项设计中通过事务 Outbox 落实。

## 当前实现状态

当前 `src/lib.rs` 仍为初始化示例函数和 smoke test；通知业务尚未实现。
