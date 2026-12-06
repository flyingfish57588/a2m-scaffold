#!/usr/bin/env python3
"""Regression tests for pre-G4 design and test package completeness."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "docs"))
from check_design_package import validate  # noqa: E402

DESIGN = """# 技术设计

## 1. 配置与默认值

配置项和默认值。

## 2. 公开 API 契约

```rust
pub struct Demo;
pub async fn run() -> Result<(), DemoError>;
```

## 3. 错误分类与脱敏

错误分类和脱敏规则。

## 4. 资源生命周期

资源生命周期与关闭。

## 5. 超时与重试

超时和有界重试。

## 6. 安全、TLS 与凭据

安全、TLS 和凭据注入。

## 7. 可观测性

tracing span 和低基数标签。

## 8. 迁移与数据一致性

迁移执行和数据一致性。

## 9. 兼容策略

公开 API 兼容策略。

## 10. 失败与边界

失败与边界语义。

## 11. 风险与未决

风险和未决事项。
"""

TEST_SPEC = """# 测试规范

## 1. 测试目标与范围

验证目标。

## 2. 测试用例清单

| Test ID | Requirement ID | Acceptance ID | Capability ID | 场景/预期 |
|---|---|---|---|---|
| TC-001 | REQ-001 | AC-001 | CAP-001 | 正常路径 |
| TC-002 | REQ-001 | AC-001 | CAP-001 | 失败路径 |

## 3. 测试用例详细设计

| Test ID | 前置条件 | 测试数据与隔离 | 执行步骤 | 期望结果 | 清理 | 执行命令 |
|---|---|---|---|---|---|---|
| TC-001 | 服务已启动 | 随机数据库 | 调用 API | 成功 | 删除数据库 | cargo test |
| TC-002 | 服务已启动 | 随机数据库 | 触发失败 | 分类错误 | 删除数据库 | cargo test |

## 4. 测试分层与边界

| 测试层级 | 依赖/隔离 | 数据与清理 | 执行命令 |
|---|---|---|---|
| Unit | 无 | 无 | cargo test |

## 5. 失败与边界场景

| Test ID | 失败/边界条件 | 预期结果 | 恢复/清理要求 |
|---|---|---|---|
| TC-002 | 连接失败 | 分类错误 | 重连 |

## 6. 实现追踪要求

每个测试必须标记 // Traceability: TC-NNN。

## 7. 通过标准

全部测试通过。
"""


def write_manifest(root: Path, directory: str, stages: str = "design") -> Path:
    manifest_path = root / directory / "10-需求交付追踪.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "feature_id": "FEATURE-DEMO",
                "stage": stages,
                "sources": {
                    "design": [f"{directory}/05-技术设计.md"],
                    "tests": f"{directory}/06-测试规范.md",
                },
                "links": [
                    {"trace_id": "TRACE-001", "test_ids": ["TC-001", "TC-002"]}
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (root / directory / "05-技术设计.md").write_text(DESIGN, encoding="utf-8")
    (root / directory / "06-测试规范.md").write_text(TEST_SPEC, encoding="utf-8")
    return manifest_path


class DesignPackageCompletenessTests(unittest.TestCase):
    def test_valid_package_passes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_manifest(root, "docs/features/feature-demo")
            self.assertEqual(validate(root), [])

    def test_missing_api_code_block_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_manifest(root, "docs/features/feature-demo")
            design_path = root / "docs/features/feature-demo/05-技术设计.md"
            design_path.write_text(
                DESIGN.split("```rust")[0] + DESIGN.split("```", 2)[2],
                encoding="utf-8",
            )
            self.assertTrue(any("public API" in error for error in validate(root)))

    def test_missing_design_topic_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_manifest(root, "docs/features/feature-demo")
            design_path = root / "docs/features/feature-demo/05-技术设计.md"
            design_path.write_text(
                DESIGN.replace("## 11. 风险与未决", "## 11. 其他").replace(
                    "风险和未决事项。", "其他事项。"
                ),
                encoding="utf-8",
            )
            self.assertTrue(any("risks/open items" in error for error in validate(root)))

    def test_missing_detailed_test_table_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_manifest(root, "docs/features/feature-demo")
            test_path = root / "docs/features/feature-demo/06-测试规范.md"
            test_path.write_text(
                TEST_SPEC.split("## 3. 测试用例详细设计")[0]
                + TEST_SPEC.split("## 4. 测试分层与边界")[1],
                encoding="utf-8",
            )
            self.assertTrue(any("detailed test-case table" in error for error in validate(root)))

    def test_uncovered_test_id_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_manifest(root, "docs/features/feature-demo")
            manifest_path = root / "docs/features/feature-demo/10-需求交付追踪.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["links"][0]["test_ids"].append("TC-003")
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            self.assertTrue(any("TC-003" in error for error in validate(root)))

    def test_empty_detail_cell_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_manifest(root, "docs/features/feature-demo")
            test_path = root / "docs/features/feature-demo/06-测试规范.md"
            test_path.write_text(
                TEST_SPEC.replace(
                    "| TC-001 | 服务已启动 | 随机数据库 | 调用 API | 成功 | 删除数据库 | cargo test |",
                    "| TC-001 | 服务已启动 | 随机数据库 |  | 成功 | 删除数据库 | cargo test |",
                ),
                encoding="utf-8",
            )
            self.assertTrue(any("empty '执行步骤'" in error for error in validate(root)))

    def test_post_g4_stage_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_manifest(root, "docs/features/feature-demo", stages="implementation")
            (root / "docs/features/feature-demo/05-技术设计.md").unlink()
            (root / "docs/features/feature-demo/06-测试规范.md").unlink()
            self.assertEqual(validate(root), [])

    def test_work_item_design_manifest_is_checked(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_manifest(root, "harness/work-items/feature-demo/design")
            self.assertEqual(validate(root), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
