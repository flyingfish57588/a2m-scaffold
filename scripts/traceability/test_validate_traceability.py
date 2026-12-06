#!/usr/bin/env python3
"""Regression tests for requirement-to-delivery traceability validation."""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

from validate_traceability import validate, validate_all


def fixture(root: Path, stage: str = "design") -> Path:
    (root / "docs/features/demo").mkdir(parents=True, exist_ok=True)
    (root / "harness/work-items/WORK-001").mkdir(parents=True, exist_ok=True)
    (root / "crates/demo/src").mkdir(parents=True, exist_ok=True)
    (root / "crates/demo/tests").mkdir(parents=True, exist_ok=True)

    (root / "docs/features/demo/01-requirements.md").write_text(
        "# Requirements\nREQ-001: account can be created\n| AC-001 | REQ-001 | Given valid input | When created | Then persisted | MUST | TC-001 |\n",
        encoding="utf-8",
    )
    (root / "docs/features/demo/03-capabilities.md").write_text(
        "| Capability ID | Domain | Function | Responsibility | Layer | Owner | Requirement IDs | Acceptance IDs | Source | Scope | Priority | Risk |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|\n"
        "| CAP-001 | Account | Create | Create account | Business | bc-demo | REQ-001 | AC-001 | user | MUST | P0 | none |\n",
        encoding="utf-8",
    )
    (root / "docs/features/demo/05-design.md").write_text("# DSN-001 Account creation design\n", encoding="utf-8")
    (root / "docs/features/demo/08-tests.md").write_text(
        "| TC-001 | REQ-001 | AC-001 | CAP-001 | Unit | valid create | cargo test |\n", encoding="utf-8"
    )
    (root / "crates/demo/src/account.rs").write_text("pub fn create_account() {}\n", encoding="utf-8")
    (root / "crates/demo/tests/account.rs").write_text(
        "// Traceability: TC-001\n#[test]\nfn creates_account_for_valid_input() {}\n", encoding="utf-8"
    )

    task_plan = {
        "schema_version": "1.0", "feature_id": "FEATURE-DEMO-001", "plan_version": 1,
        "status": "review" if stage == "planning" else "completed",
        "approval": {"approved_by": "user", "approved_at": "2026-12-06", "approved_scope": "demo", "approval_artifact": "docs/features/demo/01-requirements.md", "approved_traceability_revision": 1},
        "work_packages": [{"id": "WP-001", "title": "Create account", "objective": "Create account", "deliverables": ["account"], "exit_criteria": ["tests pass"], "task_ids": ["TASK-001"]}],
        "tasks": [{
            "id": "TASK-001", "work_package_id": "WP-001", "primary_owner": "crates/demo", "title": "Create account",
            "objective": "Create a valid account", "scope": {"in_scope": ["create"], "out_of_scope": ["delete"]},
            "crates": ["bc-demo"], "depends_on": [], "inputs": ["DSN-001"], "outputs": ["account implementation"],
            "acceptance_criteria": ["AC-001"], "test_ids": ["TC-001"], "risk": "L1", "size": "S",
            "exclusive_resources": ["file:crates/demo/src/account.rs"], "state": "PLANNED" if stage == "planning" else "DONE",
            "blocked_reasons": [], "attempts": 1, "completed_at": "2026-12-06" if stage != "planning" else "",
            "evidence": ["EV-001"] if stage != "planning" else [], "size_rationale": "", "cancellation_reason": ""
        }],
        "execution_waves": [["TASK-001"]], "change_log": []
    }
    (root / "harness/work-items/WORK-001/task-plan.json").write_text(json.dumps(task_plan), encoding="utf-8")

    manifest = {
        "schema_version": "1.0", "feature_id": "FEATURE-DEMO-001", "stage": stage, "baseline_revision": 1,
        "sources": {
            "requirements": "docs/features/demo/01-requirements.md",
            "capabilities": "docs/features/demo/03-capabilities.md",
            "design": ["docs/features/demo/05-design.md"],
            "tests": "docs/features/demo/08-tests.md",
            "task_plan": "harness/work-items/WORK-001/task-plan.json" if stage != "design" else ""
        },
        "links": [{
            "trace_id": "TRACE-001", "requirement_id": "REQ-001", "acceptance_criteria_id": "AC-001",
            "capability_ids": ["CAP-001"], "design_ids": ["DSN-001"],
            "task_ids": ["TASK-001"] if stage != "design" else [], "test_ids": ["TC-001"],
            "implementation_refs": {"source": [], "tests": []}, "evidence_ids": []
        }],
        "evidence": []
    }
    if stage == "final":
        manifest["links"][0]["implementation_refs"] = {
            "source": [{"path": "crates/demo/src/account.rs", "symbol": "create_account"}],
            "tests": [{"path": "crates/demo/tests/account.rs", "test_name": "creates_account_for_valid_input", "test_id": "TC-001"}]
        }
        manifest["links"][0]["evidence_ids"] = ["EV-001"]
        manifest["evidence"] = [{
            "id": "EV-001", "task_id": "TASK-001", "test_id": "TC-001", "kind": "test-run", "status": "passed",
            "command": "cargo test -p bc-demo", "executed_at": "2026-12-06T10:00:00-08:00", "commit": "abc123",
            "artifact_path": "docs/features/demo/11-verification.md"
        }]
        (root / "docs/features/demo/11-verification.md").write_text("EV-001: cargo test -p bc-demo passed\n", encoding="utf-8")
        task_plan["status"] = "completed"
        (root / "harness/work-items/WORK-001/task-plan.json").write_text(json.dumps(task_plan), encoding="utf-8")
    path = root / "docs/features/demo/10-需求交付追踪.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def expect(name: str, errors: list[str], should_pass: bool, fragment: str = "") -> None:
    if should_pass and errors:
        raise AssertionError(f"{name}: expected pass, got {errors}")
    if not should_pass and not errors:
        raise AssertionError(f"{name}: expected failure, got no errors")
    if fragment and not any(fragment in error for error in errors):
        raise AssertionError(f"{name}: expected {fragment!r}, got {errors}")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "design")
        errors, _ = validate(manifest, root=root)
        expect("design baseline", errors, True)

        manifest = fixture(root, "planning")
        errors, _ = validate(manifest, root=root)
        expect("planning links tasks and test allocations", errors, True)

        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["links"][0]["task_ids"] = ["TASK-999"]
        manifest.write_text(json.dumps(data), encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("unknown task", errors, False, "unknown task")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "final")
        errors, _ = validate(manifest, root=root)
        expect("complete delivery chain", errors, True)

        data = json.loads(manifest.read_text(encoding="utf-8"))
        (root / "crates/demo/tests/account.rs").write_text("#[test]\nfn creates_account_for_valid_input() {}\n", encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("missing test trace marker", errors, False, "must include trace marker")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "final")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["evidence"][0]["status"] = "not_run"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("not-run evidence cannot pass final", errors, False, "requires passed or explicitly approved waived evidence")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "design")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["links"][0]["acceptance_criteria_id"] = "AC-999"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("undefined acceptance criterion", errors, False, "not defined")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "planning")
        plan_path = root / "harness/work-items/WORK-001/task-plan.json"
        data = json.loads(plan_path.read_text(encoding="utf-8"))
        data["tasks"][0]["test_ids"] = []
        plan_path.write_text(json.dumps(data), encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("task test allocation mismatch", errors, False, "omits traceability tests")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "final")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["evidence"][0]["executed_at"] = "2026-12-06T10:00:00"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("timezone is mandatory", errors, False, "explicit timezone offset")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "design")
        capability_path = root / "docs/features/demo/03-capabilities.md"
        text = capability_path.read_text(encoding="utf-8").replace("| user | MUST |", "| user | TBD |")
        capability_path.write_text(text, encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("unresolved capability blocks G3", errors, False, "unresolved TBD capabilities")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "final")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        evidence = data["evidence"][0]
        evidence["status"] = "waived"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("waiver requires approval metadata", errors, False, "requires waiver_reason")
        evidence.update({
            "waiver_reason": "External provider sandbox unavailable; manual evidence approved",
            "approved_by": "project-owner",
            "approved_at": "2026-12-06T12:00:00-08:00",
            "approval_artifact": "docs/features/demo/11-verification.md",
        })
        manifest.write_text(json.dumps(data), encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("approved waiver is accepted distinctly from test pass", errors, True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "final")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        orphan = copy.deepcopy(data["evidence"][0])
        orphan["id"] = "EV-002"
        data["evidence"].append(orphan)
        manifest.write_text(json.dumps(data), encoding="utf-8")
        errors, _ = validate(manifest, root=root)
        expect("orphan evidence is rejected", errors, False, "unlinked evidence records are not allowed")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "design")
        errors, reports = validate_all(root)
        expect("repository-wide scan of design manifest", errors, True)
        if len(reports) != 1 or reports[0].get("feature_id") != "FEATURE-DEMO-001":
            raise AssertionError(f"repository-wide scan did not report the Feature: {reports}")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest = fixture(root, "planning")
        errors, reports = validate_all(root)
        expect("planning manifest requires matching workflow", errors, False, "requires exactly one matching")
        work_dir = root / "harness/work-items/WORK-001"
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "workflow.json").write_text(json.dumps({
            "workflow_id": "FEATURE-DEMO-001", "task_id": "FEATURE-DEMO-001", "current_state": "TASK_REVIEW", "resume_state": ""
        }), encoding="utf-8")
        errors, reports = validate_all(root)
        expect("planning manifest stage matches workflow", errors, True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        fixture(root, "final")
        work_dir = root / "harness/work-items/WORK-001"
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "workflow.json").write_text(json.dumps({
            "workflow_id": "FEATURE-DEMO-001", "task_id": "FEATURE-DEMO-001", "current_state": "IMPLEMENTING", "resume_state": ""
        }), encoding="utf-8")
        errors, _ = validate_all(root)
        expect("stale final stage is rejected while workflow is implementing", errors, False, "conflicts with workflow state")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "docs/features").mkdir(parents=True)
        errors, reports = validate_all(root)
        expect("empty repository-wide Feature scan", errors, True)
        if reports:
            raise AssertionError(f"empty scan unexpectedly produced reports: {reports}")

    print("[PASS] Traceability validator regression tests (15 cases, including --all scan).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
