#!/usr/bin/env python3
"""Validate a machine-readable Feature task plan, its task ownership, DAG and execution waves."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
PLAN_STATUSES = {"draft", "review", "approved", "in_progress", "completed", "blocked"}
TASK_STATES = {"PLANNED", "READY", "IN_PROGRESS", "BLOCKED", "REVIEW", "DONE", "CANCELLED"}
RISKS = {"L1", "L2", "L3", "L4"}
SIZES = {"S", "M", "L"}
SECURITY_IMPACTS = {"SI-0", "SI-1", "SI-2", "SI-3"}
OPERATION_PERMISSIONS = {"OP-0", "OP-1", "OP-2", "OP-3"}
APPROVED_PLAN_STATUSES = {"approved", "in_progress", "completed", "blocked"}
COMPLETE_PLAN_STATUSES = {"review", "approved", "in_progress", "completed", "blocked"}

OP3_AUTHORIZATION_FIELDS = (
    "精确目标（环境、资源、租户、数据库/服务）",
    "精确动作/命令（含参数）",
    "数据范围及是否包含个人数据/Secret",
    "预期影响与最大影响范围",
    "执行时间窗口",
    "备份/回滚/恢复方案",
    "失败停止条件",
    "授权有效期/失效时间",
    "用户明确授权内容",
    "批准人及批准时间（含时区）",
    "授权状态",
)
PLACEHOLDER_MARKERS = ("待填写", "TODO", "TBD", "待批准", "PLACEHOLDER")


def validate_op3_authorization(path: Path, task_id: str, reference: str) -> list[str]:
    """Validate that an OP-3 task references a complete, approved, single-use authorization."""
    errors: list[str] = []
    auth_path = (ROOT / reference).resolve()
    try:
        auth_path.relative_to(ROOT.resolve())
    except ValueError:
        return [f"{path}: OP-3 task {task_id} authorization must stay inside repository"]
    if not auth_path.is_file():
        return [f"{path}: OP-3 task {task_id} authorization artifact does not exist: {reference}"]
    try:
        content = auth_path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{path}: OP-3 task {task_id} authorization artifact cannot be read: {exc}"]

    values: dict[str, str] = {}
    for label in OP3_AUTHORIZATION_FIELDS:
        match = re.search(rf"^[ \t]*-[ \t]*{re.escape(label)}[ \t]*[：:][ \t]*(.*?)[ \t]*$", content, re.MULTILINE)
        if not match:
            errors.append(f"{path}: OP-3 task {task_id} authorization is missing field {label}")
            continue
        value = match.group(1).strip()
        values[label] = value
        if not value or any(marker in value for marker in PLACEHOLDER_MARKERS) or re.search(r"<[^>]+>", value):
            errors.append(f"{path}: OP-3 task {task_id} authorization field {label} is incomplete or still a placeholder")

    if values.get("授权状态") != "已批准":
        errors.append(f"{path}: OP-3 task {task_id} authorization must explicitly state 授权状态：已批准")
    return errors

REQUIRED_TASK_FIELDS = (
    "id", "work_package_id", "primary_owner", "title", "objective", "scope", "crates", "depends_on",
    "inputs", "outputs", "acceptance_criteria", "test_ids", "risk", "size",
    "exclusive_resources", "allowed_paths", "state", "security_impact", "required_permission", "special_authorization_ref",
)


def _valid_allowed_path_pattern(value: Any) -> bool:
    """Allow narrowly-scoped protected code paths only; broad layer wildcards are forbidden."""
    from pathlib import PurePosixPath
    if not isinstance(value, str) or not value.strip():
        return False
    pattern = value.strip()
    protected_roots = ("apps/", "platforms/", "foundations/", "crates/", "migrations/", "database/migrations/")
    protected_policy_prefixes = (
        ".github/workflows/", "scripts/authorization/", "scripts/ci/", "scripts/workflow/",
        "scripts/traceability/", "scripts/security/", "scripts/quality/", "scripts/context/",
        "harness/templates/", "docs/process/", "docs/security/", "docs/engineering/", "docs/features/",
    )
    root_files = {"Cargo.toml", "Cargo.lock", "rust-toolchain.toml", "AGENTS.md"}
    if pattern.startswith("/") or "\\" in pattern or ".." in PurePosixPath(pattern).parts:
        return False
    if pattern in {"*", "**", "apps/**", "platforms/**", "foundations/**", "crates/**"}:
        return False
    # Formal G3-approved feature documents stay immutable during implementation.
    # Only the traceability matrix is updated with task, source, and verification evidence.
    import re
    if pattern.startswith("docs/features/") and not re.fullmatch(r"docs/features/[^/*]+/10-需求交付追踪\.json", pattern):
        return False
    if pattern not in root_files and not pattern.startswith(protected_roots) and not pattern.startswith(protected_policy_prefixes) and not pattern.startswith(".cargo/"):
        return False
    if "**" in pattern and not pattern.endswith("/**"):
        return False
    if pattern.endswith("/**") and len(PurePosixPath(pattern[:-3]).parts) < 3:
        return False
    return True


def _string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _string_list(value: Any, *, allow_empty: bool = True) -> bool:
    return isinstance(value, list) and (allow_empty or len(value) > 0) and all(_string(item) for item in value)


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        plan: Any = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{path}: invalid JSON: {exc}"]

    if not isinstance(plan, dict):
        return [f"{path}: root must be a JSON object"]

    for field in ("schema_version", "feature_id", "plan_version", "status", "approval", "work_packages", "tasks", "execution_waves", "change_log"):
        if field not in plan:
            errors.append(f"{path}: missing top-level field {field!r}")

    if plan.get("schema_version") != "1.0":
        errors.append(f"{path}: schema_version must be '1.0'")
    if not _string(plan.get("feature_id")):
        errors.append(f"{path}: feature_id must be non-empty")
    if not isinstance(plan.get("plan_version"), int) or plan.get("plan_version", 0) < 1:
        errors.append(f"{path}: plan_version must be an integer >= 1")

    status = plan.get("status")
    if status not in PLAN_STATUSES:
        errors.append(f"{path}: invalid plan status {status!r}")

    approval = plan.get("approval")
    if not isinstance(approval, dict):
        errors.append(f"{path}: approval must be an object")
        approval = {}
    if status in APPROVED_PLAN_STATUSES:
        for key in ("approved_by", "approved_at", "approved_scope", "approval_artifact"):
            if not _string(approval.get(key)):
                errors.append(f"{path}: status {status} requires approval.{key}")
        trace_revision = approval.get("approved_traceability_revision")
        if not isinstance(trace_revision, int) or trace_revision < 1:
            errors.append(f"{path}: approved plan requires approval.approved_traceability_revision >= 1")
        approved_at = str(approval.get("approved_at", ""))
        if approved_at and not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", approved_at):
            errors.append(f"{path}: approval.approved_at must be RFC3339 with timezone")
        artifact = str(approval.get("approval_artifact", ""))
        if artifact:
            artifact_path = (ROOT / artifact).resolve()
            try:
                artifact_path.relative_to(ROOT.resolve())
            except ValueError:
                errors.append(f"{path}: approval artifact must remain inside the repository: {artifact}")
            else:
                if not artifact_path.exists():
                    errors.append(f"{path}: approval artifact does not exist: {artifact}")

    work_packages = plan.get("work_packages")
    tasks = plan.get("tasks")
    waves = plan.get("execution_waves")
    if not isinstance(work_packages, list):
        errors.append(f"{path}: work_packages must be an array")
        work_packages = []
    if not isinstance(tasks, list):
        errors.append(f"{path}: tasks must be an array")
        tasks = []
    if not isinstance(waves, list):
        errors.append(f"{path}: execution_waves must be an array")
        waves = []

    wp_by_id: dict[str, dict[str, Any]] = {}
    for index, wp in enumerate(work_packages):
        if not isinstance(wp, dict):
            errors.append(f"{path}: work_packages[{index}] must be an object")
            continue
        wp_id = wp.get("id")
        if not _string(wp_id):
            errors.append(f"{path}: work_packages[{index}].id must be non-empty")
            continue
        if wp_id in wp_by_id:
            errors.append(f"{path}: duplicate work package id {wp_id}")
        wp_by_id[wp_id] = wp
        for key in ("title", "objective"):
            if not _string(wp.get(key)):
                errors.append(f"{path}: work package {wp_id} requires {key}")
        for key in ("deliverables", "exit_criteria", "task_ids"):
            if not _string_list(wp.get(key), allow_empty=(status == "draft")):
                errors.append(f"{path}: work package {wp_id}.{key} must be an array of non-empty strings")

    task_by_id: dict[str, dict[str, Any]] = {}
    op3_authorization_owners: dict[str, str] = {}
    for index, task in enumerate(tasks):
        if not isinstance(task, dict):
            errors.append(f"{path}: tasks[{index}] must be an object")
            continue
        task_id = task.get("id")
        if not _string(task_id):
            errors.append(f"{path}: tasks[{index}].id must be non-empty")
            continue
        if task_id in task_by_id:
            errors.append(f"{path}: duplicate task id {task_id}")
        task_by_id[task_id] = task
        for key in REQUIRED_TASK_FIELDS:
            if key not in task:
                errors.append(f"{path}: task {task_id} missing field {key}")
        if task.get("work_package_id") not in wp_by_id:
            errors.append(f"{path}: task {task_id} references unknown work_package_id {task.get('work_package_id')!r}")
        for key in ("primary_owner", "title", "objective"):
            if not _string(task.get(key)):
                errors.append(f"{path}: task {task_id}.{key} must be non-empty")
        scope = task.get("scope")
        if not isinstance(scope, dict) or not _string_list(scope.get("in_scope"), allow_empty=False) or not _string_list(scope.get("out_of_scope")):
            errors.append(f"{path}: task {task_id}.scope requires non-empty in_scope and an out_of_scope array")
        for key in ("crates", "depends_on", "inputs", "outputs", "acceptance_criteria", "test_ids", "exclusive_resources"):
            if not _string_list(task.get(key), allow_empty=(key == "depends_on" or status == "draft")):
                errors.append(f"{path}: task {task_id}.{key} must be an array of non-empty strings")
        allowed_paths = task.get("allowed_paths")
        if not isinstance(allowed_paths, list) or not all(isinstance(item, str) for item in allowed_paths):
            errors.append(f"{path}: task {task_id}.allowed_paths must be an array of repository-relative path patterns")
        else:
            if len(allowed_paths) != len(set(allowed_paths)):
                errors.append(f"{path}: task {task_id}.allowed_paths must not contain duplicates")
            for allowed_path in allowed_paths:
                if not _valid_allowed_path_pattern(allowed_path):
                    errors.append(f"{path}: task {task_id} has unsafe or over-broad allowed_paths pattern {allowed_path!r}")
        if task.get("risk") not in RISKS:
            errors.append(f"{path}: task {task_id} has invalid risk {task.get('risk')!r}")
        if task.get("security_impact") not in SECURITY_IMPACTS:
            errors.append(f"{path}: task {task_id} has invalid security_impact {task.get('security_impact')!r}")
        if task.get("required_permission") not in OPERATION_PERMISSIONS:
            errors.append(f"{path}: task {task_id} has invalid required_permission {task.get('required_permission')!r}")
        special_ref = task.get("special_authorization_ref", "")
        if not isinstance(special_ref, str):
            errors.append(f"{path}: task {task_id}.special_authorization_ref must be a string")
        elif special_ref.strip():
            ref_path = (ROOT / special_ref).resolve()
            try:
                ref_path.relative_to(ROOT.resolve())
            except ValueError:
                errors.append(f"{path}: task {task_id} special_authorization_ref must stay inside repository")
            else:
                if not ref_path.is_file():
                    errors.append(f"{path}: task {task_id} special_authorization_ref does not exist: {special_ref}")
        if task.get("required_permission") == "OP-3" and task.get("state") in {"IN_PROGRESS", "REVIEW", "DONE"}:
            if not isinstance(special_ref, str) or not special_ref.strip():
                errors.append(f"{path}: OP-3 task {task_id} requires special_authorization_ref before execution")
            else:
                normalized_ref = Path(special_ref).as_posix()
                prior_owner = op3_authorization_owners.get(normalized_ref)
                if prior_owner is not None:
                    errors.append(f"{path}: OP-3 authorization artifact {normalized_ref} is single-use and cannot be reused by tasks {prior_owner} and {task_id}")
                else:
                    op3_authorization_owners[normalized_ref] = task_id
                errors.extend(validate_op3_authorization(path, task_id, special_ref))
        if task.get("size") not in SIZES:
            errors.append(f"{path}: task {task_id} has invalid size {task.get('size')!r}")
        if task.get("size") == "L" and not _string(task.get("size_rationale")):
            errors.append(f"{path}: L-size task {task_id} requires size_rationale")
        if task.get("state") not in TASK_STATES:
            errors.append(f"{path}: task {task_id} has invalid state {task.get('state')!r}")
        if not isinstance(task.get("attempts", 0), int) or task.get("attempts", 0) < 0:
            errors.append(f"{path}: task {task_id}.attempts must be an integer >= 0")
        if task.get("state") == "BLOCKED" and not _string_list(task.get("blocked_reasons"), allow_empty=False):
            errors.append(f"{path}: BLOCKED task {task_id} requires blocked_reasons")
        if task.get("state") == "DONE":
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(task.get("completed_at", ""))):
                errors.append(f"{path}: DONE task {task_id} requires completed_at YYYY-MM-DD")
            if not _string_list(task.get("evidence"), allow_empty=False):
                errors.append(f"{path}: DONE task {task_id} requires evidence")
        if task.get("state") == "CANCELLED" and not _string(task.get("cancellation_reason")):
            errors.append(f"{path}: CANCELLED task {task_id} requires cancellation_reason")

    # Ensure the work-package-to-task index and task parent reference agree exactly.
    indexed_tasks: list[str] = []
    for wp_id, wp in wp_by_id.items():
        ids = wp.get("task_ids", [])
        if isinstance(ids, list):
            for task_id in ids:
                indexed_tasks.append(task_id)
                if task_id not in task_by_id:
                    errors.append(f"{path}: work package {wp_id} references unknown task {task_id}")
                elif task_by_id[task_id].get("work_package_id") != wp_id:
                    errors.append(f"{path}: task {task_id} parent mismatch between task and work package")
    if len(indexed_tasks) != len(set(indexed_tasks)):
        errors.append(f"{path}: a task is listed more than once in work package task_ids")
    if status != "draft" and set(indexed_tasks) != set(task_by_id):
        errors.append(f"{path}: every task must appear exactly once in a work package task_ids")

    # Validate dependency references and detect cycles.
    graph: dict[str, list[str]] = {task_id: [] for task_id in task_by_id}
    for task_id, task in task_by_id.items():
        deps = task.get("depends_on", [])
        if not isinstance(deps, list):
            continue
        for dep in deps:
            if dep == task_id:
                errors.append(f"{path}: task {task_id} cannot depend on itself")
            elif dep not in task_by_id:
                errors.append(f"{path}: task {task_id} depends on unknown task {dep}")
            else:
                graph[task_id].append(dep)
                if task_by_id[dep].get("state") == "CANCELLED":
                    errors.append(f"{path}: task {task_id} depends on cancelled task {dep}")
                if task.get("state") in {"READY", "IN_PROGRESS", "REVIEW", "DONE"} and task_by_id[dep].get("state") != "DONE":
                    errors.append(f"{path}: task {task_id} cannot be {task.get('state')} until dependency {dep} is DONE")

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            errors.append(f"{path}: dependency cycle detected at task {node}")
            return
        if node in visited:
            return
        visiting.add(node)
        for dep in graph.get(node, []):
            visit(dep)
        visiting.remove(node)
        visited.add(node)

    for node in graph:
        visit(node)

    if status in COMPLETE_PLAN_STATUSES:
        if not tasks:
            errors.append(f"{path}: approved/in-progress/completed task plan must contain tasks")
        if not waves:
            errors.append(f"{path}: approved/in-progress/completed task plan requires execution_waves")
        wave_of: dict[str, int] = {}
        for wave_index, wave in enumerate(waves):
            if not isinstance(wave, list) or not wave:
                errors.append(f"{path}: execution_waves[{wave_index}] must be a non-empty task-id array")
                continue
            for task_id in wave:
                if task_id not in task_by_id:
                    errors.append(f"{path}: execution wave references unknown task {task_id}")
                    continue
                if task_id in wave_of:
                    errors.append(f"{path}: task {task_id} appears in multiple execution waves")
                wave_of[task_id] = wave_index
            # Same-wave tasks must not claim the same exclusive resource.
            resource_owner: dict[str, str] = {}
            for task_id in wave:
                task = task_by_id.get(task_id, {})
                resources = task.get("exclusive_resources", [])
                if not isinstance(resources, list):
                    continue
                for resource in resources:
                    if resource in resource_owner:
                        errors.append(f"{path}: wave {wave_index} has resource conflict {resource!r} between {resource_owner[resource]} and {task_id}")
                    else:
                        resource_owner[resource] = task_id
        if set(wave_of) != set(task_by_id):
            missing = sorted(set(task_by_id) - set(wave_of))
            extra = sorted(set(wave_of) - set(task_by_id))
            errors.append(f"{path}: execution_waves must include every task exactly once (missing={missing}, extra={extra})")
        for task_id, deps in graph.items():
            for dep in deps:
                if dep in wave_of and task_id in wave_of and wave_of[dep] >= wave_of[task_id]:
                    errors.append(f"{path}: dependency {dep} must be in an earlier wave than {task_id}")

    if status == "review" and any(task.get("state") != "PLANNED" for task in tasks if isinstance(task, dict)):
        errors.append(f"{path}: review plan requires all tasks to remain PLANNED until G4 approval")

    if status == "completed" and any(task.get("state") not in {"DONE", "CANCELLED"} for task in tasks if isinstance(task, dict)):
        errors.append(f"{path}: completed plan requires every task to be DONE or CANCELLED")

    if status == "in_progress" and not any(task.get("state") in {"READY", "IN_PROGRESS", "REVIEW", "BLOCKED", "DONE"} for task in tasks if isinstance(task, dict)):
        errors.append(f"{path}: in_progress plan requires at least one active, ready, review, blocked, or completed task")

    if status == "blocked" and not any(task.get("state") == "BLOCKED" for task in tasks if isinstance(task, dict)):
        errors.append(f"{path}: blocked plan requires at least one BLOCKED task")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", nargs="?", help="path to task-plan.json")
    parser.add_argument("--all", action="store_true", help="validate every harness/work-items/*/task-plan.json")
    args = parser.parse_args()
    if args.all:
        paths = sorted((ROOT / "harness" / "work-items").glob("*/task-plan.json"))
        if not paths:
            print("[PASS] No active task plans; nothing to validate.")
            return 0
    elif args.plan:
        candidate = Path(args.plan)
        paths = [candidate if candidate.is_absolute() else ROOT / candidate]
    else:
        parser.error("provide a task-plan.json path or use --all")

    errors: list[str] = []
    for path in paths:
        errors.extend(validate(path))
    print(f"Task plans checked: {len(paths)}")
    if errors:
        print("Task plan validation errors:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("[PASS] Task plan schema, ownership, DAG, waves and state are valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
