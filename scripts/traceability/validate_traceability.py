#!/usr/bin/env python3
"""Validate feature traceability from requirement/acceptance through design, task, test, code and evidence."""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ID_PATTERNS = {
    "requirement_id": re.compile(r"\bREQ-\d{3,}\b"),
    "acceptance_criteria_id": re.compile(r"\bAC-\d{3,}\b"),
    "capability_id": re.compile(r"\bCAP-\d{3,}\b"),
    "design_id": re.compile(r"\bDSN-\d{3,}\b"),
    "test_id": re.compile(r"\bTC-\d{3,}\b"),
    "task_id": re.compile(r"\bTASK-\d{3,}\b"),
    "trace_id": re.compile(r"\bTRACE-\d{3,}\b"),
    "evidence_id": re.compile(r"\bEV-\d{3,}\b"),
}
STAGES = {"design", "planning", "implementation", "final"}
TASK_STATES = {"PLANNED", "READY", "IN_PROGRESS", "BLOCKED", "REVIEW", "DONE", "CANCELLED"}


def _is_nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _list_of_strings(value: Any, *, allow_empty: bool = True) -> bool:
    return isinstance(value, list) and (allow_empty or bool(value)) and all(_is_nonempty(item) for item in value)


def _repo_path(root: Path, value: Any, label: str, errors: list[str], *, required: bool = True) -> Path | None:
    if value in (None, "") and not required:
        return None
    if not _is_nonempty(value):
        errors.append(f"{label} must be a non-empty repository-relative path")
        return None
    candidate = Path(value)
    if candidate.is_absolute():
        errors.append(f"{label} must be repository-relative: {value}")
        return None
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError:
        errors.append(f"{label} escapes repository root: {value}")
        return None
    if not resolved.is_file():
        errors.append(f"{label} does not exist: {value}")
        return None
    return resolved


def _read_text(path: Path | None) -> str:
    if path is None:
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _ids(text: str, pattern: re.Pattern[str]) -> set[str]:
    return set(pattern.findall(text))


def _as_string_list(value: Any, label: str, errors: list[str], *, allow_empty: bool = False) -> list[str]:
    if not _list_of_strings(value, allow_empty=allow_empty):
        errors.append(f"{label} must be an array of non-empty strings" + (" (may be empty)" if allow_empty else ""))
        return []
    return value


def _same_line_contains(text: str, identifiers: list[str]) -> bool:
    """Require all identifiers to appear together in one authoritative record line."""
    if not identifiers:
        return True
    return any(all(identifier in line for identifier in identifiers) for line in text.splitlines())


def _capability_scope_ids(text: str) -> tuple[set[str], set[str], set[str]]:
    """Return MUST/SHOULD, OUT and unresolved TBD capability identifiers."""
    required: set[str] = set()
    out: set[str] = set()
    tbd: set[str] = set()
    for line in text.splitlines():
        if "CAP-" not in line or "|" not in line:
            continue
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if not cells or not re.fullmatch(r"CAP-\d{3,}", cells[0]):
            continue
        # Template column order: ID, domain, function, responsibility, layer, owner, REQ IDs, AC IDs, source, scope, priority, risk.
        scope = cells[9].upper() if len(cells) > 9 else ""
        if scope in {"MUST", "SHOULD"}:
            required.add(cells[0])
        elif scope == "OUT":
            out.add(cells[0])
        elif scope == "TBD":
            tbd.add(cells[0])
    return required, out, tbd


