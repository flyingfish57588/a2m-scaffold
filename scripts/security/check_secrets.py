#!/usr/bin/env python3
"""Scan repository text files for high-confidence secret patterns and private-key files.

The scanner never prints matched secret values. It is a baseline guard, not a replacement
for a dedicated secret-scanning product or provider-side secret controls.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_FILE_BYTES = 1_000_000
SKIP_DIRS = {
    ".git", "target", ".venv", "venv", "__pycache__", "node_modules",
    ".mypy_cache", ".pytest_cache", "dist", "build",
}
SKIP_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf",
    ".zip", ".gz", ".xz", ".sqlite", ".db", ".bin", ".so", ".dylib",
    ".dll", ".exe", ".rlib", ".rmeta", ".o", ".a",
}
SAFE_ENV_EXAMPLES = {".env.example", ".env.sample", ".env.template"}

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----")),
    ("AWS_ACCESS_KEY_ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b")),
    ("SLACK_TOKEN", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    ("STRIPE_LIVE_SECRET", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{20,}\b")),
    ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("OPENAI_STYLE_SECRET", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}\b")),
    ("JWT_COMPACT_TOKEN", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
)

SENSITIVE_SUFFIXES = {".pem", ".p12", ".pfx", ".p7b", ".p7c", ".jks", ".keystore"}
SENSITIVE_NAMES = {"id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", "authorized_keys_private"}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str
    message: str


def is_safe_env_example(path: Path) -> bool:
    return path.name in SAFE_ENV_EXAMPLES


def is_sensitive_file(path: Path) -> bool:
    name = path.name.lower()
    return (path.suffix.lower() in SENSITIVE_SUFFIXES or name in SENSITIVE_NAMES
            or (name.startswith(".env") and not is_safe_env_example(path)))


def iter_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in relative_parts):
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        yield path


def scan(root: Path) -> tuple[list[Finding], int]:
    findings: list[Finding] = []
    scanned = 0
    root = root.resolve()
    for path in iter_files(root):
        relative = path.relative_to(root).as_posix()
        if is_sensitive_file(path):
            findings.append(Finding(relative, 1, "SENSITIVE_FILE", "敏感凭据/私钥文件不应进入仓库；确认是否为真实凭据并移出版本控制。"))
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        scanned += 1
        for line_number, line in enumerate(content.splitlines(), start=1):
            for rule, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    findings.append(Finding(relative, line_number, rule, "检测到高置信度 Secret 特征；扫描器不会输出匹配值。"))
    # Deduplicate a sensitive file that also contains a private-key marker only when
    # the rule is identical; different rules remain useful diagnostics.
    unique: dict[tuple[str, int, str], Finding] = {}
    for finding in findings:
        unique[(finding.path, finding.line, finding.rule)] = finding
    return sorted(unique.values(), key=lambda item: (item.path, item.line, item.rule)), scanned


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (defaults to this script's workspace)")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error(f"repository root does not exist: {args.root}")
    findings, scanned = scan(args.root)
    print(f"Text files scanned: {scanned}")
    if findings:
        print("Potential secret/security-file findings (values are intentionally redacted):")
        for item in findings:
            print(f"- {item.path}:{item.line}: {item.rule}: {item.message}")
        print("[FAIL] Review findings; do not paste secret values into logs or reports.")
        return 1
    print("[PASS] No configured high-confidence secret patterns or sensitive credential files found.")
    print("NOTE: this baseline scanner is not a complete secret scanner; use an approved dedicated scanner in CI/release workflows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
