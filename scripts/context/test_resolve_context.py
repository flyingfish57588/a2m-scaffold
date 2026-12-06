#!/usr/bin/env python3
"""Smoke tests for the tiered context router."""
from __future__ import annotations
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "context" / "resolve_context.py"


def run(*args: str) -> set[str]:
    result = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=ROOT, text=True, capture_output=True)
    if result.returncode != 0:
        raise AssertionError(f"router failed: {result.stderr}\n{result.stdout}")
    files = set()
    for line in result.stdout.splitlines():
        if line.startswith("- "):
            files.add(line[2:].strip())
    return files


def main() -> int:
    l0 = run("--kind", "overview", "--stage", "discovery")
    assert l0 == {"AGENTS.md", "docs/PROJECT-MAP.md"}, l0

    discovery = run("--kind", "feature", "--stage", "discovery")
    assert "docs/process/项目开发流程与交付规范.md" in discovery
    assert "docs/process/stages/01-需求探索与范围定义.md" in discovery
    assert "docs/architecture/02-Platforms层设计规范.md" not in discovery
    assert "docs/README.md" not in discovery

    architecture = run("--kind", "feature", "--stage", "architecture", "--area", "platforms")
    assert "docs/architecture/01-脚手架总体架构规范.md" in architecture
    assert "docs/architecture/02-Platforms层设计规范.md" not in architecture
    assert "docs/architecture/03-Foundations层设计规范.md" not in architecture
    assert "docs/maps/平台能力地图.md" in architecture

    design = run("--kind", "feature", "--stage", "design", "--area", "platforms", "--area", "crates")
    assert "docs/process/需求与交付全链路追踪规范.md" in design
    assert "harness/templates/需求交付追踪矩阵模板.json" in design
    assert "docs/architecture/02-Platforms层设计规范.md" in design
    assert "docs/architecture/04-Crates领域业务上下文规范.md" in design
    assert "docs/engineering/Rust Crate代码组织与编码规范.md" in design

    testing = run("--kind", "feature", "--stage", "testing", "--area", "crates")
    assert "docs/testing/测试策略与验证矩阵.md" in testing
    assert "docs/engineering/Rust Crate代码组织与编码规范.md" in testing

    planning = run("--kind", "feature", "--stage", "planning", "--area", "crates")
    assert "docs/process/需求与交付全链路追踪规范.md" in planning
    assert "harness/templates/需求交付追踪矩阵模板.json" in planning
    assert "docs/process/项目任务拆解与执行编排规范.md" in planning
    assert "docs/process/stages/07-任务拆解与执行编排.md" in planning
    assert "harness/templates/task-plan模板.json" in planning
    assert "harness/templates/Task说明模板.md" in planning
    assert "docs/testing/测试策略与验证矩阵.md" in planning
    assert "docs/engineering/Rust Crate代码组织与编码规范.md" in planning
    assert "docs/architecture/04-Crates领域业务上下文规范.md" not in planning
    assert "docs/maps/业务上下文与事件地图.md" in planning

    security_review = run("--kind", "feature", "--stage", "design", "--area", "crates", "--security-review")
    assert "docs/security/SEC-001-安全开发与AI工具权限规范.md" in security_review
    assert "harness/templates/安全影响评估模板.md" in security_review

    security_task = run("--kind", "security", "--stage", "security")
    assert "docs/security/SEC-001-安全开发与AI工具权限规范.md" in security_task
    assert "harness/templates/安全操作单次授权模板.md" in security_task

    ci_task = run("--kind", "ci", "--stage", "ci")
    assert "docs/engineering/CI-001-自动化质量门禁与持续集成规范.md" in ci_task
    assert "docs/security/SEC-001-安全开发与AI工具权限规范.md" in ci_task
    assert "docs/testing/测试策略与验证矩阵.md" in ci_task

    approval = run("--kind", "feature", "--stage", "approval", "--area", "crates")
    assert "harness/templates/编码前审批包模板.md" in approval
    assert "docs/engineering/Rust Crate代码组织与编码规范.md" in approval

    feature_docs = run("--kind", "feature", "--stage", "implementation", "--area", "crates", "--feature-doc-dir", "docs/features")
    assert "docs/engineering/Rust Crate代码组织与编码规范.md" in feature_docs
    assert "docs/features/README.md" in feature_docs
    assert "docs/architecture/04-Crates领域业务上下文规范.md" not in feature_docs

    maintenance = run("--kind", "maintenance", "--stage", "maintenance")
    assert "docs/engineering/Rust Crate代码组织与编码规范.md" in maintenance

    docs_task = run("--kind", "documentation", "--stage", "documentation")
    assert "docs/architecture/06-Docs文档体系管理规范.md" in docs_task
    assert "docs/README.md" in docs_task

    bad_resume = subprocess.run([sys.executable, str(SCRIPT), "--kind", "feature", "--stage", "implementation", "--task-id", "TASK-DOES-NOT-EXIST"], cwd=ROOT, text=True, capture_output=True)
    assert bad_resume.returncode != 0 and "workflow.json" in bad_resume.stderr

    import tempfile
    work_items = ROOT / "harness" / "work-items"
    work_items.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ROUTE-TEST-", dir=work_items) as tmp:
        item = Path(tmp)
        (item / "workflow.json").write_text("{}", encoding="utf-8")
        (item / "task-plan.json").write_text("{}", encoding="utf-8")
        task_id = item.name
        resumed = run("--kind", "feature", "--stage", "planning", "--task-id", task_id)
        assert (item.relative_to(ROOT).as_posix() + "/task-plan.json") in resumed

    # Approved feature packages must load the traceability JSON alongside Markdown sources.
    with tempfile.TemporaryDirectory(prefix="FEATURE-ROUTE-", dir=ROOT / "docs" / "features") as tmp:
        feature_dir = Path(tmp)
        (feature_dir / "01-requirements.md").write_text("# Requirements\n", encoding="utf-8")
        (feature_dir / "10-需求交付追踪.json").write_text("{}", encoding="utf-8")
        routed = run("--kind", "feature", "--stage", "implementation", "--feature-doc-dir", feature_dir.relative_to(ROOT).as_posix())
        assert (feature_dir.relative_to(ROOT).as_posix() + "/01-requirements.md") in routed
        assert (feature_dir.relative_to(ROOT).as_posix() + "/10-需求交付追踪.json") in routed

    print("[PASS] Context router L0/L1/L2 routes are selective and deterministic.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
