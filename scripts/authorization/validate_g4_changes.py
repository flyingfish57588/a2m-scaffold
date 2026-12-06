#!/usr/bin/env python3
"""Require a base-branch, signed G4 approval for protected source/configuration changes."""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TRUSTED_APPROVERS = ".github/g4-approvers/approvers.txt"
TRUSTED_KEY_DIR = ".github/g4-approvers/keys"
PROTECTED_ROOTS = ("apps/", "platforms/", "foundations/", "crates/", "migrations/", "database/migrations/")
PROTECTED_POLICY_PREFIXES = (
    "scripts/workflow/", "scripts/traceability/", "scripts/security/", "scripts/quality/",
    "scripts/context/", "harness/templates/", "docs/process/", "docs/security/", "docs/engineering/",
)
PROTECTED_ROOT_FILES = {"Cargo.toml", "Cargo.lock", "rust-toolchain.toml", "AGENTS.md"}
TRUST_ROOT_PREFIXES = (
    ".github/g4-approvers/", ".github/workflows/", ".github/rulesets/",
    "scripts/authorization/", "scripts/ci/", "scripts/architecture/", "scripts/code/",
    "scripts/context/", "scripts/docs/", "scripts/lib/", "scripts/project-map/",
    "scripts/quality/", "scripts/security/", "scripts/traceability/", "scripts/workflow/",
    "harness/templates/", "docs/architecture/", "docs/engineering/", "docs/process/", "docs/security/",
)
TRUST_ROOT_FILES = {".github/CODEOWNERS", ".github/CODEOWNERS.example", ".github/dependabot.yml", "AGENTS.md"}
WORK_ITEM_CONTROL_FILES = {"workflow.json", "task-plan.json", "g4-approval.json", "g4-approval.json.asc"}
FEATURE_TRACE_FILENAME = "10-需求交付追踪.json"
EXCLUDED_SUFFIXES = {".md", ".mdx", ".txt"}
RUNTIME_TASK_FIELDS = {"state", "blocked_reasons", "attempts", "completed_at", "evidence", "cancellation_reason"}
FINGERPRINT_RE = re.compile(r"^(?:[A-F0-9]{40}|[A-F0-9]{64})$")


def canonical_json_digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def task_plan_digest(plan: dict[str, Any]) -> str:
    """Bind G4 to immutable plan scope while excluding runtime progress fields."""
    payload = json.loads(json.dumps(plan))
    payload.pop("approval", None)
    payload.pop("status", None)
    payload.pop("change_log", None)
    for task in payload.get("tasks", []):
        if isinstance(task, dict):
            for field in RUNTIME_TASK_FIELDS:
                task.pop(field, None)
    return canonical_json_digest(payload)


def traceability_scope_digest(manifest: dict[str, Any]) -> str:
    """Bind G4 to requirement/design/test relationships, not implementation evidence."""
    payload = {
        "schema_version": manifest.get("schema_version"),
        "feature_id": manifest.get("feature_id"),
        "baseline_revision": manifest.get("baseline_revision"),
        "sources": manifest.get("sources"),
        "links": [],
    }
    for row in manifest.get("links", []):
        if not isinstance(row, dict):
            payload["links"].append(row)
            continue
        payload["links"].append({key: row.get(key) for key in (
            "trace_id", "requirement_id", "acceptance_criteria_id", "capability_ids",
            "design_ids", "task_ids", "test_ids"
        )})
    return canonical_json_digest(payload)


def git(root: Path, *args: str, text: bool = True) -> str | bytes:
    result = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=text)
    return result.stdout


def git_show(root: Path, ref: str, path: str) -> bytes | None:
    result = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=root, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def json_from_git(root: Path, ref: str, path: str) -> dict[str, Any] | None:
    raw = git_show(root, ref, path)
    if raw is None:
        return None
    try:
        value = json.loads(raw.decode("utf-8"))
    except Exception:
        return None
    return value if isinstance(value, dict) else None


def traceability_scope_changed(root: Path, base_ref: str, head_ref: str, path: str) -> bool:
    """Return True when a traceability manifest change alters the approved scope.

    G4 issuance must advance the manifest lifecycle stage from planning to
    implementation. Stage-only changes keep the scope digest stable and are
    permitted; any change to sources, links, tasks, tests or baseline is not.
    """
    base = json_from_git(root, base_ref, path)
    head = json_from_git(root, head_ref, path)
    if not isinstance(base, dict) or not isinstance(head, dict):
        return True
    return traceability_scope_digest(base) != traceability_scope_digest(head)


def is_trust_root_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    return normalized in TRUST_ROOT_FILES or normalized.startswith(TRUST_ROOT_PREFIXES)


def is_feature_design_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    return (
        len(parts) >= 3
        and parts[0] == "docs"
        and parts[1] == "features"
        and parts[-1] != FEATURE_TRACE_FILENAME
        and PurePosixPath(normalized).suffix.lower() in {".md", ".mdx", ".json", ".yaml", ".yml"}
    )


def is_feature_traceability_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    return len(parts) == 4 and parts[0] == "docs" and parts[1] == "features" and parts[-1] == FEATURE_TRACE_FILENAME


def work_item_id_from_path(path: str) -> str | None:
    parts = PurePosixPath(path.replace("\\", "/")).parts
    if len(parts) == 4 and parts[0] == "harness" and parts[1] == "work-items" and parts[3] in WORK_ITEM_CONTROL_FILES:
        return parts[2]
    return None


def is_protected_code_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    if is_trust_root_path(normalized):
        return False  # Trust-root changes use the separate protected-environment workflow.
    if normalized in PROTECTED_ROOT_FILES or normalized.startswith(".cargo/"):
        return True
    if normalized.startswith(PROTECTED_POLICY_PREFIXES) or normalized.startswith(("scripts/authorization/", "scripts/ci/")):
        return True
    for prefix in PROTECTED_ROOTS:
        if normalized.startswith(prefix):
            name = PurePosixPath(normalized).name
            return PurePosixPath(normalized).suffix.lower() not in EXCLUDED_SUFFIXES and name not in {"README", "README.md"}
    return False