def validate(manifest_path: Path, stage_override: str | None = None, root: Path = ROOT) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{manifest_path}: invalid JSON: {exc}"], {"warnings": warnings}
    if not isinstance(manifest, dict):
        return ["traceability manifest root must be a JSON object"], {"warnings": warnings}

    if manifest.get("schema_version") != "1.0":
        errors.append("schema_version must be '1.0'")
    baseline_revision = manifest.get("baseline_revision")
    if not isinstance(baseline_revision, int) or baseline_revision < 1:
        errors.append("baseline_revision must be an integer >= 1")
    if not _is_nonempty(manifest.get("feature_id")):
        errors.append("feature_id must be non-empty")
    stage = stage_override or manifest.get("stage")
    if stage not in STAGES:
        errors.append(f"stage must be one of {sorted(STAGES)}")
        stage = "design"

    sources = manifest.get("sources")
    if not isinstance(sources, dict):
        errors.append("sources must be an object")
        sources = {}

    source_paths: dict[str, Path | None] = {}
    source_paths["requirements"] = _repo_path(root, sources.get("requirements"), "sources.requirements", errors)
    source_paths["capabilities"] = _repo_path(root, sources.get("capabilities"), "sources.capabilities", errors)
    source_paths["tests"] = _repo_path(root, sources.get("tests"), "sources.tests", errors)
    design_values = sources.get("design")
    if not _list_of_strings(design_values, allow_empty=False):
        errors.append("sources.design must be a non-empty array of repository-relative paths")
        design_values = []
    design_paths = [_repo_path(root, item, f"sources.design[{i}]", errors) for i, item in enumerate(design_values)]
    if stage in {"planning", "implementation", "final"}:
        source_paths["task_plan"] = _repo_path(root, sources.get("task_plan"), "sources.task_plan", errors)
    else:
        source_paths["task_plan"] = _repo_path(root, sources.get("task_plan"), "sources.task_plan", errors, required=False)

    source_texts = {
        "requirements": _read_text(source_paths["requirements"]),
        "capabilities": _read_text(source_paths["capabilities"]),
        "tests": _read_text(source_paths["tests"]),
        "design": "\n".join(_read_text(path) for path in design_paths if path),
    }
    definitions = {
        "requirement_id": _ids(source_texts["requirements"], ID_PATTERNS["requirement_id"]),
        "acceptance_criteria_id": _ids(source_texts["requirements"], ID_PATTERNS["acceptance_criteria_id"]),
        "capability_id": _ids(source_texts["capabilities"], ID_PATTERNS["capability_id"]),
        "design_id": _ids(source_texts["design"], ID_PATTERNS["design_id"]),
        "test_id": _ids(source_texts["tests"], ID_PATTERNS["test_id"]),
    }
    for name, found in definitions.items():
        if not found:
            errors.append(f"no {name} identifiers found in its authoritative document")

    links = manifest.get("links")
    if not isinstance(links, list) or not links:
        errors.append("links must be a non-empty array")
        links = []

    used: dict[str, set[str]] = {name: set() for name in ID_PATTERNS}
    trace_ids: set[str] = set()
    task_test_refs: dict[str, set[str]] = {}
    link_rows: list[dict[str, Any]] = []
    for index, link in enumerate(links):
        label = f"links[{index}]"
        if not isinstance(link, dict):
            errors.append(f"{label} must be an object")
            continue
        trace_id = link.get("trace_id")
        if not _is_nonempty(trace_id) or not ID_PATTERNS["trace_id"].fullmatch(str(trace_id)):
            errors.append(f"{label}.trace_id must match TRACE-NNN")
        elif trace_id in trace_ids:
            errors.append(f"duplicate trace_id: {trace_id}")
        else:
            trace_ids.add(trace_id)

        scalar_fields = ("requirement_id", "acceptance_criteria_id")
        for field in scalar_fields:
            value = link.get(field)
            if not _is_nonempty(value) or not ID_PATTERNS[field].fullmatch(str(value)):
                errors.append(f"{label}.{field} must contain a valid identifier")
            else:
                used[field].add(value)
                if value not in definitions[field]:
                    errors.append(f"{label}.{field} {value} is not defined in its authoritative document")

        array_fields = ("capability_ids", "design_ids", "task_ids", "test_ids", "evidence_ids")
        normalized: dict[str, list[str]] = {}
        for field in array_fields:
            allow_empty = (field == "evidence_ids" and stage != "final") or (field == "task_ids" and stage == "design")
            values = _as_string_list(link.get(field), f"{label}.{field}", errors, allow_empty=allow_empty)
            normalized[field] = values
            key = {
                "capability_ids": "capability_id",
                "design_ids": "design_id",
                "task_ids": "task_id",
                "test_ids": "test_id",
                "evidence_ids": "evidence_id",
            }[field]
            for value in values:
                if not ID_PATTERNS[key].fullmatch(value):
                    errors.append(f"{label}.{field} contains invalid identifier {value!r}")
                used[key].add(value)
                if key in definitions and value not in definitions[key]:
                    errors.append(f"{label}.{field} {value} is not defined in its authoritative document")

        for required_field in ("capability_ids", "design_ids", "test_ids"):
            if not normalized.get(required_field):
                errors.append(f"{label}.{required_field} must contain at least one identifier to complete the design/test chain")
        if stage in {"planning", "implementation", "final"} and not normalized.get("task_ids"):
            errors.append(f"{label}.task_ids must contain at least one task from planning onward")

        implementation = link.get("implementation_refs", {})
        if not isinstance(implementation, dict):
            errors.append(f"{label}.implementation_refs must be an object")
            implementation = {}
        source_refs = implementation.get("source", [])
        test_refs = implementation.get("tests", [])
        if not isinstance(source_refs, list) or not isinstance(test_refs, list):
            errors.append(f"{label}.implementation_refs.source/tests must be arrays")
            source_refs, test_refs = [], []
        if stage in {"implementation", "final"}:
            task_states = {}
            if source_paths["task_plan"]:
                try:
                    current_plan = json.loads(source_paths["task_plan"].read_text(encoding="utf-8"))
                    task_states = {task.get("id"): task.get("state") for task in current_plan.get("tasks", []) if isinstance(task, dict)}
                except Exception:
                    task_states = {}
            linked_done = any(task_states.get(task_id) == "DONE" for task_id in normalized.get("task_ids", []))
            if stage == "final" or linked_done:
                if not source_refs:
                    errors.append(f"{label} requires implementation_refs.source for implemented trace links")
                if not test_refs:
                    errors.append(f"{label} requires implementation_refs.tests for implemented trace links")
        for ref_index, ref in enumerate(source_refs):
            if not isinstance(ref, dict):
                errors.append(f"{label}.implementation_refs.source[{ref_index}] must be an object")
                continue
            source_path = _repo_path(root, ref.get("path"), f"{label}.implementation_refs.source[{ref_index}].path", errors, required=(stage in {"implementation", "final"}))
            if not _is_nonempty(ref.get("symbol")):
                errors.append(f"{label}.implementation_refs.source[{ref_index}].symbol must be non-empty")
            elif source_path and ref["symbol"] not in _read_text(source_path):
                errors.append(f"{label}: source symbol {ref['symbol']!r} not found in {ref.get('path')}")
        requirement_id = link.get("requirement_id")
        acceptance_id = link.get("acceptance_criteria_id")
        if _is_nonempty(requirement_id) and _is_nonempty(acceptance_id):
            if not _same_line_contains(source_texts["requirements"], [requirement_id, acceptance_id]):
                errors.append(f"{label}: requirement and acceptance IDs must be associated in the same requirement-spec record")
            for capability_id in normalized.get("capability_ids", []):
                if not _same_line_contains(source_texts["capabilities"], [capability_id, requirement_id, acceptance_id]):
                    errors.append(f"{label}: capability {capability_id} must explicitly reference {requirement_id} and {acceptance_id} in the capability catalog")
            for test_id in normalized.get("test_ids", []):
                if not _same_line_contains(source_texts["tests"], [test_id, requirement_id, acceptance_id]) or not any(
                    _same_line_contains(source_texts["tests"], [test_id, capability_id]) for capability_id in normalized.get("capability_ids", [])
                ):
                    errors.append(f"{label}: test {test_id} must explicitly reference its requirement, acceptance and capability in the test specification")

        expected_test_ids = set(normalized.get("test_ids", []))
        mapped_test_ids: set[str] = set()
        for ref_index, ref in enumerate(test_refs):
            if not isinstance(ref, dict):
                errors.append(f"{label}.implementation_refs.tests[{ref_index}] must be an object")
                continue
            test_id = ref.get("test_id")
            if not _is_nonempty(test_id) or test_id not in expected_test_ids:
                errors.append(f"{label}.implementation_refs.tests[{ref_index}].test_id must reference one of this trace row's test_ids")
                continue
            mapped_test_ids.add(test_id)
            test_path = _repo_path(root, ref.get("path"), f"{label}.implementation_refs.tests[{ref_index}].path", errors, required=(stage in {"implementation", "final"}))
            if not _is_nonempty(ref.get("test_name")):
                errors.append(f"{label}.implementation_refs.tests[{ref_index}].test_name must be non-empty")
            if test_path:
                text = _read_text(test_path)
                if test_id not in text:
                    errors.append(f"{label}: test file {ref.get('path')} must include trace marker {test_id}")
                test_name = ref.get("test_name", "")
                if _is_nonempty(test_name) and test_name not in text:
                    errors.append(f"{label}: test name {test_name!r} not found in {ref.get('path')}")
        if stage == "final" and expected_test_ids - mapped_test_ids:
            errors.append(f"{label} has test_ids without implementation test references: {sorted(expected_test_ids - mapped_test_ids)}")

        link_rows.append({**normalized, "requirement_id": link.get("requirement_id"), "acceptance_criteria_id": link.get("acceptance_criteria_id"), "trace_id": trace_id})
        for task_id in normalized.get("task_ids", []):
            task_test_refs.setdefault(task_id, set()).update(normalized.get("test_ids", []))

    # Full coverage: all requirements, acceptance criteria, designs and tests must be traced.
    for key in ("requirement_id", "acceptance_criteria_id", "design_id", "test_id"):
        missing = sorted(definitions.get(key, set()) - used.get(key, set()))
        if missing:
            errors.append(f"untraced {key} definitions: {', '.join(missing)}")
    required_caps, out_caps, tbd_caps = _capability_scope_ids(source_texts["capabilities"])
    missing_caps = sorted(required_caps - used["capability_id"])
    if missing_caps:
        errors.append(f"untraced MUST/SHOULD capabilities: {', '.join(missing_caps)}")
    wrongly_traced_out = sorted(out_caps & used["capability_id"])
    if wrongly_traced_out:
        errors.append(f"OUT-of-scope capabilities must not map to implementation: {', '.join(wrongly_traced_out)}")
    if stage in {"design", "planning", "implementation", "final"} and tbd_caps:
        errors.append(f"unresolved TBD capabilities must be decided before G3: {', '.join(sorted(tbd_caps))}")
    if stage in {"planning", "implementation", "final"} and used["task_id"] == set():
        errors.append(f"stage={stage} requires task links")

    # Validate task plan and ensure the Task -> Test references agree with the trace matrix.
    plan: dict[str, Any] = {}
    plan_tasks: dict[str, dict[str, Any]] = {}
    plan_path = source_paths.get("task_plan")
    if plan_path:
        try:
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            if plan.get("feature_id") != manifest.get("feature_id"):
                errors.append("task plan feature_id does not match traceability manifest")
            plan_tasks = {task.get("id"): task for task in plan.get("tasks", []) if isinstance(task, dict) and _is_nonempty(task.get("id"))}
        except Exception as exc:
            errors.append(f"cannot read task plan: {exc}")
    if stage in {"planning", "implementation", "final"} and plan_path:
        for task_id in used["task_id"]:
            if task_id not in plan_tasks:
                errors.append(f"traceability references unknown task {task_id}")
                continue
            assigned_values = plan_tasks[task_id].get("test_ids", [])
            assigned = set(assigned_values) if isinstance(assigned_values, list) else set()
            expected_for_task = task_test_refs.get(task_id, set())
            missing_for_task = expected_for_task - assigned
            extra_tc_for_task = {value for value in assigned if isinstance(value, str) and ID_PATTERNS["test_id"].fullmatch(value)} - expected_for_task
            if missing_for_task:
                errors.append(f"task {task_id}.test_ids omits traceability tests: {sorted(missing_for_task)}")
            if extra_tc_for_task:
                errors.append(f"task {task_id}.test_ids has TC IDs not mapped to that task in traceability: {sorted(extra_tc_for_task)}")
        untraced_tasks = sorted(set(plan_tasks) - used["task_id"])
        if untraced_tasks:
            errors.append(f"task plan contains tasks without requirement-to-test trace links: {', '.join(untraced_tasks)}")
        for task_id, task in plan_tasks.items():
            if task.get("state") not in TASK_STATES:
                errors.append(f"task {task_id} has invalid state in task plan")
        if stage == "implementation" and plan.get("status") not in {"approved", "in_progress", "blocked"}:
            errors.append("implementation stage requires task plan status approved/in_progress/blocked")
        if stage in {"implementation", "final"}:
            approved_trace_revision = plan.get("approval", {}).get("approved_traceability_revision") if isinstance(plan.get("approval"), dict) else None
            if approved_trace_revision != baseline_revision:
                errors.append(f"task-plan approved_traceability_revision {approved_trace_revision!r} must match traceability baseline_revision {baseline_revision!r}")
        if stage == "final":
            if plan.get("status") != "completed":
                errors.append("final stage requires task plan status completed")
            incomplete = sorted(task_id for task_id, task in plan_tasks.items() if task.get("state") != "DONE")
            if incomplete:
                errors.append(f"final stage requires all tasks DONE: {', '.join(incomplete)}")

    # Evidence references and records.
    evidence_items = manifest.get("evidence", [])
    if not isinstance(evidence_items, list):
        errors.append("evidence must be an array")
        evidence_items = []
    evidence_by_id: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(evidence_items):
        label = f"evidence[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{label} must be an object")
            continue
        evidence_id = item.get("id")
        if not _is_nonempty(evidence_id) or not ID_PATTERNS["evidence_id"].fullmatch(str(evidence_id)):
            errors.append(f"{label}.id must match EV-NNN")
            continue
        if evidence_id in evidence_by_id:
            errors.append(f"duplicate evidence id {evidence_id}")
        evidence_by_id[evidence_id] = item
        for key in ("task_id", "test_id", "kind", "status", "command", "executed_at", "commit", "artifact_path"):
            if not _is_nonempty(item.get(key)):
                errors.append(f"{label}.{key} must be non-empty")
        if item.get("status") not in {"passed", "failed", "not_run", "blocked", "waived"}:
            errors.append(f"{label}.status has invalid value {item.get('status')!r}")
        if item.get("status") == "waived":
            for waiver_field in ("waiver_reason", "approved_by", "approved_at", "approval_artifact"):
                if not _is_nonempty(item.get(waiver_field)):
                    errors.append(f"{label}.status=waived requires {waiver_field}")
            approval_artifact = item.get("approval_artifact")
            if _is_nonempty(approval_artifact):
                _repo_path(root, approval_artifact, f"{label}.approval_artifact", errors, required=True)
            try:
                approved_at = datetime.fromisoformat(str(item.get("approved_at", "")).replace("Z", "+00:00"))
                if approved_at.tzinfo is None or approved_at.utcoffset() is None:
                    errors.append(f"{label}.approved_at must include an explicit timezone offset")
            except ValueError:
                errors.append(f"{label}.approved_at must be ISO-8601 with timezone")
        try:
            executed_at = datetime.fromisoformat(str(item.get("executed_at", "")).replace("Z", "+00:00"))
            if executed_at.tzinfo is None or executed_at.utcoffset() is None:
                errors.append(f"{label}.executed_at must include an explicit timezone offset")
        except ValueError:
            errors.append(f"{label}.executed_at must be ISO-8601 with timezone")
        artifact = _repo_path(root, item.get("artifact_path"), f"{label}.artifact_path", errors, required=(stage == "final"))
        if artifact and evidence_id not in _read_text(artifact):
            warnings.append(f"{label}: artifact does not visibly mention {evidence_id}; confirm report links the evidence")
        if item.get("task_id") not in plan_tasks and stage in {"planning", "implementation", "final"}:
            errors.append(f"{label}.task_id is not present in task plan")
        if not ID_PATTERNS["test_id"].fullmatch(str(item.get("test_id", ""))):
            errors.append(f"{label}.test_id must match TC-NNN")
        elif item.get("test_id") not in definitions["test_id"]:
            errors.append(f"{label}.test_id is not defined in test specification")

    for link in link_rows:
        for evidence_id in link.get("evidence_ids", []):
            item = evidence_by_id.get(evidence_id)
            if not item:
                errors.append(f"{link.get('trace_id')} references unknown evidence {evidence_id}")
                continue
            if item.get("task_id") not in link.get("task_ids", []):
                errors.append(f"{evidence_id} task_id is not linked by {link.get('trace_id')}")
            if item.get("test_id") not in link.get("test_ids", []):
                errors.append(f"{evidence_id} test_id is not linked by {link.get('trace_id')}")
            if stage == "final" and item.get("status") not in {"passed", "waived"}:
                errors.append(f"final stage requires passed or explicitly approved waived evidence; {evidence_id} is {item.get('status')}")
    for link in link_rows:
        if stage == "final" and not link.get("evidence_ids"):
            errors.append(f"{link.get('trace_id')} has no evidence_ids")

    if stage == "final":
        used_evidence = {e for link in link_rows for e in link.get("evidence_ids", [])}
        missing_evidence = sorted(set(evidence_by_id) - used_evidence)
        if missing_evidence:
            errors.append(f"unlinked evidence records are not allowed at final stage: {', '.join(missing_evidence)}")

    report = {
        "feature_id": manifest.get("feature_id"),
        "stage": stage,
        "trace_rows": len(link_rows),
        "requirements_covered": len(used["requirement_id"]),
        "acceptance_criteria_covered": len(used["acceptance_criteria_id"]),
        "capabilities_covered": len(used["capability_id"]),
        "design_items_covered": len(used["design_id"]),
        "tests_covered": len(used["test_id"]),
        "tasks_covered": len(used["task_id"]),
        "evidence_records": len(evidence_by_id),
        "warnings": warnings,
    }
    return errors, report



