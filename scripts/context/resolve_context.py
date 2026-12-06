#!/usr/bin/env python3
"""Resolve the minimum repository documents for a task type and workflow stage."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ["AGENTS.md", "docs/PROJECT-MAP.md"]
AREA_ARCH = {
    "platforms": ("docs/architecture/02-Platforms层设计规范.md", "docs/maps/平台能力地图.md"),
    "foundations": ("docs/architecture/03-Foundations层设计规范.md", "docs/maps/基础设施封装地图.md"),
    "crates": ("docs/architecture/04-Crates领域业务上下文规范.md", "docs/maps/业务上下文与事件地图.md"),
    "apps": ("docs/architecture/05-Apps宿主应用规范.md", "docs/maps/宿主应用地图.md"),
}
STAGE_GUIDE = {
    "discovery": "docs/process/stages/01-需求探索与范围定义.md",
    "requirements": "docs/process/stages/01-需求探索与范围定义.md",
    "architecture": "docs/process/stages/02-架构分层与能力清单.md",
    "capabilities": "docs/process/stages/02-架构分层与能力清单.md",
    "design": "docs/process/stages/03-设计测试与设计审查.md",
    "testing": "docs/process/stages/03-设计测试与设计审查.md",
    "review": "docs/process/stages/03-设计测试与设计审查.md",
    "planning": "docs/process/stages/07-任务拆解与执行编排.md",
    "approval": "docs/process/stages/04-编码验证与交付.md",
    "implementation": "docs/process/stages/04-编码验证与交付.md",
    "verification": "docs/process/stages/04-编码验证与交付.md",
    "maintenance": "docs/process/stages/06-维护任务流程.md",
    "documentation": "docs/process/stages/05-文档收敛与清理.md",
    "operations": "docs/process/stages/06-维护任务流程.md",
    "security": "docs/security/SEC-001-安全开发与AI工具权限规范.md",
    "ci": "docs/engineering/CI-001-自动化质量门禁与持续集成规范.md",
}


def add(items: list[str], path: str | None) -> None:
    if path and path not in items:
        items.append(path)


def resolve(args: argparse.Namespace) -> list[str]:
    items = list(BASE)
    if args.kind == "overview":
        pass
    elif args.kind == "feature":
        add(items, "docs/process/项目开发流程与交付规范.md")
        add(items, STAGE_GUIDE[args.stage])
        if args.stage in {"discovery", "requirements"}:
            add(items, "harness/templates/功能需求与验收模板.md")
        if args.stage == "architecture":
            add(items, "harness/templates/功能分层分析模板.md")
        if args.stage == "capabilities":
            add(items, "harness/templates/功能能力清单模板.md")
        if args.stage in {"planning", "approval", "implementation", "verification"}:
            add(items, "docs/process/项目任务拆解与执行编排规范.md")
        if args.stage == "planning":
            add(items, "harness/templates/task-plan模板.json")
            add(items, "harness/templates/Task说明模板.md")
        if args.stage in {"approval", "implementation", "verification"}:
            add(items, "harness/templates/编码前审批包模板.md")
            add(items, "harness/templates/G4编码授权模板.json")
            add(items, ".github/g4-approvers/README.md")
            add(items, "scripts/authorization/prepare_g4_approval.py")
            add(items, "scripts/authorization/validate_g4_changes.py")
            add(items, "harness/templates/G4编码授权模板.json")
            add(items, ".github/g4-approvers/README.md")
            add(items, "scripts/authorization/prepare_g4_approval.py")
            add(items, "scripts/authorization/validate_g4_changes.py")
        if args.stage in {"architecture", "capabilities", "design", "testing", "review", "planning", "implementation", "verification"}:
            add(items, "docs/architecture/01-脚手架总体架构规范.md")
        if args.stage in {"design", "testing", "review", "planning", "approval", "implementation", "verification"}:
            add(items, "docs/engineering/Rust Crate代码组织与编码规范.md")
        if args.stage in {"testing", "review", "planning", "implementation", "verification"}:
            add(items, "docs/testing/测试策略与验证矩阵.md")
        if args.stage in {"capabilities", "design", "testing", "review", "planning", "approval", "implementation", "verification"}:
            add(items, "docs/process/需求与交付全链路追踪规范.md")
        if args.stage in {"design", "testing", "review", "planning"}:
            add(items, "harness/templates/需求交付追踪矩阵模板.json")
        if args.stage in {"design", "testing", "review", "approval", "implementation", "verification"}:
            add(items, "docs/process/AI上下文分级加载规范.md")
    elif args.kind == "maintenance":
        add(items, "docs/process/项目开发流程与交付规范.md")
        add(items, "docs/engineering/Rust Crate代码组织与编码规范.md")
        add(items, STAGE_GUIDE["maintenance"])
    elif args.kind == "documentation":
        add(items, "docs/architecture/06-Docs文档体系管理规范.md")
        add(items, "docs/README.md")
        add(items, "docs/process/AI上下文分级加载规范.md")
        add(items, STAGE_GUIDE["documentation"])
    elif args.kind == "testing":
        add(items, "docs/testing/测试策略与验证矩阵.md")
        add(items, "docs/engineering/Rust Crate代码组织与编码规范.md")
        add(items, "docs/process/项目开发流程与交付规范.md")
    elif args.kind == "architecture":
        add(items, "docs/architecture/01-脚手架总体架构规范.md")
        add(items, "docs/engineering/Rust Crate代码组织与编码规范.md")
        add(items, "docs/architecture/06-Docs文档体系管理规范.md")
        add(items, "docs/process/项目开发流程与交付规范.md")
    elif args.kind == "operations":
        add(items, "docs/process/项目开发流程与交付规范.md")
    elif args.kind == "ci":
        add(items, "docs/engineering/CI-001-自动化质量门禁与持续集成规范.md")
        add(items, "docs/security/SEC-001-安全开发与AI工具权限规范.md")
        add(items, "docs/testing/测试策略与验证矩阵.md")
        add(items, "scripts/README.md")
    elif args.kind == "security":
        add(items, "docs/security/SEC-001-安全开发与AI工具权限规范.md")
        add(items, "harness/templates/安全影响评估模板.md")
        add(items, "harness/templates/安全操作单次授权模板.md")
        add(items, "docs/testing/测试策略与验证矩阵.md")

    # During G1/G2, ARCH-001 is the common classification authority; load only compact layer maps.
    # During G4/implementation, approved feature docs are primary; full layer ARCH docs are not reloaded by default.
    selected_areas = list(args.area)
    if args.kind == "architecture" and not selected_areas:
        selected_areas = list(AREA_ARCH)
    for area in selected_areas:
        arch_path, map_path = AREA_ARCH[area]
        if args.kind == "feature" and args.stage in {"architecture", "capabilities", "planning", "approval", "implementation", "verification"}:
            add(items, map_path)
        else:
            add(items, arch_path)
            add(items, map_path)
    if args.kind == "feature" and args.stage in {"architecture", "capabilities", "design", "testing", "review", "implementation", "verification"}:
        if len(args.area) > 1 or args.stage in {"architecture", "capabilities"}:
            add(items, "docs/maps/横切能力归属地图.md")
    if args.kind == "architecture":
        add(items, "docs/maps/依赖测试与影响地图.md")
    if args.kind == "testing":
        add(items, "docs/maps/依赖测试与影响地图.md")

    if args.security_review:
        add(items, "docs/security/SEC-001-安全开发与AI工具权限规范.md")
        add(items, "harness/templates/安全影响评估模板.md")
        if args.stage in {"approval", "implementation", "verification"}:
            add(items, "harness/templates/安全操作单次授权模板.md")
        if args.stage in {"design", "testing", "review", "approval", "implementation", "verification"}:
            add(items, "docs/testing/测试策略与验证矩阵.md")
    if args.feature_doc_dir:
        feature_dir = Path(args.feature_doc_dir)
        resolved_feature_dir = (feature_dir if feature_dir.is_absolute() else ROOT / feature_dir).resolve()
        try:
            resolved_feature_dir.relative_to(ROOT)
        except ValueError:
            raise SystemExit("[ERROR] feature document directory must be inside the repository")
        if not resolved_feature_dir.is_dir():
            raise SystemExit(f"[ERROR] feature document directory does not exist: {args.feature_doc_dir}")
        feature_candidates = [p for p in resolved_feature_dir.rglob("*.md") if p.is_file()]
        feature_candidates.extend(p for p in resolved_feature_dir.rglob("10-需求交付追踪.json") if p.is_file())
        for candidate in sorted(feature_candidates):
            add(items, candidate.resolve().relative_to(ROOT).as_posix())
    if args.task_id:
        if "/" in args.task_id or "\\" in args.task_id or args.task_id in {".", ".."}:
            raise SystemExit("[ERROR] task-id must be a single directory name")
        item_dir = ROOT / "harness" / "work-items" / args.task_id
        if not (item_dir / "workflow.json").is_file():
            raise SystemExit(f"[ERROR] task-id has no workflow.json: {args.task_id}")
        for name in ("workflow.json", "task-plan.json", "work-item.md", "context.md", "validation.md", "review.md"):
            candidate = item_dir / name
            if candidate.is_file():
                add(items, candidate.relative_to(ROOT).as_posix())
        design_dir = item_dir / "design"
        if design_dir.is_dir():
            for candidate in sorted(p for p in design_dir.rglob("*.md") if p.is_file()):
                add(items, candidate.relative_to(ROOT).as_posix())
    for extra in args.extra:
        candidate = Path(extra)
        resolved = candidate if candidate.is_absolute() else ROOT / candidate
        if not resolved.exists():
            raise SystemExit(f"[ERROR] requested extra path does not exist: {extra}")
        add(items, resolved.resolve().relative_to(ROOT).as_posix())
    missing = [p for p in items if not (ROOT / p).is_file()]
    if missing:
        raise SystemExit("[ERROR] routed files missing:\n" + "\n".join(missing))
    return items


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", required=True, choices=["overview", "feature", "maintenance", "documentation", "testing", "architecture", "operations", "security", "ci"])
    parser.add_argument("--stage", required=True, choices=sorted(STAGE_GUIDE))
    parser.add_argument("--area", action="append", choices=sorted(AREA_ARCH), default=[])
    parser.add_argument("--task-id", help="resume an existing harness/work-items/<task-id>")
    parser.add_argument("--feature-doc-dir", help="load an approved docs/features/<feature-id> package")
    parser.add_argument("--security-review", action="store_true", help="load SEC-001, security assessment template and applicable security test rules")
    parser.add_argument("--extra", action="append", default=[], help="additional exact file path; repeatable")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--stats", action="store_true", help="also report bytes and characters; token counts are not inferred")
    args = parser.parse_args()
    items = resolve(args)
    if args.format == "json":
        result = {"kind": args.kind, "stage": args.stage, "areas": args.area, "files": items}
        if args.stats:
            result["stats"] = {p: {"bytes": (ROOT/p).stat().st_size, "characters": len((ROOT/p).read_text(encoding="utf-8"))} for p in items}
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Context route: kind={args.kind}, stage={args.stage}, areas={','.join(args.area) or 'none'}")
        print("Read these files in order:")
        for path in items:
            print(f"- {path}")
        if args.stats:
            total_bytes = total_chars = 0
            print("\nFile sizes (not token counts):")
            for path in items:
                content = (ROOT/path).read_text(encoding="utf-8")
                size = (ROOT/path).stat().st_size
                chars = len(content)
                total_bytes += size; total_chars += chars
                print(f"- {path}: {size} bytes, {chars} chars")
            print(f"TOTAL: {total_bytes} bytes, {total_chars} chars")
            print("NOTE: exact token usage requires the tokenizer or Usage data of the actual model; this script does not claim token counts.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
