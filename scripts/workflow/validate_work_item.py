#!/usr/bin/env python3
"""Validate the single current workflow state and approval gates of a work item."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
VALID_STATES = {
    "DISCOVERY",
    "REQUIREMENTS",
    "ARCHITECTURE_PROPOSAL",
    "WAIT_G1",
    "CAPABILITY_CATALOG",
    "WAIT_G2",
    "DESIGN_PACKAGE",
    "TEST_SPECIFICATION",
    "DESIGN_REVIEW",
    "WAIT_G3",
    "TASK_PLANNING",
    "TASK_REVIEW",
    "IMPLEMENTATION_READY",
    "WAIT_G4",
    "IMPLEMENTING",
    "VERIFYING",
    "ACCEPTED",
    "BLOCKED",
}
VALID_RISKS = {"L1", "L2", "L3", "L4"}
VALID_SECURITY_IMPACT = {"TBD", "SI-0", "SI-1", "SI-2", "SI-3"}
VALID_SECURITY_ASSESSMENT = {"not_started", "screened", "draft", "reviewed", "approved"}
SECURITY_ORDER = {"SI-0": 0, "SI-1": 1, "SI-2": 2, "SI-3": 3}
VALID_GATE_STATUSES = {"not_reached", "pending", "approved", "changes_requested"}
GATES = ("G1", "G2", "G3", "G4")


def required_approvals(state: str) -> set[str]:
    if state in {"CAPABILITY_CATALOG", "WAIT_G2"}:
        return {"G1"}
    if state in {"DESIGN_PACKAGE", "TEST_SPECIFICATION", "DESIGN_REVIEW", "WAIT_G3"}:
        return {"G1", "G2"}
    if state in {"TASK_PLANNING", "TASK_REVIEW", "IMPLEMENTATION_READY", "WAIT_G4"}:
        return {"G1", "G2", "G3"}
    if state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}:
        return {"G1", "G2", "G3", "G4"}
    return set()


def validate_task_plan_reference(workflow_path: Path, data: dict[str, Any], state: str) -> list[str]:
    errors: list[str] = []
    required_states = {"TASK_REVIEW", "IMPLEMENTATION_READY", "WAIT_G4", "IMPLEMENTING", "VERIFYING", "ACCEPTED"}
    if state not in required_states:
        return errors
    raw = str(data.get("task_plan", "")).strip()
    if not raw:
        return [f"{workflow_path}: state {state} requires task_plan path"]
    candidate = Path(raw)
    if candidate.is_absolute() or ".." in candidate.parts:
        return [f"{workflow_path}: task_plan must be a relative path inside the work-item directory"]
    if candidate.as_posix() != "task-plan.json":
        return [f"{workflow_path}: task_plan must use the canonical filename task-plan.json"]
    plan_path = (workflow_path.parent / candidate).resolve()
    try:
        plan_path.relative_to(workflow_path.parent.resolve())
    except ValueError:
        return [f"{workflow_path}: task_plan path escapes work-item directory"]
    if not plan_path.is_file():
        return [f"{workflow_path}: task_plan file does not exist: {raw}"]
    try:
        plan_data = json.loads(plan_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{workflow_path}: task_plan is invalid JSON: {exc}"]
    plan_status = plan_data.get("status") if isinstance(plan_data, dict) else None
    expected = {"TASK_REVIEW": {"review"}, "IMPLEMENTATION_READY": {"review"}, "WAIT_G4": {"review"},
                "IMPLEMENTING": {"approved", "in_progress", "completed", "blocked"},
                "VERIFYING": {"in_progress", "completed", "blocked"}, "ACCEPTED": {"completed"}}
    if plan_status not in expected[state]:
        errors.append(f"{workflow_path}: state {state} requires task-plan status in {sorted(expected[state])}, got {plan_status!r}")
    if isinstance(plan_data, dict) and str(plan_data.get("feature_id", "")) != str(data.get("task_id", "")):
        errors.append(f"{workflow_path}: task-plan feature_id must match workflow task_id")
    if isinstance(plan_data, dict) and isinstance(plan_data.get("tasks"), list):
        feature_level = data.get("security_impact_level")
        feature_rank = SECURITY_ORDER.get(feature_level)
        if feature_rank is not None:
            for task in plan_data["tasks"]:
                if not isinstance(task, dict):
                    continue
                task_level = task.get("security_impact")
                task_rank = SECURITY_ORDER.get(task_level)
                if task_rank is None:
                    errors.append(f"{workflow_path}: task {task.get('id', '<unknown>')} has invalid/missing security_impact")
                elif task_rank < feature_rank:
                    errors.append(f"{workflow_path}: task {task.get('id', '<unknown>')} security_impact {task_level} is lower than Feature {feature_level}")
    if state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}:
        approved_version = data.get("approved_task_plan_version")
        plan_version = plan_data.get("plan_version") if isinstance(plan_data, dict) else None
        if not isinstance(approved_version, int) or approved_version != plan_version:
            errors.append(f"{workflow_path}: approved_task_plan_version must match task-plan plan_version {plan_version!r}")
        gates_data = data.get("approval_gates", {})
        gate_data = gates_data.get("G4", {}) if isinstance(gates_data, dict) else {}
        plan_approval = plan_data.get("approval", {}) if isinstance(plan_data, dict) else {}
        if not isinstance(gate_data, dict):
            gate_data = {}
        if not isinstance(plan_approval, dict):
            plan_approval = {}
        plan_trace_revision = plan_approval.get("approved_traceability_revision")
        workflow_trace_revision = data.get("approved_traceability_revision")
        if not isinstance(workflow_trace_revision, int) or workflow_trace_revision != plan_trace_revision:
            errors.append(f"{workflow_path}: approved_traceability_revision must match task-plan approval.approved_traceability_revision {plan_trace_revision!r}")
        for gate_field, plan_field in (("artifact", "approval_artifact"), ("approved_scope", "approved_scope"), ("approved_by", "approved_by"), ("approved_at", "approved_at")):
            if str(gate_data.get(gate_field, "")) != str(plan_approval.get(plan_field, "")):
                errors.append(f"{workflow_path}: G4 {gate_field} must match task-plan approval.{plan_field}")
    return errors


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # malformed or unreadable state file
        return [f"{path}: invalid JSON: {exc}"]

    if not isinstance(data, dict):
        return [f"{path}: root must be a JSON object"]

    for field in ("workflow_id", "task_id", "feature_name", "current_state", "risk_level", "security_impact_level", "security_assessment", "approval_gates"):
        if field not in data:
            errors.append(f"{path}: missing required field {field!r}")

    state = data.get("current_state")
    if state not in VALID_STATES:
        errors.append(f"{path}: invalid current_state {state!r}")

    risk = data.get("risk_level")
    if risk not in VALID_RISKS:
        errors.append(f"{path}: invalid risk_level {risk!r}")

    security_workflow_state = data.get("resume_state") if state == "BLOCKED" else state
    security_level = data.get("security_impact_level")
    if security_level not in VALID_SECURITY_IMPACT:
        errors.append(f"{path}: invalid security_impact_level {security_level!r}")
    if security_workflow_state not in {"DISCOVERY", "REQUIREMENTS"} and security_level == "TBD":
        errors.append(f"{path}: security_impact_level must be classified before leaving Discovery/Requirements")
    security_assessment = data.get("security_assessment")
    if not isinstance(security_assessment, dict):
        errors.append(f"{path}: security_assessment must be an object")
        security_assessment = {}
    assessment_status = security_assessment.get("status")
    if assessment_status not in VALID_SECURITY_ASSESSMENT:
        errors.append(f"{path}: invalid security_assessment.status {assessment_status!r}")
    if security_workflow_state not in {"DISCOVERY", "REQUIREMENTS"} and assessment_status == "not_started":
        errors.append(f"{path}: security assessment screening must be completed before leaving Discovery/Requirements")
    unresolved = security_assessment.get("unresolved", [])
    if not isinstance(unresolved, list) or not all(isinstance(item, str) for item in unresolved):
        errors.append(f"{path}: security_assessment.unresolved must be an array of strings")
    effective_for_security = security_workflow_state
    security_review_states = {"WAIT_G3", "TASK_PLANNING", "TASK_REVIEW", "IMPLEMENTATION_READY", "WAIT_G4", "IMPLEMENTING", "VERIFYING", "ACCEPTED"}
    if security_level in {"SI-2", "SI-3"} and effective_for_security in security_review_states:
        if assessment_status not in {"reviewed", "approved"}:
            errors.append(f"{path}: {security_level} requires a reviewed security assessment before G3/G4 planning")
        artifact = security_assessment.get("artifact", "")
        if not isinstance(artifact, str) or not artifact.strip():
            errors.append(f"{path}: {security_level} requires security_assessment.artifact")
        else:
            artifact_path = (ROOT / artifact).resolve()
            try:
                artifact_path.relative_to(ROOT.resolve())
            except ValueError:
                errors.append(f"{path}: security assessment artifact must remain inside repository")
            else:
                if not artifact_path.is_file():
                    errors.append(f"{path}: security assessment artifact does not exist: {artifact}")

    gates = data.get("approval_gates")
    if not isinstance(gates, dict):
        errors.append(f"{path}: approval_gates must be an object")
        return errors

    normalized: dict[str, dict[str, Any]] = {}
    for gate_name in GATES:
        gate = gates.get(gate_name)
        if not isinstance(gate, dict):
            errors.append(f"{path}: {gate_name} must be an object")
            continue
        status = gate.get("status")
        if status not in VALID_GATE_STATUSES:
            errors.append(f"{path}: {gate_name}.status has invalid value {status!r}")
            continue
        normalized[gate_name] = gate
        if status == "approved":
            for field in ("approved_scope", "approved_by", "approved_at", "artifact"):
                if not str(gate.get(field, "")).strip():
                    errors.append(f"{path}: {gate_name} is approved but {field} is empty")
            approved_at = str(gate.get("approved_at", ""))
            if approved_at:
                if gate_name == "G4":
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", approved_at):
                        errors.append(f"{path}: G4.approved_at must be RFC3339 with timezone")
                elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", approved_at):
                    errors.append(f"{path}: {gate_name}.approved_at must use YYYY-MM-DD")
            artifact = str(gate.get("artifact", ""))
            if artifact:
                resolved = (ROOT / artifact).resolve()
                if not resolved.exists():
                    errors.append(f"{path}: {gate_name}.artifact does not exist: {artifact}")

    effective_state = state
    if state == "BLOCKED":
        resume_state = data.get("resume_state")
        if resume_state not in VALID_STATES - {"BLOCKED"}:
            errors.append(f"{path}: BLOCKED requires a valid resume_state")
        else:
            effective_state = resume_state

    if effective_state in VALID_STATES:
        errors.extend(validate_task_plan_reference(path, data, effective_state))
        for gate_name in required_approvals(effective_state):
            gate = normalized.get(gate_name)
            if gate and gate.get("status") != "approved":
                errors.append(f"{path}: state {state} (resume {effective_state}) requires {gate_name} to be approved")

        gate_order = {name: index for index, name in enumerate(GATES)}
        waiting_gate = {
            "WAIT_G1": "G1",
            "WAIT_G2": "G2",
            "WAIT_G3": "G3",
            "WAIT_G4": "G4",
        }.get(effective_state)
        for gate_name, gate in normalized.items():
            if gate_name in required_approvals(effective_state):
                continue
            if waiting_gate == gate_name:
                if gate.get("status") not in {"pending", "changes_requested"}:
                    errors.append(f"{path}: state {state} (resume {effective_state}) requires {gate_name}.status=pending or changes_requested")
            elif waiting_gate and gate_order[gate_name] < gate_order[waiting_gate]:
                continue
            elif gate.get("status") != "not_reached":
                errors.append(f"{path}: state {state} (resume {effective_state}) requires future gate {gate_name}.status=not_reached")

        if state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}:
            blockers = data.get("blocking_issues", [])
            if not isinstance(blockers, list):
                errors.append(f"{path}: blocking_issues must be an array")
            elif blockers:
                errors.append(f"{path}: cannot be {state} while blocking_issues is non-empty")

        if state == "ACCEPTED":
            for field in ("verification_report", "review_report"):
                value = str(data.get(field, "")).strip()
                if not value:
                    errors.append(f"{path}: ACCEPTED requires {field}")
                elif not (ROOT / value).resolve().exists():
                    errors.append(f"{path}: {field} does not exist: {value}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work_item", nargs="?", help="path to a work item's workflow.json")
    parser.add_argument("--all", action="store_true", help="validate every harness/work-items/*/workflow.json")
    args = parser.parse_args()

    if args.all:
        paths = sorted((ROOT / "harness" / "work-items").glob("*/workflow.json"))
        if not paths:
            print("[PASS] No active work-item workflow files; nothing to validate.")
            return 0
    elif args.work_item:
        candidate = Path(args.work_item)
        paths = [candidate if candidate.is_absolute() else ROOT / candidate]
    else:
        parser.error("provide a workflow.json path or use --all")

    errors: list[str] = []
    for path in paths:
        errors.extend(validate(path))
    print(f"Work-item workflow files checked: {len(paths)}")
    if errors:
        print("Workflow validation errors:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("[PASS] Work-item states and approval gates are internally consistent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
