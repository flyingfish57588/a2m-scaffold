#!/usr/bin/env python3
"""Regression tests for task plan validation: schema, ownership, DAG, waves and states."""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

from validate_task_plan import validate

ROOT = Path(__file__).resolve().parents[2]


def valid_plan() -> dict:
    return {
        "schema_version": "1.0",
        "feature_id": "FEATURE-TEST-001",
        "plan_version": 1,
        "status": "approved",
        "approval": {
            "approved_by": "user",
            "approved_at": "2026-12-06T08:00:00Z",
            "approved_scope": "The three listed tasks and their execution waves",
            "approval_artifact": "docs/README.md",
            "approved_traceability_revision": 1,
        },
        "work_packages": [
            {
                "id": "WP-001",
                "title": "Core capability slice",
                "objective": "Deliver the validated core capability",
                "deliverables": ["Working capability"],
                "exit_criteria": ["All tasks are done and verified"],
                "task_ids": ["TASK-001", "TASK-002", "TASK-003"],
            }
        ],
        "tasks": [
            {
                "id": "TASK-001", "work_package_id": "WP-001", "primary_owner": "platform-contract", "title": "Publish stable contract",
                "objective": "Provide the approved stable contract", "scope": {"in_scope": ["Contract"], "out_of_scope": ["Runtime implementation"]},
                "crates": ["platform-contract"], "depends_on": [], "inputs": ["G3 contract design"],
                "outputs": ["Contract source and schema"], "acceptance_criteria": ["Contract tests pass"],
                "test_ids": ["TC-CONTRACT-001"], "risk": "L2", "security_impact": "SI-1", "required_permission": "OP-2", "special_authorization_ref": "", "size": "M", "exclusive_resources": ["contract:notification"], "allowed_paths": ["platforms/platform-contract/src/**"],
                "state": "PLANNED", "blocked_reasons": [], "attempts": 0, "completed_at": "", "evidence": [],
                "size_rationale": "", "cancellation_reason": "",
            },
            {
                "id": "TASK-002", "work_package_id": "WP-001", "primary_owner": "crates/example", "title": "Implement consumer slice",
                "objective": "Implement the consumer against the stable contract", "scope": {"in_scope": ["Consumer adapter"], "out_of_scope": ["Provider SDK"]},
                "crates": ["crates/example"], "depends_on": ["TASK-001"], "inputs": ["TASK-001 contract"],
                "outputs": ["Consumer implementation"], "acceptance_criteria": ["Consumer integration tests pass"],
                "test_ids": ["TC-CONSUMER-001"], "risk": "L2", "security_impact": "SI-1", "required_permission": "OP-2", "special_authorization_ref": "", "size": "M", "exclusive_resources": ["crate:example"], "allowed_paths": ["crates/example/src/**", "crates/example/tests/**"],
                "state": "PLANNED", "blocked_reasons": [], "attempts": 0, "completed_at": "", "evidence": [],
                "size_rationale": "", "cancellation_reason": "",
            },
            {
                "id": "TASK-003", "work_package_id": "WP-001", "primary_owner": "foundations/foundation-email", "title": "Prepare isolated channel adapter",
                "objective": "Prepare an independent technical adapter", "scope": {"in_scope": ["Provider client"], "out_of_scope": ["Business notification rules"]},
                "crates": ["foundations/foundation-email"], "depends_on": [], "inputs": ["Approved provider requirements"],
                "outputs": ["Provider adapter"], "acceptance_criteria": ["Adapter integration tests pass"],
                "test_ids": ["TC-ADAPTER-001"], "risk": "L2", "security_impact": "SI-1", "required_permission": "OP-2", "special_authorization_ref": "", "size": "S", "exclusive_resources": ["crate:foundation-email"], "allowed_paths": ["foundations/foundation-email/src/**", "foundations/foundation-email/tests/**"],
                "state": "PLANNED", "blocked_reasons": [], "attempts": 0, "completed_at": "", "evidence": [],
                "size_rationale": "", "cancellation_reason": "",
            },
        ],
        "execution_waves": [["TASK-001", "TASK-003"], ["TASK-002"]],
        "change_log": [],
    }


