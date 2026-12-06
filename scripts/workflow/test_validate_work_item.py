#!/usr/bin/env python3
"""Regression tests for Feature workflow state and task-plan approval coupling."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from validate_work_item import validate

ROOT = Path(__file__).resolve().parents[2]


def base_workflow(state: str, plan_status: str, approve_g4: bool = True) -> dict:
    gates = {}
    for name in ("G1", "G2", "G3", "G4"):
        gates[name] = {
            "status": "approved" if name in {"G1", "G2", "G3"} or (name == "G4" and approve_g4 and state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}) else "not_reached",
            "approved_scope": f"Approved {name}" if name in {"G1", "G2", "G3"} or (name == "G4" and approve_g4 and state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}) else "",
            "approved_by": "user" if name in {"G1", "G2", "G3"} or (name == "G4" and approve_g4 and state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}) else "",
            "approved_at": ("2026-12-06T08:00:00Z" if name == "G4" else "2026-12-06") if name in {"G1", "G2", "G3"} or (name == "G4" and approve_g4 and state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}) else "",
            "artifact": "docs/README.md" if name in {"G1", "G2", "G3"} or (name == "G4" and approve_g4 and state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}) else "",
        }
    if state == "WAIT_G4":
        gates["G4"]["status"] = "pending"
    return {
        "workflow_id": "FEATURE-DEV-001",
        "task_id": "FEATURE-TEST-001",
        "feature_name": "Test Feature",
        "current_state": state,
        "resume_state": "",
        "risk_level": "L2",
        "security_impact_level": "SI-1",
        "security_assessment": {"status": "screened", "artifact": "", "unresolved": []},
        "blocking_issues": [],
        "canonical_documents": [],
        "approval_gates": gates,
        "task_plan": "task-plan.json",
        "approved_task_plan_version": 1 if state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"} else None,
        "approved_traceability_revision": 1 if state in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"} else None,
        "verification_report": "docs/README.md" if state == "ACCEPTED" else "",
        "review_report": "docs/README.md" if state == "ACCEPTED" else "",
    }


def run_case(name: str, state: str, plan_status: str, expected_pass: bool, bad_path: str = "", approve_g4: bool = True) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        workflow = base_workflow(state, plan_status, approve_g4=approve_g4)
        workflow["task_plan"] = bad_path or "task-plan.json"
        (directory / "workflow.json").write_text(json.dumps(workflow), encoding="utf-8")
        plan_path = directory / "task-plan.json"
        if not bad_path or bad_path == "task-plan.json":
            plan_data = {
                "status": plan_status,
                "feature_id": "FEATURE-TEST-001",
                "plan_version": 1,
                "approval": {
                    "approval_artifact": "docs/README.md",
                    "approved_scope": "Approved G4",
                    "approved_by": "user",
                    "approved_at": "2026-12-06T08:00:00Z",
                    "approved_traceability_revision": 1,
                },
            }
            plan_path.write_text(json.dumps(plan_data), encoding="utf-8")
        errors = validate(directory / "workflow.json")
        if expected_pass and errors:
            raise AssertionError(f"{name}: expected pass, got {errors}")
        if not expected_pass and not errors:
            raise AssertionError(f"{name}: expected failure, got no errors")


def main() -> int:
    run_case("task review stage", "TASK_REVIEW", "review", True)
    run_case("waiting G4 stage", "WAIT_G4", "review", True)
    run_case("implementation after G4", "IMPLEMENTING", "approved", True)
    run_case("implementation without G4 approval", "IMPLEMENTING", "approved", False, approve_g4=False)
    run_case("wrong plan state at G4", "WAIT_G4", "approved", False)
    run_case("missing task plan", "WAIT_G4", "review", False, bad_path="missing.json")
    run_case("path traversal", "WAIT_G4", "review", False, bad_path="../task-plan.json")
    run_case("non-canonical task plan filename", "WAIT_G4", "review", False, bad_path="plans/current.json")

    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        workflow = base_workflow("WAIT_G4", "review")
        workflow["security_impact_level"] = "SI-2"
        workflow["security_assessment"] = {"status": "screened", "artifact": "", "unresolved": []}
        (directory / "workflow.json").write_text(json.dumps(workflow), encoding="utf-8")
        (directory / "task-plan.json").write_text(json.dumps({"status": "review", "feature_id": "FEATURE-TEST-001", "plan_version": 1}), encoding="utf-8")
        errors = validate(directory / "workflow.json")
        if not any("requires a reviewed security assessment" in error for error in errors):
            raise AssertionError(f"SI-2 must require reviewed assessment, got {errors}")

    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        workflow = base_workflow("WAIT_G4", "review")
        workflow["security_impact_level"] = "TBD"
        (directory / "workflow.json").write_text(json.dumps(workflow), encoding="utf-8")
        (directory / "task-plan.json").write_text(json.dumps({"status": "review", "feature_id": "FEATURE-TEST-001", "plan_version": 1}), encoding="utf-8")
        errors = validate(directory / "workflow.json")
        if not any("security_impact_level must be classified" in error for error in errors):
            raise AssertionError(f"missing security classification should fail, got {errors}")
    print("[PASS] Feature workflow/task-plan coupling regression tests (10 cases).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
