#!/usr/bin/env python3
"""Enforce repository CI workflow security and reliability conventions."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_DIR = ROOT / ".github" / "workflows"
ACTION_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", re.MULTILINE)
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
JOB_RE = re.compile(r"(?m)^  ([A-Za-z0-9_-]+):\s*$")


def validate_text(path: Path, text: str) -> list[str]:
    failures: list[str] = []
    label = path.as_posix()

    if not re.search(r"(?m)^permissions:\s*\n(?:^  [^\n]+\n?)+", text):
        failures.append(f"{label}: workflow-level explicit permissions block is required")
    else:
        permissions_block = re.search(r"(?m)^permissions:\s*\n((?:^  [^\n]+\n?)+)", text)
        assert permissions_block is not None
        permission_lines = [line.strip() for line in permissions_block.group(1).splitlines() if line.strip()]
        if permission_lines != ["contents: read"]:
            failures.append(f"{label}: v1.0 CI permissions must be exactly contents: read")

    if re.search(r"(?m)^\s*permissions:\s*(?:write-all|\{[^}]*write)", text):
        failures.append(f"{label}: broad/write permissions are forbidden")
    if "pull_request_target:" in text or "workflow_run:" in text:
        failures.append(f"{label}: privileged untrusted workflow triggers are forbidden in v1.0 CI")
    if "${{ secrets." in text:
        failures.append(f"{label}: initial quality CI must not consume repository Secrets")
    if not re.search(r"(?m)^concurrency:\s*$", text):
        failures.append(f"{label}: concurrency control is required")
    if not re.search(r"(?m)^  pull_request:\s*$", text):
        failures.append(f"{label}: pull_request trigger is required")
    if not re.search(r"(?m)^  push:\s*$", text):
        failures.append(f"{label}: push trigger is required")
    if not re.search(r"(?m)^  workflow_dispatch:\s*$", text):
        failures.append(f"{label}: workflow_dispatch trigger is required")
    if ("git show \"${BASE_REF}:scripts/authorization/validate_g4_changes.py\"" not in text
            or "--root \"$GITHUB_WORKSPACE\"" not in text
            or "--base-ref" not in text or "--head-ref" not in text):
        failures.append(f"{label}: signed G4 changed-path authorization gate requires the trusted base-commit G4 validator; do not execute the PR-head validator")
    if not re.search(r"(?m)^\s+fetch-depth:\s*0\s*$", text):
        failures.append(f"{label}: G4 diff authorization requires full Git history (fetch-depth: 0)")
    if "inputs.base_sha" not in text:
        failures.append(f"{label}: workflow_dispatch must accept an explicit base_sha for G4 diff validation")
    classifier_required = (
        "detect-change-class:", "git merge-base", "github.event.repository.default_branch",
        "git show \"${BASE_REF}:scripts/authorization/classify_changes.py\"",
        "trust_root_changed", "trust-root-maintenance",
        "git show \"${BASE_REF}:scripts/authorization/validate_trust_root_changes.py\"",
    )
    for required in classifier_required:
        if required not in text:
            failures.append(f"{label}: missing protected base-ref change classification/trust-root maintenance control: {required}")
    required_environment_expression = "needs.detect-change-class.outputs.trust_root_changed == 'true' && 'trust-root-maintenance' || 'ci-readonly'"
    if not re.search(r"(?m)^    environment:\s*$", text) or required_environment_expression not in text:
        failures.append(f"{label}: repository policy must use the protected trust-root-maintenance environment when trust-root paths change")
    if "^0+$" not in text:
        failures.append(f"{label}: first-push all-zero before SHA must fall back to merge-base with the default branch")

    actions = ACTION_RE.findall(text)
    if not actions:
        failures.append(f"{label}: at least one explicit action reference is required")
    uses_checkout = False
    for reference in actions:
        if reference.startswith("./"):
            continue
        if "@" not in reference:
            failures.append(f"{label}: action is not pinned: {reference}")
            continue
        repository, revision = reference.rsplit("@", 1)
        if not repository.count("/") == 1 or not SHA_RE.fullmatch(revision):
            failures.append(f"{label}: external action must be pinned to a full 40-character commit SHA: {reference}")
        if repository == "actions/checkout":
            uses_checkout = True
    if uses_checkout and not re.search(r"(?m)^\s+persist-credentials:\s*false\s*$", text):
        failures.append(f"{label}: actions/checkout must set persist-credentials: false")

    jobs_match = re.search(r"(?m)^jobs:\s*\n", text)
    job_section = text[jobs_match.end():] if jobs_match else ""
    jobs = list(JOB_RE.finditer(job_section))
    if not jobs:
        failures.append(f"{label}: at least one job is required")
    for index, match in enumerate(jobs):
        start = match.end()
        end = jobs[index + 1].start() if index + 1 < len(jobs) else len(job_section)
        job_body = job_section[start:end]
        job_name = match.group(1)
        if not re.search(r"(?m)^    timeout-minutes:\s*[1-9][0-9]*\s*$", job_body):
            failures.append(f"{label}: job {job_name} must declare timeout-minutes")
        if not re.search(r"(?m)^    runs-on:\s*ubuntu-24\.04\s*$", job_body):
            failures.append(f"{label}: job {job_name} must use the approved ubuntu-24.04 hosted runner")
        job_permissions = re.search(r"(?m)^    permissions:\s*\n((?:^      [^\n]+\n?)+)", job_body)
        if job_permissions:
            job_permission_lines = [line.strip() for line in job_permissions.group(1).splitlines() if line.strip()]
            if job_permission_lines != ["contents: read"]:
                failures.append(f"{label}: job {job_name} may not elevate or broaden permissions")

    if re.search(r"(?m)^\s*continue-on-error:\s*true\s*$", text):
        # Advisory checks may be non-blocking, but this must be explicit in a comment.
        lines = text.splitlines()
        for line_number, line in enumerate(lines):
            if re.match(r"\s*continue-on-error:\s*true\s*$", line):
                preceding = "\n".join(lines[max(0, line_number - 4):line_number])
                if "P1" not in preceding and "advisory" not in preceding.lower():
                    failures.append(f"{label}:{line_number + 1}: continue-on-error requires an explicit P1/advisory explanation")

    return failures


def validate(root: Path = ROOT) -> list[str]:
    workflow_dir = root / ".github" / "workflows"
    workflows = sorted(workflow_dir.glob("*.yml")) + sorted(workflow_dir.glob("*.yaml"))
    if not workflows:
        return [".github/workflows: no workflow files found"]
    failures: list[str] = []
    for path in workflows:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            failures.append(f"{path.relative_to(root)}: cannot read workflow ({exc})")
            continue
        failures.extend(validate_text(path.relative_to(root), text))

    quality_script = root / "scripts" / "quality" / "check_all.sh"
    if not quality_script.is_file() or "validate_traceability.py --all" not in quality_script.read_text(encoding="utf-8"):
        failures.append("scripts/quality/check_all.sh: Repository Policy must scan every formal Feature traceability manifest with --all")
    trust_validator = root / "scripts" / "authorization" / "validate_trust_root_changes.py"
    change_classifier = root / "scripts" / "authorization" / "classify_changes.py"
    g4_validator = root / "scripts" / "authorization" / "validate_g4_changes.py"
    if not trust_validator.is_file() or not change_classifier.is_file() or not g4_validator.is_file():
        failures.append("scripts/authorization: trusted G4 validator, change classifier and isolated trust-root validator are required")
    elif g4_validator.is_file():
        g4_text = g4_validator.read_text(encoding="utf-8")
        required_g4_base_conditions = (
            "base workflow must already be IMPLEMENTATION_READY/WAIT_G4 before G4 issuance",
            "base task plan must be in review state before G4 issuance",
            "must already be approved on the trusted base before G4 issuance",
            "task-plan scope changed between G3-reviewed base and G4 approval",
            "G3-approved traceability manifest must already exist on the trusted base before G4 issuance",
        )
        for required in required_g4_base_conditions:
            if required not in g4_text:
                failures.append(f"scripts/authorization/validate_g4_changes.py: missing base-anchored G4 precondition: {required}")

    if quality_script.is_file():
        quality_text = quality_script.read_text(encoding="utf-8")
        for required_test in (
            "scripts/authorization/test_validate_g4_changes.py",
            "scripts/authorization/test_classify_changes.py",
            "scripts/authorization/test_validate_trust_root_changes.py",
        ):
            if required_test not in quality_text:
                failures.append(f"scripts/quality/check_all.sh: missing authorization/trust-root regression suite {required_test}")
    trust_readme = root / ".github" / "g4-approvers" / "README.md"
    if not trust_readme.is_file() or "trust-root-maintenance" not in trust_readme.read_text(encoding="utf-8"):
        failures.append(".github/g4-approvers/README.md: trust-root-maintenance environment setup instructions are required")

    dependabot = root / ".github" / "dependabot.yml"
    if not dependabot.is_file():
        failures.append(".github/dependabot.yml: weekly Cargo and GitHub Actions update policy is required")
    else:
        dependency_policy = dependabot.read_text(encoding="utf-8")
        for ecosystem in ("cargo", "github-actions"):
            if f"package-ecosystem: {ecosystem}" not in dependency_policy:
                failures.append(f".github/dependabot.yml: missing {ecosystem} update configuration")
        if len(re.findall(r"(?m)^\s*interval:\s*weekly\s*$", dependency_policy)) < 2:
            failures.append(".github/dependabot.yml: Cargo and GitHub Actions updates must both be weekly")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    failures = validate(args.root.resolve())
    if failures:
        print("[FAIL] CI workflow policy violations:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    workflow_dir = args.root.resolve() / ".github" / "workflows"
    count = len(list(workflow_dir.glob("*.yml"))) + len(list(workflow_dir.glob("*.yaml")))
    print(f"[PASS] CI workflow policy validated: {count} workflow(s).")
    print("[NOTE] GitHub-hosted execution and branch protection must still be verified in the repository settings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