def valid_allowed_pattern(pattern: Any) -> bool:
    if not isinstance(pattern, str) or not pattern.strip():
        return False
    value = pattern.strip()
    if value.startswith("/") or "\\" in value or ".." in PurePosixPath(value).parts:
        return False
    if value in {"apps/**", "platforms/**", "foundations/**", "crates/**", "**", "*"}:
        return False
    # G3-approved Feature design documents are immutable during implementation.
    # Only the machine-readable traceability matrix may change to add task/code/evidence links.
    if value.startswith("docs/features/") and not re.fullmatch(r"docs/features/[^/*]+/10-需求交付追踪\.json", value):
        return False
    if value.count("*") and not value.startswith(PROTECTED_ROOTS):
        return False
    is_traceability_evidence_path = bool(re.fullmatch(r"docs/features/[^/*]+/10-需求交付追踪\.json", value))
    if value not in PROTECTED_ROOT_FILES and not value.startswith(PROTECTED_ROOTS) and not value.startswith(PROTECTED_POLICY_PREFIXES) and not value.startswith(("scripts/authorization/", "scripts/ci/")) and not value.startswith(".cargo/") and not is_traceability_evidence_path:
        return False
    if "**" in value and not value.endswith("/**"):
        return False
    if value.endswith("/**") and len(PurePosixPath(value[:-3]).parts) < 3:
        return False
    return True


def parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def load_trusted_keys(root: Path, base_ref: str, homedir: Path) -> tuple[dict[str, str], list[str]]:
    errors: list[str] = []
    allowlist_raw = git_show(root, base_ref, TRUSTED_APPROVERS)
    if allowlist_raw is None:
        return set(), [f"trusted approver allowlist is missing from base ref: {TRUSTED_APPROVERS}"]
    trusted_approvers: dict[str, str] = {}
    for line in allowlist_raw.decode("utf-8", errors="replace").splitlines():
        value = line.split("#", 1)[0].strip()
        if not value:
            continue
        parts = [part.strip() for part in value.split("|", 1)]
        fingerprint = parts[0].upper()
        approver_id = parts[1] if len(parts) == 2 else ""
        if not FINGERPRINT_RE.fullmatch(fingerprint) or not approver_id or any(ch in approver_id for ch in "\r\n|"):
            errors.append(f"invalid G4 approver entry in base allowlist; expected FINGERPRINT|APPROVER_ID: {value!r}")
        elif fingerprint in trusted_approvers:
            errors.append(f"duplicate G4 approver fingerprint in base allowlist: {fingerprint}")
        else:
            trusted_approvers[fingerprint] = approver_id
    if not trusted_approvers:
        return {}, errors + ["no trusted G4 approver identities are configured on the base branch (fail closed)"]

    key_listing = git(root, "ls-tree", "-r", "--name-only", base_ref, "--", TRUSTED_KEY_DIR).splitlines()
    imported: set[str] = set()
    for key_path in key_listing:
        if not key_path.lower().endswith((".asc", ".pub", ".gpg")):
            continue
        key_bytes = git_show(root, base_ref, key_path)
        if not key_bytes:
            continue
        result = subprocess.run(
            ["gpg", "--batch", "--homedir", str(homedir), "--import"],
            input=key_bytes, capture_output=True,
        )
        if result.returncode != 0:
            errors.append(f"cannot import trusted GPG key {key_path}: {result.stderr.decode(errors='replace').strip()}")
            continue
        listing = subprocess.run(
            ["gpg", "--batch", "--homedir", str(homedir), "--with-colons", "--fingerprint", "--list-keys"],
            capture_output=True, text=True,
        )
        imported.update(line.split(":")[9].upper() for line in listing.stdout.splitlines() if line.startswith("fpr:") and len(line.split(":")) > 9)
    missing = set(trusted_approvers) - imported
    if missing:
        errors.append(f"trusted fingerprints have no imported public key in base ref: {', '.join(sorted(missing))}")
    return {fingerprint: approver_id for fingerprint, approver_id in trusted_approvers.items() if fingerprint in imported}, errors


def verify_detached_signature(root: Path, ref: str, approval_path: str, homedir: Path, allowed_fingerprints: set[str]) -> tuple[dict[str, Any] | None, str | None]:
    approval_bytes = git_show(root, ref, approval_path)
    signature_bytes = git_show(root, ref, approval_path + ".asc")
    if approval_bytes is None or signature_bytes is None:
        return None, f"G4 approval artifact and detached signature must already exist on base branch: {approval_path}[.asc]"
    try:
        approval = json.loads(approval_bytes.decode("utf-8"))
    except Exception as exc:
        return None, f"G4 approval JSON is invalid: {exc}"
    if not isinstance(approval, dict):
        return None, "G4 approval JSON root must be an object"
    with tempfile.TemporaryDirectory(prefix="g4-verify-") as tmp:
        data_path = Path(tmp) / "approval.json"
        sig_path = Path(tmp) / "approval.json.asc"
        data_path.write_bytes(approval_bytes)
        sig_path.write_bytes(signature_bytes)
        result = subprocess.run(
            ["gpg", "--batch", "--homedir", str(homedir), "--status-fd", "1", "--verify", str(sig_path), str(data_path)],
            capture_output=True, text=True,
        )
    status_text = result.stdout + "\n" + result.stderr
    if result.returncode != 0:
        return None, "G4 approval detached GPG signature is invalid"
    valid_fingerprints = []
    for line in status_text.splitlines():
        if line.startswith("[GNUPG:] VALIDSIG "):
            parts = line.split()
            if len(parts) > 2:
                valid_fingerprints.append(parts[2].upper())
    trusted = [fp for fp in valid_fingerprints if fp in allowed_fingerprints]
    if len(trusted) != 1:
        return None, "G4 approval signer is not exactly one configured trusted approver"
    return approval, trusted[0]


