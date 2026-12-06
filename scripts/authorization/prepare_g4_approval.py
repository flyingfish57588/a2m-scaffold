#!/usr/bin/env python3
"""Prepare an unsigned G4 approval payload; a human approver must complete and sign it."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from validate_g4_changes import task_plan_digest, traceability_scope_digest

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-item", required=True, help="repository-relative work-item directory")
    parser.add_argument("--traceability", required=True, help="repository-relative formal traceability JSON")
    parser.add_argument("--output", help="output path; defaults to <work-item>/g4-approval.json")
    args = parser.parse_args()

    work_dir = (ROOT / args.work_item).resolve()
    trace_path = (ROOT / args.traceability).resolve()
    try:
        work_dir.relative_to(ROOT)
        trace_path.relative_to(ROOT)
    except ValueError:
        print("[FAIL] work-item and traceability paths must remain inside repository", file=sys.stderr)
        return 1

    plan_path = work_dir / "task-plan.json"
    workflow_path = work_dir / "workflow.json"
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[FAIL] cannot read G4 inputs: {exc}", file=sys.stderr)
        return 1

    output = (ROOT / args.output).resolve() if args.output else work_dir / "g4-approval.json"
    try:
        output.relative_to(work_dir)
    except ValueError:
        print("[FAIL] G4 approval output must be inside the current work-item directory", file=sys.stderr)
        return 1
    if output.exists():
        print(f"[FAIL] refusing to overwrite existing approval artifact: {output.relative_to(ROOT)}", file=sys.stderr)
        return 1

    expected_path = output.relative_to(ROOT).as_posix()
    plan_approval = plan.get("approval", {})
    if plan_approval.get("approval_artifact") != expected_path:
        print("[FAIL] task-plan approval.approval_artifact must point to the output path", file=sys.stderr)
        return 1
    if plan.get("feature_id") != trace.get("feature_id") or plan.get("feature_id") != workflow.get("task_id"):
        print("[FAIL] Feature ID mismatch among workflow, task plan and traceability", file=sys.stderr)
        return 1
    if trace.get("sources", {}).get("task_plan") != plan_path.relative_to(ROOT).as_posix():
        print("[FAIL] traceability sources.task_plan must point to this task-plan.json", file=sys.stderr)
        return 1

    tasks = plan.get("tasks", [])
    authorized_tasks = sorted(task.get("id") for task in tasks if isinstance(task, dict) and task.get("allowed_paths"))
    allowed_paths = sorted({path for task in tasks if isinstance(task, dict) for path in task.get("allowed_paths", [])})
    payload = {
        "schema_version": "1.0",
        "approval_id": f"G4-{plan['feature_id']}-{plan.get('plan_version', 0)}",
        "feature_id": plan["feature_id"],
        "task_plan_path": plan_path.relative_to(ROOT).as_posix(),
        "plan_version": plan.get("plan_version"),
        "task_plan_sha256": task_plan_digest(plan),
        "traceability_path": trace_path.relative_to(ROOT).as_posix(),
        "traceability_revision": trace.get("baseline_revision"),
        "traceability_scope_sha256": traceability_scope_digest(trace),
        "authorized_task_ids": authorized_tasks,
        "allowed_paths": allowed_paths,
        "approved_scope": plan_approval.get("approved_scope", ""),
        "approved_by": "",
        "approved_by_fingerprint": "",
        "approved_at": "",
        "expires_at": "",
        "status": "pending",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[PASS] Unsigned G4 approval draft created: {output.relative_to(ROOT)}")
    print("[IMPORTANT] This is NOT an approval. A human must review the scope, fill signer/timestamps, set status=approved, and create the detached GPG signature.")
    print(f"[NEXT] gpg --armor --detach-sign --output '{output.relative_to(ROOT)}.asc' '{output.relative_to(ROOT)}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
