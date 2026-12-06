# foundation-postgres

- 所属层级：Foundations 技术封装
- Cargo manifest：`foundations/foundation-postgres/Cargo.toml`
- 源码入口：`foundations/foundation-postgres/src`
- 追踪矩阵：`docs/features/FEATURE-001-postgres-foundation/10-需求交付追踪.json`

## 1. 技术定位与适用场景

`foundation-postgres` 为上层提供无业务语义的 PostgreSQL/SQLx 技术封装：

- 显式配置校验与连接池生命周期；
- 有界健康检查与脱敏池统计；
- 低层事务提交/回滚；
- 由所有者显式提供的迁移执行器；
- 错误分类、敏感信息脱敏和低基数 tracing；
- 受控 SQLx 重导出与高级访问器。

适用场景：Platform Runtime、BC Adapter 和 Apps 组合根需要在同一套连接、超时、TLS、错误和可观测约定下访问 PostgreSQL。

## 2. 明确非目标

- 不拥有 BC Repository、业务 SQL、业务 Schema、业务迁移文件或 Outbox 决策；
- 不读取环境变量、配置文件或 Secret Provider；配置和凭据必须由调用方显式注入；
- 不提供 ORM、查询构建器、Unit of Work 或业务租户路由；
- 不提供全局单例或隐式启动副作用；
- 不自动执行迁移；
- 不自动重试查询、事务、迁移或非幂等写操作；
- 不承诺跨 SQLx 大版本的内部实现稳定。

## 3. 依赖边界

允许依赖：Kernel（可选）与下列第三方库。

| 依赖 | 用途 |
|---|---|
| `sqlx` | PostgreSQL 驱动、连接池、迁移执行 |
| `thiserror` | 配置错误类型 |
| `tokio` | 异步运行时原语与超时 |
| `tracing` | 低基数 span/事件 |
| `zeroize` | 凭据内存清理 |

禁止依赖任何其他项目 crate（包括其他 Foundation、Platform、BC 和 Apps）。新增依赖前必须说明必要性并运行：

```bash
python3 scripts/architecture/check_workspace_boundaries.py
```

## 4. 配置项、默认值与校验

### 4.1 `PostgresConfig`

通过 `PostgresConfig::builder()` 构建；字段私有，构建时统一校验。

| 字段 | 必需 | 默认值 | 校验 |
|---|---|---|---|
| `host` | 是 | — | 非空，≤255 字节 |
| `port` | 否 | `5432` | 非零 |
| `database` | 是 | — | 非空，≤63 字节 |
| `user` | 是 | — | 非空，≤63 字节 |
| `password` | 否 | 无 | 由 `DatabasePassword` 封装 |
| `tls` | 否 | `TlsMode::VerifyFull { root_cert_pem: None }` | 提供根证书时不得为空 |
| `application_name` | 否 | `a2m-foundation` | 非空，≤63 字节 |
| `pool` | 否 | `PoolConfig::default()` | 见下表 |

`PostgresConfig` 的 `Debug` 只显示 `password: Some("***")`，不实现 `Serialize`、`Clone` 或 `Display`。

### 4.2 `PoolConfig`

| 字段 | 默认值 | 校验 |
|---|---|---|
| `min_connections` | `0` | ≤ `max_connections` |
| `max_connections` | `10` | `1..=1000` |
| `acquire_timeout` | `5s` | `>0`，≤24h |
| `connect_timeout` | `5s` | `>0`，≤24h |
| `idle_timeout` | `10min` | 提供时 `>0`，≤24h |
| `max_lifetime` | `30min` | 提供时 `>0`，≤24h |
| `statement_timeout` | `30s` | 提供时 `>0`，≤24h |
| `close_timeout` | `5s` | `>0`，≤24h |
| `health_check_timeout` | `3s` | `>0`，≤24h |
| `retry` | `max_attempts=1`、`100ms`、`1s` | `max_attempts` 为 `1..=10`；退避递增且有上限 |

`statement_timeout` 通过 PostgreSQL 会话参数设置；超时错误由 SQLSTATE `57014` 映射为 `StatementTimeout`。

### 4.3 凭据

`DatabasePassword` 使用 `Zeroizing<String>`，Drop 时清零：

- 不实现 `Display`、`Serialize` 或 `Clone`；
- `Debug` 固定输出 `DatabasePassword(***)`；
- 仅 `expose_secret()` 显式暴露，用于构建驱动连接选项；
- 密码、DSN、SQL 和参数不得进入日志、错误响应或 tracing 字段。

## 5. 公开 API 与错误