def run_case(name: str, plan: dict, should_pass: bool, expected: str = "", authorization_text: str | None = None) -> None:
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory(dir=ROOT, prefix=".test-op3-auth-") as auth_tmp:
        if authorization_text is not None:
            auth_path = Path(auth_tmp) / "authorization.md"
            auth_path.write_text(authorization_text, encoding="utf-8")
            plan["tasks"][0]["special_authorization_ref"] = auth_path.relative_to(ROOT).as_posix()
        path = Path(tmp) / "task-plan.json"
        path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
        errors = validate(path)
        if should_pass and errors:
            raise AssertionError(f"{name}: expected pass, got {errors}")
        if not should_pass and not errors:
            raise AssertionError(f"{name}: expected failure, got no errors")
        if expected and not any(expected in error for error in errors):
            raise AssertionError(f"{name}: expected error containing {expected!r}, got {errors}")


def main() -> int:
    base = valid_plan()
    run_case("valid plan", base, True)

    bad = copy.deepcopy(base)
    bad["tasks"][0]["depends_on"] = ["TASK-002"]
    run_case("dependency cycle", bad, False, "dependency cycle")

    bad = copy.deepcopy(base)
    bad["tasks"][1]["depends_on"] = ["TASK-UNKNOWN"]
    run_case("unknown dependency", bad, False, "unknown task")

    bad = copy.deepcopy(base)
    bad["execution_waves"] = [["TASK-001", "TASK-002", "TASK-003"]]
    run_case("dependency in same wave", bad, False, "earlier wave")

    bad = copy.deepcopy(base)
    bad["tasks"][2]["exclusive_resources"] = ["contract:notification"]
    run_case("parallel resource conflict", bad, False, "resource conflict")

    bad = copy.deepcopy(base)
    bad["execution_waves"] = [["TASK-001"], ["TASK-002"]]
    run_case("incomplete waves", bad, False, "include every task")

    bad = copy.deepcopy(base)
    bad["tasks"][0]["size"] = "L"
    run_case("large task rationale", bad, False, "requires size_rationale")

    bad = copy.deepcopy(base)
    bad["tasks"][0]["state"] = "DONE"
    bad["tasks"][0]["completed_at"] = "2026-12-06"
    run_case("done task without evidence", bad, False, "requires evidence")

    bad = copy.deepcopy(base)
    bad["tasks"][0]["required_permission"] = "OP-3"
    bad["tasks"][0]["state"] = "IN_PROGRESS"
    run_case("OP-3 task requires single-operation authorization", bad, False, "requires special_authorization_ref")

    bad = copy.deepcopy(base)
    bad["tasks"][0]["required_permission"] = "OP-3"
    bad["tasks"][0]["state"] = "IN_PROGRESS"
    bad["tasks"][0]["special_authorization_ref"] = "../outside.md"
    run_case("OP-3 authorization path traversal", bad, False, "must stay inside repository")

    approved_auth = """# 安全操作单次授权：OP3-TEST
- 精确目标（环境、资源、租户、数据库/服务）：隔离测试环境 / test-db-1
- 精确动作/命令（含参数）：执行指定的回滚演练命令 --dry-run=false
- 数据范围及是否包含个人数据/Secret：仅合成测试数据，不含个人数据或 Secret
- 预期影响与最大影响范围：仅影响 test-db-1 的测试 schema
- 执行时间窗口：2026-12-06T16:00:00-08:00 至 2026-12-06T16:15:00-08:00
- 备份/回滚/恢复方案：执行前创建快照，失败时恢复 test-db-1 快照
- 失败停止条件：目标不匹配、快照失败或出现未预期记录立即停止
- 授权有效期/失效时间：2026-12-06T16:15:00-08:00
- 用户明确授权内容：用户明确批准在上述时间窗口对指定隔离测试数据库执行该命令
- 批准人及批准时间（含时区）：项目负责人 / 2026-12-06T15:55:00-08:00
- 授权状态：已批准
"""
    good = copy.deepcopy(base)
    good["tasks"][0]["required_permission"] = "OP-3"
    good["tasks"][0]["state"] = "IN_PROGRESS"
    run_case("OP-3 task with complete approved one-time authorization", good, True, authorization_text=approved_auth)

    bad = copy.deepcopy(base)
    bad["tasks"][0]["required_permission"] = "OP-3"
    bad["tasks"][0]["state"] = "IN_PROGRESS"
    pending_auth = approved_auth.replace("- 授权状态：已批准", "- 授权状态：待批准")
    run_case("OP-3 pending authorization is rejected", bad, False, "must explicitly state 授权状态：已批准", authorization_text=pending_auth)

    bad = copy.deepcopy(base)
    bad["tasks"][0]["required_permission"] = "OP-3"
    bad["tasks"][0]["state"] = "IN_PROGRESS"
    incomplete_auth = approved_auth.replace("隔离测试环境 / test-db-1", "")
    run_case("OP-3 incomplete authorization is rejected", bad, False, "is incomplete or still a placeholder", authorization_text=incomplete_auth)

    reused = copy.deepcopy(base)
    reused["tasks"][0]["required_permission"] = "OP-3"
    reused["tasks"][0]["state"] = "IN_PROGRESS"
    reused["tasks"][1]["required_permission"] = "OP-3"
    reused["tasks"][1]["state"] = "IN_PROGRESS"
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory(dir=ROOT, prefix=".test-op3-auth-") as auth_tmp:
        auth_path = Path(auth_tmp) / "authorization.md"
        auth_path.write_text(approved_auth, encoding="utf-8")
        relative_ref = auth_path.relative_to(ROOT).as_posix()
        reused["tasks"][0]["special_authorization_ref"] = relative_ref
        reused["tasks"][1]["special_authorization_ref"] = relative_ref
        plan_path = Path(tmp) / "task-plan.json"
        plan_path.write_text(json.dumps(reused, ensure_ascii=False), encoding="utf-8")
        errors = validate(plan_path)
        if not any("single-use and cannot be reused" in error for error in errors):
            raise AssertionError(f"OP-3 authorization must not be reused by another task, got {errors}")

    bad = copy.deepcopy(base)
    bad["tasks"][0]["security_impact"] = "SI-9"
    run_case("invalid task security impact", bad, False, "invalid security_impact")

    bad = copy.deepcopy(base)
    bad["status"] = "review"
    bad["approval"] = {"approved_by": "", "approved_at": "", "approved_scope": "", "approval_artifact": ""}
    run_case("review plan before approval", bad, True)


    bad = copy.deepcopy(base)
    bad["tasks"][0]["allowed_paths"] = ["crates/**"]
    run_case("over-broad task allowed_paths", bad, False, "unsafe or over-broad allowed_paths")

    bad = copy.deepcopy(base)
    bad["tasks"][0]["allowed_paths"] = ["crates/example/src/../../**"]
    run_case("task allowed_paths traversal", bad, False, "unsafe or over-broad allowed_paths")

    bad = copy.deepcopy(base)
    bad["tasks"][0]["allowed_paths"] = ["docs/features/**"]
    run_case("task allowed_paths outside protected implementation roots", bad, False, "unsafe or over-broad allowed_paths")


    policy_path = copy.deepcopy(base)
    policy_path["tasks"][0]["allowed_paths"] = ["scripts/authorization/*.py"]
    run_case("explicit authorization-tool path is allowed", policy_path, True)

    feature_doc_path = copy.deepcopy(base)
    feature_doc_path["tasks"][0]["allowed_paths"] = ["docs/features/feature-example/10-需求交付追踪.json"]
    run_case("exact feature traceability matrix path is allowed", feature_doc_path, True)

    immutable_feature_doc = copy.deepcopy(base)
    immutable_feature_doc["tasks"][0]["allowed_paths"] = ["docs/features/feature-example/05-architecture-design.md"]
    run_case("G3-approved feature design documents cannot be changed during implementation", immutable_feature_doc, False, "unsafe or over-broad allowed_paths")

    print("[PASS] Task plan validator regression tests (22 cases).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
