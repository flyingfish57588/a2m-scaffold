#!/usr/bin/env python3
"""Validate isolated trust-root maintenance changes after GitHub environment approval."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

APPROVERS_PATH = ".github/g4-approvers/approvers.txt"
KEY_DIR = ".github/g4-approvers/keys/"
CODEOWNERS_PATH = ".github/CODEOWNERS"
FINGERPRINT_RE = re.compile(r"^(?:[A-F0-9]{40}|[A-F0-9]{64})$")
ALLOWED_PREFIXES = (
    ".github/g4-approvers/", ".github/workflows/", ".github/rulesets/",
    "scripts/authorization/", "scripts/ci/", "scripts/architecture/", "scripts/code/",
    "scripts/context/", "scripts/docs/", "scripts/lib/", "scripts/project-map/",
    "scripts/quality/", "scripts/security/", "scripts/traceability/", "scripts/workflow/",
    "harness/templates/", "docs/architecture/", "docs/engineering/", "docs/process/", "docs/security/",
)
ALLOWED_FILES = {
    ".github/CODEOWNERS", ".github/CODEOWNERS.example", ".github/dependabot.yml", "AGENTS.md",
}
REQUIRED_CODEOWNER_PATTERNS = (
    "/.github/g4-approvers/", "/.github/workflows/", "/.github/rulesets/", "/.github/CODEOWNERS",
    "/scripts/authorization/", "/scripts/ci/", "/scripts/architecture/", "/scripts/code/",
    "/scripts/context/", "/scripts/docs/", "/scripts/lib/", "/scripts/project-map/",
    "/scripts/quality/", "/scripts/security/", "/scripts/traceability/", "/scripts/workflow/",
    "/harness/templates/", "/docs/architecture/", "/docs/engineering/", "/docs/process/", "/docs/security/",
    "/AGENTS.md",
)


def run_git(root: Path, *args: str, text: bool = False) -> str | bytes:
    result = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=text)
    return result.stdout


def show(root: Path, ref: str, path: str) -> bytes | None:
    result = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=root, capture_output=True)
    return result.stdout if result.returncode == 0 else None


def changed_paths(root: Path, base_ref: str, head_ref: str) -> list[str]:
    raw = run_git(root, "diff", "--name-only", "-z", "--no-renames", f"{base_ref}..{head_ref}")
    assert isinstance(raw, bytes)
    return sorted({item.decode("utf-8", errors="surrogateescape") for item in raw.split(b"\0") if item})


def validate_approvers_and_keys(root: Path, head_ref: str) -> list[str]:
    errors: list[str] = []
    raw = show(root, head_ref, APPROVERS_PATH)
    if raw is None:
        return [f"trust-root maintenance must retain {APPROVERS_PATH}"]
    identities: dict[str, str] = {}
    for line in raw.decode("utf-8", errors="replace").splitlines():
        value = line.split("#", 1)[0].strip()
        if not value:
            continue
        parts = [part.strip() for part in value.split("|", 1)]
        fingerprint = parts[0].upper()
        identity = parts[1] if len(parts) == 2 else ""
        if not FINGERPRINT_RE.fullmatch(fingerprint) or not identity or any(char in identity for char in "\r\n|"):
            errors.append(f"invalid approver entry; expected FULL_FINGERPRINT|CANONICAL_ID: {value!r}")
        elif fingerprint in identities:
            errors.append(f"duplicate approver fingerprint: {fingerprint}")
        else:
            identities[fingerprint] = identity
    if not identities:
        errors.append("trust-root maintenance must leave at least one trusted approver configured")
        return errors

    imported: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="trust-root-gpg-") as tmp:
        home = Path(tmp)
        home.chmod(0o700)
        key_paths = run_git(root, "ls-tree", "-r", "--name-only", head_ref, "--", KEY_DIR, text=True).splitlines()
        for key_path in key_paths:
            if not key_path.lower().endswith((".asc", ".pub", ".gpg")):
                continue
            key_bytes = show(root, head_ref, key_path)
            if not key_bytes:
                continue
            result = subprocess.run(["gpg", "--batch", "--homedir", str(home), "--import"], input=key_bytes, capture_output=True)
            if result.returncode != 0:
                errors.append(f"cannot import public key {key_path}: {result.stderr.decode(errors='replace').strip()}")
                continue
            listing = subprocess.run(
                ["gpg", "--batch", "--homedir", str(home), "--with-colons", "--fingerprint", "--list-keys"],
                capture_output=True, text=True,
            )
            imported.update(
                line.split(":")[9].upper()
                for line in listing.stdout.splitlines()
                if line.startswith("fpr:") and len(line.split(":")) > 9
            )
        secret_listing = subprocess.run(
            ["gpg", "--batch", "--homedir", str(home), "--with-colons", "--list-secret-keys"],
            capture_output=True, text=True,
        )
        if any(line.startswith(("sec:", "ssb:")) for line in secret_listing.stdout.splitlines()):
            errors.append("private key material must never be committed in the trust-root key directory")
    missing = sorted(set(identities) - imported)
    if missing:
        errors.append("approver fingerprints lack matching imported public keys: " + ", ".join(missing))
    return errors


def validate_codeowners(root: Path, head_ref: str) -> list[str]:
    raw = show(root, head_ref, CODEOWNERS_PATH)
    if raw is None:
        return [f"trust-root maintenance requires an active {CODEOWNERS_PATH}; .example is not active protection"]
    text = raw.decode("utf-8", errors="replace")
    active_lines = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if not active_lines:
        return [f"{CODEOWNERS_PATH} must contain active owner rules"]
    rules: dict[str, list[str]] = {}
    for line in active_lines:
        parts = line.split()
        if len(parts) < 2:
            return [f"invalid CODEOWNERS rule: {line!r}"]
        pattern, owners = parts[0], parts[1:]
        if any(owner.startswith("@ORG/") or "REPLACE" in owner.upper() or owner.startswith("@EXAMPLE") for owner in owners):
            return [f"CODEOWNERS contains placeholder owner: {line!r}"]
        if not all(owner.startswith("@") for owner in owners):
            return [f"CODEOWNERS owner must be a GitHub user/team: {line!r}"]
        rules[pattern] = owners
    missing = [pattern for pattern in REQUIRED_CODEOWNER_PATTERNS if pattern not in rules]
    if missing:
        return ["CODEOWNERS must explicitly protect trust-root paths: " + ", ".join(missing)]
    return []


def validate(root: Path, base_ref: str, head_ref: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    try:
        run_git(root, "cat-file", "-e", f"{base_ref}^{{commit}}")
        run_git(root, "cat-file", "-e", f"{head_ref}^{{commit}}")
        paths = changed_paths(root, base_ref, head_ref)
    except Exception as exc:
        return [f"cannot inspect trust-root Git diff: {exc}"], []
    trust_paths = [path for path in paths if path.startswith(ALLOWED_PREFIXES) or path in ALLOWED_FILES]
    unexpected = sorted(set(paths) - set(trust_paths))
    if not trust_paths:
        errors.append("no trust-root files changed; this validator is only for trust-root maintenance")
    if unexpected:
        errors.append("trust-root maintenance PR must be isolated from Feature/source changes: " + ", ".join(unexpected))
    errors.extend(validate_approvers_and_keys(root, head_ref))
    errors.extend(validate_codeowners(root, head_ref))
    return errors, trust_paths


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--base-ref", required=True)
    parser.add_argument("--head-ref", default="HEAD")
    args = parser.parse_args()
    errors, paths = validate(args.root.resolve(), args.base_ref, args.head_ref)
    if errors:
        print("[FAIL] Trust-root maintenance validation:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"[PASS] {len(paths)} isolated trust-root path(s) validated after protected GitHub environment approval.")
    print("[NOTE] The GitHub environment must require security-owner reviewers; this script cannot inspect repository environment settings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