| 类型 | 说明 |
|---|---|
| `PostgresConfig` / `PostgresConfigBuilder` / `ConfigError` | 显式配置与构建时校验 |
| `PoolConfig` / `RetryPolicy` | 池、超时与有界重试策略 |
| `DatabasePassword` | 不透明、零化凭据 |
| `TlsMode` | `VerifyFull` 默认；测试禁用仅在 feature 下存在 |
| `PostgresPool` | 连接、获取、健康检查、统计、关闭、事务、迁移 |
| `PostgresConnection` | 池连接与高级 SQLx 访问器 |
| `PostgresTransaction` | `commit` / `rollback` / 高级连接访问 |
| `HealthStatus` / `PoolStats` | 健康结果与脱敏整数统计 |
| `PostgresError` / `PostgresErrorKind` / `PostgresResult` | 稳定错误分类 |

`PostgresErrorKind` 为 `#[non_exhaustive]`，当前包含：`Config`、`Connect`、`AcquireTimeout`、`StatementTimeout`、`Tls`、`Protocol`、`Query`、`Migration`、`Cancelled`、`Closed`、`Timeout`、`Internal`。

`PostgresError` 的 `Display`/`Debug` 只输出错误类别和操作名；原始驱动错误必须通过 `diagnostic_source()` 显式获取，且不得直接记录到日志或返回给调用方。

## 6. 资源生命周期

```rust
let pool = PostgresPool::connect(config).await?;
let mut connection = pool.acquire().await?;
let status = pool.health_check().await?;
pool.close().await?;
```

- 池由宿主创建、持有并在关停时调用 `close()`；克隆共享同一底层 SQLx 池。
- `close()` 在 `close_timeout` 内有界返回，重复调用安全。
- 关闭后 `acquire()` 返回 `Closed`。
- 事务持有池连接；`commit()`/`rollback()` 显式结束。未提交事务被 Drop 时由 SQLx 回滚，连接随后归还。
- `PostgresConnection` 与 `PostgresTransaction` 不借用池生命周期，便于在宿主中传递。

## 7. 超时、取消、重试与健康检查

- 连接、获取、健康检查和关闭均有独立超时；超时映射为 `Timeout`，获取超时映射为 `AcquireTimeout`。
- 取消：future 被丢弃时由 Tokio/SQLx 取消；事务取消按 Drop 语义回滚。
- 重试：仅 `Connect` 和 `Protocol` 类错误在 `RetryPolicy` 允许时有界重试，指数退避并封顶；查询、事务、迁移和写操作永不自动重试。
- 健康检查执行 `SELECT 1`，返回 `healthy`、实测 `latency` 和 `PoolStats { size, idle, in_use, max }`；失败返回分类错误。

## 8. 迁移执行

迁移文件由所有者维护，Foundation 只提供显式执行入口：

```rust
let migrator = Migrator::new(std::path::Path::new("./migrations")).await?;
pool.run_migrations(&migrator).await?;
```

- 创建池、应用启动或健康检查都不会自动执行迁移；
- 重复执行同一 `Migrator` 由 SQLx 的迁移表保证幂等；
- 迁移失败统一映射为 `Migration`，原始诊断不默认输出。

## 9. SQLx 重导出与兼容策略

重导出子集：

- `Migrator`；
- `PgConnection`、`PgPool`、`PgRow`；
- `Executor`、`FromRow`、`Row`；
- `query`、`query_as`、`query_scalar`；
- `AssertSqlSafe`（显式审计的动态 SQL 入口）。

兼容原则：

- 只承诺上述子集；未列出的 SQLx 项不承诺稳定。
- 编译期 `query!` / `query_as!` 宏不重导出。需要宏的 BC Adapter 可直接依赖 `sqlx`，并使用 `as_sqlx_pool()` / `as_mut_sqlx_connection()`；该兼容成本由使用方承担。
- 高级访问器暴露底层驱动类型，明确不承诺跨 SQLx 大版本稳定；升级 SQLx 主版本必须评估重导出兼容性并更新本 README。
- SQLx 0.9 要求动态 SQL 显式审计；`AssertSqlSafe` 仅用于已人工审计的动态标识符/SQL，字面量 SQL 不应包装。
- 0.x 阶段允许破坏性变更，但必须经过设计审查并在此记录；公开枚举使用 `#[non_exhaustive]`，配置和错误字段保持私有。

## 10. TLS

- 生产默认 `TlsMode::VerifyFull`，校验证书链和主机名；可选注入 PEM 根证书。
- `TlsMode::Debug` 只显示是否配置根证书，不打印 PEM 内容。
- `TlsMode::DisabledForLocalTests` 仅在 `test-tls-disable` feature 下编译存在；生产构建不得启用。
- `integration-tests` feature 隐含 `test-tls-disable`，用于隔离明文测试服务；TLS 失败测试仍显式使用 `VerifyFull` 证明默认拒绝行为。

## 11. 测试与故障模拟

单元/契约测试（无外部依赖）：