WORKFLOW_STAGE_STATES = {
    "design": {"DESIGN_PACKAGE", "TEST_SPECIFICATION", "DESIGN_REVIEW", "WAIT_G3", "TASK_PLANNING", "TASK_REVIEW"},
    "planning": {"TASK_PLANNING", "TASK_REVIEW", "IMPLEMENTATION_READY", "WAIT_G4"},
    "implementation": {"IMPLEMENTING", "VERIFYING"},
    "final": {"ACCEPTED"},
}


def validate_all(root: Path = ROOT) -> tuple[list[str], list[dict[str, Any]]]:
    """Scan every formal Feature traceability manifest and validate its declared lifecycle stage."""
    root = root.resolve()
    errors: list[str] = []
    reports: list[dict[str, Any]] = []
    manifests = sorted((root / "docs" / "features").glob("*/10-需求交付追踪.json"))
    seen_features: set[str] = set()
    workflow_index: dict[str, list[tuple[Path, dict[str, Any]]]] = {}
    for workflow_path in sorted((root / "harness" / "work-items").glob("*/workflow.json")):
        try:
            workflow = json.loads(workflow_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{workflow_path.relative_to(root)}: invalid workflow JSON while scanning Feature manifests: {exc}")
            continue
        if isinstance(workflow, dict):
            identifiers = {workflow.get("task_id"), workflow.get("workflow_id")}
            for feature_id in identifiers:
                if _is_nonempty(feature_id):
                    workflow_index.setdefault(feature_id, []).append((workflow_path, workflow))

    for manifest_path in manifests:
        relative = manifest_path.relative_to(root).as_posix()
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{relative}: invalid traceability JSON: {exc}")
            continue
        if not isinstance(manifest, dict):
            errors.append(f"{relative}: traceability manifest root must be an object")
            continue
        feature_id = manifest.get("feature_id")
        if not _is_nonempty(feature_id):
            errors.append(f"{relative}: feature_id is required for repository-wide traceability scan")
            continue
        if feature_id in seen_features:
            errors.append(f"{relative}: duplicate Feature traceability manifest for {feature_id}")
        seen_features.add(feature_id)
        stage = manifest.get("stage")
        if stage not in STAGES:
            errors.append(f"{relative}: invalid lifecycle stage {stage!r}")
            continue

        matches = workflow_index.get(feature_id, [])
        workflow: dict[str, Any] | None = None
        workflow_path: Path | None = None
        if len(matches) > 1:
            errors.append(f"{relative}: multiple workflow.json files identify Feature {feature_id}")
            continue
        if matches:
            workflow_path, workflow = matches[0]
        elif stage in {"planning", "implementation", "final"}:
            errors.append(f"{relative}: stage={stage} requires exactly one matching harness/work-items/*/workflow.json")
            continue

        if workflow is not None and workflow_path is not None:
            current_state = workflow.get("current_state")
            effective_state = workflow.get("resume_state") if current_state == "BLOCKED" else current_state
            allowed_states = WORKFLOW_STAGE_STATES[stage]
            if effective_state not in allowed_states:
                errors.append(
                    f"{relative}: manifest stage={stage} conflicts with workflow state={current_state!r} "
                    f"(effective={effective_state!r}); expected one of {sorted(allowed_states)}"
                )
                continue

        manifest_errors, report = validate(manifest_path, None, root)
        if manifest_errors:
            errors.extend(f"{relative}: {item}" for item in manifest_errors)
        else:
            reports.append({"manifest": relative, **report})
    return errors, reports

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", nargs="?", help="feature 10-需求交付追踪.json")
    parser.add_argument("--all", action="store_true", help="scan every formal Feature traceability manifest")
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (primarily for tests)")
    parser.add_argument("--stage", choices=sorted(STAGES), help="override manifest stage for single-manifest validation")
    parser.add_argument("--report-out", help="write validation summary JSON to a repository-relative path")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.all and (args.manifest or args.stage):
        parser.error("--all cannot be combined with manifest or --stage")
    if args.all:
        errors, reports = validate_all(root)
        for report in reports:
            print(f"Traceability: feature={report.get('feature_id')} stage={report.get('stage')} manifest={report.get('manifest')}")
            for key in ("trace_rows", "requirements_covered", "acceptance_criteria_covered", "capabilities_covered", "design_items_covered", "tests_covered", "tasks_covered", "evidence_records"):
                print(f"- {key}: {report.get(key, 0)}")
        if not reports and not errors:
            print("[PASS] No formal Feature traceability manifests found; repository-wide scan is currently empty.")
    else:
        if not args.manifest:
            parser.error("provide a manifest or use --all")
        manifest_path = Path(args.manifest)
        if not manifest_path.is_absolute():
            manifest_path = root / manifest_path
        errors, report = validate(manifest_path, args.stage, root)
        print(f"Traceability: feature={report.get('feature_id')} stage={report.get('stage')}")
        for key in ("trace_rows", "requirements_covered", "acceptance_criteria_covered", "capabilities_covered", "design_items_covered", "tests_covered", "tasks_covered", "evidence_records"):
            print(f"- {key}: {report.get(key, 0)}")
        for warning in report.get("warnings", []):
            print(f"[WARN] {warning}")
        if args.report_out:
            raw = Path(args.report_out)
            output = (root / raw).resolve() if not raw.is_absolute() else raw.resolve()
            try:
                output.relative_to(root)
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            except ValueError:
                errors.append("--report-out must remain inside the repository root")
            except Exception as exc:
                errors.append(f"cannot write report: {exc}")
    if errors:
        print("Traceability errors:")
        for error in errors:
            print(f"- {error}")
        return 1
    print("[PASS] Traceability links and lifecycle stages are valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