def validate_plan_patterns(plan: dict[str, Any], label: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    all_patterns: list[str] = []
    seen: set[str] = set()
    tasks = plan.get("tasks", [])
    if not isinstance(tasks, list):
        return [f"{label}: tasks must be an array"], []
    for task in tasks:
        if not isinstance(task, dict):
            continue
        task_id = str(task.get("id", "<unknown>"))
        patterns = task.get("allowed_paths")
        if not isinstance(patterns, list):
            errors.append(f"{label}: task {task_id}.allowed_paths must be an array")
            continue
        if not all(isinstance(item, str) for item in patterns) or len(patterns) != len(set(patterns)):
            errors.append(f"{label}: task {task_id}.allowed_paths contains duplicate or invalid values")
        for pattern in patterns:
            if not valid_allowed_pattern(pattern):
                errors.append(f"{label}: task {task_id} has unsafe or over-broad allowed_paths pattern {pattern!r}")
            elif pattern not in seen:
                seen.add(pattern)
                all_patterns.append(pattern)
    return errors, sorted(all_patterns)


def validate_approval_record(
    root: Path, base_ref: str, head_ref: str, workflow_path: str, workflow_base: dict[str, Any],
    workflow_head: dict[str, Any], plan_base: dict[str, Any], plan_head: dict[str, Any],
    trusted_approvers: dict[str, str], homedir: Path,
) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    approval_base = plan_base.get("approval", {})
    approval_head = plan_head.get("approval", {})
    gate_base = workflow_base.get("approval_gates", {}).get("G4", {})
    gate_head = workflow_head.get("approval_gates", {}).get("G4", {})
    if not all(isinstance(v, dict) for v in (approval_base, approval_head, gate_base, gate_head)):
        return None, [f"{workflow_path}: missing structured G4 approval metadata"]
    if gate_base.get("status") != "approved" or gate_head.get("status") != "approved":
        errors.append(f"{workflow_path}: G4 must be approved in both the base and proposed workflow state")
    executable_states = {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}
    base_state = workflow_base.get("current_state")
    if base_state == "BLOCKED":
        base_state = workflow_base.get("resume_state")
    if base_state not in executable_states:
        errors.append(f"{workflow_path}: base workflow must already be in an approved implementation state before protected code changes")
    base_plan_statuses = {"approved", "in_progress", "completed", "blocked"}
    if plan_base.get("status") not in base_plan_statuses:
        errors.append(f"{workflow_path}: base task plan must already be approved before protected code changes")
    head_plan_statuses = {"approved", "in_progress", "completed", "blocked"}
    if plan_head.get("status") not in head_plan_statuses:
        errors.append(f"{workflow_path}: proposed task plan must remain in an approved execution state for protected changes")
    if workflow_base.get("approved_task_plan_version") != plan_base.get("plan_version"):
        errors.append(f"{workflow_path}: base approved_task_plan_version does not match the base task plan")
    base_approval = plan_base.get("approval", {})
    if not isinstance(base_approval, dict) or workflow_base.get("approved_traceability_revision") != base_approval.get("approved_traceability_revision"):
        errors.append(f"{workflow_path}: base approved traceability revision does not match the base task plan approval")
    if workflow_head.get("current_state") not in {"IMPLEMENTING", "VERIFYING", "ACCEPTED", "BLOCKED"}:
        errors.append(f"{workflow_path}: code changes require workflow state IMPLEMENTING/VERIFYING/ACCEPTED (or BLOCKED with such resume_state)")
    if workflow_head.get("current_state") == "BLOCKED" and workflow_head.get("resume_state") not in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}:
        errors.append(f"{workflow_path}: BLOCKED workflow must resume an implementation state for code changes")

    artifact_path = str(approval_base.get("approval_artifact", ""))
    if not artifact_path or artifact_path != str(approval_head.get("approval_artifact", "")):
        errors.append(f"{workflow_path}: G4 approval artifact path changed or is missing")
    if artifact_path != str(gate_base.get("artifact", "")) or artifact_path != str(gate_head.get("artifact", "")):
        errors.append(f"{workflow_path}: workflow G4 artifact must match task-plan approval artifact")
    if not artifact_path.startswith("harness/work-items/") or not artifact_path.endswith("/g4-approval.json") or ".." in PurePosixPath(artifact_path).parts:
        errors.append(f"{workflow_path}: G4 approval artifact must be the canonical work-item g4-approval.json")
        return None, errors

    plan_version = plan_head.get("plan_version")
    trace_revision = approval_head.get("approved_traceability_revision")
    if workflow_head.get("approved_task_plan_version") != plan_version:
        errors.append(f"{workflow_path}: approved_task_plan_version does not match the current task plan")
    if workflow_head.get("approved_traceability_revision") != trace_revision:
        errors.append(f"{workflow_path}: approved_traceability_revision does not match task-plan approval")
    for field in ("approved_by", "approved_at", "approved_scope"):
        if str(approval_base.get(field, "")) != str(approval_head.get(field, "")):
            errors.append(f"{workflow_path}: task-plan approval.{field} changed after G4 signature")
        gate_field = "approved_scope" if field == "approved_scope" else field
        if str(gate_base.get(gate_field, "")) != str(approval_base.get(field, "")) or str(gate_head.get(gate_field, "")) != str(approval_base.get(field, "")):
            errors.append(f"{workflow_path}: G4 {gate_field} does not match task-plan approval")

    plan_sha = task_plan_digest(plan_head)
    trace_path = None
    trace_base = None
    trace_head = None
    # The task-plan may include the traceability source path in its approved inputs; require one unique manifest.
    candidate_manifests = sorted((root / "docs" / "features").glob("*/10-需求交付追踪.json"))
    for candidate in candidate_manifests:
        try:
            current = json.loads(candidate.read_text(encoding="utf-8"))
        except Exception:
            continue
        if current.get("feature_id") == plan_head.get("feature_id"):
            trace_path = candidate.relative_to(root).as_posix()
            trace_head = current
            trace_base_raw = git_show(root, base_ref, trace_path)
            if trace_base_raw:
                try:
                    trace_base = json.loads(trace_base_raw.decode("utf-8"))
                except Exception:
                    trace_base = None
            break
    if not trace_path or not isinstance(trace_head, dict) or not isinstance(trace_base, dict):
        errors.append(f"{workflow_path}: the feature traceability manifest must exist on both base and head")
        return None, errors
    if approval_head.get("approved_traceability_revision") != trace_head.get("baseline_revision"):
        errors.append(f"{workflow_path}: traceability baseline_revision does not match G4 approval")

    approval, signer = verify_detached_signature(root, base_ref, artifact_path, homedir, set(trusted_approvers))
    if approval is None:
        errors.append(signer or f"{workflow_path}: G4 signature verification failed")
        return None, errors

    required_fields = (
        "schema_version", "approval_id", "feature_id", "task_plan_path", "plan_version", "task_plan_sha256",
        "traceability_path", "traceability_revision", "traceability_scope_sha256", "authorized_task_ids",
        "allowed_paths", "approved_scope", "approved_by", "approved_by_fingerprint", "approved_at", "expires_at", "status",
    )
    for field in required_fields:
        if field not in approval or approval[field] in (None, "", []):
            errors.append(f"{workflow_path}: signed G4 approval missing {field}")
    if errors:
        return None, errors
    if approval.get("schema_version") != "1.0" or approval.get("status") != "approved":
        errors.append(f"{workflow_path}: signed G4 approval must use schema 1.0 and status approved")
    if approval.get("feature_id") != plan_head.get("feature_id"):
        errors.append(f"{workflow_path}: signed G4 approval feature_id mismatch")
    task_plan_path = f"{PurePosixPath(workflow_path).parent}/task-plan.json"
    if approval.get("task_plan_path") != task_plan_path:
        errors.append(f"{workflow_path}: signed G4 approval task_plan_path mismatch")
    if approval.get("plan_version") != plan_version:
        errors.append(f"{workflow_path}: signed G4 approval plan_version mismatch")
    if approval.get("task_plan_sha256") != plan_sha or approval.get("task_plan_sha256") != task_plan_digest(plan_base):
        errors.append(f"{workflow_path}: task plan changed after G4 approval (digest mismatch)")
    if approval.get("traceability_path") != trace_path:
        errors.append(f"{workflow_path}: signed G4 approval traceability_path mismatch")
    if approval.get("traceability_revision") != trace_revision:
        errors.append(f"{workflow_path}: signed G4 approval traceability_revision mismatch")
    if approval.get("traceability_scope_sha256") != traceability_scope_digest(trace_head) or approval.get("traceability_scope_sha256") != traceability_scope_digest(trace_base):
        errors.append(f"{workflow_path}: requirements/design/test traceability scope changed after G4 approval")
    if approval.get("approved_scope") != approval_base.get("approved_scope"):
        errors.append(f"{workflow_path}: signed G4 approval scope mismatch")
    if approval.get("approved_by") != approval_base.get("approved_by") or approval.get("approved_at") != approval_base.get("approved_at"):
        errors.append(f"{workflow_path}: signed G4 approver metadata mismatch")
    if str(approval.get("approved_by_fingerprint", "")).upper() != signer:
        errors.append(f"{workflow_path}: signed G4 fingerprint does not match cryptographic signer")
    expected_approver_id = trusted_approvers.get(signer)
    if not expected_approver_id or approval.get("approved_by") != expected_approver_id:
        errors.append(f"{workflow_path}: approved_by does not match the canonical human identity bound to the trusted GPG fingerprint")

    allowed_errors, allowed_paths = validate_plan_patterns(plan_head, workflow_path)
    errors.extend(allowed_errors)
    expected_task_ids = sorted(task.get("id") for task in plan_head.get("tasks", []) if isinstance(task, dict) and task.get("allowed_paths"))
    if sorted(approval.get("authorized_task_ids", [])) != expected_task_ids:
        errors.append(f"{workflow_path}: signed G4 authorized_task_ids do not match task plan")
    if sorted(approval.get("allowed_paths", [])) != allowed_paths:
        errors.append(f"{workflow_path}: signed G4 allowed_paths do not match task plan")

    approved_at = parse_timestamp(approval.get("approved_at"))
    expires_at = parse_timestamp(approval.get("expires_at"))
    now = datetime.now(timezone.utc)
    if approved_at is None:
        errors.append(f"{workflow_path}: signed G4 approved_at must be ISO-8601 with timezone")
    elif approved_at > now:
        errors.append(f"{workflow_path}: signed G4 approval time is in the future")
    if expires_at is None:
        errors.append(f"{workflow_path}: signed G4 expires_at must be ISO-8601 with timezone")
    elif expires_at <= now:
        errors.append(f"{workflow_path}: signed G4 approval has expired")
    if approved_at and expires_at and expires_at <= approved_at:
        errors.append(f"{workflow_path}: G4 expiry must be later than approval time")

    # Workflow approval timestamp may be date-only for older templates; require exact match with signed artifact.
    if str(gate_head.get("approved_at", "")) != str(approval.get("approved_at", "")):
        errors.append(f"{workflow_path}: workflow G4 approved_at must match signed approval timestamp")
    if errors:
        return None, errors

    return {
        "workflow_path": workflow_path,
        "feature_id": plan_head.get("feature_id"),
        "plan": plan_head,
        "allowed_task_ids": set(expected_task_ids),
    }, []