```bash
cargo test -p foundation-postgres --lib
cargo test -p foundation-postgres --lib --features test-tls-disable
```

集成/故障测试（需要隔离 PostgreSQL）：

```bash
TEST_DATABASE_URL='postgres://user:password@127.0.0.1:5432/postgres' \
  cargo test -p foundation-postgres --features integration-tests
```

- 每个测试创建并删除随机命名的数据库，不共享表或 schema 状态；
- 禁止连接生产数据库或使用生产凭据；
- 覆盖池生命周期、健康检查、事务提交/回滚/Drop、显式迁移、迁移失败、池耗尽、连接拒绝、重复关闭、TLS `VerifyFull` 拒绝明文服务等场景；
- CI PostgreSQL service 由独立信任根 PR 配置；未提供 `TEST_DATABASE_URL` 时默认 `cargo test --workspace` 不依赖数据库，集成测试未执行不得报告为通过。

## 12. 代码组织与质量约束

- 生产文件默认 ≤500 行，函数默认 ≤100 行；
- `unsafe_code` 禁止；生产代码禁止 `unwrap`/`expect`/`panic`/`todo`/原生浮点算术；
- 模块划分：`config`、`credential`、`tls`、`pool`、`health`、`transaction`、`migrate`、`error`、`retry`、`observability`、`sqlx_reexport`；
- 架构边界、格式、Clippy 和测试为强制门禁。

## 13. 验证与审查记录

- G1–G4 已批准（2026-12-06，`github:flyingfish57588`）；G4 签名工件见 `harness/work-items/FEATURE-001-postgres-foundation/g4-approval.json` 与 `.asc`。
- 实施 PR：#9（TASK-001 源码）、#10（TASK-002/003 集成测试与文档）、#11（D-001 隔离 CI PostgreSQL service，独立 trust-root PR）、#12（TASK-004 验证证据）。
- 本地验证：`cargo fmt --all -- --check`、Clippy P0、`cargo test --workspace`、隔离 PostgreSQL 17.9 上的 15 个集成/故障测试，以及完整 `scripts/quality/check_all.sh` 均通过。
- CI 验证：PR 必需检查通过；`main` push CI 在 `postgres:17.9-alpine` 服务上执行 `integration-tests` feature；TC-031 由 GitHub Actions run 47655641738 的实际步骤证明。
- 追踪证据：`docs/features/FEATURE-001-postgres-foundation/10-需求交付追踪.json` 的 EV-001~EV-034 全部 `passed`；`validate_traceability.py --stage final` 通过。
- 已知限制：`cargo audit` / `cargo deny` 未安装、未执行（D-002），不得视为通过；`sqlx` 池内部可能保留密码副本，已由 G3 安全评估接受为残余风险。

## 14. As-built 差异说明

G3/G4 批准的 `05-技术设计.md` 与 `06-测试规范.md` 保持不可变；本节记录实现事实与批准文档的差异，避免把 as-built 行为误读为设计承诺。

- **Tracing 命名**：DSN-011 列出 `postgres.connect` / `postgres.acquire` 等 span 名；实现统一使用 `postgres.operation` span，并以低基数 `db.operation` 字段区分操作。这样避免 span 名随操作增长而扩散。
- **受控重导出**：除 DSN-005 列出的子集外，额外重导出 `AssertSqlSafe`，用于已人工审计的动态 SQL（SQLx 0.9 要求显式标记）；字面量 SQL 不包装。
- **集成测试隔离**：DSN-013 写的是随机 schema/表名前缀；实现改为每个测试创建并删除独立随机数据库，隔离更强。CI service 使用 `postgres:17.9-alpine`，测试账号在该隔离实例内创建/删除数据库。
- **TLS 根证书错误**：DSN-008 允许根证书解析失败返回 `Config` 或 `Tls`；实现把 PEM 交给驱动，无效 PEM 在连接阶段呈现为 `Tls`。构建期只校验 PEM 非空。
- **错误分类**：`Cancelled` 保留在公开 `PostgresErrorKind` 分类中，但当前 SQLx 映射不会主动产生该 kind；未分类错误归入 `Internal`。取消行为由 Drop/回滚语义处理。
- **测试 feature**：`integration-tests` 隐含 `test-tls-disable`，使集成测试可连接隔离明文 PostgreSQL；TLS 失败测试仍显式使用 `VerifyFull` 证明默认拒绝。
- **测试规范粒度**：G3 的 `06-测试规范.md` 只逐条记录场景与预期，未逐 TC 展开前置条件、数据、步骤和清理；实现细节以测试源码中的 `// Traceability: TC-NNN` 标记和 `tests/common/mod.rs` 为准。后续 Feature 的 G3/G4 已由独立流程门禁要求逐 TC 补全，不得沿用本 Feature 的简略格式。
