#!/usr/bin/env python3
"""Classify Git changes for the protected trust-root maintenance path."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

TRUST_ROOT_PREFIXES = (
    ".github/g4-approvers/", ".github/workflows/", ".github/rulesets/",
    "scripts/authorization/", "scripts/ci/", "scripts/architecture/", "scripts/code/",
    "scripts/context/", "scripts/docs/", "scripts/lib/", "scripts/project-map/",
    "scripts/quality/", "scripts/security/", "scripts/traceability/", "scripts/workflow/",
    "harness/templates/", "docs/architecture/", "docs/engineering/", "docs/process/", "docs/security/",
)
TRUST_ROOT_FILES = {".github/CODEOWNERS", ".github/CODEOWNERS.example", ".github/dependabot.yml", "AGENTS.md"}


def git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


def changed_paths(root: Path, base_ref: str, head_ref: str) -> list[str]:
    raw = git(root, "diff", "--name-only", "-z", "--no-renames", f"{base_ref}..{head_ref}")
    return sorted({part.decode("utf-8", errors="surrogateescape") for part in raw.split(b"\0") if part})


def is_trust_root_path(path: str) -> bool:
    normalized = path.replace("\\", "/")
    return normalized in TRUST_ROOT_FILES or normalized.startswith(TRUST_ROOT_PREFIXES)


def classify(root: Path, base_ref: str, head_ref: str) -> dict[str, object]:
    paths = changed_paths(root, base_ref, head_ref)
    trust_paths = [path for path in paths if is_trust_root_path(path)]
    return {
        "base_ref": base_ref,
        "head_ref": head_ref,
        "trust_root_changed": bool(trust_paths),
        "trust_root_paths": trust_paths,
        "changed_paths": paths,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--base-ref", required=True)
    parser.add_argument("--head-ref", default="HEAD")
    parser.add_argument("--github-output", type=Path, help="append GitHub Actions outputs")
    args = parser.parse_args()
    try:
        result = classify(args.root.resolve(), args.base_ref, args.head_ref)
    except Exception as exc:
        print(f"[FAIL] Cannot classify Git changes: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.github_output:
        with args.github_output.open("a", encoding="utf-8") as handle:
            handle.write(f"base_sha={args.base_ref}\n")
            handle.write(f"trust_root_changed={'true' if result['trust_root_changed'] else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