def list_workflow_paths(root: Path, ref: str) -> list[str]:
    return [
        path for path in git(root, "ls-tree", "-r", "--name-only", ref, "--", "harness/work-items/").splitlines()
        if path.endswith("/workflow.json")
    ]


def feature_traceability_path(root: Path, ref: str, feature_id: str) -> tuple[str | None, dict[str, Any] | None]:
    found: list[tuple[str, dict[str, Any]]] = []
    for candidate in sorted((root / "docs" / "features").glob(f"*/{FEATURE_TRACE_FILENAME}")):
        path = candidate.relative_to(root).as_posix()
        raw = git_show(root, ref, path)
        if raw is None:
            continue
        try:
            value = json.loads(raw.decode("utf-8"))
        except Exception:
            continue
        if isinstance(value, dict) and value.get("feature_id") == feature_id:
            found.append((path, value))
    if len(found) != 1:
        return None, None
    return found[0]


def validate_signed_g4_payload(
    root: Path,
    base_ref: str,
    head_ref: str,
    workflow_path: str,
    workflow_base: dict[str, Any],
    workflow_head: dict[str, Any],
    plan_base: dict[str, Any],
    plan_head: dict[str, Any],
    trusted_approvers: dict[str, str],
    homedir: Path,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Verify a new G4 approval in HEAD against a G3-approved BASE baseline and BASE trust keys."""
    errors: list[str] = []
    # G4 must approve a plan that was already reviewed on the trusted base branch.
    # Never accept G1-G3 or task-plan readiness asserted only in the same G4 PR.
    base_state = workflow_base.get("current_state")
    if base_state not in {"IMPLEMENTATION_READY", "WAIT_G4"}:
        errors.append(f"{workflow_path}: base workflow must already be IMPLEMENTATION_READY/WAIT_G4 before G4 issuance")
    if plan_base.get("status") != "review":
        errors.append(f"{workflow_path}: base task plan must be in review state before G4 issuance")
    if workflow_base.get("task_id") != plan_base.get("feature_id"):
        errors.append(f"{workflow_path}: base workflow task_id and task-plan feature_id differ")
    for name in ("G1", "G2", "G3"):
        item = workflow_base.get("approval_gates", {}).get(name, {})
        if not isinstance(item, dict) or item.get("status") != "approved":
            errors.append(f"{workflow_path}: {name} must already be approved on the trusted base before G4 issuance")
    base_gates = workflow_base.get("approval_gates", {})
    if not isinstance(base_gates, dict):
        errors.append(f"{workflow_path}: base approval_gates must be an object")
        base_gates = {}
    base_g4 = base_gates.get("G4", {})
    if not isinstance(base_g4, dict) or base_g4.get("status") not in {"pending", "not_reached"}:
        errors.append(f"{workflow_path}: base G4 gate must be pending/not_reached before initial G4 issuance")
    if task_plan_digest(plan_base) != task_plan_digest(plan_head):
        errors.append(f"{workflow_path}: task-plan scope changed between G3-reviewed base and G4 approval; return to task planning/review")
    base_trace_revision = workflow_base.get("approved_traceability_revision")
    base_plan_version = workflow_base.get("approved_task_plan_version")
    if base_plan_version is not None and base_plan_version != plan_base.get("plan_version"):
        errors.append(f"{workflow_path}: base approved task-plan version does not match the G3-reviewed task plan")
    base_plan_approval = plan_base.get("approval", {})
    if not isinstance(base_plan_approval, dict):
        errors.append(f"{workflow_path}: base task-plan approval metadata must be an object")
        base_plan_approval = {}
    if base_trace_revision is not None and base_plan_approval.get("approved_traceability_revision") not in (None, base_trace_revision):
        errors.append(f"{workflow_path}: base approved traceability revision conflicts with G3-reviewed baseline")
    plan_approval = plan_head.get("approval", {})
    head_gates = workflow_head.get("approval_gates", {})
    if not isinstance(head_gates, dict):
        errors.append(f"{workflow_path}: proposed approval_gates must be an object")
        head_gates = {}
    gate = head_gates.get("G4", {})
    if not isinstance(plan_approval, dict) or not isinstance(gate, dict):
        return None, [f"{workflow_path}: G4 approval metadata must be structured objects"]
    artifact_path = str(plan_approval.get("approval_artifact", ""))
    canonical_path = f"{PurePosixPath(workflow_path).parent}/g4-approval.json"
    if artifact_path != canonical_path:
        return None, [f"{workflow_path}: approval artifact must use canonical path {canonical_path}"]
    if gate.get("artifact") != artifact_path or gate.get("status") != "approved":
        errors.append(f"{workflow_path}: proposed G4 gate must be approved and point to the canonical artifact")
    if workflow_head.get("current_state") not in {"IMPLEMENTING", "VERIFYING", "ACCEPTED"}:
        errors.append(f"{workflow_path}: G4 issuance must transition workflow into an implementation state")
    if plan_head.get("status") not in {"approved", "in_progress", "completed", "blocked"}:
        errors.append(f"{workflow_path}: G4 issuance requires an approved task plan")
    if workflow_head.get("approved_task_plan_version") != plan_head.get("plan_version"):
        errors.append(f"{workflow_path}: approved task-plan version does not match proposed plan")
    if workflow_head.get("approved_traceability_revision") != plan_approval.get("approved_traceability_revision"):
        errors.append(f"{workflow_path}: approved traceability revision does not match task-plan approval")
    if workflow_head.get("task_id") != plan_head.get("feature_id"):
        errors.append(f"{workflow_path}: workflow task_id and task-plan feature_id differ")
    for name in ("G1", "G2", "G3"):
        item = head_gates.get(name, {})
        if not isinstance(item, dict) or item.get("status") != "approved":
            errors.append(f"{workflow_path}: {name} must be approved before G4 issuance")

    approval, signer = verify_detached_signature(root, head_ref, artifact_path, homedir, set(trusted_approvers))
    if approval is None:
        errors.append(signer or f"{workflow_path}: proposed G4 signature verification failed")
        return None, errors

    required = (
        "schema_version", "approval_id", "feature_id", "task_plan_path", "plan_version", "task_plan_sha256",
        "traceability_path", "traceability_revision", "traceability_scope_sha256", "authorized_task_ids",
        "allowed_paths", "approved_scope", "approved_by", "approved_by_fingerprint", "approved_at", "expires_at", "status",
    )
    for field in required:
        if field not in approval or approval[field] in (None, "", []):
            errors.append(f"{workflow_path}: signed G4 approval missing {field}")
    if errors:
        return None, errors

    if approval.get("schema_version") != "1.0" or approval.get("status") != "approved":
        errors.append(f"{workflow_path}: signed G4 approval must use schema 1.0 and status approved")
    if approval.get("feature_id") != plan_head.get("feature_id"):
        errors.append(f"{workflow_path}: signed approval feature_id mismatch")
    if approval.get("task_plan_path") != f"{PurePosixPath(workflow_path).parent}/task-plan.json":
        errors.append(f"{workflow_path}: signed approval task_plan_path mismatch")
    if approval.get("plan_version") != plan_head.get("plan_version"):
        errors.append(f"{workflow_path}: signed approval plan_version mismatch")
    if approval.get("task_plan_sha256") != task_plan_digest(plan_head):
        errors.append(f"{workflow_path}: signed approval task-plan digest mismatch")

    trace_path, trace = feature_traceability_path(root, head_ref, str(plan_head.get("feature_id", "")))
    base_trace_path, base_trace = feature_traceability_path(root, base_ref, str(plan_base.get("feature_id", "")))
    if not trace_path or not isinstance(trace, dict):
        errors.append(f"{workflow_path}: exactly one Feature traceability manifest must exist in the proposed head")
    elif not base_trace_path or not isinstance(base_trace, dict):
        errors.append(f"{workflow_path}: G3-approved traceability manifest must already exist on the trusted base before G4 issuance")
    elif base_trace_path != trace_path:
        errors.append(f"{workflow_path}: traceability manifest path changed between G3 review and G4 issuance")
    elif traceability_scope_digest(base_trace) != traceability_scope_digest(trace):
        errors.append(f"{workflow_path}: traceability scope changed between G3 review and G4 issuance; return to G3")
    else:
        if approval.get("traceability_path") != trace_path:
            errors.append(f"{workflow_path}: signed approval traceability_path mismatch")
        if approval.get("traceability_revision") != trace.get("baseline_revision"):
            errors.append(f"{workflow_path}: signed approval traceability revision mismatch")
        if approval.get("traceability_scope_sha256") != traceability_scope_digest(trace):
            errors.append(f"{workflow_path}: signed approval traceability scope digest mismatch")
        if plan_approval.get("approved_traceability_revision") != trace.get("baseline_revision"):
            errors.append(f"{workflow_path}: task-plan approved traceability revision mismatch")

    allowed_errors, allowed_paths = validate_plan_patterns(plan_head, workflow_path)
    errors.extend(allowed_errors)
    expected_task_ids = sorted(
        task.get("id") for task in plan_head.get("tasks", [])
        if isinstance(task, dict) and task.get("allowed_paths")
    )
    if sorted(approval.get("authorized_task_ids", [])) != expected_task_ids:
        errors.append(f"{workflow_path}: signed approval authorized_task_ids mismatch")
    if sorted(approval.get("allowed_paths", [])) != allowed_paths:
        errors.append(f"{workflow_path}: signed approval allowed_paths mismatch")

    for field, expected in (
        ("approved_by", plan_approval.get("approved_by")),
        ("approved_at", plan_approval.get("approved_at")),
        ("approved_scope", plan_approval.get("approved_scope")),
    ):
        if approval.get(field) != expected:
            errors.append(f"{workflow_path}: signed approval {field} does not match task-plan approval")
    for field, expected in (
        ("approved_by", approval.get("approved_by")),
        ("approved_at", approval.get("approved_at")),
        ("approved_scope", approval.get("approved_scope")),
    ):
        if gate.get(field) != expected:
            errors.append(f"{workflow_path}: workflow G4 {field} does not match signed approval")

    fingerprint = str(approval.get("approved_by_fingerprint", "")).upper()
    if fingerprint != signer:
        errors.append(f"{workflow_path}: signed approval fingerprint does not match cryptographic signer")
    if trusted_approvers.get(signer) != approval.get("approved_by"):
        errors.append(f"{workflow_path}: signer does not match the canonical trusted human identity")
    approved_at = parse_timestamp(approval.get("approved_at"))
    expires_at = parse_timestamp(approval.get("expires_at"))
    now = datetime.now(timezone.utc)
    if approved_at is None or approved_at > now:
        errors.append(f"{workflow_path}: approved_at must be a valid non-future timezone-aware timestamp")
    if expires_at is None or expires_at <= now:
        errors.append(f"{workflow_path}: expires_at must be a valid future timezone-aware timestamp")
    if approved_at and expires_at and expires_at <= approved_at:
        errors.append(f"{workflow_path}: expires_at must be later than approved_at")
    if errors:
        return None, errors
    return {
        "workflow_path": workflow_path,
        "feature_id": plan_head.get("feature_id"),
        "plan": plan_head,
        "allowed_task_ids": set(expected_task_ids),
    }, []


def _feature_has_g4_approval(root: Path, base_ref: str, feature_id: str) -> bool:
    for workflow_path in list_workflow_paths(root, base_ref):
        workflow = json_from_git(root, base_ref, workflow_path)
        if not workflow:
            continue
        plan_path = f"{PurePosixPath(workflow_path).parent}/task-plan.json"
        plan = json_from_git(root, base_ref, plan_path) or {}
        if plan.get("feature_id") == feature_id or workflow.get("task_id") == feature_id:
            gate = workflow.get("approval_gates", {}).get("G4", {})
            approval = plan.get("approval", {})
            return (
                isinstance(gate, dict) and gate.get("status") == "approved"
                and isinstance(approval, dict) and bool(approval.get("approval_artifact"))
            )
    return False


def validate(root: Path, base_ref: str, head_ref: str) -> tuple[list[str], list[str]]:
    """Validate design/control-plane transitions and signed G4 authorization for changed paths."""
    errors: list[str] = []
    try:
        git(root, "cat-file", "-e", f"{base_ref}^{{commit}}")
        git(root, "cat-file", "-e", f"{head_ref}^{{commit}}")
        raw_paths = git(root, "diff", "--name-only", "-z", "--no-renames", f"{base_ref}..{head_ref}", text=False)
        changed_paths = sorted({item.decode("utf-8", errors="surrogateescape") for item in raw_paths.split(b"\0") if item})
    except Exception as exc:
        return [f"cannot inspect Git diff {base_ref}..{head_ref}: {exc}"], []

    trust_root_changes = [path for path in changed_paths if is_trust_root_path(path)]
    if trust_root_changes:
        return [
            "trust-root/control-plane paths require the dedicated trust-root-maintenance environment and must not be processed by the Feature G4 gate: "
            + ", ".join(trust_root_changes)
        ], trust_root_changes

    protected_changes = [path for path in changed_paths if is_protected_code_path(path)]
    design_changes = [path for path in changed_paths if is_feature_design_path(path)]
    trace_changes = [path for path in changed_paths if is_feature_traceability_path(path)]
    control_changes = [path for path in changed_paths if work_item_id_from_path(path)]
    g4_artifact_changes = [
        path for path in control_changes
        if PurePosixPath(path).name in {"g4-approval.json", "g4-approval.json.asc"}
    ]

    # Design can evolve freely before G4, but must be merged before G4 issuance. Once G4 exists on base,
    # the approved design baseline is immutable; changes require a separate design revision/work item.
    design_dirs = sorted({"/".join(PurePosixPath(path).parts[:3]) for path in design_changes})
    if design_changes and (protected_changes or g4_artifact_changes):
        errors.append("Feature design documents must be merged and approved before G4 issuance or implementation; do not combine design with G4 approval or source changes in one PR")
    for directory in design_dirs:
        trace_path = f"{directory}/{FEATURE_TRACE_FILENAME}"
        trace = json_from_git(root, base_ref, trace_path)
        if isinstance(trace, dict) and _feature_has_g4_approval(root, base_ref, str(trace.get("feature_id", ""))):
            errors.append(f"approved G4 design baseline is immutable; design document changed under {directory}. Create a separately reviewed design revision and re-approve before implementation")

    # Prevent deleting or renaming canonical control records; retain an auditable work-item history.
    deleted_controls = [path for path in control_changes if git_show(root, head_ref, path) is None]
    if deleted_controls:
        errors.append("work-item control records cannot be deleted or renamed: " + ", ".join(deleted_controls))

    workflow_paths_base = list_workflow_paths(root, base_ref)
    workflow_paths_head = list_workflow_paths(root, head_ref)
    if protected_changes and not workflow_paths_base:
        return ["protected code changes detected but the base branch has no approved Feature work item; G4 must be approved and merged to base before code changes"], protected_changes
    workflow_paths = sorted(set(workflow_paths_base) | set(workflow_paths_head))
    workflow_by_id_base: dict[str, str] = {}
    for workflow_path in workflow_paths_base:
        workflow = json_from_git(root, base_ref, workflow_path) or {}
        plan_path = f"{PurePosixPath(workflow_path).parent}/task-plan.json"
        plan = json_from_git(root, base_ref, plan_path) or {}
        feature_id = str(plan.get("feature_id") or workflow.get("task_id") or "")
        if feature_id:
            workflow_by_id_base[feature_id] = workflow_path

    # Design documents must be associated with the Feature ID recorded by the base traceability manifest.
    for path in design_changes:
        parts = PurePosixPath(path).parts
        feature_dir = "/".join(parts[:3])
        trace = json_from_git(root, base_ref, f"{feature_dir}/{FEATURE_TRACE_FILENAME}")
        if isinstance(trace, dict) and _feature_has_g4_approval(root, base_ref, str(trace.get("feature_id", ""))):
            errors.append(f"G3/G4-approved design document is protected from modification: {path}")

    approved_features: list[dict[str, Any]] = []
    relevant_workflow_paths: set[str] = set()
    changed_work_item_ids = {work_item_id_from_path(path) for path in control_changes}
    changed_work_item_ids.discard(None)
    for workflow_path in workflow_paths:
        workflow_base = json_from_git(root, base_ref, workflow_path)
        workflow_head = json_from_git(root, head_ref, workflow_path)
        plan_path = f"{PurePosixPath(workflow_path).parent}/task-plan.json"
        plan_base = json_from_git(root, base_ref, plan_path)
        plan_head = json_from_git(root, head_ref, plan_path)
        feature_id = str((plan_base or {}).get("feature_id") or (plan_head or {}).get("feature_id") or (workflow_base or {}).get("task_id") or (workflow_head or {}).get("task_id") or "")
        work_item_id = PurePosixPath(workflow_path).parent.name
        has_control_change = work_item_id in changed_work_item_ids
        has_code_change = bool(protected_changes)
        has_trace_change = False
        for trace_path in trace_changes:
            trace_base = json_from_git(root, base_ref, trace_path)
            trace_feature_id = str(trace_base.get("feature_id", "")) if isinstance(trace_base, dict) else ""
            if trace_feature_id and trace_feature_id == feature_id:
                has_trace_change = True
                break
        if not has_control_change and not has_code_change and not has_trace_change:
            continue
        relevant_workflow_paths.add(workflow_path)
        if not all(isinstance(item, dict) for item in (workflow_base, workflow_head, plan_base, plan_head)):
            if has_code_change:
                errors.append(f"protected code changes require a complete G4-approved work item already present on base: {workflow_path}")
            elif has_control_change and not any(PurePosixPath(path).name in {"g4-approval.json", "g4-approval.json.asc"} for path in control_changes if work_item_id_from_path(path) == work_item_id):
                # A new or still-pre-G4 work item may be created/updated before implementation authorization.
                # The normal workflow/task-plan validators check its structure and state in the repository-quality job.
                continue
            else:
                errors.append(f"G4 approval cannot be issued until workflow.json and task-plan.json are present on the base branch: {workflow_path}")
            continue

        gate_base = workflow_base.get("approval_gates", {}).get("G4", {})
        gate_head = workflow_head.get("approval_gates", {}).get("G4", {})
        base_g4_approved = isinstance(gate_base, dict) and gate_base.get("status") == "approved"
        head_g4_approved = isinstance(gate_head, dict) and gate_head.get("status") == "approved"
        artifact_changed_for_item = any(PurePosixPath(path).parent.as_posix() == PurePosixPath(workflow_path).parent.as_posix() and PurePosixPath(path).name in {"g4-approval.json", "g4-approval.json.asc"} for path in g4_artifact_changes)

        if artifact_changed_for_item:
            trace_scope_changes = [
                path for path in trace_changes
                if traceability_scope_changed(root, base_ref, head_ref, path)
            ]
            if protected_changes or design_changes or trace_scope_changes:
                errors.append(
                    f"{workflow_path}: G4 approval artifact changes must be isolated from design, traceability scope, and implementation changes"
                )
                continue
            # G4 approval is a separate, signed transition. Keys are read only from the trusted base commit.
            with tempfile.TemporaryDirectory(prefix="g4-issue-keyring-") as key_tmp:
                homedir = Path(key_tmp)
                os.chmod(homedir, 0o700)
                trusted_approvers, trust_errors = load_trusted_keys(root, base_ref, homedir)
                errors.extend(trust_errors)
                if not trusted_approvers:
                    continue
                if base_g4_approved:
                    errors.append(f"{workflow_path}: an already-issued G4 artifact is immutable; start a new approved Feature revision rather than replacing its signature in place")
                    continue
                candidate, candidate_errors = validate_signed_g4_payload(
                    root, base_ref, head_ref, workflow_path, workflow_base, workflow_head,
                    plan_base, plan_head, trusted_approvers, homedir,
                )
                if candidate:
                    approved_features.append(candidate)
                else:
                    errors.extend(candidate_errors)
            continue

        if head_g4_approved and not base_g4_approved:
            errors.append(f"{workflow_path}: G4 cannot become approved without adding a signed g4-approval.json and detached .asc in the same approval PR")
            continue

        if base_g4_approved:
            with tempfile.TemporaryDirectory(prefix="g4-keyring-") as key_tmp:
                homedir = Path(key_tmp)
                os.chmod(homedir, 0o700)
                trusted_approvers, trust_errors = load_trusted_keys(root, base_ref, homedir)
                errors.extend(trust_errors)
                if not trusted_approvers:
                    continue
                candidate, candidate_errors = validate_approval_record(
                    root, base_ref, head_ref, workflow_path, workflow_base, workflow_head, plan_base, plan_head,
                    trusted_approvers, homedir,
                )
                if candidate:
                    approved_features.append(candidate)
                else:
                    errors.extend(candidate_errors)
        elif has_code_change:
            # Pre-G4 work items may evolve with design; they cannot authorize protected implementation changes.
            continue

    # Every traceability manifest update after G4 is part of the approved implementation scope.
    for path in trace_changes:
        parts = PurePosixPath(path).parts
        directory = "/".join(parts[:3])
        base_manifest = json_from_git(root, base_ref, path)
        feature_id = str(base_manifest.get("feature_id", "")) if isinstance(base_manifest, dict) else ""
        if feature_id and _feature_has_g4_approval(root, base_ref, feature_id):
            if path not in protected_changes:
                protected_changes.append(path)
        elif protected_changes:
            errors.append(f"pre-G4 traceability changes cannot be combined with protected implementation changes: {path}")

    if errors:
        return errors, sorted(set(protected_changes))

    if not protected_changes:
        return [], []
    if not approved_features:
        return ["protected code changes detected but no base-approved G4 Feature authorizes them; G4 must be merged to base before implementation"], protected_changes

    all_matches: list[str] = []
    for changed_path in sorted(set(protected_changes)):
        matches: list[tuple[str, str]] = []
        for feature in approved_features:
            for task in feature["plan"].get("tasks", []):
                if not isinstance(task, dict) or task.get("id") not in feature["allowed_task_ids"]:
                    continue
                patterns = task.get("allowed_paths", [])
                if any(fnmatch.fnmatchcase(changed_path, pattern) for pattern in patterns):
                    matches.append((feature["feature_id"], task.get("id", "")))
        matches = sorted(set(matches))
        if len(matches) != 1:
            errors.append(f"changed protected path {changed_path} must match exactly one approved Task allowlist; matches={matches}")
            continue
        feature_id, task_id = matches[0]
        feature = next(item for item in approved_features if item["feature_id"] == feature_id)
        task = next(item for item in feature["plan"].get("tasks", []) if item.get("id") == task_id)
        if task.get("state") not in {"READY", "IN_PROGRESS", "REVIEW", "DONE"}:
            errors.append(f"changed protected path {changed_path} maps to Task {task_id} in non-executable state {task.get('state')!r}")
    return errors, sorted(set(protected_changes))

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--base-ref", required=True, help="trusted base commit/ref; approval keys and G4 artifacts are loaded from this ref")
    parser.add_argument("--head-ref", default="HEAD", help="proposed commit/ref containing the changes")
    args = parser.parse_args()
    errors, paths = validate(args.root.resolve(), args.base_ref, args.head_ref)
    if errors:
        print("[FAIL] G4 change authorization:")
        for error in errors:
            print(f"- {error}")
        return 1
    if paths:
        print(f"[PASS] {len(paths)} protected code/config path(s) are covered by a valid signed G4 approval.")
    else:
        print("[PASS] No protected application/platform/foundation/crate code paths changed; G4 file-scope check not required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
